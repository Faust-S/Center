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
    test_ok=code==0 and len(counts)==6 and counts["tests"]>0 and counts["pass"]==counts["tests"] and not any(counts[k] for k in ("fail","skipped","cancelled","todo"))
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
def checkout_t4(q,token):
    target=q.root/"t4";target.mkdir()
    if not token:return None
    if q.run("T4_INIT",["git","init","-q"],cwd=target,report=False)[0]:return None
    auth=dict(q.env)
    auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
                 "GIT_CONFIG_VALUE_0":"Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
    if q.run("T4_FETCH",["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/T4.git",P["t4"]],cwd=target,env=auth,report=False,timeout=180)[0]:return None
    del auth
    if q.run("T4_CHECKOUT",["git","checkout","--detach","-q",P["t4"]],cwd=target,report=False)[0]:return None
    head=q.run("T4_HEAD",["git","rev-parse","HEAD"],cwd=target,report=False)
    tree=q.run("T4_TREE",["git","rev-parse","HEAD^{tree}"],cwd=target,report=False)
    exact=head[0]==tree[0]==0 and head[1].strip()==P["t4"] and tree[1].strip()==P["t4Tree"]
    status("T4_EXACT_SOURCE","PASS" if exact else "FAIL")
    return target if exact else None

def qualify_source(q,token):
    t4=checkout_t4(q,token);token=""
    if t4 is None:
        status("T4_EXACT_SOURCE","BLOCKED");return False
    for name,expected in (("research-synthesis.mjs","24038d736d5387282ca696302c444a2ba0118d96"),
                          ("research-readiness.mjs","5f2ef008167cacf6d7265a571d30bcea6acf9f06"),
                          ("research-next-actions.mjs","2fefbac041ac2ff50fb600d57455f623c133da6d"),
                          ("research-lineage-readiness.mjs","a1cb1be0b29dd462cb249ebb39b69f1d77ae138a")):
        c1,b1=q.run("T4_ORIGINAL_BLOB",["git","rev-parse","HEAD:search/runtime/"+name],cwd=t4,report=False)
        c2,b2=q.run("AGENT_ORIGINAL_BLOB",["git","rev-parse","HEAD:runtime/t4-original/"+name],report=False)
        exact=c1==c2==0 and b1.strip()==b2.strip()==expected
        status("T4_"+("LINEAGE" if "lineage" in name else "PLANNER" if "next-actions" in name else "READINESS" if name=="research-readiness.mjs" else "SYNTHESIS")+"_BLOB_MATCH","PASS" if exact else "FAIL")
        if not exact:return False
    for name,count in (("research-synthesis.test.mjs",75),("research-readiness.test.mjs",149)):
        code,out=q.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/name)],timeout=120,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",out))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    syntax=q.run("PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/personal_agent.py","runtime/t4_research_readiness.py","runtime/t4_research_assessment_task.py","runtime/t4_synthesis_task.py","runtime/t4_synthesis_bridge.py","runtime/t4_continuation_task.py","runtime/t4_gap_task.py","runtime/t4_research_task.py","runtime/daily_driver_engine.py","runtime/durable_automation.py","cells/interaction_surface.py","runtime/t4_quantities_tool.py","tests/test_t4_quantities_tool.py","tests/test_t4_research_catalog.py","tests/test_t4_readback_packets.py","tests/test_t4_verified_prefix.py"],timeout=120)[0]==0
    js=all(q.run("T4_NODE_SYNTAX_"+str(i),["node","--check",path],timeout=60)[0]==0 for i,path in enumerate(("runtime/t4_combined_worker.mjs","runtime/t4_quantity_entry.mjs","runtime/t4_synthesis_worker.mjs","runtime/t4-original/research-synthesis.mjs","runtime/t4-original/research-readiness.mjs","runtime/t4-original/research-next-actions.mjs","runtime/t4-original/research-synthesis-references.mjs","runtime/t4-original/research-lineage-readiness.mjs")))
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:
        q.block("T4_READINESS_BATCHES","T4_DISCOVERY_REGRESSION");return False
    import time
    import xml.etree.ElementTree as ET
    def timed_tests(label,files,count,timeout):
        started=time.monotonic()
        ok=q.pytest(label,py,files,timeout=timeout)
        status(label+"_ELAPSED_SECONDS",round(time.monotonic()-started,3))
        if count is not None:
            try:
                cases=list(ET.parse(q.logs/(label+".xml")).iter("testcase"))
                complete=len(cases)==count and not any(
                    c.find("skipped") is not None or c.find("failure") is not None or
                    c.find("error") is not None for c in cases)
            except (OSError,ET.ParseError):
                complete=False
            status(label+"_EXPECTED_COUNT",count)
            status(label+"_COMPLETE","PASS" if complete else "FAIL")
            ok=ok and complete
        return ok
    # Check the actual saved-material mutation witness separately, then
    # rerun the complete previously accepted short/large Core and transport
    # regression on the optimized runtime. Do not repeat the long 17/24 test.
    code,blob=q.run("T4_INTEGRITY_TEST_BLOB",["git","rev-parse","HEAD:tests/test_t4_quantities_tool.py"],report=False)
    same=code==0 and blob.strip()=="38f098b8e9cba0db2ade3e9b7b6535033936bc68"
    status("T4_INTEGRITY_TEST_BLOB_MATCH","PASS" if same else "FAIL")
    if not same:return False
    integrity=timed_tests("T4_REPLAY_CORE_INTEGRITY",["tests/test_t4_quantities_tool.py::test_replay_cache_rejects_changed_saved_core_material"],1,300)
    addressed=timed_tests("T4_PREPARATION_ADDRESSED",["tests/test_t4_research_catalog.py","tests/test_t4_readback_packets.py","tests/test_t4_verified_prefix.py"],45,180)
    product=timed_tests("T4_READINESS_BATCHES",["tests/test_t4_quantities_tool.py","-k","not test_extended_core_research_history_restart and not test_replay_cache_rejects_changed_saved_core_material"],8,1200)
    discovery=timed_tests("T4_DISCOVERY_REGRESSION",["tests/test_freeserp_agent_preview.py","tests/test_crossref_agent_tool_runtime.py"],47,180)
    core_schema=timed_tests("CORE_TASK_SCHEMA_REGRESSION",["tests/test_agent069_task_schema_memo.py"],10,180)
    core_audit=timed_tests("CORE_AUDIT_SCOPE_REGRESSION",["tests/test_agent069_audit_scope.py"],18,180)
    projection=timed_tests("FINAL_PROJECTION_SCHEMA_REGRESSION",["tests/test_t4_latest_projection_schema_readback.py"],10,180)
    automation=timed_tests("FINAL_AUTOMATION_READBACK_REGRESSION",["tests/test_t4_automation_task_readback.py"],10,180)
    target=timed_tests("AGENT0613_TARGET_BOUNDARIES",["tests/test_agent0612_t4_isolation.py","tests/test_agent0612_optional_program_boundaries.py","tests/test_runtime_release_manifest_authority.py","tests/test_flint_direct_workbook.py","tests/test_flint_chart_workbook.py","tests/test_t2_domain_exchange_v1.py","tests/test_t2_domain_atomic_workspace.py","tests/test_agent05_release_identity.py","tests/test_agent063_workspace_view_installed_witness.py","tests/test_setup_core_browser_installed.py","tests/test_t3_local_model_share.py"],316,900)
    import xml.etree.ElementTree as ET
    try:
        cases=list(ET.parse(q.logs/"AGENT0613_TARGET_BOUNDARIES.xml").iter("testcase"))
        target=target and bool(cases) and not any(c.find("skipped") is not None or c.find("failure") is not None or c.find("error") is not None for c in cases)
    except (OSError,ET.ParseError):
        target=False
    status("AGENT0613_TARGET_BOUNDARIES_COMPLETE","PASS" if target else "FAIL")
    status("T4_EXTENDED_CORE","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return syntax and js and integrity and addressed and product and discovery and core_schema and core_audit and projection and automation and target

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
    case=os.environ["T4_PRODUCT_CASE"]
    if case not in ("UI","SOURCE"):return False
    status("T4_PRODUCT_CASE",case)
    if case!="SOURCE":return False
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if not exact_hardening(q) or not exact_final_changes(q):return False
    import hashlib
    for rel,expected in (("runtime/personal_agent.py",P["coreBlob"]),
                         ("tests/test_t4_readback_packets.py",P["testBlob"]),
                         ("schemas/causal-binding.schema.json","d1bd1c808b9e20e0ad9462982e195d9ca6330fa6"),
                         ("schemas/typed-ref.schema.json","cc2f4b34dc73081496b988769b81010c4eadea5b")):
        raw=(q.src/rel).read_bytes()
        code,out=q.run("CAUSAL_EXACT_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
        if code or out.strip()!=expected or hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=expected:
            status("CAUSAL_EXACT_BLOBS","FAIL");return False
    status("CAUSAL_EXACT_BLOBS","PASS")
    good=qualify_source(q,token)
    clean=q.run("T4_FINAL_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"])[0]==0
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
    status("T4_FINAL_SOURCE_REGRESSION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
