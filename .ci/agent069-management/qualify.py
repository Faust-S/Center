"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"f47d632b5befd63fb5d7a2cdef4aad80c076a317\",\"agentTree\":\"812f79a4bf68d8c99f75966d4fec6309372e67cd\",\"scope\":\"MANAGEMENT_SOURCE_ONLY\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/agent069-management.json"
PREFIX="refs/heads/ci/once/agent069-management/"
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
    if q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)[0]:
        q.block("MANAGEMENT_NODE","DESKTOP_NODE","DESKTOP_CORE_BUILD")
        return False
    q.run("MANAGEMENT_NODE",["node","--test","tests/program-management-model.test.mjs"],cwd=desktop,timeout=120)
    if q.run("MODELING_NATIVE_NPM_CI",["npm","run","modeling:ci"],cwd=desktop,timeout=600)[0]:
        q.block("DESKTOP_NODE","DESKTOP_CORE_BUILD","DESKTOP_FULL_BUILD")
        return False
    code,node_out=q.run("DESKTOP_NODE",["npm","test"],cwd=desktop,timeout=480)
    if code:q.node_locations(node_out)
    for line in node_out.splitlines():
        match=re.fullmatch(r"[ℹ#] (tests|pass|fail|skipped) ([0-9]{1,6})",line.strip())
        if match:status("NODE_TOTAL_"+match[1].upper(),match[2])
    code,out=q.run("DESKTOP_CORE_BUILD",["npm","run","build:core"],cwd=desktop,timeout=600)
    if code:
        changed={"programs-center.tsx":"P","program-management-list.tsx":"L","provider-connections.tsx":"C","workbench.tsx":"W","deferred-screens.tsx":"D","ui-preferences.tsx":"U"}
        for path,line,col,err in re.findall(r"(src/[^\s(]+)\(([0-9]+),([0-9]+)\): error (TS[0-9]+)",out):
            key=changed.get(Path(path).name)
            if key:status("MANAGEMENT_TYPE_ERROR",key+":"+line+":"+col+":"+err)
            else:
                location=q.coordinate(path,int(line),int(col),cwd="desktop")
                if location:status("DESKTOP_CORE_BUILD_LOCATION",location)
    code,_=q.run("ORIGINAL_ACTIVITY_PREPARE",["node","scripts/prepare-public-modules.mjs","--only-activity","--fetch"],cwd=q.src,timeout=300)
    if code:
        q.block("ORIGINAL_ACTIVITY_VERIFY","DESKTOP_FULL_BUILD")
    else:
        code,_=q.run("ORIGINAL_ACTIVITY_VERIFY",["node","scripts/prepare-public-modules.mjs","--only-activity","--check"],cwd=q.src,timeout=120)
        if code:q.block("DESKTOP_FULL_BUILD")
        else:
            code,out=q.run("DESKTOP_FULL_BUILD",["npm","run","build"],cwd=desktop,timeout=600)
            if code:
                if "Original Activity sources required" in out:status("FULL_BUILD_CAUSE","ACTIVITY_RECEIPT_ABSENT")
                elif "MODELING_DESKTOP_BUILD_FAILED:../node_modules/typescript" in out:status("FULL_BUILD_CAUSE","TYPESCRIPT")
                elif "MODELING_DESKTOP_BUILD_FAILED:../node_modules/vite" in out:status("FULL_BUILD_CAUSE","VITE")
                else:status("FULL_BUILD_CAUSE","UNCLASSIFIED")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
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
    status("AGENT069_MANAGEMENT_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
