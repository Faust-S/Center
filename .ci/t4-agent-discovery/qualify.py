"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"602e1ff76424fc7b5a8ef821f3eec9f788ad4f7b\",\"agentTree\":\"877da89842fcdc7d3e42eef810c57d44b2ced592\",\"t4\":\"494aa50956395b54f8089d0e1e78a14186f9680d\",\"t4Tree\":\"4313c71ab04512d5fcded4e64d5b588503a4edba\",\"scope\":\"T4_REAL_TECHNICAL_PAIRED_REFERENCE_SCHEMA\",\"installed_accepted\":false}")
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
    witness=t4/"search/qualification/agent-technical-frequency-live.py"
    helper=t4/"search/qualification/technical_model_witness.py"
    cli=t4/"search/qualification/technical-dependent-evidence-cli.mjs"
    if q.run("T4_WITNESS_SYNTAX",[py,"-m","py_compile",witness,helper,"qualification/t4_publication_live.py"],timeout=60)[0]:return False
    if q.run("T4_NODE_SYNTAX",["node","--check",cli],timeout=60)[0]:return False
    q.env.update({"IWXA_T4_LIVE_PUBLIC":"1","IWXA_T4_REAL_MODEL":"1","IWXA_T4_U01_PUBLIC_ROOT":str(public),
                  "IWXA_T4_U01_CANDIDATE":str(candidate)})
    code,out=q.run("T4_REAL_TECHNICAL_MODEL",[py,witness],timeout=2400,report=False)
    status("T4_REAL_TECHNICAL_MODEL","PASS" if code==0 else "TIMEOUT" if code==-2 else "FAIL")
    observed={}
    tech=r"T4_TECH_(?:SOURCE_[12]_SHA256=[a-f0-9]{64}|PAGE_[12]_(?:HTTP=(?:[1-5]\d{2}|UNKNOWN)|FORMAT=(?:TEXT|OTHER)|(?:REQUEST|ORIGIN)_MATCH=(?:PASS|FAIL)|READABLE=(?:PASS|UNAVAILABLE))|(?:ARTIFACT_PIN|NATIVE_INSTALL|BINDINGS|DEFAULT_LOCAL_MODE|EXPLICIT_PUBLIC_ROUTE|PAGE_[12]|COLD_RECEIPTS|COLD_ATTACHMENTS|EXACT_SPANS|UNKNOWN_BASIS|CALCULATION_LOCAL_MODE|PRODUCT_TOOL_RECEIPTS|PRODUCT_DRAFT_ATTACHMENT|PRODUCT_COLD_RESTART|DIAGNOSTIC_SAVED|CLEANUP)=PASS|CLOCK_(?:RELATION=(?:EQUAL|LEFT_LESS|LEFT_GREATER|NOT_COMPARABLE)|CANDIDATES=\d{1,6})|NODE_SCOPE=WINDOWS_SOURCE_RUNNER|MODEL=OBSERVED|TASK_SUBMISSION=PASS|STATUS=(?:COMPLETE|SOURCE_UNAVAILABLE)|READ_FAILURE=[A-Z_]{1,100})"
    model=r"T4_MODEL_(?:(?:RUNTIME|PIN|SMOKE|DEPENDENT_PREPARATION|DEPENDENT_COMPUTATION_RETAINED|DEPENDENT_REVIEW_DRAFT|PRODUCT_RESULT|PRODUCT_COMPUTED_CLAIM|PRODUCT_RESULT_COLD_RESTART|PRODUCT_HUMAN_REVIEW_ROUTE)=PASS|PRODUCT_PROMPT=(?:COMPACT_EXACT|FULL_EXACT)|PRODUCT_CALL=OBSERVED|DEPENDENT_CALL=(?:OBSERVED|FAILED)|DEPENDENT_FAILURE=(?:ASSERTION|PORT_ERROR)|DEPENDENT_PARSE=(?:MODEL_PROPOSAL|PARTIAL_MODEL_PROPOSAL|NO_CITED_CLAIMS|RESPONSE_MISSING|INVALID_MODEL_RESPONSE|NO_READABLE_PASSAGES|MODEL_INPUT_LIMIT)|DEPENDENT_(?:INPUT_CHARS|OUTPUT_CHARS|PINNED_PASSAGES|CLAIMS|UNANSWERED|CITED_OBSERVATIONS)=\d{1,8}|NODE_FAILURE=[A-Z_]{1,100}|SEMANTIC_ACCEPTANCE=NOT_RUN)"
    paired=r"T4_MODEL_(?:(?:BASELINE|DEPENDENT)_(?:CALL=(?:OBSERVED|FAILED)|FAILURE=(?:ASSERTION|PORT_ERROR)|PARSE=(?:MODEL_PROPOSAL|PARTIAL_MODEL_PROPOSAL|NO_CITED_CLAIMS|RESPONSE_MISSING|INVALID_MODEL_RESPONSE|NO_READABLE_PASSAGES|MODEL_INPUT_LIMIT)|PARSE_ERROR=MODEL_[A-Z_]{3,80}|(?:OUTPUT_CHARS|CLAIMS|UNANSWERED|CITED_OBSERVATIONS)=\d{1,8}|(?:COMPUTATION_RETAINED|REVIEW_DRAFT)=PASS)|DEPENDENT_SCHEMA=EXACT_IDS)"
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(tech,value) or re.fullmatch(model,value) or re.fullmatch(paired,value):
            k,v=value.split("=",1)
            if k in observed:return False
            observed[k]=v;print(value,flush=True)
        if code:
            m=re.search(r'File "[^"]*(?:agent-technical-frequency-live|technical_model_witness|t4_publication_live)\.py", line (\d{1,5}),',value)
            if m:status("T4_WITNESS_LINE",m[1])
            m=re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?:: technical_dependent_node_failed)?",value)
            if m:status("T4_FINITE_FAILURE",m[1])
    required={**{"T4_TECH_"+key:"PASS" for key in ("ARTIFACT_PIN","NATIVE_INSTALL","BINDINGS","DEFAULT_LOCAL_MODE","EXPLICIT_PUBLIC_ROUTE","PAGE_1","PAGE_2","PAGE_1_READABLE","PAGE_2_READABLE","COLD_RECEIPTS","COLD_ATTACHMENTS","EXACT_SPANS","UNKNOWN_BASIS","CALCULATION_LOCAL_MODE","PRODUCT_TOOL_RECEIPTS","PRODUCT_DRAFT_ATTACHMENT","PRODUCT_COLD_RESTART","CLEANUP","TASK_SUBMISSION")},
        **{"T4_MODEL_"+key:"PASS" for key in ("RUNTIME","PIN","SMOKE","DEPENDENT_PREPARATION","DEPENDENT_COMPUTATION_RETAINED","DEPENDENT_REVIEW_DRAFT","PRODUCT_RESULT","PRODUCT_COMPUTED_CLAIM","PRODUCT_RESULT_COLD_RESTART","PRODUCT_HUMAN_REVIEW_ROUTE")},
        "T4_TECH_CLOCK_RELATION":"LEFT_GREATER","T4_TECH_NODE_SCOPE":"WINDOWS_SOURCE_RUNNER","T4_TECH_MODEL":"OBSERVED","T4_TECH_STATUS":"COMPLETE",
        "T4_MODEL_PRODUCT_CALL":"OBSERVED","T4_MODEL_SEMANTIC_ACCEPTANCE":"NOT_RUN"}
    product=all(observed.get(k)==v for k,v in required.items()) and observed.get("T4_MODEL_PRODUCT_PROMPT") in ("COMPACT_EXACT","FULL_EXACT") and all("T4_TECH_SOURCE_"+str(i)+"_SHA256" in observed for i in (1,2))
    dependent=observed.get("T4_MODEL_DEPENDENT_SCHEMA")=="EXACT_IDS" and all(
        observed.get("T4_MODEL_"+variant+"_CALL")=="OBSERVED"
        and observed.get("T4_MODEL_"+variant+"_COMPUTATION_RETAINED")=="PASS"
        and observed.get("T4_MODEL_"+variant+"_REVIEW_DRAFT")=="PASS"
        and "T4_MODEL_"+variant+"_PARSE" in observed
        for variant in ("BASELINE","DEPENDENT"))
    parsed=("MODEL_PROPOSAL","PARTIAL_MODEL_PROPOSAL","NO_CITED_CLAIMS")
    for variant in ("BASELINE","DEPENDENT"):
        status("T4_"+variant+"_FORMAT","PASS" if observed.get("T4_MODEL_"+variant+"_PARSE") in parsed else "FAIL")
    status("PRODUCT_SOURCE_TASK_RESULT","PASS" if product else "NOT_QUALIFIED")
    status("DEPENDENT_WITNESS_EXECUTION","COMPLETE" if dependent else "INCOMPLETE")
    status("SEMANTIC_INDEPENDENT_ACCEPTANCE","NOT_RUN")
    status("DEPENDENT_PRODUCT_INTEGRATION","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return code==0 and product and dependent and all(q.results.values())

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
