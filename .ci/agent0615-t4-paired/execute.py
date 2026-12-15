"""Reuse the exact original paired benchmark and full Desktop source route."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from admission import P,ROOT,admit,blob
sys.path.insert(0,str(ROOT/".ci/agent065-modeling"))
from qualify import Qualification,cleanup_private,status

def exact_file(q,rel,expected):
    code,out=q.run("EXACT_PIN",["git","rev-parse","HEAD:"+rel],report=False)
    return code==0 and out.strip()==expected and blob(q.src/rel)==expected

def pair_exact(old,qa,qb):
    a,b=old.tree_entries(qa),old.tree_entries(qb)
    if a is None or b is None or len(a)!=P["baselineEntries"] or len(b)!=P["candidateEntries"]:return False
    delta={k:[a.get(k),b.get(k)] for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
    return (delta==P["allowedDelta"]
        and all(exact_file(q,path,sha) for q in (qa,qb) for path,sha in P["sharedPins"].items())
        and old.tracked(qa) and old.tracked(qb))

def benchmark(root,token):
    spec=importlib.util.spec_from_file_location("original_paired",ROOT/".ci/t4-automation-full-paired/qualify.py")
    old=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    old.P=P
    if len(old.WANTED)!=P["witnessesPerSide"]:return False
    ra=root/"baseline";rb=root/"candidate";ra.mkdir();rb.mkdir()
    qa,qb=Qualification(ra),Qualification(rb)
    if not qa.checkout(token,P["source"],P["sourceTree"],status_prefix="BASELINE_"):return False
    if not qb.checkout(token,P["candidate"],P["candidateTree"],status_prefix="CANDIDATE_"):return False
    ok=pair_exact(old,qa,qb)
    status("EXACT_DOCUMENTATION_ONLY_PAIR","PASS" if ok else "FAIL")
    if not ok:return False
    t4=old.checkout_t4(qa,token);del token
    if t4 is None:return False
    for name,count in (("research-synthesis.test.mjs",75),("research-readiness.test.mjs",149)):
        code,out=qa.run("T4_ORIGINAL_NODE_"+str(count),["node",str(t4/"search/runtime"/name)],timeout=120,report=False)
        ok=code==0 and bool(re.search(r"assertions: "+str(count)+r" PASS",out))
        status("T4_ORIGINAL_NODE_"+str(count),"PASS" if ok else "FAIL")
        if not ok:return False
    if not old.check(qa,t4,"BASELINE") or not old.check(qb,t4,"CANDIDATE"):return False
    py=qb.venv("pairedqa",["requirements-ci.txt"])
    if py is None:return False
    baseline=old.trial(qa,py,"BASELINE")
    candidate=old.trial(qb,py,"CANDIDATE")
    final=pair_exact(old,qa,qb)
    status("FINAL_EXACT_PAIR","PASS" if final else "FAIL")
    paired=baseline[0] and candidate[0] and final
    absolute=paired and baseline[1] and candidate[1]
    status("T4_FULL_PAIRED_FUNCTIONAL","PASS" if paired else "FAIL")
    status("T4_BOTH_ABSOLUTE_PERFORMANCE_GATES","PASS" if absolute else "FAIL")
    if paired and baseline[2]>0:
        delta=candidate[2]-baseline[2]
        status("T4_FULL_PAIRED_DELTA_SECONDS",round(delta,3))
        status("T4_FULL_PAIRED_DELTA_PERCENT",round((candidate[2]/baseline[2]-1)*100,3))
        status("T4_COMPARATIVE_PERFORMANCE_GATE","PASS" if absolute and delta<=0 else "REVIEW_REQUIRED" if absolute else "FAIL")
    else:
        status("T4_COMPARATIVE_PERFORMANCE_GATE","NOT_EVALUATED")
    return absolute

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
    locked=json.loads((desktop/"node_modules/typescript/package.json").read_text(encoding="utf-8"))["version"]==P["typescript"]
    status("T4_UI_LOCKED_TYPESCRIPT","PASS" if locked else "FAIL")
    if not locked:return False
    tests=["tests/research-followup-control.test.mjs","tests/combined-research-control.test.mjs","tests/web-research-entry.test.mjs","tests/tools-read-execution-route.test.mjs","tests/task-composer-workspace.test.mjs","tests/browser-pane-model.test.mjs","tests/research-quantity-control.test.mjs","tests/t2-domain-composer-readback.test.mjs","tests/workbench-workspace-refresh.test.mjs","tests/workspace-navigation-integration.test.mjs","tests/workspace-navigation.test.mjs","tests/preview-dock-model.test.mjs","tests/agent062-v8-progressive-ux.test.mjs"]
    code,out=q.run("T4_UI_NODE",[node,"--test","--test-reporter=tap",*tests],cwd=desktop,timeout=240)
    counts={}
    for key in ("tests","pass","fail","skipped","cancelled","todo"):
        found=re.findall(r"(?m)^# "+key+r" (\d+)\s*$",out)
        if len(found)==1:
            counts[key]=int(found[0]);status("T4_UI_"+key.upper(),counts[key])
    if code:q.node_locations(out)
    test_ok=code==0 and len(counts)==6 and counts["tests"]==P["uiCases"] and counts["pass"]==P["uiCases"] and not any(counts[k] for k in ("fail","skipped","cancelled","todo"))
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
def desktop(root,token):
    q=Qualification(root)
    if not q.checkout(token,P["candidate"],P["candidateTree"]):return False
    del token
    if not all(exact_file(q,p,h) for p,h in P["sharedPins"].items()):
        status("T4_UI_EXACT_BLOBS","FAIL");return False
    status("T4_UI_EXACT_BLOBS","PASS")
    lock=json.loads((q.src/"desktop/package-lock.json").read_bytes())
    locked=lock["packages"]["node_modules/typescript"]["version"]==P["typescript"]
    public=all(not key or (isinstance(value.get("resolved"),str)
        and value["resolved"].startswith("https://registry.npmjs.org/")
        and isinstance(value.get("integrity"),str) and value["integrity"])
        for key,value in lock["packages"].items())
    status("T4_UI_LOCK_ADMISSION","PASS" if locked and public else "FAIL")
    if not locked or not public:return False
    if q.run("T4_UI_INITIAL_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"])[0]:return False
    good=qualify_ui(q)
    clean=q.run("T4_UI_FINAL_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"])[0]==0
    final=all(exact_file(q,p,h) for p,h in P["sharedPins"].items())
    status("T4_UI_FINAL_EXACT_BLOBS","PASS" if final else "FAIL")
    return good and clean and final

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None
    good=False
    try:
        if not admit():
            status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        mode=sys.argv[1] if len(sys.argv)==2 else ""
        node=shutil.which("node")
        ready=(mode in ("paired","desktop") and sys.version_info[:2]==(3,12) and node
               and subprocess.check_output([node,"--version"],text=True).strip()=="v"+P["node"])
        status("TOOLCHAIN","PASS" if ready else "FAIL")
        if not ready:return 1
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=benchmark(root,token) if mode=="paired" else desktop(root,token)
    except Exception:
        status("W04_QUALIFICATION_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
            good=good and clean
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    status("PROTECTED_WRITE_ACTIVATION","false")
    status("PRODUCT_ACCEPTED","false")
    status("W04_EXECUTION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
