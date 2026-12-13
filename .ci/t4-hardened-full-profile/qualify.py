"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"source\":\"d984d28621d80db640de2b7d2bd443b7b7b66549\",\"sourceTree\":\"4a282d20c7265810e5fede4763e729668fe37d26\",\"sourceProduct\":\"2db78881362d6a71a1eb94b4a7293f08661387c2\",\"sourceProductTree\":\"756e5d4d01da23497cada7d627a9946d1b29af15\",\"integrated\":\"5966f973f44a8d4eee63c8226555c8f2cab2a352\",\"integratedTree\":\"4778e9289d06cce5194c40e1d3db0af6411debd2\",\"product\":\"84aa9823a624cc7fd42eec0bae289d1516c3f344\",\"productTree\":\"3aca1fe0f57eda4fa593aa83ffca0b56113f190d\",\"t4\":\"e1af2d98109fee97d454e8f6bdc6e41b718b0337\",\"t4Tree\":\"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f\",\"benchmarkBlob\":\"d7e1215fc9fb322aa04977d191adae0013c575fa\",\"previousFullRun\":49018738913,\"ownerIntegrityRun\":49109049308,\"scope\":\"T4_HARDENED_FULL_ORIGINAL_ROUTE_CPU_SAMPLING_DIAGNOSTIC_ONLY\",\"installed_accepted\":false,\"failedPerformanceRun\":49110981534,\"originalFunctionalRun\":49112238575,\"sourcePackageRun\":49113269450,\"profileIntervalCpuMs\":25,\"profileTimeoutSeconds\":3300,\"performanceQualification\":false}")
REQUEST=".github/ci-requests/t4-hardened-full-profile.json"
PREFIX="refs/heads/ci/once/t4-hardened-full-profile/"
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
SELECTOR=BLOB_PATH+"::test_extended_core_research_history_restart"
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
    # Diagnostic only: the unchanged historical pytest selector is run with
    # a bounded Python CPU sampler. Its wall time is not an admission result.
    key="PROFILE_T4_EXTENDED_CORE"
    report=q.logs/(key+".xml")
    summary=q.root/"profile-summary.json"
    driver=Path(__file__).resolve().with_name("profile_driver.py")
    env=dict(q.env)
    env.pop("IWXA_MODELING_NATIVE_REQUIRED",None)
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    start=time.monotonic()
    rc,data=q.run(key,[py,"-B",driver,q.src,summary,"-q","--tb=short",SELECTOR,"-s",
                       "-o","junit_family=xunit1","--junitxml="+str(report)],
                  env=env,timeout=P["profileTimeoutSeconds"],report=False)
    elapsed=time.monotonic()-start
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    status("PROFILE_ELAPSED_SECONDS",round(elapsed,3))
    status("PROFILE_CHILD_CPU_SECONDS",round(after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,3))
    status("PROFILE_TIMING_QUALIFICATION","NOT_APPLICABLE")
    try:
        cases=list(ET.parse(report).iter("testcase"))
        exact=len(cases)==1 and not any(cases[0].find(k) is not None for k in ("failure","error","skipped"))
    except (OSError,ET.ParseError):exact=False
    kinds="SOURCE|BATCH|CATALOG|PREVIEW|ASSESSMENT|COLD_CATALOG|COLD_PREVIEW|COLD_ASSESSMENT|COLD_PYTHON_RSS_KIB|COLD_CHILD_RSS_KIB|COLD"
    observed=[(kind,int(n),int(ms)) for kind,n,ms in re.findall(
        r"(?m)^T4_EXTENDED_WITNESS ("+kinds+r") ([0-9]{1,2}) ([0-9]{1,10})\s*$",data)]
    witnesses=sorted((kind,n) for kind,n,_ in observed)==sorted(WANTED)
    for kind,n,ms in observed:status("PROFILE_T4_EXTENDED_"+kind+"_"+str(n),ms)
    good=rc==0 and exact and witnesses and exact_file(q,BLOB_PATH,P["benchmarkBlob"]) and tracked(q)
    status("PROFILE_WITNESSES_COMPLETE","PASS" if witnesses else "FAIL")
    status("PROFILE_FUNCTIONAL_HISTORY","PASS" if good else "FAIL")
    if not good:return False
    try:
        raw=summary.read_bytes()
        if len(raw)>262144:return False
        record=json.loads(raw)
        samples=record["samples"]
        if (record["schema"]!="IWXA_T4_PYTHON_CPU_SAMPLE_V1" or record["interval_cpu_ms"]!=25
                or record["pytest_exit"]!=0 or type(samples) is not int or not 0<samples<=1000000):
            return False
        paths={hashlib.sha256(p.encode()).hexdigest() for p in tree_entries(q)
               if p.endswith(".py")}
        totals=record["module_counts"]
        hot=record["hotspots"]
        if not isinstance(totals,list) or not isinstance(hot,list) or len(totals)>100 or len(hot)>80:return False
        def valid(row,cols):
            return (isinstance(row,list) and len(row)==cols and row[0] in paths
                    and all(type(n) is int and 0<=n<=samples for n in row[1:]))
        if not all(valid(row,3) for row in totals):return False
        if not all(isinstance(row,list) and len(row)==4 and row[0] in paths
                   and type(row[1]) is int and 1<=row[1]<=1000000
                   and all(type(n) is int and 0<=n<=samples for n in row[2:]) for row in hot):return False
        if any(row[1]>row[2] for row in totals) or any(row[2]>row[3] for row in hot):return False
        if type(record["outside_source_leaf"]) is not int or not 0<=record["outside_source_leaf"]<=samples:return False
        cpu=record["python_process_cpu_ms"]
        if type(cpu) is not int or cpu<=0 or cpu>10000000:return False
    except (OSError,ValueError,TypeError,KeyError):return False
    status("PROFILE_SAMPLES",samples)
    status("PROFILE_PYTHON_PROCESS_CPU_MS",cpu)
    status("PROFILE_OUTSIDE_SOURCE_LEAF",record["outside_source_leaf"])
    for row in totals:status("PROFILE_MODULE",":".join(map(str,row)))
    for row in hot:status("PROFILE_HOTSPOT",":".join(map(str,row)))
    status("PROFILE_SUMMARY_SHA256",hashlib.sha256(raw).hexdigest())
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
    status("PROFILE_HOST_LOGICAL_CPUS",os.cpu_count() or 0)
    status("PROFILE_HOST_AFFINITY_CPUS",len(os.sched_getaffinity(0)))
    quota=Path("/sys/fs/cgroup/cpu.max")
    if quota.is_file():
        value=quota.read_text(encoding="ascii").strip()
        if re.fullmatch(r"(max|[0-9]{1,12}) [0-9]{1,12}",value):
            status("PROFILE_HOST_CPU_MAX",value)
    # Fixed CPU calibration is auxiliary evidence only; it cannot scale the
    # mandatory 1800-second performance gate or invalidate a prior failure.
    def calibration():
        state=b"iwxa-t4-profile-calibration"
        started=time.monotonic()
        for _ in range(1000000):
            state=hashlib.sha256(state).digest()
        return round((time.monotonic()-started)*1000)
    status("PROFILE_CALIBRATION_BEFORE_MS",calibration())
    diagnostic=trial(qb,py,"HARDENED")
    status("PROFILE_CALIBRATION_AFTER_MS",calibration())
    final_pair=check_pair(qa,qb) and tracked(qa) and tracked(qb)
    status("PROFILE_FINAL_EXACT_TREE","PASS" if final_pair else "FAIL")
    status("PROFILE_ORIGINAL_PERFORMANCE_GATE","FAIL_RECORDED_49110981534")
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
    status("T4_HARDENED_FULL_PROFILE_DIAGNOSTIC","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
