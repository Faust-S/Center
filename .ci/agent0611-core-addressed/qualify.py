"""Exact native build and Rust diagnostics. No raw private output or delivery."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING
PIN=json.loads("{\"agent\":\"3f1315185e9cccd91719bb57e09eab246dd37238\",\"agentTree\":\"c55747be9abac700845e15bd685c041fe744334b\",\"scope\":\"AGENT0611_CORE_ADDRESSED_AND_NATIVE_DEPENDENCIES\",\"installedAccepted\":false,\"publish\":false}")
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

# The previous full regression reported failures in 27 of 657 exact Core
# modules. Ordinals refer to the unchanged sorted source catalogue.
# No failing module is omitted; OCR and routing use their original native
# requirements instead of requiring optional software in ordinary Core.
GROUPS={
    "corrected-retry": [64,96,400],
    "corrected-install": [107,353,462,553,583],
    "corrected-runtime": [489,539,591],
    "remaining-contracts": [8,17,94,217,481,517,533,582,589,638],
    "remaining-native-and-harness": [185,456,598,603],
    "routing": [113],
    "ocr": [158],
}
def run(q, token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):return False
    catalog=[p for p in q.files if re.fullmatch(r'tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py',p) and not MODELING.fullmatch(p)]
    selected=[i for rows in GROUPS.values() for i in rows]
    if len(catalog)!=657 or len(selected)!=27 or len(set(selected))!=27:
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
    if group=="routing":
        if q.run("ORIGINAL_ORTOOLS_DEPENDENCY",[py,"-m","pip","install","ortools==9.14.6206"],timeout=600)[0]:return False
        if q.run("ORIGINAL_ORTOOLS_VERSION",[py,"-c","from importlib.metadata import version; from ortools.constraint_solver import pywrapcp; assert version('ortools')=='9.14.6206'; assert callable(pywrapcp.RoutingModel)"],timeout=60)[0]:return False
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
