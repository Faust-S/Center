"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P={"agent":"db53ab3eb02d774721dffdd4e939bc60ffef5f58","agentTree":"0086edd32399fe3fa276db6e4cda2320ca53b832","scope":"NEXT_AGENT_WORKSPACE_T4_GRAPHICS_SOURCE_COMPOSITION","installed_accepted":False}
REQUEST=".github/ci-requests/agent-next-integrations-refresh.json"
PREFIX="refs/heads/ci/once/agent-next-integrations/"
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
    tests=["tests/preview-dock-model.test.mjs","tests/tools-read-execution-route.test.mjs","tests/tools-read-catalog-latency.test.mjs","tests/agent06-obscura-user-install.test.mjs","tests/task-composer-workspace.test.mjs","tests/graphics-edit-request.test.mjs","tests/graphics-edit-selection.test.mjs","tests/graphics-native-export.test.mjs","tests/graphics-result.test.mjs","tests/task-saved-tool-source.test.mjs","tests/work-area-flow.test.mjs","tests/trajectory-publication.test.mjs","tests/graphics-brush-mask.test.mjs","tests/web-research-entry.test.mjs","tests/agent-02-navigation.test.mjs","tests/navigation-view-persistence.test.mjs","tests/workbench-navigation-isolation.test.mjs","tests/workbench-presentation-projections.test.mjs","tests/workspace-navigation-integration.test.mjs","tests/workspace-navigation.test.mjs","tests/task-composer-native-return.test.mjs","tests/home-dashboard-062.test.mjs","tests/home-dashboard-render-isolation.test.mjs","tests/task-plan-navigation.test.mjs","tests/meta-harness-composer-integration.test.mjs","tests/browser-pane-model.test.mjs","tests/browser-pane-queue-race.test.mjs","tests/research-quantity-control.test.mjs","tests/combined-research-control.test.mjs","tests/research-followup-control.test.mjs"]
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
def qualify_source(q):
    q.run("PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/web_research_materials.py","runtime/daily_driver_engine.py","tests/test_crossref_agent_tool_runtime.py","runtime/t4_quantities_tool.py","runtime/t4_research_task.py","runtime/t4_gap_task.py","cells/interaction_surface.py","tests/test_t4_quantities_tool.py"],timeout=120)
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:
        q.block("T4_RESEARCH_REGRESSION","DOCUMENT_REGRESSION","READ_RECEIPT_REGRESSION","SHARED_RESULT_REGRESSION","T4_EXISTING_INSTANCE")
    else:
        q.pytest("T4_RESEARCH_REGRESSION",py,["tests/test_crossref_agent_tool_runtime.py","tests/test_freeserp_agent_preview.py","tests/test_crossref_metadata_v1.py"],timeout=300)
        q.pytest("T4_QUANTITY_PRODUCT_ROUTE",py,["tests/test_t4_quantities_tool.py"],timeout=480)
        q.pytest("T4_POLICY_REGRESSION",py,["tests/cells/test_tool_policy_planning.py","tests/cells/test_tool_provider_port.py"],timeout=240)
        q.pytest("DOCUMENT_REGRESSION",py,["tests/test_daily_driver.py","tests/test_workspace_composer_integration.py","tests/test_browser_document_actions.py"],timeout=480)
        q.pytest("READ_RECEIPT_REGRESSION",py,["tests/test_agent06_obscura_native_read.py","tests/test_agent06_obscura_web_optin.py","tests/test_meta_harness_tool_read.py"],timeout=480)
        q.pytest("SHARED_RESULT_REGRESSION",py,["tests/test_agent06_company_original_core_result.py","tests/test_agent06_company_saved_document_route.py","tests/test_agent0610_office_shared_result.py"],timeout=300)
        q.pytest("T4_EXISTING_INSTANCE",py,["tests/test_t4_discovery_registry_adoption.py"],timeout=240)
        q.pytest("T4_GRAPHICS_CATALOG_REGRESSION",py,["tests/test_graphics_file_tool.py","tests/test_graphics_dimension.py","tests/test_graphics_text.py"],timeout=300)
        q.pytest("WORKSPACE_ORIGINAL_SETUP_REGRESSION",py,["tests/test_t3_kernel_candidate.py","tests/test_agent06_t3_setup_payload.py","tests/test_setup_core_release.py","tests/test_agent06_t3_installed_kernel_origin.py","tests/test_agent04_product_version.py"],timeout=480)
        q.pytest("MANAGED_RUNTIME_MANIFEST_REGRESSION",py,["tests/test_runtime_release_manifest_authority.py"],timeout=120)
        q.pytest("WORKSPACE_PERSISTED_SEARCH_REGRESSION",py,["tests/test_work_areas_interaction.py","tests/test_agent067_installed_personal_workspace.py"],timeout=300)
        q.pytest("WORKSPACE_METHOD_RECOVERY",py,["tests/test_agent067_method_attempt_process_recovery.py"],timeout=300)
        q.run("WORKSPACE_NATIVE_METHOD_RECOVERY",[shutil.which("node") or "node","--test","tests/test_agent067_native_method_recovery.test.mjs"],timeout=120)
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return all(q.results.values())

def run(q,token):
    case=os.environ["T4_PRODUCT_CASE"]
    if case not in ("UI","SOURCE"):return False
    status("T4_PRODUCT_CASE",case)
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if case=="UI":return qualify_ui(q)
    if case=="SOURCE":return qualify_source(q)
    return False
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
    status("NEXT_AGENT_SOURCE_COMPOSITION_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
