"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"84aa9823a624cc7fd42eec0bae289d1516c3f344\",\"agentTree\":\"3aca1fe0f57eda4fa593aa83ffca0b56113f190d\",\"parent\":\"2db78881362d6a71a1eb94b4a7293f08661387c2\",\"coreBlob\":\"b4dcbd22688ea829f15f4a7acdbe716479daa180\",\"testBlob\":\"26c743716f1f0e0565041c9f613d75c6c311f414\",\"guardBlob\":\"3528cdea62b6d07dabf34146e22bfd6c4de17676\",\"ownerTestBlob\":\"a6a61d2962ec101fbc2c29c5333752dcb74cdafd\",\"t4\":\"e1af2d98109fee97d454e8f6bdc6e41b718b0337\",\"t4Tree\":\"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f\",\"priorRuns\":[49016131758,49017100889,49109049308],\"scope\":\"T4_HARDENED_EXACT_ORIGINAL_SOURCE_AND_UI_REGRESSION_445_224_185\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-hardened-functional-regression.json"
PREFIX="refs/heads/ci/once/t4-hardened-functional-regression/"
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
        and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})
def qualify_ui(q):
    node=shutil.which("node")
    npm=shutil.which("npm.cmd")
    if not node or not npm:
        status("T4_UI_TOOLCHAIN","BLOCKED");return False
    npmcli=Path(npm).parent/"node_modules"/"npm"/"bin"/"npm-cli.js"
    if not npmcli.is_file():
        status("T4_UI_TOOLCHAIN","BLOCKED");return False
    desktop=q.src/"desktop"
    if q.run("T4_UI_NPM_CI",[node,npmcli,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=900)[0]:return False
    tests=["tests/research-followup-control.test.mjs","tests/combined-research-control.test.mjs","tests/web-research-entry.test.mjs","tests/tools-read-execution-route.test.mjs","tests/task-composer-workspace.test.mjs","tests/browser-pane-model.test.mjs","tests/research-quantity-control.test.mjs","tests/t2-domain-composer-readback.test.mjs","tests/workbench-workspace-refresh.test.mjs","tests/workspace-navigation-integration.test.mjs","tests/workspace-navigation.test.mjs","tests/preview-dock-model.test.mjs","tests/agent062-v8-progressive-ux.test.mjs"]
    code,out=q.run("T4_UI_NODE",[node,"--test","--test-reporter=tap",*tests],cwd=desktop,timeout=240)
    counts={}
    for key in ("tests","pass","fail","skipped","cancelled","todo"):
        found=re.findall(r"(?m)^# "+key+r" (\d+)\s*$",out)
        if len(found)==1:
            counts[key]=int(found[0]);status("T4_UI_"+key.upper(),counts[key])
    if code:q.node_locations(out)
    test_ok=code==0 and len(counts)==6 and counts["tests"]==185 and counts["pass"]==185 and not any(counts[k] for k in ("fail","skipped","cancelled","todo"))
    status("T4_UI_COMPLETE","PASS" if test_ok else "FAIL")
    tc,ts_output=q.run("T4_UI_TYPECHECK",[node,desktop/"node_modules"/"typescript"/"bin"/"tsc","--noEmit","--pretty","false"],cwd=desktop,timeout=300)
    check=tc==0
    if not check:
        for match in re.finditer(r"(?m)^([^\r\n]+)\((\d{1,7}),(\d{1,5})\): error (TS[0-9]{4,5}):",ts_output):
            location=q.coordinate(match[1],match[2],match[3],cwd="desktop")
            if location:status("T4_UI_TYPECHECK_LOCATION",match[4]+":"+location)
    build=q.run("T4_UI_CORE_VITE",[node,desktop/"node_modules"/"vite"/"bin"/"vite.js","build","--mode","core-only"],cwd=desktop,timeout=600)[0]==0
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return test_ok and check and build and all(q.results.values())
def exact_hardening(q):
    import hashlib
    for rel,expected in (("tools/t3_one_core_payload.py",P["guardBlob"]),
                         ("tests/test_agent0613_native_owner_exact_bytes.py",P["ownerTestBlob"])):
        raw=(q.src/rel).read_bytes()
        code,out=q.run("HARDENED_EXACT_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
        if code or out.strip()!=expected or hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=expected:
            status("T4_HARDENED_GUARD_IDENTITY","FAIL")
            return False
    status("T4_HARDENED_GUARD_IDENTITY","PASS")
    return True

def run(q,token):
    if os.environ["T4_PRODUCT_CASE"]!="UI":return False
    status("T4_PRODUCT_CASE","UI")
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if not exact_hardening(q):return False
    for rel,expected in (
            ("runtime/personal_agent.py",P["coreBlob"]),
            ("desktop/package.json","777e29e6760c61b51a1c54bda0fcd190458e4ce4"),
            ("desktop/package-lock.json","a698c870571ac6ea9cc4091e764b8763e5baaf23"),
            ("desktop/src/research-readiness-control.tsx","b7ec066467fa06f2c15bd113a4e346cbf171facb"),
            ("desktop/tests/research-followup-control.test.mjs","500da9b90d499898ef0984389ece8bd14f31615f")):
        code,out=q.run("UI_PIN_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
        c2,out2=q.run("UI_WORKTREE_BLOB",["git","hash-object","--path="+rel,rel],report=False)
        if code or c2 or out.strip()!=expected or out2.strip()!=expected:
            status("T4_UI_EXACT_BLOBS","FAIL");return False
    status("T4_UI_EXACT_BLOBS","PASS")
    if q.run("T4_UI_INITIAL_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"])[0]:return False
    good=qualify_ui(q)
    clean=q.run("T4_UI_FINAL_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"])[0]==0
    status("T4_EXTENDED_CORE","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    final=exact_hardening(q)
    return good and clean and final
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
    status("T4_HARDENED_UI_REGRESSION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
