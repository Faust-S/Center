"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"source\":\"de9dd7e51ebb5952a8c0d5a5c5e6e17304e28429\",\"sourceTree\":\"6bed36c524fd6801dfb298cb6d68a74d5d595b8f\",\"integrated\":\"a03f3dcc009eeb31e54d396873e0f5f68c8dbca5\",\"integratedTree\":\"3ab4e9b4572ccfea6cd2a70f3c71444179c75086\",\"benchmarkBlob\":\"d7e1215fc9fb322aa04977d191adae0013c575fa\",\"priorPairedFail\":49001244304,\"priorOptimizedFail\":49008625657,\"scope\":\"T4_SAME_RUNNER_AB_17_SOURCE_6_SYNTHESIS_SUBMISSION_REUSE_DIAGNOSTIC_ONLY\",\"installed_accepted\":false}")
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
    from contextvars import ContextVar
    preparing=ContextVar("diagnostic_prepare",default=False)
    timing={"PACKET_PREPARE_MS":0.0,"NODE_PREPARE_MS":0.0,"NODE_MS":0.0}
    counts.update(PACKET=0,PACKET_PREPARE=0,NODE_RUN=0,NODE_PREPARE_RUN=0)
    packet=tool._invoke_packet
    @functools.wraps(packet)
    def counted_packet(package_root,node,request,expected_keys):
        counts["PACKET"]+=1
        active=request.get("mode") in tool._READBACK_MODES
        token=preparing.set(active)
        begin=time.perf_counter()
        if active:counts["PACKET_PREPARE"]+=1
        try:return packet(package_root,node,request,expected_keys)
        finally:
            if active:timing["PACKET_PREPARE_MS"]+=1000*(time.perf_counter()-begin)
            preparing.reset(token)
    monkeypatch.setattr(tool,"_invoke_packet",counted_packet)
    run=subprocess.run
    @functools.wraps(run)
    def counted_run(*args,**kwargs):
        argv=args[0] if args else kwargs.get("args")
        if not (isinstance(argv,(tuple,list)) and any(str(x).endswith("t4_quantity_entry.mjs") for x in argv)):
            return run(*args,**kwargs)
        counts["NODE_RUN"]+=1
        active=preparing.get()
        if active:counts["NODE_PREPARE_RUN"]+=1
        begin=time.perf_counter()
        try:return run(*args,**kwargs)
        finally:
            ms=1000*(time.perf_counter()-begin)
            timing["NODE_MS"]+=ms
            if active:timing["NODE_PREPARE_MS"]+=ms
    monkeypatch.setattr(subprocess,"run",counted_run)
    start=time.perf_counter();cpu=time.process_time()
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    _exercise_original_research(tmp_path,monkeypatch,False,extended=True)
    end_children=resource.getrusage(resource.RUSAGE_CHILDREN)
    values={**counts,**{k:round(v) for k,v in timing.items()},"WALL_MS":round((time.perf_counter()-start)*1000),
        "PYTHON_CPU_MS":round((time.process_time()-cpu)*1000),
        "CHILD_CPU_MS":round(1000*((end_children.ru_utime+end_children.ru_stime)-(children.ru_utime+children.ru_stime)))}
    for key,value in sorted(values.items()):
        print("T4_PAIRED_METRIC "+key+" "+str(value),flush=True)
''')
    text=exact_replace(text,'for item in items[:8]:','for item in items[:2]:')
    text=exact_replace(text,
        '        assert len(originals)==17 and len(plans)==16 and len(summaries)==24\n',
        '''        assert len(originals)==17 and len(plans)==16 and len(summaries)==6
        assert len({d["task_id"] for d in [*originals,*plans,*summaries]})==39
        assert len(discovery_calls)==16 and len(set(discovery_calls))==16
        assert len(invocation)==38
        assert len(historical)==4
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
        assert {b["task_id"] for b in catalog["batches"] if b["historical"]}==set(historical)
        witness("CATALOG",6,begin)
        begin=time.perf_counter()
        preview=reopened.t4_readiness_preview(**{**scope,"batches":batch_refs})
        assert [v["task_id"] for v in preview["source_results"]]==[d["task_id"] for d in originals]
        assert preview["preview"]["researchSufficiency"]=="NOT_ESTABLISHED"
        assert not preview["model_invoked"] and not preview["network_performed"]
        assert preview["lineage"]["inheritedBatches"]==historical
        assert not preview["gap_choices"]
        witness("PREVIEW",6,begin)
        begin=time.perf_counter()
        assert all(core.digest_obj(reopened.task_detail(d["task_id"]))==core.digest_obj(d)
                   for d in [*originals,*plans,*summaries])
        witness("REOPEN",39,begin)
        return
''')
    path=q.src/"tests/test_t4_paired_diagnostic.py"
    if path.exists():raise RuntimeError("DIAGNOSTIC_PATH")
    path.write_text(text,encoding="utf-8")
    return path,hashlib.sha256(text.encode("utf-8")).hexdigest()

METRICS={"VALIDATE","FULL_VALIDATOR","READ_RECORD","TASK_DETAIL","PACKET","NODE_RUN","WALL_MS","PYTHON_CPU_MS","CHILD_CPU_MS","PACKET_PREPARE","NODE_PREPARE_RUN","PACKET_PREPARE_MS","NODE_PREPARE_MS","NODE_MS"}
WITNESSES={("SOURCE",n) for n in range(3,18)}|{("BATCH",n) for n in range(1,7)}|{("CATALOG",6),("PREVIEW",6),("REOPEN",39)}
def trial(q,py,label,index):
    report=q.logs/(label+str(index)+".xml")
    code,data=q.run(label+str(index),[py,"-m","pytest","-q","-s","--tb=short",
        "tests/test_t4_paired_diagnostic.py::test_extended_core_research_history_restart",
        "--basetemp="+str(q.root/("trial-"+str(index))),"--junitxml="+str(report)],timeout=1500,report=False)
    try:
        cases=list(ET.parse(report).iter("testcase"))
        good=code==0 and len(cases)==1 and not any(cases[0].find(x) is not None for x in ("failure","error","skipped"))
    except (OSError,ET.ParseError):good=False
    metrics=re.findall(r"(?m)^T4_PAIRED_METRIC ([A-Z_]+) ([0-9]{1,12})\s*$",data)
    witnesses=re.findall(r"(?m)^T4_EXTENDED_WITNESS ([A-Z_]+) ([0-9]{1,3}) ([0-9]{1,12})\s*$",data)
    good=good and len(metrics)==len(METRICS) and {k for k,v in metrics}==METRICS
    good=good and len(witnesses)==len(WITNESSES) and {(k,int(n)) for k,n,v in witnesses}==WITNESSES
    if good:
        m={k:int(v) for k,v in metrics}
        good=(0<m["NODE_PREPARE_RUN"]<=m["NODE_RUN"] and
              m["NODE_PREPARE_RUN"]<=m["PACKET_PREPARE"]<=m["PACKET"] and
              0<m["NODE_PREPARE_MS"]<=m["NODE_MS"] and
              m["NODE_PREPARE_MS"]<=m["PACKET_PREPARE_MS"])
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
    # No mandatory performance verdict from an instrumented reduced history.
    py=qb.venv("pairedqa",["requirements-ci.txt"])
    if py is None:return False
    copies=[]
    try:
        for q in (qa,qb):copies.append(diagnostic_copy(q))
        if copies[0][1]!=copies[1][1]:return False
        status("T4_PAIRED_IDENTICAL_DIAGNOSTIC","PASS")
        good=True
        for i,(q,label) in enumerate(((qa,"BASELINE"),(qb,"OPTIMIZED")),1):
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
