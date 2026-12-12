"""Original Learn synthetic archive and real local Task, isolated read-only source checkout. Only fixed qualification statuses leave."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status

PIN=json.loads(r'''{"agent":"ff3fd0d223989a503ba278ee98a120d537d6d2af","agentTree":"4c12b20670ef1005fcf16740fc83a7c5922d061e","base":"0dd44adecf5721218b7c465f2f4f9e70b57a58a6","fixtureBlob":"7ff96115ccc51885e46b036e72aa57d60eb28113","testBlob":"9c135bf150dc9e59e4cf7ac2150e1ddfdbf4b4c6","priorRun":48893040208,"failedRun":48894131137,"scope":"AGENT0613_LEARN_ORIGINAL_ARCHIVE_REAL_LOCAL_TASK_DIAGNOSTIC_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
PREFIX="refs/heads/ci/once/agent0613-learn-real-task/"
REQUEST=".github/ci-requests/agent0613-learn-real-task.json"
TEST="tests/test_t2_learn_real_local_task.py"
FIXTURE="tests/fixtures/learn-owner-archives/workspace-A.iwxa"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL,
                                   encoding="utf-8").strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]
    head=git("rev-parse","HEAD")
    if (os.environ.get("GITHUB_REPOSITORY")!="Faust-S/Center"
        or os.environ.get("GITHUB_EVENT_NAME")!="push"
        or os.environ.get("GITHUB_RUN_ATTEMPT")!="1"
        or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"
        or not ref.startswith(PREFIX)):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent))
        and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent
        and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})


# Only constant diagnostic classes may leave the private test report.
SAFE_STAGES = frozenset(("BEFORE_INVOCATION","PROVIDER_BINDING","MODEL_PIN",
                        "SELECTED_SOURCE","FOREIGN_SOURCE","PROVIDER_CALL","PROVIDER_RETURNED"))
SAFE_ERRORS = frozenset(["basic_runtime_output_frame_invalid","basic_runtime_output_reasoning_invalid","basic_runtime_output_reasoning_unfinished","basic_runtime_output_empty","basic_runtime_output_invalid","basic_runtime_prompt_required","basic_runtime_prompt_too_large","basic_runtime_token_limit_invalid","basic_runtime_timeout_invalid","basic_runtime_busy","basic_runtime_executable_changed","basic_runtime_timeout","basic_runtime_start_failed","basic_runtime_generation_failed","basic_runtime_context_window_insufficient","basic_runtime_context_budget_too_large","basic_runtime_native_memory_unavailable","basic_runtime_native_dependency_unavailable","basic_runtime_native_instruction_unsupported","basic_runtime_native_crash","basic_runtime_native_cli_argument_invalid","basic_runtime_native_cli_input_unavailable","basic_runtime_native_model_load_failed","basic_runtime_native_cli_exit_1","basic_runtime_native_cli_exit_2","warm_engine_output_truncated","warm_engine_finish_reason_unverified","warm_engine_not_enabled","warm_engine_executable_changed","basic_model_binding_changed","basic_model_not_ready","basic_runtime_model_not_active","basic_runtime_component_changed","basic_runtime_model_pin_changed","basic_runtime_model_digest_changed","basic_model_unavailable","basic_model_chat_metadata_required","local_model_requires_active_local_provider","local_document_path_invalid","local_document_source_missing","local_document_source_changed","local_document_content_too_large","local_document_utf8_required","local_document_task_sources_missing","local_document_analysis_empty","local_document_analysis_too_large","local_document_analysis_word_budget_exceeded","automation_work_area_binding_missing","automation_work_area_changed","automation_work_area_source_forbidden","automation_work_area_conversation_mismatch","automation_work_area_local_model_required","automation_occurrence_work_area_changed","work_area_unknown","work_area_source_not_permitted","work_area_local_sources_forbidden","PORT_UNAVAILABLE","PORT_PROTOCOL_ERROR","PROVIDER_ERROR","TIMEOUT","CANCELLED","UNKNOWN"])
SAFE_TYPES = frozenset(["AssertionError","ValueError","RuntimeError","SourceAcquisitionError","BasicGGUFError","ExplorerLocalAIError","ModelProviderPortError","ModelInvocationError","ValidationError","OSError","TimeoutError","FileNotFoundError","KeyError","TypeError","UnicodeDecodeError","AttributeError","UNKNOWN"])

def report_failure(q):
    try:
        report = ET.parse(q.logs/"LEARN_REAL_LOCAL_TASK.xml")
        matches = set()
        for node in report.iter("failure"):
            for stage,code,kind in re.findall(r"\bLEARN_DIAG=([A-Z_]+):([A-Za-z_0-9]+):([A-Za-z_0-9]+)\b",
                                               (node.get("message") or "")+"\n"+(node.text or "")):
                if stage in SAFE_STAGES and code in SAFE_ERRORS and kind in SAFE_TYPES:
                    matches.add((stage,code,kind))
        if len(matches)==1:
            stage,code,kind=next(iter(matches))
            status("LEARN_FAILED_STAGE",stage)
            status("LEARN_FAILED_CODE",code)
            status("LEARN_FAILED_TYPE",kind)
        else:
            status("LEARN_FAILURE_DIAGNOSTIC","UNAVAILABLE")
    except (OSError,ET.ParseError):
        status("LEARN_FAILURE_DIAGNOSTIC","UNAVAILABLE")

def run(q,token):
    if os.name!="nt" or sys.version_info[:2]!=(3,12):
        return False
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):
        return False
    if (git("-C",str(q.src),"rev-parse","HEAD:"+FIXTURE)!=PIN["fixtureBlob"]
            or git("-C",str(q.src),"rev-parse","HEAD:"+TEST)!=PIN["testBlob"]):
        q.block("QA_INPUT_IDENTITY")
        return False
    status("QA_INPUT_IDENTITY","PASS")
    py=q.venv("agentqa",["requirements-ci.txt"])
    if py is None:
        return False
    q.env["IWXA_LEARN_REAL_LOCAL_TASK"]="1"
    if not q.pytest("LEARN_REAL_LOCAL_TASK",py,[TEST],native=True,timeout=1800):
        report_failure(q)
        return False
    cases=list(ET.parse(q.logs/"LEARN_REAL_LOCAL_TASK.xml").iter("testcase"))
    good=len(cases)==1 and all(c.find("failure") is None and c.find("error") is None and c.find("skipped") is None for c in cases)
    status("REQUIRED_REAL_TASK_CASE","PASS" if good else "FAIL")
    return good and all(q.results.values())

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None
    ok=False
    clean=True
    try:
        if not admit():
            status("ADMISSION","FAIL")
            return 1
        status("ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-learn-task-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,ET.ParseError):
        status("LEARN_REAL_TASK_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("TASK_EXECUTION_REVIEW_RESULT","PASS" if ok else "NOT_CONFIRMED")
        status("LEARN_RETURN_IMPORT","NOT_RUN")
        status("LIVE_SITE_ACCEPTANCE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("LEARN_REAL_TASK_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
