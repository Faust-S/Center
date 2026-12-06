"""One-shot native T4 browser source and original T3 assistant build. No private source in logs or artifacts."""
import base64, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
PINS={"T4":("c70b894f02be0dced0cce58845e2d1c4e7567d11","3dae76512ea8fe31f688fbb0b8d27e7a4ddba676")}
REQUEST=".github/ci-requests/t4-browser-research.json"
PREFIX="refs/heads/ci/once/t4-browser-research/"
def output(label,status):
    print(label+"="+str(status),flush=True)
def capture(args,cwd=None,env=None,timeout=120):
    return subprocess.run(args,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",timeout=timeout)
def git(*args,cwd=None):
    p=capture(["git",*args],cwd)
    if p.returncode:raise RuntimeError("git")
    return p.stdout.strip()
def admit():
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if not (os.environ["GITHUB_REPOSITORY"]=="Faust-S/Center" and os.environ["GITHUB_EVENT_NAME"]=="push" and ref.startswith(PREFIX)):return False
    before=ref[len(PREFIX):]
    return bool(re.fullmatch("[0-9a-f]{40}",before)) and all(event.get(k) is False for k in ("created","deleted","forced")) and event.get("ref")==ref and event.get("before")==before and event.get("after")==head==os.environ["GITHUB_SHA"] and git("rev-list","--parents","-n","1",head).split()==[head,before] and git("diff-tree","--no-commit-id","--name-status","-r",before,head)=="A\t"+REQUEST and json.loads(Path(REQUEST).read_text())=={"schema":"iwxa.ci.once/1","t4":PINS["T4"][0],"prepared_sha":before}
def checkout(name,root,token,pin_tree=None):
    target=root/name;target.mkdir()
    pin,tree=pin_tree or PINS[name];git("init","-q",cwd=target)
    env=os.environ.copy()
    env.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",GIT_CONFIG_VALUE_0="Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode(),GIT_TERMINAL_PROMPT="0")
    p=capture(["git","fetch","--quiet","--depth=1","https://github.com/Faust-S/"+name+".git",pin],target,env,120)
    if p.returncode:output(name+"_CHECKOUT","BLOCKED");return None
    git("checkout","--quiet","--detach","FETCH_HEAD",cwd=target)
    ok=git("rev-parse","HEAD",cwd=target)==pin and git("rev-parse","HEAD^{tree}",cwd=target)==tree
    output(name+"_EXACT_SOURCE","PASS" if ok else "FAIL")
    return target if ok else None
def run(label,paths,cwd):
    if not paths:output(label,"NO_TEST_FILES");return False
    try:
        p=capture(["node","--test","--test-reporter=tap",*paths],cwd,timeout=180)
        counts={}
        assertions={}
        for line in p.stdout.splitlines():
            m=re.fullmatch(r"#\s+(tests|pass|fail|skipped|cancelled|todo)\s+(\d{1,7})",line.strip())
            if m:counts[m[1]]=int(m[2])
            m=re.fullmatch(r"# T4 ([A-Za-z /-]+) assertions: (\d+) PASS",line.strip())
            if m:assertions[m[1]]=int(m[2])
        for k,v in counts.items():output(label+"_"+k.upper(),v)
        for k,v in sorted(assertions.items()):output(label+"_"+k.upper().replace(" ","_").replace("-","_").replace("/","_"),v)
        required={"tests","pass","fail","skipped","cancelled","todo"}
        ok=p.returncode==0 and counts.keys()==required and counts["tests"]>0 and counts["pass"]==counts["tests"] and not any(counts[k] for k in ("fail","skipped","cancelled","todo"))
        output(label,"PASS" if ok else "FAIL")
        return ok
    except Exception:
        output(label,"ERROR");return False
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():output("EXACT_ADMISSION","FAIL");return 1
        output("EXACT_ADMISSION","PASS")
        if not token:output("PRIVATE_ACCESS","BLOCKED");return 1
        root=Path(tempfile.mkdtemp(prefix="iwxa-t4-browser-",dir=os.environ["RUNNER_TEMP"]))
        t4=checkout("T4",root,token);token=""
        if t4 is None:return 1
        runtime=sorted(str(p.relative_to(t4)) for p in (t4/"search/runtime").glob("*.test.mjs"))
        ext=sorted(str(p.relative_to(t4)) for p in (t4/"search/browser-extension").glob("*.test.mjs"))
        output("RUNTIME_FILES",len(runtime));output("EXTENSION_FILES",len(ext))
        a=run("T4_RUNTIME",runtime,t4);b=run("T4_EXTENSION",ext,t4);good=a and b
        live=capture(["node","search/qualification/crossref-dates-live.mjs"],t4,timeout=60)
        found={}
        for line in live.stdout.splitlines():
            m=re.fullmatch(r"T4_DATES_(SOURCE_[12]_(?:STATUS|DOI|DATE|DATE_MATCH)|RELATION|PROVENANCE|MODEL|FAILURE|LIVE)=([A-Z0-9_-]{1,64})",line.strip())
            if m:
                if m[1] in found:raise RuntimeError("duplicate live marker")
                found[m[1]]=m[2]
                output("T4_DATES_"+m[1],m[2])
        live_ok=live.returncode==0 and found.get("LIVE")=="PASS" and found.get("PROVENANCE")=="PASS" and found.get("MODEL")=="NOT_REQUIRED" and found.get("RELATION")=="LEFT_EARLIER" and all(found.get("SOURCE_"+str(i)+"_"+key)==value for i in (1,2) for key,value in (("STATUS","RESULTS"),("DOI","FOUND"),("DATE_MATCH","PASS")))
        output("T4_LIVE_PUBLIC_METADATA","PASS" if live_ok else "FAIL")
        good=good and live_ok
        output("LIVE_WEB_PREVIEW","NODE_ONLY_NO_BROWSER")
        output("REAL_LOCAL_MODEL","NOT_RUN")
        output("PRODUCT_INTEGRATION","NOT_RUN")
    except Exception:
        output("INTERNAL","FAIL");good=False
    finally:
        if root is not None:
            shutil.rmtree(root,ignore_errors=True)
            clean=not root.exists();output("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
        output("T4_COMMON_RESEARCH_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
