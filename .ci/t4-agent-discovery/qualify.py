"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,shutil,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"cb32501047c767e9b5e738013d8fd80e80f99dd7\",\"agentTree\":\"0de024ee601ca04f29e410b6b585637f46b60612\",\"t4\":\"2a17cbde06640dc815453c213d26ea03eade7fed\",\"t4Tree\":\"dc544644ee6dcac13bcabf1b55df6846f54d72c8\",\"scope\":\"T4_RANKED_COVERAGE_PLANNER_AND_BOUNDED_REAL_SEQUENTIAL_SYNTHESIS\",\"installed_accepted\":false}")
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
    tests=["tests/research-followup-control.test.mjs","tests/combined-research-control.test.mjs","tests/web-research-entry.test.mjs","tests/tools-read-execution-route.test.mjs","tests/task-composer-workspace.test.mjs","tests/browser-pane-model.test.mjs"]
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
def run(q,token):
    case=os.environ["T4_PRODUCT_CASE"]
    if case not in ("SOURCE","UI"):return False
    status("T4_PRODUCT_CASE",case)
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if case=="UI":return qualify_ui(q)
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
    # Fail early on the original source and mixed legacy/new Task path.
    code1,blob1=q.run("T4_ORIGINAL_REFERENCE_BLOB",["git","rev-parse","HEAD:search/runtime/research-synthesis-references.mjs"],cwd=t4,report=False)
    code2,blob2=q.run("AGENT_ORIGINAL_REFERENCE_BLOB",["git","rev-parse","HEAD:runtime/t4-original/research-synthesis-references.mjs"],report=False)
    exact=code1==code2==0 and blob1.strip()==blob2.strip()=="59eceb7cb1fe80d53ec7b53e8d2fcdf8f6b922e2"
    status("T4_REFERENCE_BLOB_MATCH","PASS" if exact else "FAIL")
    if not exact:return False
    c1,b1=q.run("T4_ORIGINAL_PLANNER_BLOB",["git","rev-parse","HEAD:search/runtime/research-next-actions.mjs"],cwd=t4,report=False)
    c2,b2=q.run("AGENT_ORIGINAL_PLANNER_BLOB",["git","rev-parse","HEAD:runtime/t4-original/research-next-actions.mjs"],report=False)
    exact=c1==c2==0 and b1.strip()==b2.strip()=="3eda0fb7b3fed2aacbcf91502f4ccf65702ed731"
    status("T4_PLANNER_BLOB_MATCH","PASS" if exact else "FAIL")
    if not exact:return False
    for path,count in (("research-synthesis.test.mjs",58),("research-readiness.test.mjs",88)):
        code,output=q.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/path)],timeout=90,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",output))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    if not q.pytest("T4_MIXED_SYNTHESIS_RESULTS",py,["tests/test_t4_quantities_tool.py"],timeout=900):return False
    if not q.pytest("T4_DISCOVERY_REGRESSION",py,["tests/test_freeserp_agent_preview.py","tests/test_crossref_agent_tool_runtime.py"],timeout=180):return False
    witness=t4/"search/qualification/agent-technical-frequency-live.py"
    helper=t4/"search/qualification/technical_model_witness.py"
    cli=t4/"search/qualification/technical-dependent-evidence-cli.mjs"
    if q.run("T4_WITNESS_SYNTAX",[py,"-m","py_compile",witness,helper,t4/"search/qualification/technical_product_research_witness.py",t4/"search/qualification/technical_selected_gap_witness.py",t4/"search/qualification/technical_durable_gap_witness.py",t4/"search/qualification/technical_live_followup_witness.py",t4/"search/qualification/technical_real_synthesis_witness.py","qualification/t4_publication_live.py"],timeout=60)[0]:return False
    if q.run("T4_NODE_SYNTAX",["node","--check",cli],timeout=60)[0]:return False
    if q.run("T4_GAP_NODE_SYNTAX",["node","--check",t4/"search/qualification/technical-selected-gap-cli.mjs"],timeout=60)[0]:return False
    q.env.update({"IWXA_T4_SEQUENTIAL_SYNTHESIS":"1","IWXA_T4_LINKED_SYNTHESIS":"1","IWXA_T4_LIVE_FOLLOWUP":"1","IWXA_T4_DURABLE_GAP_MODEL":"1","IWXA_T4_LIVE_PUBLIC":"1","IWXA_T4_REAL_MODEL":"1","IWXA_T4_PRODUCT_COMBINED":"1","IWXA_T4_U01_PUBLIC_ROOT":str(public),
                  "IWXA_T4_U01_CANDIDATE":str(candidate)})
    code,out=q.run("T4_REAL_TECHNICAL_MODEL",[py,witness],timeout=2400,report=False)
    status("T4_REAL_TECHNICAL_MODEL","PASS" if code==0 else "TIMEOUT" if code==-2 else "FAIL")
    observed={}
    tech=r"T4_TECH_(?:SOURCE_[12]_SHA256=[a-f0-9]{64}|PAGE_[12]_(?:HTTP=(?:[1-5]\d{2}|UNKNOWN)|FORMAT=(?:TEXT|OTHER)|(?:REQUEST|ORIGIN)_MATCH=(?:PASS|FAIL)|READABLE=(?:PASS|UNAVAILABLE))|(?:ARTIFACT_PIN|NATIVE_INSTALL|CONSENT_RECEIPT|BINDINGS|DEFAULT_LOCAL_MODE|EXPLICIT_PUBLIC_ROUTE|PAGE_[12]|COLD_RECEIPTS|COLD_ATTACHMENTS|EXACT_SPANS|UNKNOWN_BASIS|CALCULATION_LOCAL_MODE|PRODUCT_TOOL_RECEIPTS|PRODUCT_DRAFT_ATTACHMENT|PRODUCT_COLD_RESTART|DIAGNOSTIC_SAVED|CLEANUP)=PASS|CLOCK_(?:RELATION=(?:EQUAL|LEFT_LESS|LEFT_GREATER|NOT_COMPARABLE)|CANDIDATES=\d{1,6})|NODE_SCOPE=WINDOWS_SOURCE_RUNNER|MODEL=OBSERVED|TASK_SUBMISSION=PASS|STATUS=(?:COMPLETE|SOURCE_UNAVAILABLE)|READ_FAILURE=[A-Z_]{1,100})"
    model=r"T4_MODEL_(?:(?:RUNTIME|PIN|SMOKE|PRODUCT_PREPARATION|PRODUCT_DURABLE_ADMISSION|PRODUCT_SCHEDULER|PRODUCT_RUN_RECORD|PRODUCT_COMPUTED_CLAIM|PRODUCT_RESULT|PRODUCT_PLAN_BINDING|PRODUCT_RESULT_COLD_RESTART|PRODUCT_HUMAN_REVIEW_ROUTE)=PASS|PRODUCT_SCHEMA_CALL=OBSERVED|PRODUCT_(?:PINNED_PASSAGES|INPUT_CHARS|PROPOSALS|UNANSWERED|CITED_DOCUMENTS)=\d{1,8}|PRODUCT_PARSE=(?:MODEL_PROPOSAL|PARTIAL_MODEL_PROPOSAL|NO_CITED_CLAIMS|INVALID_MODEL_RESPONSE|RESPONSE_MISSING|NO_READABLE_PASSAGES|MODEL_INPUT_LIMIT)|PRODUCT_JOB_FAILURE=[A-Z_]{1,100}|SEMANTIC_ACCEPTANCE=NOT_RUN)"
    gap=r"T4_MODEL_GAP_(?:SELECTION=(?:PASS|NOT_OBSERVED)|(?:PREPARATION|REPEAT_FENCE|CONFIRMATION_REQUIRED|RESULT_UNCHANGED|PRODUCT_ADMISSION|PRODUCT_SCHEDULER|PRODUCT_RUN_RECORD|PRODUCT_RESULT|PRODUCT_REVIEW|PRODUCT_COLD_RESTART)=PASS|PRODUCT_JOB=FAIL|SCHEMA_CALL=OBSERVED|PARSE=(?:PROPOSED|NEEDS_USER_QUERY|REJECTED)|(?:PARSE_ERROR|NODE_FAILURE)=[A-Z_]{3,80}|QUERY_COUNT=[0-2]|SEARCH_EXECUTION=NOT_REQUESTED)"
    followup=r"T4_MODEL_FOLLOWUP_(?:DISCOVERY=(?:PASS|UNAVAILABLE|NOT_REQUESTED)|SOURCE=(?:PASS|NO_ALLOWED_NEW_LEAD|UNREADABLE)|(?:LEADS|ELIGIBLE_LEADS|PAGE_COUNT|PROPOSALS|NEW_ORIGINS)=\d{1,8}|(?:ADMISSION|SCHEDULER|RUN_RECORD|RESULT|REVIEW|PREVIOUS_UNCHANGED|COLD_RESTART|PERMISSION|COLD_PERMISSION)=PASS|SCHEMA_CALL=OBSERVED|PARSE=(?:MODEL_PROPOSAL|PARTIAL_MODEL_PROPOSAL|NO_CITED_CLAIMS|INVALID_MODEL_RESPONSE))"
    synthesis=r"T4_MODEL_SYNTHESIS_(?:PARSE_ERROR=[A-Z_]{3,80}|(?:ITEM_REFERENCE_FORMAT|ORIGINAL_CALCULATION|ADMISSION|SCHEDULER|RUN_RECORD|CALCULATION_PRESERVED|GAPS_PRESERVED|RESULT|REVIEW|SOURCE_UNCHANGED|COLD_RESTART|LINKED_READINESS|LINKED_NEXT_ACTIONS)=PASS|INPUT=(?:PASS|NO_MODEL_STATEMENT|INPUT_LIMIT)|REFERENCES=(?:PASS|NOT_OBSERVED)|SCHEMA_CALL=OBSERVED|JOB=FAIL|PARSE=(?:MODEL_PROPOSAL|INVALID_MODEL_RESPONSE|NO_SYNTHESIZED_FINDINGS)|LINKED_COMPARISON=(?:PASS|NOT_OBSERVED)|(?:SELECTED_ITEMS|SELECTED_GAPS|FINDINGS|RELATIONS|LINKED_ORIGINAL_RESULTS|LINKED_FINDING_STAGES|LINKED_CITATION_STAGES|LINKED_CROSS_FINDINGS|LINKED_CROSS_RELATIONS|LINKED_COVERAGE_ITEMS|LINKED_TOTAL_ITEMS|LINKED_COVERAGE_GAPS|LINKED_TOTAL_GAPS)=\d{1,8})"
    sequence=r"T4_MODEL_SEQUENCE_(?:(?:INITIAL|FINAL)_(?:ITEMS|GAPS|BATCHES)=\d{1,8}|TOTAL_(?:ITEMS|GAPS)=\d{1,8}|(?:CALLS|VALID_CALLS)=[0-2]|ROUND_[12]_(?:PARSE=(?:MODEL_PROPOSAL|INVALID_MODEL_RESPONSE|NO_SYNTHESIZED_FINDINGS)|(?:ITEMS|GAPS)=\d{1,8}|COLD=PASS)|STOP=(?:NO_NEW_BATCH|JOB_FAILED)|COLD_RESTART=PASS|PROGRESS=(?:PASS|ALREADY_COMPLETE|NO_GAIN))"
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(tech,value) or re.fullmatch(model,value) or re.fullmatch(gap,value) or re.fullmatch(followup,value) or re.fullmatch(synthesis,value) or re.fullmatch(sequence,value):
            k,v=value.split("=",1)
            if k in observed:return False
            observed[k]=v;print(value,flush=True)
        if code:
            m=re.search(r'File "[^"]*(?:agent-technical-frequency-live|technical_product_research_witness|technical_model_witness|technical_selected_gap_witness|technical_durable_gap_witness|technical_live_followup_witness|technical_real_synthesis_witness|t4_publication_live)\.py", line (\d{1,5}),',value)
            if m:status("T4_WITNESS_LINE",m[1])
            m=re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))",value)
            if m:status("T4_FINITE_FAILURE",m[1])
    required={**{"T4_TECH_"+key:"PASS" for key in ("ARTIFACT_PIN","NATIVE_INSTALL","CONSENT_RECEIPT","BINDINGS","DEFAULT_LOCAL_MODE","EXPLICIT_PUBLIC_ROUTE","PAGE_1","PAGE_2","PAGE_1_READABLE","PAGE_2_READABLE","COLD_RECEIPTS","COLD_ATTACHMENTS","EXACT_SPANS","UNKNOWN_BASIS","CALCULATION_LOCAL_MODE","PRODUCT_TOOL_RECEIPTS","PRODUCT_DRAFT_ATTACHMENT","PRODUCT_COLD_RESTART","CLEANUP","TASK_SUBMISSION")},
        **{"T4_MODEL_"+key:"PASS" for key in ("RUNTIME","PIN","SMOKE","PRODUCT_PREPARATION","PRODUCT_DURABLE_ADMISSION","PRODUCT_SCHEDULER","PRODUCT_RUN_RECORD","PRODUCT_COMPUTED_CLAIM","PRODUCT_RESULT","PRODUCT_PLAN_BINDING","PRODUCT_RESULT_COLD_RESTART","PRODUCT_HUMAN_REVIEW_ROUTE")},
        "T4_TECH_CLOCK_RELATION":"LEFT_GREATER","T4_TECH_NODE_SCOPE":"WINDOWS_SOURCE_RUNNER","T4_TECH_MODEL":"OBSERVED","T4_TECH_STATUS":"COMPLETE",
        "T4_MODEL_PRODUCT_SCHEMA_CALL":"OBSERVED","T4_MODEL_SEMANTIC_ACCEPTANCE":"NOT_RUN"}
    product=all(observed.get(k)==v for k,v in required.items()) and all("T4_TECH_SOURCE_"+str(i)+"_SHA256" in observed for i in (1,2))
    parsed=observed.get("T4_MODEL_PRODUCT_PARSE") in ("MODEL_PROPOSAL","PARTIAL_MODEL_PROPOSAL","NO_CITED_CLAIMS")
    status("PRODUCT_COMBINED_TASK_RESULT","PASS" if product else "NOT_QUALIFIED")
    status("PRODUCT_COMBINED_FORMAT","PASS" if parsed else "FAIL")
    status("SEMANTIC_INDEPENDENT_ACCEPTANCE","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    planning=all(observed.get("T4_MODEL_GAP_"+k)==v for k,v in {"SELECTION":"PASS","PREPARATION":"PASS","REPEAT_FENCE":"PASS","SCHEMA_CALL":"OBSERVED","CONFIRMATION_REQUIRED":"PASS","RESULT_UNCHANGED":"PASS","SEARCH_EXECUTION":"NOT_REQUESTED","PRODUCT_ADMISSION":"PASS","PRODUCT_SCHEDULER":"PASS","PRODUCT_RUN_RECORD":"PASS","PRODUCT_RESULT":"PASS","PRODUCT_REVIEW":"PASS","PRODUCT_COLD_RESTART":"PASS"}.items())
    proposed=observed.get("T4_MODEL_GAP_PARSE")=="PROPOSED" and observed.get("T4_MODEL_GAP_QUERY_COUNT") in ("1","2")
    status("GAP_REAL_STRUCTURED_PLANNING","PASS" if planning else "NOT_QUALIFIED")
    status("GAP_NEW_QUERY_PROPOSAL","PASS" if proposed else "NOT_OBSERVED")
    status("GAP_PRODUCT_INTEGRATION","PASS" if planning and proposed else "NOT_QUALIFIED")
    continued=all(observed.get("T4_MODEL_FOLLOWUP_"+k)=="PASS" for k in ("DISCOVERY","SOURCE","PERMISSION","COLD_PERMISSION","ADMISSION","SCHEDULER","RUN_RECORD","RESULT","REVIEW","PREVIOUS_UNCHANGED","COLD_RESTART"))
    continued=continued and observed.get("T4_MODEL_FOLLOWUP_NEW_ORIGINS") in ("1","2","3") and observed.get("T4_MODEL_FOLLOWUP_SCHEMA_CALL")=="OBSERVED" and observed.get("T4_MODEL_FOLLOWUP_PAGE_COUNT") in ("1","2") and observed.get("T4_MODEL_FOLLOWUP_PARSE") in ("MODEL_PROPOSAL","PARTIAL_MODEL_PROPOSAL","NO_CITED_CLAIMS")
    status("LINKED_REAL_EVIDENCE","PASS" if continued else "NOT_QUALIFIED")
    synth=all(observed.get("T4_MODEL_SYNTHESIS_"+k)=="PASS" for k in (
        "ITEM_REFERENCE_FORMAT","ORIGINAL_CALCULATION","INPUT","ADMISSION","SCHEDULER","RUN_RECORD","CALCULATION_PRESERVED",
        "GAPS_PRESERVED","REFERENCES","RESULT","REVIEW","SOURCE_UNCHANGED","COLD_RESTART",
        "LINKED_READINESS","LINKED_NEXT_ACTIONS","LINKED_COMPARISON"))
    synth=synth and observed.get("T4_MODEL_SYNTHESIS_SCHEMA_CALL")=="OBSERVED" and observed.get("T4_MODEL_SYNTHESIS_PARSE")=="MODEL_PROPOSAL" and observed.get("T4_MODEL_SYNTHESIS_LINKED_ORIGINAL_RESULTS")=="2" and observed.get("T4_MODEL_SYNTHESIS_LINKED_CITATION_STAGES")=="2"
    status("LINKED_REAL_SYNTHESIS","PASS" if synth else "NOT_QUALIFIED")
    def count(k):
        v=observed.get("T4_MODEL_SEQUENCE_"+k,"")
        return int(v) if v.isdecimal() else -1
    calls=count("CALLS");valid=count("VALID_CALLS")
    initial_items=count("INITIAL_ITEMS");initial_gaps=count("INITIAL_GAPS")
    final_items=count("FINAL_ITEMS");final_gaps=count("FINAL_GAPS")
    seq=(calls in (1,2) and 1<=valid<=calls and count("INITIAL_BATCHES")==1 and count("FINAL_BATCHES")==1+calls
         and 0<=initial_items<=final_items<=count("TOTAL_ITEMS")
         and 0<=initial_gaps<=final_gaps<=count("TOTAL_GAPS")
         and (final_items>initial_items or final_gaps>initial_gaps)
         and all(observed.get("T4_MODEL_SEQUENCE_ROUND_"+str(i)+"_COLD")=="PASS" for i in range(1,calls+1))
         and observed.get("T4_MODEL_SEQUENCE_COLD_RESTART")=="PASS"
         and observed.get("T4_MODEL_SEQUENCE_PROGRESS")=="PASS")
    status("SEQUENTIAL_REAL_SYNTHESIS","PASS" if seq else "NOT_QUALIFIED")
    return code==0 and product and parsed and planning and proposed and continued and synth and seq and all(q.results.values())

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
