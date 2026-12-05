"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"d6f693ef1e46cb458ed23a0d6766281c6a223c18\",\"agentTree\":\"bed110c8f6871d7022759b41a7dd885a9b182b2e\",\"scope\":\"T4_LONG_NATIVE_RESEARCH_ATTACHMENT_R3_UI_REGRESSION\",\"installed_accepted\":false}")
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
    tests=["tests/preview-dock-model.test.mjs","tests/tools-read-execution-route.test.mjs","tests/tools-read-catalog-latency.test.mjs","tests/agent06-obscura-user-install.test.mjs","tests/task-composer-workspace.test.mjs"]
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
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return all(q.results.values())
def run(q,token):
    case=os.environ["T4_PRODUCT_CASE"]
    if case not in ("R3","UI","SOURCE"):return False
    status("T4_PRODUCT_CASE",case)
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if case=="UI":return qualify_ui(q)
    if case=="SOURCE":return qualify_source(q)
    public=Path(os.environ["GITHUB_WORKSPACE"])/".public-u01"
    candidate=Path(os.environ["RUNNER_TEMP"])/"t4-u01-candidate"
    code,head=q.run("U01_PUBLIC_PIN",["git","rev-parse","HEAD"],cwd=public,report=False)
    good=code==0 and head.strip()=="afb49d5912b9f6ab8fc8054d8b554079a6bbda2e"
    status("U01_PUBLIC_PIN","PASS" if good else "FAIL")
    if not good:return False
    py=q.venv("t4live",["requirements-ci.txt"])
    if py is None:return False
    if q.run("T4_WITNESS_SYNTAX",[py,"-m","py_compile","qualification/t4_publication_live.py","runtime/web_research_materials.py"],timeout=60)[0]:return False
    status("T4_PYTHON_PRODUCT_REGRESSION","SEPARATE_SOURCE_JOB")
    q.env.update({"IWXA_T4_LIVE_PUBLIC":"1","IWXA_T4_REAL_MODEL":"1","IWXA_T4_CURRENT_PRODUCT":"1",
                  "IWXA_T4_GENERAL_WEB":"1" if case=="R1" else "0","IWXA_T4_GENERAL_CASE":"OSM",
                  "IWXA_T4_SENDER_PUBLICATION":"1","IWXA_T4_R3_MANUAL_DIRECT":"1",
                  "IWXA_T4_U01_PUBLIC_ROOT":str(public),"IWXA_T4_U01_CANDIDATE":str(candidate)})
    code,out=q.run("T4_LIVE_PUBLICATION",[py,"-m","qualification.t4_publication_live"],timeout=2400)
    discovery=("GENERAL_DISCOVERY_PASS","DISCOVERED_SOURCE_SELECTED_PASS","DISCOVERED_PAGE_READ_PASS") if case=="R1" else (
        "CROSSREF_HTTP_PASS","EXPECTED_DOI_PASS","DEPOSITED_RESOURCE_PASS","NATIVE_PAGE_PASS")
    stages=("ARTIFACT_PIN_PASS","NATIVE_INSTALL_PASS","BINDINGS_PASS",*discovery,
            "TWO_ATTACHMENTS_PASS","LOCAL_RUNTIME_PASS","LOCAL_MODEL_PIN_PASS","COLD_RECEIPTS_PASS","REAL_SMOKE_PASS",
            "PRELIMINARY_NOTE_PASS","EXACT_MODEL_INPUT_PASS","REAL_RESULT_PASS","ORIGINAL_ATTACHMENTS_INTACT_PASS",
            "PRELIMINARY_NOTE_RESTART_PASS","REAL_TASK_PROVENANCE_PASS","CLEANUP_PASS")
    observed=[s for s in stages if re.search(r"(?m)^T4_LIVE_STAGE_"+s+r"\r?$",out)]
    views=[v for v in ("COMPACT_VIEW_PASS","FULL_SOURCE_VIEW_PASS") if re.search(r"(?m)^T4_LIVE_STAGE_"+v+r"\r?$",out)]
    for stage in observed+views:status("T4_LIVE_STAGE",stage)
    status("T4_LIVE_STAGES",str(len(observed)+int(len(views)==1))+"/"+str(len(stages)+1))
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_INPUT_(?:ORIGINAL_BYTES|COMPACT_BYTES|PARTIAL_PAGES|STORED_RECEIPT_BYTES|DISCOVERED_RANK)=\d{1,8}",value):
            print(value,flush=True)
        if re.fullmatch(r"T4_R3_(?:(?:READ|INPUT|ANSWER)_(?:HUMAN_NUMBER|BACTERIA_NUMBER|REFERENCE_MASS)=(?:PRESENT|NOT_OBSERVED)|SELECTED_LEAD=(?:DOI|PUBLISHER)|EXACT_RESOURCE_LINK=(?:PRESENT|NOT_OBSERVED))",value):
            print(value,flush=True)
        if re.fullmatch(r"T4_R3_(?:LARGEST|TOTAL)_ATTACHMENT_BYTES=\d{1,8}",value):
            print(value,flush=True)
        if value=="T4_R3_READ_SELECTION=MANUAL_DIRECT":
            print(value,flush=True)
        if re.fullmatch(r"T4_R3_REQUEST_ORIGIN=(?:ARTICLE|RESOLVER|DOI)",value):
            print(value,flush=True)
        if re.fullmatch(r"T4_R3_READ_FAILURE=(?:ORIGIN_DENIED|ENGINE_MISSING|ENGINE_DIGEST_MISMATCH|ENGINE_UNREADABLE|FORMAT_DENIED|ENGINE_LAUNCH_FAILED|ENGINE_TIMEOUT|ENGINE_OUTPUT_LIMIT|ENGINE_FETCH_FAILED|ENGINE_EMPTY_OUTPUT|ENGINE_NON_UTF8_OUTPUT|ENGINE_WORKER_FAILED|WORKER_PROTOCOL_INVALID|WORKER_FINAL_ORIGIN_DENIED|WORKER_READY_TIMEOUT|WORKER_READY_INVALID|CA_SOURCE_SYMLINK_DENIED|CA_SOURCE_UNAVAILABLE|CA_SOURCE_INVALID|CA_SOURCE_UNREADABLE|CA_PIN_MISMATCH|CA_PEM_INVALID|CA_STAGE_FAILED|PORT_UNAVAILABLE|PORT_PROTOCOL_ERROR|READ_BINDING_CHANGED|UNCLASSIFIED)",value):
            print(value,flush=True)
        if code:
            m=re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?:: ([a-z][a-z0-9_]{2,100}))?",value)
            if m:status("T4_FINITE_FAILURE",m[1]+(":"+m[2] if m[2] else ""))
            m=re.search(r'File "[^"]*t4_publication_live\.py", line (\d{1,5}),',value)
            if m:status("T4_WITNESS_LINE",m[1])
    for marker in ("ANSWER_TOPIC_PRESENT","ANSWER_TOPIC_MISSING","ANSWER_SOURCE_LABELS_PRESENT",
                   "ANSWER_SOURCE_LABELS_INCOMPLETE","ANSWER_UNKNOWN_LABELS_PRESENT","ANSWER_UNKNOWN_LABELS_ABSENT",
                   "ANSWER_PAGE_CITATION_PRESENT","ANSWER_PAGE_CITATION_MISSING","ANSWER_ODBL_OBSERVED",
                   "ANSWER_ODBL_NOT_OBSERVED","ANSWER_ATTRIBUTION_OBSERVED","ANSWER_ATTRIBUTION_NOT_OBSERVED"):
        if re.search(r"(?m)^T4_LIVE_STAGE_"+marker+r"\r?$",out):status("T4_ANSWER_OBSERVATION",marker)
    status("REAL_LOCAL_MODEL","PASS" if "REAL_RESULT_PASS" in observed else "NOT_CONFIRMED")
    status("SEMANTIC_ACCEPTANCE","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return code==0 and tuple(observed)==stages and len(views)==1 and all(q.results.values())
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
