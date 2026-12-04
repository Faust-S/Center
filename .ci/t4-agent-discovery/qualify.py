"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"dab6c37cb75642d41f875051642b76b4a8d3d7e3\",\"agentTree\":\"36f63934ff473bc82a8711a4100ba30dbfc91bf7\",\"atlas\":\"6a8526b407416539646b32f9e253c7f0afee0d29\",\"atlasTree\":\"66f9eee3b21c5dac4801409321126212c509025d\",\"knowledge\":\"ce2ad361fc8db2b106062606bd108b76d9058ffe\",\"knowledgeTree\":\"88ccbb96addad54ced121ad008079756810d297e\",\"setup\":\"029c43c203cb2198e5ede8d482a3ffcdd9256c33\",\"setupTree\":\"b41aa615f660acf319efe764197b9fa9197a266d\",\"modelingLock\":\"9da7e581c3bd6041b45499a11deb1571e73d77d0\",\"agentVersion\":\"0.6.10\",\"scope\":\"T4_AGENT0610_INSTALLED_WEB_RESEARCH_API\",\"productionAccepted\":false,\"kernelCandidateActivated\":false,\"sourceQualifiedAgent\":\"dab6c37cb75642d41f875051642b76b4a8d3d7e3\",\"sourceQualifiedTree\":\"36f63934ff473bc82a8711a4100ba30dbfc91bf7\",\"stagerBlob\":\"0e5cc3f129e0ae6caf4261b7abaa05102f5fa0be\",\"stagerParent\":\"b195ac69b9eafc32caa2569cd8a45d27b77939a8\",\"stagerTestBlob\":\"17091eb1808c57c10ca61cf748a92791653aacfc\",\"setupOwnerRun\":46910422615,\"witnessBlobs\":{\"tools/qualify_setup_core_modeling_gui.ps1\":\"2b3bb777c81823caa7727943c926e0a6abebe9d4\",\"tools/qualify_setup_core_runtime.ps1\":\"b402ced0a070ab2767ee33d35e063d766e04f267\",\"tests/test_agent065_modeling_installed_witness.py\":\"92c652a31e4e0edd79241f2324ef2c0acf7379f1\",\"tools/qualify_setup_core_web_research.py\":\"4c37caedc46f914a58538ca0e348ae0ed1776320\"},\"sourceRunMode\":\"SAME_EXACT_WORKFLOW_SOURCE_JOB\",\"u01BundleRun\":43913122794,\"u01ManifestSha256\":\"d53a21682a174f34f9bbdfbb9214b45b0fec58f489ad12a7dd535e326baaaef5\",\"u01WindowsArchiveSha256\":\"fa25e7b76800faad4f0ca5b8837d03311ff8cd7720f895c495f8c632969157a5\"}")
REQUEST=".github/ci-requests/agent069-windows.json"
PREFIX="refs/heads/ci/once/agent069-windows/"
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
    q.run("PYTHON_SYNTAX",[sys.executable,"-m","compileall","-q","adapters","runtime","providers","tools/qualify_setup_core_web_research.py"],timeout=120)
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:q.block("CROSSREF_ADAPTER","CROSSREF_TOOL_RUNTIME","PROVIDER_REGRESSION")
    else:
        q.pytest("CROSSREF_ADAPTER",py,["tests/test_crossref_metadata_v1.py"],timeout=120)
        q.pytest("CROSSREF_TOOL_RUNTIME",py,["tests/test_crossref_agent_tool_runtime.py"],timeout=180)
        q.pytest("FREESERP_PREVIEW",py,["tests/test_freeserp_agent_preview.py"],timeout=180)
        q.pytest("PROVIDER_REGRESSION",py,["tests/test_fc3_provider_registry.py","tests/test_provider_connection_usage.py","tests/cells/test_model_provider_routing.py","tests/test_agent06_obscura_web_optin.py"],timeout=300)
        q.pytest("T4_EXISTING_INSTANCE",py,["tests/test_t4_discovery_registry_adoption.py"],timeout=240)
        q.pytest("DOCUMENT_REGRESSION",py,["tests/test_daily_driver.py","tests/test_workspace_composer_integration.py","tests/test_browser_document_actions.py"],timeout=480)
        q.pytest("OFFICE_T3_REGRESSION",py,["tests/test_agent0610_t3_041_adoption.py","tests/test_agent0610_managed_office_mcp.py","tests/test_agent0610_word_selected_read.py","tests/test_agent0610_excel_selected_read.py","tests/test_agent0610_powerpoint_live_selection.py","tests/test_agent0610_word_live_document.py","tests/test_agent0610_word_exact_path.py","tests/test_agent0610_word_live_append.py","tests/test_agent0610_excel_live_fill.py","tests/test_agent0610_excel_install_supply.py","tests/test_agent0610_actual_office_mcp_schemas.py","tests/test_agent067_professional_install.py","tests/test_agent06_setup_core_script_integrity.py"],timeout=480)
    desktop=q.src/"desktop"
    code,_=q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)
    if code:q.block("DESKTOP_TYPES","DESKTOP_CORE_BUILD","PUBLICATION_NODE")
    else:
        code,out=q.run("PUBLICATION_NODE",["node","--test","tests/preview-dock-model.test.mjs","tests/tools-read-execution-route.test.mjs","tests/task-draft-startup.test.mjs","tests/office-native-launch.test.mjs","tests/office-native-live-task-ui.test.mjs","tests/office-personal-file-picker.test.mjs","tests/office-task-entry.test.mjs","tests/office-word-result-append.test.mjs"],cwd=desktop,timeout=120)
        if code:q.node_locations(out)
        for line in out.splitlines():
            match=re.fullmatch(r"[ℹ#] (tests|pass|fail|skipped) ([0-9]{1,6})",line.strip())
            if match:status("NODE_TOTAL_"+match[1].upper(),match[2])
        code,_=q.run("DESKTOP_TYPES",["npm","exec","--","tsc","--noEmit"],cwd=desktop,timeout=240)
        if code:q.block("DESKTOP_CORE_BUILD")
        else:q.run("DESKTOP_CORE_BUILD",["npm","run","build:core"],cwd=desktop,timeout=300)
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
