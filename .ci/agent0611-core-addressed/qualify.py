"""Exact native build and Rust diagnostics. No raw private output or delivery."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING
PIN=json.loads("{\"agent\":\"7e9150356dca421072ad1a43d45af0b7d25024e7\",\"agentTree\":\"58f9f76f86e146aa85a245d1bfbaf4567a005971\",\"scope\":\"AGENT0611_CORE_ADDRESSED_AND_NATIVE_DEPENDENCIES\",\"installedAccepted\":false,\"publish\":false}")
REQUEST=".github/ci-requests/agent0611-core-addressed.json"
PREFIX="refs/heads/ci/once/agent0611-core-addressed/"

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

# Original failing modules and the related existing regression modules.
# Only exact catalogue ordinals and finite diagnostics leave the runner.
GROUPS={
    "remaining-architecture": [
        217,
        533,
        589,
        591
    ],
    "interaction-surface": [
        8,
        69,
        488
    ],
    "word": [
        84,
        85,
        86,
        87,
        88
    ],
    "excel": [
        70,
        71,
        72,
        73
    ],
    "powerpoint": [
        78,
        79,
        80,
        81
    ],
    "flint": [
        338,
        340,
        344,
        345,
        347
    ]
}
def run(q, token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):return False
    catalog=[p for p in q.files if re.fullmatch(r'tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py',p) and not MODELING.fullmatch(p)]
    selected=[i for rows in GROUPS.values() for i in rows]
    if len(catalog)!=657 or len(selected)!=25 or len(set(selected))!=25:
        status("CORE_CATALOGUE_ADMISSION","FAIL");return False
    group=os.environ.get("QUALIFICATION_GROUP","")
    if group not in GROUPS:return False
    files=[catalog[i-1] for i in GROUPS[group]]
    status("CORE_CATALOGUE_ADMISSION","PASS")
    status("ADDRESSED_MODULES",len(files))
    for i in GROUPS[group]:status("ORIGINAL_CORE_MODULE_ORDINAL",i)
    if group=="ocr":
        from release_gate import OCR_MODULE, ocr_gate
        if files!=[OCR_MODULE]:return False
        return ocr_gate(q)
    py=q.venv("addressqa",["requirements-ci.txt"])
    if py is None:return False
    if q.run("TEST_SYNTAX",[py,"-c","from pathlib import Path; import sys; [compile(Path(p).read_bytes(),p,'exec') for p in sys.argv[1:]]",*files],timeout=120)[0]:
        return False
    if group=="remaining-architecture":
        # Emit only existing, finite rule identifiers and catalogue ordinals.
        # The JSON, source paths and detail remain in disposable private logs.
        _, raw=q.run("ARCHITECTURE_DIAGNOSTIC",[py,q.src/"tools/dependency_graph_check.py"],timeout=120,report=False)
        try:
            result=json.loads(raw)
            for item in result.get("issues",[]):
                rule=item.get("rule")
                coordinate=q.coordinates.get(item.get("path"))
                if rule in {"FD-01","FD-02","FD-03","FD-04","FD-05","FD-06","FD-07","FD-08","CR-01"} and coordinate:
                    status("ARCHITECTURE_RULE_FILE",rule+":"+str(coordinate))
            status("ARCHITECTURE_ISSUES",len(result.get("issues",[])))
        except (ValueError,TypeError,AttributeError):
            status("ARCHITECTURE_DIAGNOSTIC","UNAVAILABLE")
        for p in sorted((q.src/"tools").glob("*.py")):
            src=p.read_text(encoding="utf-8")
            hits=[src.index(t) for t in ("from adapters","from providers","from runtime") if t in src]
            if hits and not 0<=src.find("sys.path.insert(0")<min(hits):
                coordinate=q.coordinates.get(p.relative_to(q.src).as_posix())
                if coordinate:status("ENTRYPOINT_ROOT_FILE",coordinate)
    if group=="routing":
        if q.run("ORIGINAL_ORTOOLS_DEPENDENCY",[py,"-m","pip","install","ortools==9.14.6206","simpy==4.1.2"],timeout=600)[0]:return False
        if q.run("ORIGINAL_ORTOOLS_VERSION",[py,"-c","from importlib.metadata import version; from ortools.constraint_solver import pywrapcp; assert version('ortools')=='9.14.6206'; assert callable(pywrapcp.RoutingModel); import simpy; assert version('simpy')=='4.1.2'; assert callable(simpy.Environment)"],timeout=60)[0]:return False
    q.pytest("ADDRESSED_CORE_REGRESSION",py,files,native=group=="routing",timeout=1800)
    status("INSTALLED_GUI","NOT_RUN")
    return all(q.results.values())

def main():
    if not admit():status("ADMISSION","FAIL");return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    # Reuse the original prefix required by cleanup_private. Never widen
    # its deletion guard or suppress a failed cleanup.
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-addressed-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root);ok=run(q,token)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        status("ADDRESSED_CORE_INTERNAL","FAIL")
    finally:
        del token
        clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("ADDRESSED_CORE_QUALIFICATION","PASS" if ok and clean else "FAIL")
    status("PRODUCT_ACCEPTED","false")
    return 0 if ok and clean else 1
if __name__=="__main__":sys.exit(main())
