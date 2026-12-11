"""Addressed regressions using existing qualification owner; no private output."""
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING

PIN=json.loads(r'''{"agent":"b12577bb40e454169d12827ccabdab1d0686845d","agentTree":"1546d169da11a7ec5712261dcc290ded56416964","previous_run":48831628163,"scope":"AGENT0612_ADDRESSED_ACCUMULATED_REGRESSION","publish":false,"productAccepted":false}''')
REQUEST=".github/ci-requests/agent0612-addressed.json"
PREFIX="refs/heads/ci/once/agent0612-addressed/"
CORE_GROUPS={"python":(118,221),"qwen-default":(466,),"qwen-short":(466,)}
DESKTOP_ORDINALS=(961,1109,1160)

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL,encoding="utf-8").strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]
    head=git("rev-parse","HEAD")
    if (os.environ.get("GITHUB_REPOSITORY")!="Faust-S/Center"
        or os.environ.get("GITHUB_EVENT_NAME")!="push"
        or os.environ.get("GITHUB_RUN_ATTEMPT")!="1"
        or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"
        or not ref.startswith(PREFIX)):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent))
        and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent
        and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})

def qwen_diagnostics(q,label):
    helper=q.src/"tests/meta_harness_qwen_diagnostic.py"
    allowed=set()
    for node in ast.parse(helper.read_text(encoding="utf-8")).body:
        if (isinstance(node,ast.Assign) and len(node.targets)==1
            and isinstance(node.targets[0],ast.Name)
            and node.targets[0].id in {"_ALLOWED","_GRAPH_ALLOWED","_PROCESS_ALLOWED","_SYSTEM_ALLOWED"}
            and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name)
            and node.value.func.id=="frozenset" and len(node.value.args)==1):
            allowed.update(v for v in ast.literal_eval(node.value.args[0])
                           if isinstance(v,str) and re.fullmatch("[A-Za-z0-9_]{1,100}",v))
    if len(allowed)<40:
        status("QWEN_DIAGNOSTIC_ADMISSION","FAIL")
        return False
    status("QWEN_DIAGNOSTIC_ADMISSION","PASS")
    data=(q.logs/(label+".log")).read_text(encoding="utf-8",errors="replace")
    for field in ("QWEN_PRODUCT_BLOCKED","QWEN_PRODUCT_DIAGNOSTIC"):
        values=re.findall(r"(?m)^\s*"+field+r"=([A-Za-z0-9_]+)\s*$",data)
        for value in sorted(set(values)&allowed):
            status(field,value)
    for payload in sorted(set(re.findall(r"TRANSPORT_DIAGNOSTIC:FIRST:([A-Za-z0-9_:]{1,1400})",data))):
        status("QWEN_FIRST_REFUSAL",":".join(v if v in allowed else "OTHER" for v in payload.split(":")[:16]))
    fixture={"WIN_PATH_LENGTH","WIN_CWD_INVALID","WIN_PATH_MISSING","WIN_ACCESS_DENIED","WIN_SHARING_VIOLATION","WIN_INVALID_PARAMETER","ACP_ERROR","STOP_UNCONFIRMED","CANCELLED","FILE_NOT_FOUND","NOT_DIRECTORY","PERMISSION_ERROR","BROKEN_PIPE","TIMEOUT","UNICODE_ERROR","TYPE_ERROR","VALUE_ERROR","ASSERTION_ERROR","OS_ERROR","RUNTIME_ERROR","OTHER"}
    for phase,kind in sorted(set(re.findall(r"QWEN_FIXTURE_PROCESS=(OPENED|START):([A-Z_]+)",data))):
        if kind in fixture:
            status("QWEN_FIXTURE_PROCESS",phase+":"+kind)
    return True

def run(q,token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):
        return False
    if sys.version_info[:2]!=(3,12) or os.name!="nt":
        return False
    group=os.environ.get("QUALIFICATION_GROUP","")
    catalogue=[p for p in q.files if re.fullmatch(r"tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py",p) and not MODELING.fullmatch(p)]
    if len(catalogue)!=663 or len(q.files)!=4033:
        status("CATALOGUE_ADMISSION","FAIL")
        return False
    status("CATALOGUE_ADMISSION","PASS")
    if group=="desktop":
        files=[q.files[i-1] for i in DESKTOP_ORDINALS]
        if not all(re.fullmatch(r"desktop/tests/[A-Za-z0-9_-]+\.test\.mjs",p) for p in files):
            return False
        node=shutil.which("node")
        npm=shutil.which("npm.cmd")
        if not node or not npm:
            return False
        npmcli=Path(npm).parent/"node_modules"/"npm"/"bin"/"npm-cli.js"
        if not npmcli.is_file():
            return False
        if q.run("DESKTOP_NPM_CI",[node,npmcli,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=q.src/"desktop",timeout=900)[0]:
            return False
        report=q.logs/"addressed-node-failures.jsonl"
        reporter=Path(__file__).resolve().parents[1]/"agent065-modeling"/"node-failures.mjs"
        code,out=q.run("NODE_REGRESSION",[node,"--test","--test-reporter=tap","--test-reporter="+reporter.as_uri(),"--test-reporter-destination=stdout","--test-reporter-destination="+str(report),*[p.removeprefix("desktop/") for p in files]],cwd=q.src/"desktop",timeout=900,report=False)
        from report_evidence import node_counts,node_accepted
        counts=node_counts(out)
        if counts is not None:
            for k,v in counts.items():
                status("NODE_"+k.upper(),v)
        good=node_accepted(code,True,counts)
        q.results["NODE_REGRESSION"]=good
        status("NODE_REGRESSION","PASS" if good else "FAIL")
        if not good:
            q.diagnostics("NODE_REGRESSION",out)
            q.node_locations(out,report)
        return all(q.results.values())
    if group not in CORE_GROUPS:
        return False
    files=[catalogue[i-1] for i in CORE_GROUPS[group]]
    for i in CORE_GROUPS[group]:
        status("ORIGINAL_CORE_MODULE_ORDINAL",i)
    py=q.venv("addressqa",["requirements-ci.txt"])
    if py is None:
        return False
    if q.run("TEST_SYNTAX",[py,"-c","from pathlib import Path; import sys; [compile(Path(p).read_bytes(),p,'exec') for p in sys.argv[1:]]",*files],timeout=120)[0]:
        return False
    if group=="python":
        if q.run("ORIGINAL_ORTOOLS_DEPENDENCY",[py,"-m","pip","install","ortools==9.14.6206","simpy==4.1.2"],timeout=600)[0]:
            return False
        if q.run("ORIGINAL_ORTOOLS_VERSION",[py,"-c","from importlib.metadata import version; from ortools.constraint_solver import pywrapcp; assert version('ortools')=='9.14.6206'; assert callable(pywrapcp.RoutingModel); import simpy; assert version('simpy')=='4.1.2'"],timeout=60)[0]:
            return False
    if group=="qwen-short":
        base=q.root/"p"
        if base.exists() or len(str(base))>100:
            status("SHORT_TEST_ROOT_ADMISSION","FAIL")
            return False
        q.env["PYTEST_ADDOPTS"]="--basetemp="+str(base)
        status("SHORT_TEST_ROOT_LENGTH",len(str(base)))
        status("SHORT_TEST_ROOT_ADMISSION","PASS")
    elif group=="qwen-default":
        q.env.pop("PYTEST_ADDOPTS",None)
        status("DEFAULT_TEST_ROOT","PASS")
    label="ADDRESSED_CORE_REGRESSION"
    q.pytest(label,py,files,native=group.startswith("qwen-"),timeout=1800)
    if group.startswith("qwen-") and not qwen_diagnostics(q,label):
        return False
    return all(q.results.values())

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None
    ok=False
    clean=True
    try:
        if not admit():
            status("ADMISSION","FAIL")
            return 1
        status("ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-full-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        status("ADDRESSED_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("PRODUCT_ACCEPTED","false")
    status("ADDRESSED_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
