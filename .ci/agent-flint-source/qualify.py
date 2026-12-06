"""Exact source-only Flint qualification. No private source/logs published."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P="{\"agent\":\"a7cfe6d959048921ccc15749a76062128e632235\",\"agentTree\":\"6edb876c1fa34bb7be60405137b7e2bff444b393\",\"scope\":\"AGENT0611_CORRECTED_DESKTOP_WITNESSES\",\"installed_accepted\":false}"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()

REQUEST=".github/ci-requests/agent-flint-source.json"
PREFIX="refs/heads/ci/once/agent-flint-source/"
P=json.loads(P)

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
    desktop=q.src/"desktop"
    tests=["tests/interactive-task-list-state.test.mjs","tests/k01-accepted-project-ui.test.mjs","tests/pe04-first-screen.test.mjs","tests/product-experience-startup.test.mjs","tests/program-readiness-guidance.test.mjs","tests/task-model-readback-ui.test.mjs","tests/agent-02-primary-flow.test.mjs","tests/agent04-atlas-native-file-picker.test.mjs","tests/agent05-u01-verified-output-open.test.mjs","tests/document-readback.test.mjs"]
    if not all((desktop/p).is_file() for p in tests):
        status("CORRECTED_TEST_FILES","MISSING");return False
    status("CORRECTED_TEST_FILES",len(tests))
    if q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)[0]!=0:
        q.block("CORRECTED_NODE_REGRESSION");return False
    report=q.logs/"node-failures.jsonl"
    reporter=(Path(__file__).resolve().parents[1]/"agent065-modeling"/"node-failures.mjs").as_uri()
    code,out=q.run("CORRECTED_NODE_REGRESSION",["node","--test","--test-reporter=tap","--test-reporter="+reporter,
        "--test-reporter-destination=stdout","--test-reporter-destination="+str(report),*tests],
        cwd=desktop,timeout=300,report=False)
    counts={}
    for field in ("tests","pass","fail","skipped"):
        match=re.search(r"(?m)^# "+field+r" (\d+)\s*$",out)
        if match:
            counts[field]=int(match.group(1));status("NODE_"+field.upper(),counts[field])
    valid=(code==0 and set(counts)=={"tests","pass","fail","skipped"} and counts["tests"]>0
        and counts["pass"]==counts["tests"] and counts["fail"]==counts["skipped"]==0)
    q.results["CORRECTED_NODE_REGRESSION"]=valid
    status("CORRECTED_NODE_REGRESSION","PASS" if valid else "FAIL")
    if not valid:q.node_locations(out,report)
    return valid

def main():
    if not admit():
        status("ADMISSION","FAIL");return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-flint-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root)
        ok=run(q,token)
    except Exception:
        status("QUALIFICATION","ERROR")
    finally:
        del token
        clean=cleanup_private(root)
        status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("SOURCE_QUALIFICATION","PASS" if ok and clean else "FAIL")
    status("INSTALLED_ACCEPTED","false")
    return 0 if ok and clean else 1

if __name__=="__main__":sys.exit(main())
