"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"2b2bc7196ee23a983493a13a24ca812fa28dc629\",\"agentTree\":\"3dea2d07bb962a2e9722eed1ca52cc0842762836\",\"scope\":\"T4_AGENT0611_INTEGRATION_SOURCE_UI\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-agent-discovery.json"
PREFIX="refs/heads/ci/once/t4-agent-discovery/"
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
    tests=["tests/preview-dock-model.test.mjs","tests/tools-read-execution-route.test.mjs","tests/tools-read-catalog-latency.test.mjs","tests/agent06-obscura-user-install.test.mjs","tests/task-composer-workspace.test.mjs","tests/graphics-edit-request.test.mjs","tests/graphics-edit-selection.test.mjs","tests/graphics-native-export.test.mjs","tests/graphics-result.test.mjs"]
    code,out=q.run("T4_UI_NODE",[node,"--test","--test-reporter=tap",*tests],cwd=desktop,timeout=240)
    counts={}
    for key in ("tests","pass","fail","skipped","cancelled","todo"):
        found=re.findall(r"(?m)^# "+key+r" (\d+)\s*$",out)
        if len(found)==1:
            counts[key]=int(found[0]);status("T4_UI_"+key.upper(),counts[key])
    test_ok=code==0 and len(counts)==6 and counts["tests"]>0 and counts["pass"]==counts["tests"] and not any(counts[k] for k in ("fail","skipped","cancelled","todo"))
    status("T4_UI_COMPLETE","PASS" if test_ok else "FAIL")
    check=q.run("T4_UI_TYPECHECK",[node,desktop/"node_modules"/"typescript"/"bin"/"tsc","--noEmit"],cwd=desktop,timeout=300)[0]==0
    build=q.run("T4_UI_CORE_VITE",[node,desktop/"node_modules"/"vite"/"bin"/"vite.js","build","--mode","core-only"],cwd=desktop,timeout=600)[0]==0
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return test_ok and check and build and all(q.results.values())
def qualify_source(q):
    q.run("PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/web_research_materials.py","runtime/daily_driver_engine.py","runtime/session_runtime.py","tests/test_crossref_agent_tool_runtime.py"],timeout=120)
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:q.block("T4_RESEARCH_REGRESSION","DOCUMENT_REGRESSION","SHARED_RESULT_REGRESSION","T4_EXISTING_INSTANCE")
    else:
        q.pytest("T4_RESEARCH_REGRESSION",py,["tests/test_crossref_agent_tool_runtime.py","tests/test_freeserp_agent_preview.py"],timeout=300)
        q.pytest("DOCUMENT_REGRESSION",py,["tests/test_daily_driver.py","tests/test_workspace_composer_integration.py","tests/test_browser_document_actions.py"],timeout=480)
        q.pytest("SHARED_RESULT_REGRESSION",py,["tests/test_agent06_company_original_core_result.py","tests/test_agent06_company_saved_document_route.py","tests/test_agent0610_office_shared_result.py"],timeout=300)
        q.pytest("T4_EXISTING_INSTANCE",py,["tests/test_t4_discovery_registry_adoption.py"],timeout=240)
    q.pytest("GRAPHICS_SHARED_OWNER_REGRESSION",py,["tests/test_graphics_local_route.py","tests/test_graphics_edit_source.py","tests/test_graphics_native_export.py","tests/test_graphics_edit_selection.py","tests/test_work_areas_interaction.py","tests/test_t3_mode.py","tests/test_agent04_product_version.py","tests/test_setup_core_release.py"],timeout=600) if py is not None else q.block("GRAPHICS_SHARED_OWNER_REGRESSION")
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
    status("T4_AGENT_DIRECT_PAGE_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
