"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"source\":\"dd9aeb268ead5562fb547f6c9e704d08d31201f2\",\"sourceTree\":\"373150ae10a0a4414e3fe7324697b5562b97ea00\",\"integrated\":\"79d8ddb56d53f4b45562f71a84ab00a432fb81ef\",\"integratedTree\":\"d1ca4c91d528835986687108a92c9e8c0a59144f\",\"benchmarkBlob\":\"d7e1215fc9fb322aa04977d191adae0013c575fa\",\"priorPass\":48949250864,\"priorFail\":48994128073,\"scope\":\"T4_SAME_RUNNER_ABBA_NINE_SOURCE_TWO_SYNTHESIS_DIAGNOSTIC_ONLY\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-agent-paired-diagnostic.json"
PREFIX="refs/heads/ci/once/t4-agent-paired-diagnostic/"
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

import hashlib,time,xml.etree.ElementTree as ET

# Diagnostic copy only. Original benchmark stays byte-for-byte untouched.
def exact_replace(text,old,new):
    if text.count(old)!=1:raise RuntimeError("DIAGNOSTIC_ANCHOR")
    return text.replace(old,new)

def diagnostic_copy(q):
    original=q.src/"tests/test_t4_quantities_tool.py"
    raw=original.read_bytes()
    if hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=P["benchmarkBlob"]:
        raise RuntimeError("BENCHMARK_BLOB")
    text=raw.decode("utf-8")
    text=exact_replace(text,
        '    _exercise_original_research(tmp_path,monkeypatch,False,extended=True)\n',
        '''    import functools, resource, subprocess, time
    counts={}
    def count(owner,name,label):
        fn=getattr(owner,name)
        counts[label]=0
        @functools.wraps(fn)
        def wrapped(*args,**kwargs):
            counts[label]+=1
            return fn(*args,**kwargs)
        for attr in ("cache_clear","cache_info","cache_parameters"):
            if hasattr(fn,attr):setattr(wrapped,attr,getattr(fn,attr))
        monkeypatch.setattr(owner,name,wrapped)
    count(core,"validate","VALIDATE")
    count(core,"_validator","FULL_VALIDATOR")
    count(core,"_read_schema_record","READ_RECORD")
    count(DailyDriverEngine,"task_detail","TASK_DETAIL")
    count(tool,"_invoke_packet","PACKET")
    run=subprocess.run
    counts["NODE_RUN"]=0
    @functools.wraps(run)
    def counted_run(*args,**kwargs):
        argv=args[0] if args else kwargs.get("args")
        if isinstance(argv,(tuple,list)) and any(str(x).endswith("t4_quantity_entry.mjs") for x in argv):
            counts["NODE_RUN"]+=1
        return run(*args,**kwargs)
    monkeypatch.setattr(subprocess,"run",counted_run)
    start=time.perf_counter();cpu=time.process_time()
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    _exercise_original_research(tmp_path,monkeypatch,False,extended=True)
    end_children=resource.getrusage(resource.RUSAGE_CHILDREN)
    values={**counts,"WALL_MS":round((time.perf_counter()-start)*1000),
        "PYTHON_CPU_MS":round((time.process_time()-cpu)*1000),
        "CHILD_CPU_MS":round(1000*((end_children.ru_utime+end_children.ru_stime)-(children.ru_utime+children.ru_stime)))}
    for key,value in sorted(values.items()):
        print("T4_PAIRED_METRIC "+key+" "+str(value),flush=True)
''')
    text=exact_replace(text,'for round_number in range(3,17):','for round_number in range(3,9):')
    text=exact_replace(text,'if len(originals) not in (9,13,17):','if len(originals)!=9:')
    text=exact_replace(text,'for item in items[:8]:','for item in items[:2]:')
    text=exact_replace(text,
        '        assert len(originals)==17 and len(plans)==16 and len(summaries)==24\n',
        '''        assert len(originals)==9 and len(plans)==8 and len(summaries)==2
        assert len({d["task_id"] for d in [*originals,*plans,*summaries]})==19
        assert len(discovery_calls)==8 and len(set(discovery_calls))==8
        assert len(invocation)==18
        scope={"task_id":originals[-1]["task_id"],"expected_result_digest":originals[-1]["accepted_artifact_digest"],
               "workspace_id":"personal"}
        def forbidden(*args,**kwargs):
            raise AssertionError("diagnostic readback must not acquire or invoke")
        reopened=DailyDriverEngine(config)
        monkeypatch.setattr(reopened.model_invocation,"invoke",forbidden)
        monkeypatch.setattr(fs,"json_request",forbidden)
        monkeypatch.setattr(Port,"invoke",forbidden)
        begin=time.perf_counter()
        catalog=reopened.t4_readiness_catalog(**scope)
        assert not catalog["has_more"] and catalog["anchor_kind"]=="SOURCE_RESULT"
        assert {b["task_id"] for b in catalog["batches"]}=={b["task_id"] for b in batch_refs}
        witness("CATALOG",2,begin)
        begin=time.perf_counter()
        preview=reopened.t4_readiness_preview(**{**scope,"batches":batch_refs})
        assert [v["task_id"] for v in preview["source_results"]]==[d["task_id"] for d in originals]
        assert preview["preview"]["researchSufficiency"]=="NOT_ESTABLISHED"
        assert not preview["model_invoked"] and not preview["network_performed"]
        witness("PREVIEW",2,begin)
        begin=time.perf_counter()
        assert all(core.digest_obj(reopened.task_detail(d["task_id"]))==core.digest_obj(d)
                   for d in [*originals,*plans,*summaries])
        witness("REOPEN",19,begin)
        return
''')
    path=q.src/"tests/test_t4_paired_diagnostic.py"
    if path.exists():raise RuntimeError("DIAGNOSTIC_PATH")
    path.write_text(text,encoding="utf-8")
    return path,hashlib.sha256(text.encode("utf-8")).hexdigest()

METRICS={"VALIDATE","FULL_VALIDATOR","READ_RECORD","TASK_DETAIL","PACKET","NODE_RUN","WALL_MS","PYTHON_CPU_MS","CHILD_CPU_MS"}
WITNESSES={("SOURCE",n) for n in range(3,10)}|{("BATCH",1),("BATCH",2),("CATALOG",2),("PREVIEW",2),("REOPEN",19)}
def trial(q,py,label,index):
    report=q.logs/(label+str(index)+".xml")
    code,data=q.run(label+str(index),[py,"-m","pytest","-q","-s","--tb=short",
        "tests/test_t4_paired_diagnostic.py::test_extended_core_research_history_restart",
        "--basetemp="+str(q.root/("trial-"+str(index))),"--junitxml="+str(report)],timeout=750,report=False)
    try:
        cases=list(ET.parse(report).iter("testcase"))
        good=code==0 and len(cases)==1 and not any(cases[0].find(x) is not None for x in ("failure","error","skipped"))
    except (OSError,ET.ParseError):good=False
    metrics=re.findall(r"(?m)^T4_PAIRED_METRIC ([A-Z_]+) ([0-9]{1,12})\s*$",data)
    witnesses=re.findall(r"(?m)^T4_EXTENDED_WITNESS ([A-Z_]+) ([0-9]{1,3}) ([0-9]{1,12})\s*$",data)
    good=good and len(metrics)==len(METRICS) and {k for k,v in metrics}==METRICS
    good=good and len(witnesses)==len(WITNESSES) and {(k,int(n)) for k,n,v in witnesses}==WITNESSES
    if good:
        for k,v in metrics:status("T4_PAIR_"+str(index)+"_"+label+"_"+k,int(v))
        for k,n,v in witnesses:status("T4_PAIR_"+str(index)+"_"+label+"_"+k+"_"+n,int(v))
    status("T4_PAIR_"+str(index)+"_"+label,"PASS" if good else "TIMEOUT" if code==-2 else "FAIL")
    return good

def run(root,token):
    qa_root=root/"source-side";qa_root.mkdir()
    qb_root=root/"integrated-side";qb_root.mkdir()
    qa=Qualification(qa_root);qb=Qualification(qb_root)
    if not qa.checkout(token,P["source"],P["sourceTree"],status_prefix="SOURCE_"):return False
    if not qb.checkout(token,P["integrated"],P["integratedTree"],status_prefix="INTEGRATED_"):return False
    # One common dependency environment and one runner. No product dependency changes.
    py=qb.venv("pairedqa",["requirements-ci.txt"])
    if py is None:return False
    copies=[]
    try:
        for q in (qa,qb):copies.append(diagnostic_copy(q))
        if copies[0][1]!=copies[1][1]:return False
        status("T4_PAIRED_IDENTICAL_DIAGNOSTIC","PASS")
        good=True
        for i,(q,label) in enumerate(((qa,"SOURCE"),(qb,"INTEGRATED"),(qb,"INTEGRATED"),(qa,"SOURCE")),1):
            good=trial(q,py,label,i) and good
            if not good:break
        return good
    finally:
        for path,_ in copies:path.unlink(missing_ok=True)

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","");root=None;good=False
    try:
        if not admit():status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(root,token)
    except Exception:
        status("T4_PAIRED_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_PAIRED_DIAGNOSTIC","PASS" if good else "FAIL")
    status("T4_COMPARATIVE_PERFORMANCE_GATE","NOT_EVALUATED")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
