"""One-shot native T4 browser source and original T3 assistant build. No private source in logs or artifacts."""
import base64, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
PINS={"T4":("6a58d9cd2e61914ae5e8765c6735d082fe3567be","1b6e9c7bb5002f86342f53c6385c3b94bfe9eb6d")}
REQUEST=".github/ci-requests/t4-keyless-adapter.json"
PREFIX="refs/heads/ci/once/t4-keyless-adapter/"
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
def checkout(name,root,token):
    target=root/name;target.mkdir()
    pin,tree=PINS[name];git("init","-q",cwd=target)
    env=os.environ.copy()
    env.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",GIT_CONFIG_VALUE_0="Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode(),GIT_TERMINAL_PROMPT="0")
    p=capture(["git","fetch","--quiet","--depth=1","https://github.com/Faust-S/"+name+".git",pin],target,env,120)
    if p.returncode:output(name+"_CHECKOUT","BLOCKED");return None
    git("checkout","--quiet","--detach","FETCH_HEAD",cwd=target)
    ok=git("rev-parse","HEAD",cwd=target)==pin and git("rev-parse","HEAD^{tree}",cwd=target)==tree
    output(name+"_EXACT_SOURCE","PASS" if ok else "FAIL")
    return target if ok else None
def run(label,args,cwd,timeout=180):
    try:
        p=capture(args,cwd,timeout=timeout)
        output(label,"PASS" if p.returncode==0 else "FAIL")
        for line in p.stdout.splitlines():
            m=re.fullmatch(r"(?:#|ℹ)\s+(tests|pass|fail|skipped)\s+(\d{1,7})",line.strip())
            if m:output(label+"_"+m[1].upper(),m[2])
            m=re.fullmatch(r"(?:# )?T4 (?:evidence-model assertions|Tavily keyless research assertions|web research panel): (\d+) (?:PASS|checks passed \(mock DOM and host\))",line.strip())
            if m:output(label+"_FOCUSED_ASSERTIONS",m[1])
        return p.returncode==0
    except subprocess.TimeoutExpired:
        output(label,"TIMEOUT");return False
    except Exception:
        output(label,"ERROR");return False
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():output("EXACT_ADMISSION","FAIL");return 1
        output("EXACT_ADMISSION","PASS")
        if not token:output("PRIVATE_ACCESS","BLOCKED");return 1
        root=Path(tempfile.mkdtemp(prefix="iwxa-t4-keyless-",dir=os.environ["RUNNER_TEMP"]))
        t4=checkout("T4",root,token);token=""
        if t4 is None:return 1
        runtime=sorted(str(p.relative_to(t4)) for p in (t4/"search/runtime").glob("*.test.mjs"))
        good=run("T4_RUNTIME",["node","--test","--test-reporter=tap",*runtime],t4)
        # Use the original runtime, fixed public synthetic phrase, one keyless
        # request, and emit only a finite status/count. No results published.
        witness=r'''
import {createBrowserResearchDiscovery} from "./search/runtime/browser-discovery.mjs";
import {prepareSearchPreview} from "./search/runtime/review.mjs";
const context={ownerId:"synthetic",contextId:"keyless-live",revision:"1"};
const preview=prepareSearchPreview(context,{query:"RFC 9309 Robots Exclusion Protocol"});
const discovery=createBrowserResearchDiscovery({},"tavily-keyless");
const start=performance.now();
const result=await discovery.search({preview,getCurrentContext:()=>context,confirmedQuery:preview.query,scope:"SYNTHETIC_RESEARCH"});
const allowed=["RESULTS","EMPTY","SOURCE_REFUSED","RATE_LIMIT","SOURCE_UNAVAILABLE","HTTP_ERROR","NETWORK_ERROR","TIMEOUT","INVALID_RESPONSE","RESPONSE_LIMIT","CANCELLED"];
const status=allowed.includes(result.status)?result.status:"OTHER";
console.log("LIVE_TAVILY_STATUS="+status);
console.log("LIVE_TAVILY_LEADS="+(result.leads?.length??0));
console.log("LIVE_TAVILY_MS="+Math.round(performance.now()-start));
console.log("LIVE_TAVILY_BYTES="+(result.bodyBytes??0));
console.log("LIVE_TAVILY_HTTP_STATUS="+(result.httpStatus??0));
const ok=status==="RESULTS"&&result.source==="tavily-keyless"&&result.leads.length>0&&result.leads.length<=5&&result.leads.every(x=>x.kind==="SEARCH_LEAD"&&!x.snippet)&&!result.fullTextRead&&!result.independentVerification;
process.exitCode=ok?0:1;
'''
        if good:
            p=capture(["node","--input-type=module","-e",witness],t4,timeout=35)
            for line in p.stdout.splitlines():
                if re.fullmatch(r"LIVE_TAVILY_(?:STATUS=[A-Z_]+|(?:LEADS|MS|BYTES|HTTP_STATUS)=\d{1,8})",line):print(line,flush=True)
            output("KEYLESS_LIVE","PASS" if p.returncode==0 else "FAIL")
            good=p.returncode==0 and good
        else:output("KEYLESS_LIVE","BLOCKED")
        output("PAID_REQUESTS",0)
        output("INSTALLED_BROWSER","NOT_RUN")
    except Exception:
        output("INTERNAL","FAIL");good=False
    finally:
        if root is not None:
            shutil.rmtree(root,ignore_errors=True)
            clean=not root.exists();output("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
        output("KEYLESS_ADAPTER_NATIVE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
