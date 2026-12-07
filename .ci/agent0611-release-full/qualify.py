"""Exact full Agent 0.6.11 qualification using original disposable owners."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING
PIN=json.loads("{\"agent\":\"26cb578e456b8f9ac07588325d1d65f61c696bb8\",\"agentTree\":\"a12448fc284c5cfb3560a8eeaaf7c83142f25293\",\"scope\":\"CONSOLIDATED_AGENT0611_FULL_SOURCE_AND_DESKTOP\",\"installedAccepted\":false,\"publish\":false}")
REQUEST=".github/ci-requests/agent0611-release-full.json"
PREFIX="refs/heads/ci/once/agent0611-release-full/"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})

# All original tests are included in exactly one Python group. Native
# prerequisites are isolated from ordinary Core, not skipped or simulated.
ROUTING_ORDINALS = (103, 104, 105, 106, 111)
OCR_ORDINAL = 158

def run(q, token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):
        return False
    if sys.version_info[:2] != (3,12):
        q.block("PYTHON_BASELINE")
        return False
    catalogue = [p for p in q.files if re.fullmatch(r'tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py',p)]
    core = [p for p in catalogue if not MODELING.fullmatch(p)]
    modeling = [p for p in catalogue if MODELING.fullmatch(p)]
    if (len(catalogue),len(core),len(modeling)) != (681,657,24):
        q.block("FULL_CATALOGUE_ADMISSION")
        return False
    from release_gate import OCR_MODULE, ocr_gate
    ocr = [core[OCR_ORDINAL-1]]
    routing = [core[i-1] for i in ROUTING_ORDINALS]
    ordinary = [p for p in core if p not in routing and p not in ocr]
    all_python = ordinary + routing + ocr + modeling
    if ocr != [OCR_MODULE] or len(ordinary)!=651 or len(all_python)!=681 or len(set(all_python))!=681 or set(all_python)!=set(catalogue):
        q.block("FULL_CATALOGUE_ADMISSION")
        return False
    status("FULL_CATALOGUE_ADMISSION","PASS")
    status("PYTHON_CATALOGUE",len(catalogue))
    group = os.environ.get("QUALIFICATION_GROUP","")
    if group == "desktop":
        return q.desktop()
    if group == "ocr":
        return ocr_gate(q)
    if group == "native-modeling":
        py=q.venv("modelqa",["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
        if py is None:
            return False
        if q.run("NATIVE_VERSION_CHECK",[py,"-c",
            "from importlib.metadata import version; from tempfile import TemporaryDirectory; from adapters.modeling.mesa_live_dependencies import prepare_native_environment,require_native_dependencies; scratch=TemporaryDirectory(); prepare_native_environment(scratch.name); require_native_dependencies(scratch.name); import mesa,simpy,r4pm,solara; pins={'mesa':'3.5.2','simpy':'4.1.2','r4pm':'0.6.2','solara':'1.66.3','solara-ui':'1.66.3','solara-server':'1.66.3','solara-assets2':'1.1.0'}; assert all(version(k)==v for k,v in pins.items()); scratch.cleanup()"],timeout=120)[0]:
            return False
        q.pytest("MODELING_NATIVE_REGRESSION",py,modeling,native=True,timeout=1800)
    elif group == "routing":
        py=q.venv("routingqa",["requirements-ci.txt"])
        if py is None:
            return False
        if q.run("ORIGINAL_ORTOOLS_DEPENDENCY",[py,"-m","pip","install","ortools==9.14.6206","simpy==4.1.2"],timeout=600)[0]:
            return False
        if q.run("ORIGINAL_ORTOOLS_VERSION",[py,"-c","from importlib.metadata import version; from ortools.constraint_solver import pywrapcp; assert version('ortools')=='9.14.6206'; assert callable(pywrapcp.RoutingModel); import simpy; assert version('simpy')=='4.1.2'; assert callable(simpy.Environment)"],timeout=60)[0]:
            return False
        q.pytest("ROUTING_NATIVE_REGRESSION",py,routing,native=True,timeout=1800)
    elif group == "core":
        q.run("PYTHON_COMPILE",[sys.executable,"-m","compileall","-q","adapters","runtime","cells","providers","surfaces"],timeout=180)
        py=q.venv("coreqa",["requirements-ci.txt"])
        if py is None:
            return False
        code,raw=q.run("ARCHITECTURE_DIAGNOSTIC",[py,q.src/"tools/dependency_graph_check.py"],timeout=120,report=False)
        try:
            result=json.loads(raw)
            issues=result["issues"]
            if not isinstance(issues,list):
                raise ValueError("invalid architecture report")
            for item in issues:
                rule=item.get("rule")
                coordinate=q.coordinates.get(item.get("path"))
                if rule in {"FD-01","FD-02","FD-03","FD-04","FD-05","FD-06","FD-07","FD-08","CR-01"} and coordinate:
                    status("ARCHITECTURE_RULE_FILE",rule+":"+str(coordinate))
            status("ARCHITECTURE_ISSUES",len(issues))
            good=code==0 and result.get("status")=="PASS" and not issues
        except (ValueError,TypeError,KeyError,AttributeError):
            good=False
        q.results["ARCHITECTURE_DIAGNOSTIC"]=good
        status("ARCHITECTURE_DIAGNOSTIC","PASS" if good else "FAIL")
        q.pytest("CORE_REGRESSION",py,ordinary,timeout=3300)
    else:
        return False
    status("INSTALLED_GUI","NOT_RUN")
    return all(q.results.values())

def main():
    if not admit():
        status("ADMISSION","FAIL")
        return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-full-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        status("FULL_QUALIFICATION_INTERNAL","FAIL")
    finally:
        del token
        clean=cleanup_private(root)
        status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("GROUP_QUALIFICATION","PASS" if ok and clean else "FAIL")
    status("PRODUCT_ACCEPTED","false")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
