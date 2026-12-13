"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P={"source":"d984d28621d80db640de2b7d2bd443b7b7b66549","sourceTree":"4a282d20c7265810e5fede4763e729668fe37d26","sourceProduct":"2db78881362d6a71a1eb94b4a7293f08661387c2","sourceProductTree":"756e5d4d01da23497cada7d627a9946d1b29af15","integrated":"5966f973f44a8d4eee63c8226555c8f2cab2a352","integratedTree":"4778e9289d06cce5194c40e1d3db0af6411debd2","product":"84aa9823a624cc7fd42eec0bae289d1516c3f344","productTree":"3aca1fe0f57eda4fa593aa83ffca0b56113f190d","t4":"e1af2d98109fee97d454e8f6bdc6e41b718b0337","t4Tree":"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f","benchmarkBlob":"d7e1215fc9fb322aa04977d191adae0013c575fa","previousFullRun":49018738913,"ownerIntegrityRun":49109049308,"scope":"T4_HARDENED_SCHEMA_ATTRIBUTION_DIAGNOSTIC_ONLY","installed_accepted":False,"failedPerformanceRun":49110981534,"originalFunctionalRun":49112238575,"sourcePackageRun":49113269450,"profileIntervalCpuMs":None,"profileTimeoutSeconds":1800,"performanceQualification":False,"selector":"tests/test_t4_quantities_tool.py::test_original_tool_receipts_to_t4_calculation_and_result[False]","boundaryLabels":["core.validate","core.require_ref","core._read_schema_record","core._verify_state_chain","core.verify_bundle_dir","core.causal_digest","core.safe_source","core.sha_file","core._audit_preflight","core.TaskStateSchemaMemo.read","core._BoundedRecordSchemaChecks.read","core._BoundedRecordSchemaChecks.check_causal","core._PackedAuditObservation.restore","core.AuditPreflightMemo._pack","host.task_detail","bridge._chain","bridge.prepare_for_result","quantity._invoke_packet","quantity._readback_key","quantity.node_launch"],"schemaLabels":["typed-ref.schema.json","causal-binding.schema.json","agent-task.schema.json","task-state.schema.json","skill-descriptor.schema.json","source-manifest.schema.json","context-projection.schema.json","run-bundle.schema.json","agent-result.schema.json","action-candidate.schema.json","review-decision.schema.json","accepted-operator-artifact.schema.json","context-growth-proposal.schema.json","checkpoint.schema.json","other"],"synthesisPriorRun":49121126549,"schemaPriorRun":49129724320,"attributionScopes":["bound_projection","latest_projection","snapshot_status","compile_context","other"],"maxSchemaInventory":256}
REQUEST=".github/ci-requests/t4-hardened-schema-attribution.json"
PREFIX="refs/heads/ci/once/t4-hardened-schema-attribution/"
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
        and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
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


import hashlib,resource,time,xml.etree.ElementTree as ET

BLOB_PATH="tests/test_t4_quantities_tool.py"
SELECTOR=P["selector"]
ORIGINALS={"research-synthesis.mjs":"24038d736d5387282ca696302c444a2ba0118d96",
           "research-readiness.mjs":"5f2ef008167cacf6d7265a571d30bcea6acf9f06",
           "research-next-actions.mjs":"2fefbac041ac2ff50fb600d57455f623c133da6d",
           "research-lineage-readiness.mjs":"a1cb1be0b29dd462cb249ebb39b69f1d77ae138a"}
WANTED=([("SOURCE",n) for n in range(3,18)]+[("BATCH",n) for n in range(1,25)]
        +[(k,24) for k in ("CATALOG","PREVIEW","ASSESSMENT","COLD_CATALOG","COLD_PREVIEW","COLD_ASSESSMENT")]
        +[("COLD_PYTHON_RSS_KIB",1),("COLD_CHILD_RSS_KIB",1),("COLD",58)])
def blob_at(path):
    raw=path.read_bytes()
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode("ascii")+raw).hexdigest()
def exact_file(q,rel,expected):
    code,out=q.run("EXACT_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
    return code==0 and out.strip()==expected and blob_at(q.src/rel)==expected
def tracked(q):
    code,out=q.run("CLEAN_TREE",["git","status","--porcelain","--untracked-files=all"],report=False)
    return code==0 and not out.strip()
def compare_product(q,token,product,tree):
    # Exact product-parent admission; never rewrite its regression test.
    auth=dict(q.env)
    auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0":"Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
    code,_=q.run("FETCH_PRODUCT_PARENT",["git","fetch","--no-tags","--depth","1",
        "https://github.com/Faust-S/iwxa-personal-agent.git",product],env=auth,timeout=300,report=False)
    del auth
    if code:return False
    c1,b1=q.run("PRODUCT_TREE",["git","rev-parse",product+"^{tree}"],report=False)
    c2,b2=q.run("PRODUCT_PARENT",["git","cat-file","-p","HEAD"],report=False)
    c3,b3=q.run("PRODUCT_DIFF",["git","diff","--name-status",product,"HEAD"],report=False)
    return c1==c2==c3==0 and b1.strip()==tree and [l for l in b2.splitlines() if l.startswith("parent ")]==["parent "+product] and b3.strip()=="M\t"+BLOB_PATH
PAIR_DELTA={
    "tools/t3_one_core_payload.py":("55e0818c7ce49a187dee22b1ada58ac3185e86d2","3528cdea62b6d07dabf34146e22bfd6c4de17676"),
    "tests/test_agent0613_native_owner_exact_bytes.py":(None,"a6a61d2962ec101fbc2c29c5333752dcb74cdafd"),
}
SHARED={
    "requirements-ci.txt":"02fb6d155c55fac9433ab00f074a2307dc393b58",
    "schemas/causal-binding.schema.json":"d1bd1c808b9e20e0ad9462982e195d9ca6330fa6",
    "schemas/typed-ref.schema.json":"cc2f4b34dc73081496b988769b81010c4eadea5b",
}
def tree_entries(q):
    code,out=q.run("PAIR_FULL_TREE",["git","ls-tree","-r","--full-tree","HEAD"],report=False)
    if code:return None
    entries={}
    for line in out.splitlines():
        meta,sep,path=line.partition("\t")
        if not sep or path in entries:return None
        entries[path]=meta
    return entries
def check_pair(qa,qb):
    a,b=tree_entries(qa),tree_entries(qb)
    if a is None or b is None or len(a)!=4072 or len(b)!=4073:return False
    changes={k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
    if changes!=set(PAIR_DELTA):return False
    for path,(old,new) in PAIR_DELTA.items():
        if old is None:
            if path in a or (qa.src/path).exists():return False
        elif a.get(path)!="100644 blob "+old or not exact_file(qa,path,old):return False
        if b.get(path)!="100644 blob "+new or not exact_file(qb,path,new):return False
    return all(exact_file(q,path,sha) for q in (qa,qb) for path,sha in SHARED.items())
def check(q,t4,label):
    good=exact_file(q,BLOB_PATH,P["benchmarkBlob"]) and tracked(q)
    for name,sha in ORIGINALS.items():
        code,out=q.run("ORIGINAL_T4_BLOB",["git","rev-parse","HEAD:search/runtime/"+name],cwd=t4,report=False)
        good=good and code==0 and out.strip()==sha and blob_at(t4/"search/runtime"/name)==sha and exact_file(q,"runtime/t4-original/"+name,sha)
    status(label+"_EXACT_BENCHMARK_AND_ORIGINALS","PASS" if good else "FAIL")
    if not good:return False
    syntax=q.run(label+"_PYTHON_SYNTAX",[sys.executable,"-m","py_compile",
        "runtime/personal_agent.py","runtime/t4_research_readiness.py","runtime/t4_research_assessment_task.py",
        "runtime/t4_synthesis_task.py","runtime/t4_synthesis_bridge.py","runtime/t4_continuation_task.py",
        "runtime/t4_gap_task.py","runtime/t4_research_task.py","runtime/daily_driver_engine.py",
        "cells/interaction_surface.py","runtime/t4_quantities_tool.py",BLOB_PATH,
        "tests/test_t4_research_catalog.py","tests/test_t4_readback_packets.py","tests/test_t4_verified_prefix.py"],timeout=120)[0]==0
    js=all(q.run(label+"_NODE_SYNTAX_"+str(i),["node","--check",path],timeout=60)[0]==0 for i,path in enumerate((
        "runtime/t4_combined_worker.mjs","runtime/t4_quantity_entry.mjs","runtime/t4_synthesis_worker.mjs",
        "runtime/t4-original/research-synthesis.mjs","runtime/t4-original/research-readiness.mjs",
        "runtime/t4-original/research-next-actions.mjs","runtime/t4-original/research-synthesis-references.mjs",
        "runtime/t4-original/research-lineage-readiness.mjs")))
    return syntax and js
def trial(q,py,label):
    key="BOUNDARY_T4_SHORT_CORE"
    report=q.logs/(key+".xml")
    summary=q.root/"boundary-summary.json"
    driver=Path(__file__).resolve().with_name("boundary_driver.py")
    env=dict(q.env)
    env.pop("IWXA_MODELING_NATIVE_REQUIRED",None)
    self_report=q.root/"schema-self-test.json"
    self_rc,_=q.run("SCHEMA_OBSERVER_SELF_TEST",[py,"-B",driver,q.src,self_report,
                    json.dumps(P["boundaryLabels"]),"--schema-self-test"],env=env,timeout=120,report=False)
    try:
        test=json.loads(self_report.read_bytes())
        self_ok=(self_rc==0 and test["pytest_exit"]==0
                 and test["schema_observations"]["typed-ref.schema.json"][:6]==[4,1,3,1,1,0]
                 and test["schema_observations"]["agent-task.schema.json"][:6]==[1,1,1,1,0,0]
                 and test["projection_paths"]["other:no_memo"][:6]==[1,1,1,1,0,0]
                 and test["projection_paths"]["other:memo"][:6]==[1,1,1,1,0,0])
    except (OSError,ValueError,KeyError,TypeError):self_ok=False
    status("SCHEMA_OBSERVER_SELF_TEST","PASS" if self_ok else "FAIL")
    if not self_ok:return False
    start=time.monotonic()
    rc,_=q.run(key,[py,"-B",driver,q.src,summary,json.dumps(P["boundaryLabels"]),
                    "-q","--tb=short",SELECTOR,"-o","junit_family=xunit1",
                    "--junitxml="+str(report)],env=env,
                    timeout=P["profileTimeoutSeconds"],report=False)
    status("BOUNDARY_ELAPSED_SECONDS",round(time.monotonic()-start,3))
    status("BOUNDARY_TIMING_QUALIFICATION","NOT_APPLICABLE")
    try:
        cases=list(ET.parse(report).iter("testcase"))
        exact=(len(cases)==1 and cases[0].get("name")==
               "test_original_tool_receipts_to_t4_calculation_and_result[False]"
               and not any(cases[0].find(k) is not None for k in ("failure","error","skipped")))
    except (OSError,ET.ParseError):exact=False
    good=rc==0 and exact and exact_file(q,BLOB_PATH,P["benchmarkBlob"]) and tracked(q)
    status("BOUNDARY_ORIGINAL_SHORT_TEST","PASS" if good else "FAIL")
    if not good:return False
    try:
        raw=summary.read_bytes()
        if len(raw)>131072:return False
        row=json.loads(raw)
        if (row["schema"]!="IWXA_T4_SCHEMA_ATTRIBUTION_V1" or row["pytest_exit"]!=0
                or set(row["boundaries"])!=set(P["boundaryLabels"])):return False
        for name,counters in row["boundaries"].items():
            if (not isinstance(counters,list) or len(counters)!=6
                    or any(type(n) is not int or not 0<=n<=10**15 for n in counters)
                    or counters[1]>counters[0] or counters[4]>counters[2]
                    or counters[5]>counters[3]):return False
        decisions=row["cache_decisions"]
        if (not isinstance(decisions,list) or len(decisions)!=3
                or any(type(n) is not int or not 0<=n<=10**9 for n in decisions)
                or sum(decisions)!=row["boundaries"]["quantity._readback_key"][0]
                or row["boundaries"]["quantity.node_launch"][0]==0
                or row["boundaries"]["host.task_detail"][0]==0
                or row["boundaries"]["core._verify_state_chain"][0]==0):return False
        schemas=row["schema_observations"]
        if set(schemas)!=set(P["schemaLabels"]):return False
        for name,c in schemas.items():
            if (not isinstance(c,list) or len(c)!=8
                    or any(type(n) is not int or not 0<=n<=10**15 for n in c)
                    or c[1]>c[0] or c[3]>c[2] or c[3]>c[1]
                    or c[2]+c[4]+c[5]!=c[0] or c[5]>c[1] or c[7]>c[6]
                    or (name!="typed-ref.schema.json" and c[4]!=0)):return False
        if (sum(c[0] for c in schemas.values())!=row["boundaries"]["core.validate"][0]
                or sum(c[1] for c in schemas.values())!=row["boundaries"]["core.validate"][1]
                or schemas["typed-ref.schema.json"][2]==0
                or schemas["typed-ref.schema.json"][4]==0):return False
        names=sorted(f.name for f in (q.src/"schemas").glob("*.schema.json") if f.is_file())
        if not 14<=len(names)<=P["maxSchemaInventory"] or len(names)!=len(set(names)):return False
        labels={name:hashlib.sha256(name.encode("utf-8")).hexdigest() for name in names}
        details=row["schema_detail"]; paths=row["projection_paths"]
        if row["schema_inventory_size"]!=len(labels) or set(details)!=set(labels.values())|{"unknown"}:return False
        if set(paths)!={origin+":"+scope for origin in P["attributionScopes"] for scope in ("memo","no_memo")}:return False
        def valid_counters(c):
            return (isinstance(c,list) and len(c)==8
                    and all(type(n) is int and 0<=n<=10**15 for n in c)
                    and c[1]<=c[0] and c[3]<=c[2] and c[3]<=c[1]
                    and c[2]+c[4]+c[5]==c[0] and c[5]<=c[1] and c[7]<=c[6])
        if any(not valid_counters(c) for c in [*details.values(),*paths.values()]):return False
        def total(rows):return [sum(c[i] for c in rows) for i in range(8)]
        if total(list(details.values()))!=total(list(schemas.values())):return False
        if total(list(paths.values()))!=schemas["context-projection.schema.json"]:return False
        for name in P["schemaLabels"]:
            if name=="other":
                remainder=[details[label] for n,label in labels.items() if n not in P["schemaLabels"]]
                remainder.append(details["unknown"])
                if total(remainder)!=schemas["other"]:return False
            elif details[labels[name]]!=schemas[name]:return False
    except (OSError,ValueError,TypeError,KeyError):return False
    status("SCHEMA_INVENTORY_SIZE",len(labels))
    for label,c in sorted(details.items()):
        if c[0]:status("SCHEMA_DETAIL",label+":"+":".join(map(str,c)))
    for label,c in sorted(paths.items()):
        status("PROJECTION_PATH",label+":"+":".join(map(str,c)))
    status("SCHEMA_ATTRIBUTION_RECONCILIATION","PASS")
    for name in P["schemaLabels"]:
        status("SCHEMA_COUNTS",name+":"+":".join(map(str,schemas[name])))
    status("SCHEMA_TOTAL_ACTUAL_VALIDATOR_CALLS",sum(c[2] for c in schemas.values()))
    status("SCHEMA_TYPED_REF_MEMO_HITS",schemas["typed-ref.schema.json"][4])
    status("SCHEMA_COUNT_RECONCILIATION","PASS")
    for name in P["boundaryLabels"]:
        status("BOUNDARY_COUNTS",name+":"+":".join(map(str,row["boundaries"][name])))
    status("BOUNDARY_PACKET_CACHE_DECISIONS",":".join(map(str,decisions)))
    status("BOUNDARY_SUMMARY_SHA256",hashlib.sha256(raw).hexdigest())
    return True

def run(root,token):
    qa_root=root/"source-side";qa_root.mkdir()
    qb_root=root/"integrated-side";qb_root.mkdir()
    qa=Qualification(qa_root);qb=Qualification(qb_root)
    if not qa.checkout(token,P["source"],P["sourceTree"],status_prefix="BASELINE_"):return False
    if not qb.checkout(token,P["integrated"],P["integratedTree"],status_prefix="HARDENED_"):return False
    for q,label,product,tree in (
            (qa,"BASELINE",P["sourceProduct"],P["sourceProductTree"]),
            (qb,"HARDENED",P["product"],P["productTree"])):
        ok=compare_product(q,token,product,tree)
        status(label+"_PRODUCT_PARENT_ONLY_TEST_CHANGE","PASS" if ok else "FAIL")
        if not ok:return False
    pair_ok=check_pair(qa,qb)
    status("HARDENED_EXACT_TWO_PATH_DELTA","PASS" if pair_ok else "FAIL")
    if not pair_ok:return False
    t4=checkout_t4(qa,token);token=""
    if t4 is None:return False
    for name,count in (("research-synthesis.test.mjs",75),("research-readiness.test.mjs",149)):
        code,out=qa.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/name)],timeout=120,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",out))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    if not check(qa,t4,"BASELINE") or not check(qb,t4,"HARDENED"):return False
    # A single shared environment. Preserve original test and runtime bytes.
    py=qb.venv("pairedqa",["requirements-ci.txt"])
    if py is None:return False
    diagnostic=trial(qb,py,"HARDENED")
    final_pair=check_pair(qa,qb) and tracked(qa) and tracked(qb)
    status("BOUNDARY_FINAL_EXACT_TREE","PASS" if final_pair else "FAIL")
    status("BOUNDARY_ORIGINAL_PERFORMANCE_GATE","FAIL_RECORDED_49110981534")
    return diagnostic and final_pair

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","");root=None;good=False
    try:
        if not admit():status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(root,token)
    except Exception:
        status("T4_FULL_PAIRED_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    status("T4_HARDENED_SCHEMA_COST_DIAGNOSTIC","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
