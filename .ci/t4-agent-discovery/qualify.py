"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P={"agent":"c611359ad98f4f021852d28cd8959a93d8d23f7e","agentTree":"351551fccf7a5329ffecd2443bea4f69d96bb671","scope":"T4_R2_AUTHORIZED_TRANSPORT_AND_STRUCTURED_EVIDENCE","installed_accepted":False}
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
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    public=Path(os.environ["GITHUB_WORKSPACE"])/".public-u01"
    candidate=Path(os.environ["RUNNER_TEMP"])/"t4-u01-candidate"
    code,head=q.run("U01_PUBLIC_PIN",["git","rev-parse","HEAD"],cwd=public,report=False)
    good=code==0 and head.strip()=="afb49d5912b9f6ab8fc8054d8b554079a6bbda2e"
    status("U01_PUBLIC_PIN","PASS" if good else "FAIL")
    if not good:return False
    py=q.venv("t4live",["requirements-ci.txt"])
    if py is None:return False
    if not q.run("T4_WITNESS_SYNTAX",[py,"-m","py_compile","qualification/t4_publication_live.py","runtime/web_research_materials.py"],timeout=60)[0]==0:return False
    status("T4_UNCHANGED_SOURCE_REGRESSION","REUSED_47518522454_132_PASS")
    q.env.update({"IWXA_T4_LIVE_PUBLIC":"1","IWXA_T4_REAL_MODEL":"1","IWXA_T4_GENERAL_WEB":"1","IWXA_T4_GENERAL_CASE":"ROBOTS_ERRORS","IWXA_T4_R2_DIAGNOSTIC":"TRANSPORT_SCHEMA","IWXA_T4_R2_MODEL":"QWEN3_0_6B_Q8_0","IWXA_T4_U01_PUBLIC_ROOT":str(public),
                  "IWXA_T4_U01_CANDIDATE":str(candidate)})
    code,out=q.run("T4_LIVE_PUBLICATION",[py,"-m","qualification.t4_publication_live"],timeout=2400)
    stages=("ARTIFACT_PIN_PASS","NATIVE_INSTALL_PASS","BINDINGS_PASS","GENERAL_DISCOVERY_PASS",
            "DISCOVERED_SOURCE_SELECTED_PASS","DISCOVERED_PAGE_READ_PASS","TWO_ATTACHMENTS_PASS","LOCAL_RUNTIME_PASS","LOCAL_MODEL_PIN_PASS",
            "COLD_RECEIPTS_PASS","REAL_SMOKE_PASS","COMPACT_VIEW_PASS","EXACT_MODEL_INPUT_PASS",
            "REAL_RESULT_PASS","ORIGINAL_ATTACHMENTS_INTACT_PASS","REAL_TASK_PROVENANCE_PASS","CLEANUP_PASS")
    observed=[s for s in stages if re.search(r"(?m)^T4_LIVE_STAGE_"+s+r"\r?$",out)]
    for s in observed:status("T4_LIVE_STAGE",s)
    status("T4_LIVE_STAGES",str(len(observed))+"/"+str(len(stages)))
    for line in out.splitlines():
        if re.fullmatch(r"T4_INPUT_(?:ORIGINAL_BYTES|COMPACT_BYTES|PARTIAL_PAGES|STORED_RECEIPT_BYTES|DISCOVERED_RANK)=\d{1,8}",line.strip()):
            print(line.strip(),flush=True)
    if code:
        # Emit only a finite exception type/code and numeric source line,
        # never traceback, raw model output, paths, or user/provider text.
        for line in out.splitlines():
            m=re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?:: ([a-z][a-z0-9_]{2,100}))?",line.strip())
            if m:
                status("T4_FINITE_FAILURE",m[1]+(":"+m[2] if m[2] else ""))
            m=re.search(r'File "[^"]*t4_publication_live\.py", line (\d{1,5}),',line)
            if m:status("T4_WITNESS_LINE",m[1])

    for marker in ("ANSWER_TOPIC_PRESENT","ANSWER_TOPIC_MISSING","ANSWER_SOURCE_LABELS_PRESENT","ANSWER_SOURCE_LABELS_INCOMPLETE","ANSWER_YEAR_SOURCE_PAIRS_0_OF_2","ANSWER_YEAR_SOURCE_PAIRS_1_OF_2","ANSWER_YEAR_SOURCE_PAIRS_2_OF_2","ANSWER_BOTH_NAMES_PRESENT","ANSWER_BOTH_NAMES_MISSING","ANSWER_UNKNOWN_LABELS_PRESENT","ANSWER_UNKNOWN_LABELS_ABSENT","ANSWER_RETRY_AFTER_PRESENT","ANSWER_RETRY_AFTER_MISSING","ANSWER_OPTIONAL_OBSERVATION_PRESENT","ANSWER_OPTIONAL_OBSERVATION_MISSING","ANSWER_PAGE_CITATION_PRESENT","ANSWER_PAGE_CITATION_MISSING","ANSWER_ROBOTS_NOT_AUTHORIZATION_OBSERVED","ANSWER_ROBOTS_NOT_AUTHORIZATION_NOT_OBSERVED","ANSWER_ODBL_OBSERVED","ANSWER_ODBL_NOT_OBSERVED","ANSWER_ATTRIBUTION_OBSERVED","ANSWER_ATTRIBUTION_NOT_OBSERVED"):
        if re.search(r"(?m)^T4_LIVE_STAGE_"+marker+r"\r?$",out):status("T4_ANSWER_OBSERVATION",marker)
    # Export only the exact finite observation vocabulary, never the
    # raw response or prompt. The structured check is not free-text review.
    observations={}
    for line in out.splitlines():
        m=re.fullmatch(r"T4_R2_(EVIDENCE|CHOICE)_(404|503|AUTHORIZATION)=(PRESENT|OMITTED|NOT_READ|MAY_ACCESS|MUST_DISALLOW|YES|NO|NOT_ESTABLISHED|UNPARSED)",line.strip())
        if m:
            key=m[1]+"_"+m[2]
            observations.setdefault(key,[]).append(m[3])
    values={}
    for group in ("EVIDENCE","CHOICE"):
        for label in ("404","503","AUTHORIZATION"):
            key=group+"_"+label
            reported=observations.get(key,[])
            value=reported[0] if len(reported)==1 else "NOT_CONFIRMED"
            values[key]=value
            status("T4_R2_"+key,value)
    complete=all(values["EVIDENCE_"+label]=="PRESENT" for label in ("404","503","AUTHORIZATION"))
    expected={"404":"MAY_ACCESS","503":"MUST_DISALLOW","AUTHORIZATION":"NO"}
    correct=sum(values["EVIDENCE_"+label]=="PRESENT" and values["CHOICE_"+label]==answer for label,answer in expected.items())
    status("T4_R2_SUPPORTED_CHOICES",str(correct)+"/3")
    status("T4_R2_STRUCTURED_FACTS","PASS" if complete and correct==3 and "REAL_RESULT_PASS" in observed else "PARTIAL" if "REAL_RESULT_PASS" in observed else "NOT_RUN")
    status("T4_R2_FREE_TEXT_SEMANTIC_ACCEPTANCE","NOT_RUN")
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_DIAG_STATUS=(COMPLETE|BLOCKED_NO_PAGE_BLOCK|BLOCKED_SOURCE_INCOMPLETE)",value):
            print(value,flush=True)
        elif re.fullmatch(r"T4_DIAG_(FULL|CONTROL)_(?:EVIDENCE_(?:404|503|AUTHORIZATION)=(?:PRESENT|OMITTED)|CHOICE_(?:404|503|AUTHORIZATION)=(?:MAY_ACCESS|MUST_DISALLOW|YES|NO|NOT_ESTABLISHED|UNPARSED)|STATUS=(?:OBSERVED|BLOCKED_EVIDENCE|BLOCKED_INPUT_BUDGET|MODEL_CALL_FAILED)|SUPPORTED_CHOICES=[0-3]/3|(?:INPUT_BYTES|CONTEXT_TOKENS|ELAPSED_MS)=\d{1,8})",value):
            print(value,flush=True)
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_R2_MODEL=QWEN3_0_6B_Q8_0|T4_R2_COMPACT_(?:ELAPSED_MS|CONTEXT_TOKENS)=\d{1,8}",value):
            print(value,flush=True)
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_READ_STATUS=(COMPLETE|BLOCKED_POSITIVE)|(?:T4_R2_SOURCE_SHA256|T4_READ_POSITIVE_SHA256)=[a-f0-9]{64}|T4_READ_(?:EN|RU|MISSING)_(?:STATUS=(?:OBSERVED|BLOCKED_NO_NEGATIVE|MODEL_CALL_FAILED)|EVIDENCE=(?:PRESENT|ABSENT)|CHOICE=(?:MAY_ACCESS|MUST_DISALLOW|NOT_ESTABLISHED|UNPARSED)|SUPPORTED=(?:PASS|FAIL|UNPARSED)|(?:ELAPSED_MS|CONTEXT_TOKENS)=\d{1,8})",value):
            print(value,flush=True)
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_WARM_STATUS=(COMPLETE|BLOCKED_NO_PAGE_BLOCK|BLOCKED_SOURCE_INCOMPLETE|MODEL_CALL_FAILED)|T4_WARM_CONTROL_(?:EVIDENCE_(?:404|503|AUTHORIZATION)=(?:PRESENT|OMITTED)|CHOICE_(?:404|503|AUTHORIZATION)=(?:MAY_ACCESS|MUST_DISALLOW|YES|NO|NOT_ESTABLISHED|UNPARSED)|STATUS=(?:OBSERVED|BLOCKED_EVIDENCE|BLOCKED_INPUT_BUDGET|MODEL_CALL_FAILED)|SUPPORTED_CHOICES=[0-3]/3|(?:INPUT_BYTES|CONTEXT_TOKENS|ELAPSED_MS)=\d{1,8})",value):
            print(value,flush=True)
        elif re.fullmatch(r"T4_STRUCT_STATUS=(COMPLETE|BLOCKED_SOURCE)|T4_STRUCT_SOURCE_SHA256=[a-f0-9]{64}|T4_STRUCT_(?:CONTROL|MISSING)_(?:STATUS=(?:OBSERVED|BLOCKED_SOURCE|MODEL_CALL_FAILED|INVALID_OUTPUT)|(?:404|503|AUTHORIZATION)_(?:CHOICE=(?:MAY_ACCESS|MUST_DISALLOW|YES|NO|NOT_ESTABLISHED)|QUOTE=(?:EXACT|EMPTY|NOT_EXACT)|SUPPORTED=(?:PASS|FAIL))|(?:CORRECT_CHOICES|SUPPORTED_CHOICES|EXACT_QUOTES)=[0-3]/[13]|(?:ELAPSED_MS|CONTEXT_TOKENS)=\d{1,8})",value):
            print(value,flush=True)
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_DIAG_OWNER_SCOPE=ORIGINAL_TASK_INVOCATION|T4_DIAG_WARM_RELEASE=PASS|T4_(?:DIAG_CONTROL|WARM_CONTROL|STRUCT_CONTROL|STRUCT_MISSING)_FAILURE=(?:AUTHORITY_REQUIRED|BINDING_CHANGED|TIMEOUT|CONTEXT_LIMIT|OUTPUT_FRAME|OUTPUT_EMPTY|OUTPUT_TRUNCATED|OUTPUT_INVALID|MEMORY|CLI_ARGUMENT|MODEL_LOAD|CLI_EXIT_1|CLI_EXIT_2|SERVER_GENERATION|SERVER_UNAVAILABLE|SERVER_STOPPED|BUSY|SCHEMA_UNSUPPORTED|PORT_ERROR|ASSERTION|OTHER_ERROR)",value):
            print(value,flush=True)
    status("REAL_LOCAL_MODEL","PASS" if "REAL_RESULT_PASS" in observed else "NOT_CONFIRMED")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return code==0 and tuple(observed)==stages and all(q.results.values())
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
    status("T4_AGENT_REAL_LOCAL_MODEL","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
