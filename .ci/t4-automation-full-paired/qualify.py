"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P={"source":"50e402e74fd773de052c182fa78a0425d5b368cd","sourceTree":"e6a48351b3fb118e0f33c12bef3091db213e1774","sourceProduct":"9a2b169cfde1bf567a4578e5da339835ab39f80d","sourceProductTree":"ff5b4685fd3b555d14965823ad6c87ec64aa5171","integrated":"fbd5f8b422ae842fb7d0253e7b5a7c85fedbe7fa","integratedTree":"2bf5e0e6a1b18584ec6222a145f84a2706e4c339","product":"480dd59f535f0be5a4c04b49624e84d6c037ffb7","productTree":"148de7789a442a39b6f99c9257e6daa41f222f6b","t4":"e1af2d98109fee97d454e8f6bdc6e41b718b0337","t4Tree":"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f","benchmarkBlob":"d7e1215fc9fb322aa04977d191adae0013c575fa","previousFullRun":49018738913,"ownerIntegrityRun":49109049308,"scope":"T4_AUTOMATION_FULL_SAME_RUNNER_UNCHANGED_17_24_58_AND_1800_GATE","installed_accepted":False,"failedHardenedFullRun":49110981534,"projectionShortPairRun":49131065642,"projectionFullFailedRun":49140360819,"automationDiagnosticRun":49155215997,"automationShortPairRun":49159439929}
REQUEST=".github/ci-requests/t4-automation-full-paired.json"
PREFIX="refs/heads/ci/once/t4-automation-full-paired/"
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
    "runtime/daily_driver_engine.py":("6086463de0b4bc6c13c25a1dcd2c34ba79e41aaa","de87b53241048b1e699ce5ebe0e667b1e4495dd9"),
    "runtime/durable_automation.py":("cf9d1165aecba4d2a03bc357dd2f4756d8d7d02a","a3772f60ef0826e5293ea7aa60b667e92c419933"),
    "tests/test_t4_automation_task_readback.py":(None,"35a55854816607ac1f39a71828579270dad7a3b7"),
}
SHARED={
    "requirements-ci.txt":"02fb6d155c55fac9433ab00f074a2307dc393b58",
    "schemas/causal-binding.schema.json":"d1bd1c808b9e20e0ad9462982e195d9ca6330fa6",
    "schemas/typed-ref.schema.json":"cc2f4b34dc73081496b988769b81010c4eadea5b",
    "schemas/context-projection.schema.json":"a604fb557ed77f6da324d65cbfbebd4b5e2a0107",
    "schemas/automation-job.schema.json":"e47c3e430cd9ee448ba44e2e32b54b0dbef61e35",
    "runtime/personal_agent.py":"d834a1ddd2e16005120ebecf60eae0235837ed10",
    "tests/test_t4_latest_projection_schema_readback.py":"9cb0d59a9861210f3e9c55ebd5eba644f26b916f",
    "tools/t3_one_core_payload.py":"3528cdea62b6d07dabf34146e22bfd6c4de17676",
    "tests/test_agent0613_native_owner_exact_bytes.py":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd",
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
    if a is None or b is None or len(a)!=4074 or len(b)!=4075:return False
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
        "runtime/t4_gap_task.py","runtime/t4_research_task.py","runtime/daily_driver_engine.py","runtime/durable_automation.py",
        "cells/interaction_surface.py","runtime/t4_quantities_tool.py",BLOB_PATH,
        "tests/test_t4_research_catalog.py","tests/test_t4_readback_packets.py","tests/test_t4_verified_prefix.py"],timeout=120)[0]==0
    js=all(q.run(label+"_NODE_SYNTAX_"+str(i),["node","--check",path],timeout=60)[0]==0 for i,path in enumerate((
        "runtime/t4_combined_worker.mjs","runtime/t4_quantity_entry.mjs","runtime/t4_synthesis_worker.mjs",
        "runtime/t4-original/research-synthesis.mjs","runtime/t4-original/research-readiness.mjs",
        "runtime/t4-original/research-next-actions.mjs","runtime/t4-original/research-synthesis-references.mjs",
        "runtime/t4-original/research-lineage-readiness.mjs")))
    return syntax and js
def trial(q,py,label):
    key=label+"_T4_EXTENDED_CORE"
    status(label+"_FUNCTIONAL_BUDGET_SECONDS",3300)
    status(label+"_MANDATORY_LIMIT_SECONDS",1800)
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    start=time.monotonic()
    executed=q.pytest(key,py,[SELECTOR,"-s"],timeout=3300)
    elapsed=time.monotonic()-start
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    status(label+"_ELAPSED_SECONDS",round(elapsed,3))
    status(label+"_CHILD_CPU_SECONDS",round(after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,3))
    try:
        cases=list(ET.parse(q.logs/(key+".xml")).iter("testcase"))
        exact=len(cases)==1 and not any(cases[0].find(k) is not None for k in ("failure","error","skipped"))
    except (OSError,ET.ParseError):exact=False
    log=q.logs/(key+".log")
    data=log.read_text(encoding="utf-8",errors="replace") if log.is_file() else ""
    kinds="SOURCE|BATCH|CATALOG|PREVIEW|ASSESSMENT|COLD_CATALOG|COLD_PREVIEW|COLD_ASSESSMENT|COLD_PYTHON_RSS_KIB|COLD_CHILD_RSS_KIB|COLD"
    observed=[(kind,int(n),int(ms)) for kind,n,ms in re.findall(
        r"(?m)^T4_EXTENDED_WITNESS ("+kinds+r") ([0-9]{1,2}) ([0-9]{1,10})\s*$",data)]
    witnesses=sorted((kind,n) for kind,n,_ in observed)==sorted(WANTED)
    for kind,n,ms in observed:status(label+"_T4_EXTENDED_"+kind+"_"+str(n),ms)
    good=bool(executed and exact and witnesses and exact_file(q,BLOB_PATH,P["benchmarkBlob"]) and tracked(q))
    status(label+"_WITNESSES_COMPLETE","PASS" if witnesses else "FAIL")
    status(label+"_FUNCTIONAL_HISTORY","PASS" if good else "FAIL")
    gate=good and elapsed<=1800
    status(label+"_PERFORMANCE_GATE","PASS" if gate else "FAIL")
    return good,gate,elapsed
def run(root,token):
    qa_root=root/"source-side";qa_root.mkdir()
    qb_root=root/"integrated-side";qb_root.mkdir()
    qa=Qualification(qa_root);qb=Qualification(qb_root)
    if not qa.checkout(token,P["source"],P["sourceTree"],status_prefix="BASELINE_"):return False
    if not qb.checkout(token,P["integrated"],P["integratedTree"],status_prefix="AUTOMATION_"):return False
    for q,label,product,tree in (
            (qa,"BASELINE",P["sourceProduct"],P["sourceProductTree"]),
            (qb,"CANDIDATE",P["product"],P["productTree"])):
        ok=compare_product(q,token,product,tree)
        status(label+"_PRODUCT_PARENT_ONLY_TEST_CHANGE","PASS" if ok else "FAIL")
        if not ok:return False
    pair_ok=check_pair(qa,qb)
    status("AUTOMATION_EXACT_THREE_PATH_DELTA","PASS" if pair_ok else "FAIL")
    if not pair_ok:return False
    t4=checkout_t4(qa,token);token=""
    if t4 is None:return False
    for name,count in (("research-synthesis.test.mjs",75),("research-readiness.test.mjs",149)):
        code,out=qa.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/name)],timeout=120,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",out))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    if not check(qa,t4,"BASELINE") or not check(qb,t4,"CANDIDATE"):return False
    # A single shared environment. Preserve original test and runtime bytes.
    py=qb.venv("pairedqa",["requirements-ci.txt"])
    if py is None:return False
    baseline=trial(qa,py,"BASELINE")
    integrated=trial(qb,py,"CANDIDATE")
    final_pair=check_pair(qa,qb) and tracked(qa) and tracked(qb)
    status("AUTOMATION_FINAL_EXACT_TREE","PASS" if final_pair else "FAIL")
    paired=baseline[0] and integrated[0] and final_pair
    status("T4_FULL_PAIRED_FUNCTIONAL","PASS" if paired else "FAIL")
    if paired and baseline[2]>0:
        status("T4_FULL_PAIRED_DELTA_SECONDS",round(integrated[2]-baseline[2],3))
        status("T4_FULL_PAIRED_DELTA_PERCENT",round((integrated[2]/baseline[2]-1)*100,3))
    status("T4_AUTOMATION_ABSOLUTE_PERFORMANCE_GATE","PASS" if paired and integrated[1] else "FAIL")
    status("T4_COMPARATIVE_PERFORMANCE_GATE","PASS" if paired and integrated[1] else "FAIL")
    return paired and integrated[1]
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
    status("T4_AUTOMATION_FULL_PAIRED_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
