"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"8e5fa8dc03b83863d66e0307976334c79a216abf\",\"agentTree\":\"f77f5530ed98b2ca380eff913c49aba70b9d71c4\",\"product\":\"8e5fa8dc03b83863d66e0307976334c79a216abf\",\"productTree\":\"f77f5530ed98b2ca380eff913c49aba70b9d71c4\",\"integrated\":\"a03f3dcc009eeb31e54d396873e0f5f68c8dbca5\",\"integratedTree\":\"3ab4e9b4572ccfea6cd2a70f3c71444179c75086\",\"t4\":\"e1af2d98109fee97d454e8f6bdc6e41b718b0337\",\"t4Tree\":\"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f\",\"benchmarkBlob\":\"d7e1215fc9fb322aa04977d191adae0013c575fa\",\"priorFullPaired\":49001244304,\"priorUI\":49003934547,\"scope\":\"T4_DURABLE_SUBMISSION_LOCAL_REUSE_REGRESSION_THEN_EXACT_PERFORMANCE\",\"installed_accepted\":false}")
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
def compare_product(q,token):
    # Exact product-parent admission; never rewrite its regression test.
    auth=dict(q.env)
    auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0":"Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
    code,_=q.run("FETCH_PRODUCT_PARENT",["git","fetch","--no-tags","--depth","1",
        "https://github.com/Faust-S/iwxa-personal-agent.git",P["product"]],env=auth,timeout=300,report=False)
    del auth
    if code:return False
    c1,b1=q.run("PRODUCT_TREE",["git","rev-parse",P["product"]+"^{tree}"],report=False)
    c2,b2=q.run("PRODUCT_PARENT",["git","cat-file","-p","HEAD"],report=False)
    c3,b3=q.run("PRODUCT_DIFF",["git","diff","--name-status",P["product"],"HEAD"],report=False)
    return c1==c2==c3==0 and b1.strip()==P["productTree"] and ("parent "+P["product"]) in b2.splitlines() and b3.strip()=="M\t"+BLOB_PATH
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
    q=Qualification(root)
    if not q.checkout(token,P["integrated"],P["integratedTree"],status_prefix="OPTIMIZED_"):return False
    if not compare_product(q,token):
        status("OPTIMIZED_PRODUCT_PARENT_ONLY_TEST_CHANGE","FAIL");return False
    status("OPTIMIZED_PRODUCT_PARENT_ONLY_TEST_CHANGE","PASS")
    t4=checkout_t4(q,token);token=""
    if t4 is None:return False
    for name,count in (("research-synthesis.test.mjs",75),("research-readiness.test.mjs",149)):
        code,out=q.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/name)],timeout=120,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",out))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    if not check(q,t4,"OPTIMIZED"):return False
    py=q.venv("t4performance",["requirements-ci.txt"])
    if py is None:return False
    result=trial(q,py,"OPTIMIZED")
    status("T4_COMPARATIVE_PERFORMANCE_GATE","PASS" if result[0] and result[1] else "FAIL")
    return result[0] and result[1]
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","");root=None;good=False
    try:
        if not admit():status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(root,token)
    except Exception:
        status("T4_OPTIMIZED_PERFORMANCE_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    status("T4_OPTIMIZED_FULL_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
