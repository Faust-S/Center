"""Exact, disposable source-package preflight; no native install or publication."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"2badac40517491a2ddb0af19073dd030c8d8655d\",\"agentTree\":\"ce90b4a5ae3cd1dbcbd5384f6ebdb318b4f060ad\",\"priorRun\":48990510764,\"priorHead\":\"ba016f88bac651acee216ba9bf977e9b0ee1b7d8\",\"scope\":\"T4_AGENT0613_EXACT_WINDOWS_SOURCE_PACKAGE_PREFLIGHT\",\"nativeInstalled\":false,\"publish\":false}")
REQUEST=".github/ci-requests/t4-agent-package-preflight.json"
PREFIX="refs/heads/ci/once/t4-agent-package-preflight/"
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
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    py=q.venv("packageqa",["requirements-ci.txt"])
    if py is None:return False
    code,data=q.run("T4_PACKAGE_PAYLOAD",[py,"-I","-B",Path(__file__).with_name("payload.py"),q.src,q.root,P["agent"],P["agentTree"]],timeout=600,report=False)
    lines=data.splitlines()
    expected={"T4_PACKAGE_PIN=PASS","T4_PACKAGE_MANIFEST=PASS","T4_PACKAGE_CONTENT=PASS","T4_PACKAGE_RUNTIME_FILES=26","T4_PACKAGE_SUPPORT_FILES=8","T4_PACKAGE_EXTRACTED_PYTHON=PASS","T4_PACKAGE_EXTRACTED_NODE=PASS","T4_PACKAGE_QUANTITY_PREVIEW_COMPARISON=PASS","T4_PACKAGE_WITHOUT_PINNED_NODE_FAIL_CLOSED=PASS"}
    observed={s for s in lines if s in expected}
    for line in sorted(observed):print(line,flush=True)
    for line in lines:
        if re.fullmatch(r"T4_PACKAGE_(?:FILES|BYTES)=[0-9]{1,12}",line):print(line,flush=True)
    for line in lines:
        if re.fullmatch(r"T4_PACKAGE_FAILURE=(?:BUILD|MANIFEST|INVENTORY|INTEGRITY|IMPORT|NODE|QUANTITY|FAIL_CLOSED|OTHER)",line):print(line,flush=True)
    status("T4_PACKAGE_PREFLIGHT_COMPLETE","PASS" if code==0 and observed==expected else "FAIL")
    status("NATIVE_SETUP","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return code==0 and observed==expected
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:status("PACKAGE_PREFLIGHT_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_EXACT_PACKAGE_PREFLIGHT","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
