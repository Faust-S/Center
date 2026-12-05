"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"520dbccd61b7019de3acb533034662f0d8a5534b\",\"agentTree\":\"24360bcc39245d3c79420a4f85e94566a8127bb5\",\"agentVersion\":\"0.6.10\",\"scope\":\"T4_CURRENT_AGENT_RETRIEVAL_AND_PRELIMINARY_RESULT\",\"productionAccepted\":false}")
REQUEST=".github/ci-requests/t4-agent-current.json"
PREFIX="refs/heads/ci/once/t4-agent-current/"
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
    q.run("PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/web_research_materials.py","runtime/daily_driver_engine.py","tests/test_crossref_agent_tool_runtime.py","tests/test_freeserp_agent_preview.py"],timeout=120)
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:q.block("T4_RESEARCH_REGRESSION","DOCUMENT_REGRESSION","SHARED_RESULT_REGRESSION","T4_EXISTING_INSTANCE")
    else:
        q.pytest("T4_RESEARCH_REGRESSION",py,["tests/test_crossref_agent_tool_runtime.py","tests/test_freeserp_agent_preview.py"],timeout=300)
        q.pytest("DOCUMENT_REGRESSION",py,["tests/test_daily_driver.py","tests/test_workspace_composer_integration.py","tests/test_browser_document_actions.py"],timeout=480)
        q.pytest("SHARED_RESULT_REGRESSION",py,["tests/test_agent06_company_original_core_result.py","tests/test_agent06_company_saved_document_route.py","tests/test_agent0610_office_shared_result.py"],timeout=300)
        q.pytest("T4_EXISTING_INSTANCE",py,["tests/test_t4_discovery_registry_adoption.py"],timeout=240)
    status("DESKTOP_SOURCE","UNCHANGED")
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
