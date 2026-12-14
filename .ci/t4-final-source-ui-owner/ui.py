"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P={"agent":"480dd59f535f0be5a4c04b49624e84d6c037ffb7","agentTree":"148de7789a442a39b6f99c9257e6daa41f222f6b","parent":"9a2b169cfde1bf567a4578e5da339835ab39f80d","coreBlob":"d834a1ddd2e16005120ebecf60eae0235837ed10","testBlob":"26c743716f1f0e0565041c9f613d75c6c311f414","guardBlob":"3528cdea62b6d07dabf34146e22bfd6c4de17676","ownerTestBlob":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","t4":"e1af2d98109fee97d454e8f6bdc6e41b718b0337","t4Tree":"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f","priorRuns":[49016131758,49017100889,49109049308,49112238575,49113269450,49159439929,49250855405],"scope":"T4_FINAL_EXACT_SOURCE_UI_OWNER_465_224_185_24","installed_accepted":False,"expectedPython":465,"expectedOriginalNode":224,"expectedUi":185,"expectedOwner":24,"changedBlobs":{"runtime/personal_agent.py":"d834a1ddd2e16005120ebecf60eae0235837ed10","runtime/daily_driver_engine.py":"de87b53241048b1e699ce5ebe0e667b1e4495dd9","runtime/durable_automation.py":"a3772f60ef0826e5293ea7aa60b667e92c419933","tests/test_t4_latest_projection_schema_readback.py":"9cb0d59a9861210f3e9c55ebd5eba644f26b916f","tests/test_t4_automation_task_readback.py":"35a55854816607ac1f39a71828579270dad7a3b7"},"ownerBlobs":{"runtime/__init__.py":"8c584580a704f397abc27d8e386968d5a98704af","runtime/t3_candidate_identity.py":"ab5a0ab4111002d17f66ffe2dcf78f38536b94fc","tools/k03_public_sources.py":"9457bcc42a6efc4f0e76574316c9d3e85da12a1d","tools/t3_kernel_candidate.py":"1d083d4719e86974cd6fa36c943a4e45bc68ca3a","tools/t3_one_core_payload.py":"3528cdea62b6d07dabf34146e22bfd6c4de17676","tests/test_agent0613_native_owner_exact_bytes.py":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","tests/test_agent06_t3_setup_payload.py":"5ee1ddd3ef44c2091b113207ffde74b90ef8cadf","tests/test_t3_kernel_candidate.py":"f4f5b2c15513ddbe6681eba235ca5c45320fc0ab","tools/build_setup_core_windows_candidate.ps1":"d4c0baa70dee67c8ee6052e6108a4c0b74d730eb"}}
REQUEST=".github/ci-requests/t4-final-source-ui-owner.json"
PREFIX="refs/heads/ci/once/t4-final-source-ui-owner/"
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

def exact_final_changes(q):
    import hashlib
    good=True
    for rel,expected in P["changedBlobs"].items():
        raw=(q.src/rel).read_bytes()
        code,out=q.run("FINAL_EXACT_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
        good=good and code==0 and out.strip()==expected and hashlib.sha1(("blob "+str(len(raw))+"\0").encode("ascii")+raw).hexdigest()==expected
    status("FINAL_OPTIMIZATION_BLOBS","PASS" if good else "FAIL")
    return good

def run(q,token):
    if os.environ["T4_PRODUCT_CASE"]!="UI":return False
    status("T4_PRODUCT_CASE","UI")
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if not exact_hardening(q) or not exact_final_changes(q):return False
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
    final=exact_hardening(q) and exact_final_changes(q)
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
    status("T4_FINAL_UI_REGRESSION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
