"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"8931550facd191fca4129e53fdc06dfeda6382e5\",\"agentTree\":\"6533fa9f0412478c267506ac6ec5f8185f1454a4\",\"agentVersion\":\"0.6.10\",\"scope\":\"T4_AGENT_CURRENT_DESKTOP_SOURCE_ONLY\",\"productionAccepted\":false,\"previousPythonRun\":47502105424,\"nativeQualificationRun\":47499517000}")
REQUEST=".github/ci-requests/t4-agent-desktop-current.json"
PREFIX="refs/heads/ci/once/t4-agent-desktop-current/"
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
    desktop=q.src/"desktop"
    code,_=q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)
    if code:
        q.block("RESEARCH_DESKTOP_SOURCE")
        return False
    status("PYTHON_RESEARCH_REGRESSION","REUSED_47502105424_237_PASS")
    code,out=q.run("RESEARCH_DESKTOP_SOURCE",["node","--test","tests/tools-read-execution-route.test.mjs","tests/task-draft-startup.test.mjs","tests/preview-dock-model.test.mjs"],cwd=desktop,timeout=120)
    if code:q.node_locations(out)
    for line in out.splitlines():
        match=re.fullmatch(r"[ℹ#] (tests|pass|fail|skipped) ([0-9]{1,6})",line.strip())
        if match:status("NODE_TOTAL_"+match[1].upper(),match[2])
    status("DESKTOP_BUILD","REUSED_NATIVE_47499517000")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return all(q.results.values())
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():
            status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("SOURCE_QUALIFICATION_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_AGENT_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
