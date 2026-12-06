"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"c611359ad98f4f021852d28cd8959a93d8d23f7e\",\"agentTree\":\"351551fccf7a5329ffecd2443bea4f69d96bb671\",\"t4\":\"c1e95e4cd9e03096f7b4de40b0a8fe176a1a255c\",\"t4Tree\":\"32cf88e81fa45f1b0f5afc58c38519d4381c2e8c\",\"scope\":\"T4_TWO_REAL_SCIENTIFIC_PUBLICATIONS_CHOICE_AND_OPEN_RESEARCH\",\"installed_accepted\":false}")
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
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    t4=checkout_t4(q,token);token=""
    if t4 is None:status("T4_EXACT_SOURCE","BLOCKED");return False
    public=Path(os.environ["GITHUB_WORKSPACE"])/".public-u01"
    candidate=Path(os.environ["RUNNER_TEMP"])/"t4-u01-candidate"
    code,head=q.run("U01_PUBLIC_PIN",["git","rev-parse","HEAD"],cwd=public,report=False)
    good=code==0 and head.strip()=="afb49d5912b9f6ab8fc8054d8b554079a6bbda2e"
    status("U01_PUBLIC_PIN","PASS" if good else "FAIL")
    if not good:return False
    py=q.venv("t4live",["requirements-ci.txt"])
    if py is None:return False
    witness=t4/"search/qualification/scientific-model-research.py"
    if q.run("T4_WITNESS_SYNTAX",[py,"-m","py_compile",witness,"qualification/t4_publication_live.py"],timeout=60)[0]:return False
    if q.run("T4_NODE_SYNTAX",["node","--check",t4/"search/qualification/scientific-evidence-cli.mjs"],timeout=60)[0]:return False
    q.env.update({"IWXA_T4_LIVE_PUBLIC":"1","IWXA_T4_REAL_MODEL":"1","IWXA_T4_MULTI_PUBLICATION":"1","IWXA_T4_SCIENCE_REFINED":"1","IWXA_T4_R2_MODEL":"QWEN3_0_6B_Q8_0","IWXA_T4_U01_PUBLIC_ROOT":str(public),
                  "IWXA_T4_U01_CANDIDATE":str(candidate)})
    code,out=q.run("T4_PAIRED_MODEL",[py,witness],timeout=2400)
    stages=("ARTIFACT_PIN_PASS","NATIVE_INSTALL_PASS","BINDINGS_PASS","CROSSREF_HTTP_PASS","EXPECTED_DOI_PASS",
            "DEPOSITED_RESOURCE_PASS","NATIVE_PAGE_PASS","SECOND_DISCOVERY_PASS","SECOND_PAGE_PASS","FOUR_ATTACHMENTS_PASS",
            "LOCAL_RUNTIME_PASS","LOCAL_MODEL_PIN_PASS","COLD_RECEIPTS_PASS","REAL_SMOKE_PASS","COMPACT_VIEW_PASS",
            "EXACT_MODEL_INPUT_PASS","REAL_RESULT_PASS","ORIGINAL_ATTACHMENTS_INTACT_PASS","REAL_TASK_PROVENANCE_PASS","CLEANUP_PASS")
    observed=[s for s in stages if re.search(r"(?m)^T4_LIVE_STAGE_"+s+r"\r?$",out)]
    for stage in observed:status("T4_LIVE_STAGE",stage)
    status("T4_LIVE_STAGES",str(len(observed))+"/"+str(len(stages)))
    pair={}
    names=r"(?:EARLIER|DATE|LICENSE|MISSING|OPEN)"
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_SCIENCE_SOURCE_[12]_SHA256=[a-f0-9]{64}|T4_SCIENCE_RETRIEVAL_MODE=REFINED|T4_SCIENCE_STATUS=COMPLETE|T4_SCIENCE_CALLS_OBSERVED=[0-5]|T4_SCIENCE_SUPPORTED=[0-3]/3|T4_SCIENCE_MISSING_CONTROL=(?:ADMISSIBLE|REVIEW_REQUIRED)|T4_SCIENCE_MISSING_ABSTENTION=(?:PASS|FAIL|REVIEW_REQUIRED)|T4_SCIENCE_OPEN_(?:CITED_DOCUMENTS|CLAIMS|UNANSWERED)=\d{1,2}",value) or re.fullmatch(r"T4_SCIENCE_"+names+r"_(?:(?:INPUT_CHARS|OUTPUT_CHARS|ELAPSED_MS)=\d{1,8}|EVIDENCE=(?:PRESENT|OMITTED)|SUPPORTED=(?:PASS|FAIL)|ANSWER=(?:A|B|UNKNOWN|UNPARSED)|CALL=(?:OBSERVED|MODEL_CALL_FAILED)|PARSE=(?:PARSED|MODEL_PROPOSED|NOT_ESTABLISHED_BY_MODEL|RESPONSE_MISSING|INVALID_MODEL_RESPONSE)|FAILURE=(?:AUTHORITY_REQUIRED|BINDING_CHANGED|TIMEOUT|CONTEXT_LIMIT|OUTPUT_FRAME|OUTPUT_EMPTY|OUTPUT_TRUNCATED|OUTPUT_INVALID|MEMORY|CLI_ARGUMENT|MODEL_LOAD|CLI_EXIT_1|CLI_EXIT_2|SERVER_GENERATION|SERVER_UNAVAILABLE|SERVER_STOPPED|BUSY|SCHEMA_UNSUPPORTED|PORT_ERROR|ASSERTION|OTHER_ERROR))",value):
            key,observed_value=value.split("=",1)
            if key in pair:return False
            pair[key]=observed_value
            print(value,flush=True)
        if code:
            m=re.search(r'File "[^"]*(?:scientific-model-research|paired-model-research|t4_publication_live)\.py", line (\d{1,5}),',value)
            if m:status("T4_WITNESS_LINE",m[1])
            m=re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?:: (scientific_node_failed))?",value)
            if m:status("T4_FINITE_FAILURE",m[1]+(":"+m[2] if m[2] else ""))
    complete=pair.get("T4_SCIENCE_RETRIEVAL_MODE")=="REFINED" and pair.get("T4_SCIENCE_STATUS")=="COMPLETE" and pair.get("T4_SCIENCE_CALLS_OBSERVED")=="5" and all(
        k in pair for k in ("T4_SCIENCE_SOURCE_1_SHA256","T4_SCIENCE_SOURCE_2_SHA256","T4_SCIENCE_SUPPORTED","T4_SCIENCE_MISSING_ABSTENTION","T4_SCIENCE_OPEN_CITED_DOCUMENTS"))
    status("T4_PAIRED_EXECUTION","COMPLETE" if complete else "INCOMPLETE")
    status("SEMANTIC_INDEPENDENT_ACCEPTANCE","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return code==0 and tuple(observed)==stages and complete and all(q.results.values())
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
