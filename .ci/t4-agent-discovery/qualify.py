"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"afc84752217e7a75605345d5166963a15e0b8ae8\",\"agentTree\":\"718a7d0033c6f9f9f905751f19cb6a4a2cda5b6d\",\"t4\":\"e1af2d98109fee97d454e8f6bdc6e41b718b0337\",\"t4Tree\":\"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f\",\"scope\":\"T4_RECORD_SCHEMA_OBSERVATION_PAIRED_PREPARATION_DIAGNOSTIC\",\"installed_accepted\":false}")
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

def qualify_source(q,token):
    t4=checkout_t4(q,token);token=""
    if t4 is None:
        status("T4_EXACT_SOURCE","BLOCKED");return False
    for name,expected in (("research-synthesis.mjs","24038d736d5387282ca696302c444a2ba0118d96"),
                          ("research-readiness.mjs","5f2ef008167cacf6d7265a571d30bcea6acf9f06"),
                          ("research-next-actions.mjs","2fefbac041ac2ff50fb600d57455f623c133da6d"),
                          ("research-lineage-readiness.mjs","a1cb1be0b29dd462cb249ebb39b69f1d77ae138a")):
        c1,b1=q.run("T4_ORIGINAL_BLOB",["git","rev-parse","HEAD:search/runtime/"+name],cwd=t4,report=False)
        c2,b2=q.run("AGENT_ORIGINAL_BLOB",["git","rev-parse","HEAD:runtime/t4-original/"+name],report=False)
        exact=c1==c2==0 and b1.strip()==b2.strip()==expected
        status("T4_"+("LINEAGE" if "lineage" in name else "PLANNER" if "next-actions" in name else "READINESS" if name=="research-readiness.mjs" else "SYNTHESIS")+"_BLOB_MATCH","PASS" if exact else "FAIL")
        if not exact:return False
    for name,count in (("research-synthesis.test.mjs",75),("research-readiness.test.mjs",149)):
        code,out=q.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/name)],timeout=120,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",out))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    syntax=q.run("PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/personal_agent.py","runtime/t4_research_readiness.py","runtime/t4_research_assessment_task.py","runtime/t4_synthesis_task.py","runtime/t4_synthesis_bridge.py","runtime/t4_continuation_task.py","runtime/t4_gap_task.py","runtime/t4_research_task.py","runtime/daily_driver_engine.py","cells/interaction_surface.py","runtime/t4_quantities_tool.py","tests/test_t4_quantities_tool.py","tests/test_t4_research_catalog.py","tests/test_t4_readback_packets.py","tests/test_t4_verified_prefix.py"],timeout=120)[0]==0
    js=all(q.run("T4_NODE_SYNTAX_"+str(i),["node","--check",path],timeout=60)[0]==0 for i,path in enumerate(("runtime/t4_combined_worker.mjs","runtime/t4_quantity_entry.mjs","runtime/t4_synthesis_worker.mjs","runtime/t4-original/research-synthesis.mjs","runtime/t4-original/research-readiness.mjs","runtime/t4-original/research-next-actions.mjs","runtime/t4-original/research-synthesis-references.mjs","runtime/t4-original/research-lineage-readiness.mjs")))
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:
        q.block("T4_READINESS_BATCHES","T4_DISCOVERY_REGRESSION");return False
    import time
    import xml.etree.ElementTree as ET
    def timed_tests(label,files,count,timeout):
        started=time.monotonic()
        ok=q.pytest(label,py,files,timeout=timeout)
        status(label+"_ELAPSED_SECONDS",round(time.monotonic()-started,3))
        if count is not None:
            try:
                cases=list(ET.parse(q.logs/(label+".xml")).iter("testcase"))
                complete=len(cases)==count and not any(
                    c.find("skipped") is not None or c.find("failure") is not None or
                    c.find("error") is not None for c in cases)
            except (OSError,ET.ParseError):
                complete=False
            status(label+"_EXPECTED_COUNT",count)
            status(label+"_COMPLETE","PASS" if complete else "FAIL")
            ok=ok and complete
        return ok
    # Paired exact-byte file schema observations on identical saved chains.
    code,blob=q.run("T4_RECORD_PROBE_TEST_BLOB",["git","rev-parse","HEAD:tests/test_t4_quantities_tool.py"],report=False)
    same=code==0 and blob.strip()=="f15913d9b3f031692bff2f6525ac19c9f9ae516f"
    status("T4_RECORD_PROBE_TEST_BLOB_MATCH","PASS" if same else "FAIL")
    if not same:return False
    label="T4_RECORD_SCHEMA_OBSERVATION_PROBE"
    selector="tests/test_t4_quantities_tool.py::test_profile_extended_core_record_schema_observations"
    observed=timed_tests(label,[selector,"-s"],1,1800)
    data=(q.logs/(label+".log")).read_text(encoding="utf-8",errors="replace")
    labels=("TASK","STATE","PROJECTION","BUNDLE","RESULT","REVIEW","ACCEPTED","GROWTH","SKILL")
    trials=[]
    consistent=True
    for stage,mode,trial,ms,entries,bytes_ in re.findall(r"(?m)^T4_RECORD_PROBE_TRIAL (9|13|17) (OFF|ON) ([1-4]) ([0-9]{1,10}) ([0-9]{1,10}) ([0-9]{1,10})\s*$",data):
        trials.append((int(stage),mode,int(trial)))
        count,size=int(entries),int(bytes_)
        consistent=consistent and ((count==size==0) if mode=="OFF" else
                                    (0<count<=2048 and 0<size<=16777216))
        status("T4_RECORD_PROBE_"+stage+"_"+mode+"_"+trial+"_MS",int(ms))
        status("T4_RECORD_PROBE_"+stage+"_"+mode+"_"+trial+"_MEMO",entries+","+bytes_)
    rows=[]
    for stage,mode,trial,category,reads,checks,ms in re.findall(r"(?m)^T4_RECORD_PROBE_CATEGORY (9|13|17) (OFF|ON) ([1-4]) ("+"|".join(labels)+r") ([0-9]{1,10}) ([0-9]{1,10}) ([0-9]{1,10})\s*$",data):
        rows.append((int(stage),mode,int(trial),category))
        consistent=consistent and int(checks)<=int(reads) and (mode!="OFF" or checks==reads)
        status("T4_RECORD_PROBE_"+stage+"_"+mode+"_"+trial+"_"+category,
               ",".join((reads,checks,ms)))
    expected=[(stage,mode,i) for stage in (9,13,17) for i,mode in enumerate(("OFF","ON","ON","OFF"),1)]
    witnessed=sorted(int(n) for n,_ in re.findall(r"(?m)^T4_EXTENDED_WITNESS SOURCE ([0-9]{1,2}) ([0-9]{1,10})\s*$",data))
    complete=(sorted(trials)==sorted(expected) and
              sorted(rows)==sorted((*trial,k) for trial in expected for k in labels)
              and witnessed==list(range(3,18)) and consistent)
    status("T4_RECORD_PROBE_WITNESSES_COMPLETE","PASS" if complete else "FAIL")
    status("T4_EXTENDED_CORE","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return syntax and js and observed and complete

def run(q,token):
    case=os.environ["T4_PRODUCT_CASE"]
    if case not in ("UI","SOURCE"):return False
    status("T4_PRODUCT_CASE",case)
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if case=="UI":return qualify_ui(q)
    if case=="SOURCE":return qualify_source(q,token)
    return False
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
    status("T4_AGENT_DIRECT_PAGE_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
