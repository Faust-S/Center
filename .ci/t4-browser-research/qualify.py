"""One-shot native T4 browser source and original T3 assistant build. No private source in logs or artifacts."""
import base64, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
PINS={"T3":("56cdee9825867b0bf7c5f5aaa80ade7ed3402d3b","ca06db67eda476dfdd6fba7689cb0068b3bdcc56"),"T4":("a3000bb07d66eebf86401c5b272d5a59e23b6f2b","30f95d3e4c907b64dc3c260bc989f0cc2c8de267")}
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
    return bool(re.fullmatch("[0-9a-f]{40}",before)) and all(event.get(k) is False for k in ("created","deleted","forced")) and event.get("ref")==ref and event.get("before")==before and event.get("after")==head==os.environ["GITHUB_SHA"] and git("rev-list","--parents","-n","1",head).split()==[head,before] and git("diff-tree","--no-commit-id","--name-status","-r",before,head)=="A\t"+REQUEST and json.loads(Path(REQUEST).read_text())=={"schema":"iwxa.ci.once/1","t3":PINS["T3"][0],"t4":PINS["T4"][0],"prepared_sha":before}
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
def run(label,args,cwd,timeout=180):
    try:
        p=capture(args,cwd,timeout=timeout)
        output(label,"PASS" if p.returncode==0 else "FAIL")
        for line in p.stdout.splitlines():
            m=re.fullmatch(r"(?:#|ℹ)\s+(tests|pass|fail|skipped)\s+(\d{1,7})",line.strip())
            if m:output(label+"_"+m[1].upper(),m[2])
            m=re.fullmatch(r"(?:# )?T4 (?:evidence-model assertions|web research panel): (\d+) (?:PASS|checks passed \(mock DOM and host\))",line.strip())
            if m:output(label+"_FOCUSED_ASSERTIONS",m[1])
        return p.returncode==0
    except subprocess.TimeoutExpired:
        output(label,"TIMEOUT");return False
    except Exception:
        output(label,"ERROR");return False
def compare(t3,t4,prior,freeserp):
    vendor=t3/"browser-local-inference/domain-assistant/web-research/vendor"
    manifest=json.loads((vendor/"source.json").read_text())
    expected={"review.mjs","research.mjs","freeserp.mjs","crossref.mjs","browser-discovery.mjs","evidence-model.mjs","material-transfer.mjs"}
    if manifest["repository"]!="Faust-S/T4" or manifest["commit"]!="7fa334aeb693767c40cd6555cf68aadcfb41da72" or len(manifest["files"])!=7 or {f["path"] for f in manifest["files"]}!=expected:return False
    for f in manifest["files"]:
        name=f["path"]; pin=f.get("commit",manifest["commit"])
        expected_pin="186b6d5cb545fa3b8057e099f694f1eda786e268" if name=="freeserp.mjs" else PINS["T4"][0] if name=="evidence-model.mjs" else manifest["commit"]
        if pin!=expected_pin:return False
        owner=freeserp if name=="freeserp.mjs" else t4 if name=="evidence-model.mjs" else prior
        source=owner/"search/runtime"/name
        if source.read_bytes()!=(vendor/name).read_bytes() or git("rev-parse","HEAD:search/runtime/"+name,cwd=owner)!=f["blob"]:return False
    return True
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():output("EXACT_ADMISSION","FAIL");return 1
        output("EXACT_ADMISSION","PASS")
        if not token:output("PRIVATE_ACCESS","BLOCKED");return 1
        root=Path(tempfile.mkdtemp(prefix="iwxa-t4-browser-",dir=os.environ["RUNNER_TEMP"]))
        t3=checkout("T3",root,token);t4=checkout("T4",root,token)
        prior_root=root/"previous";prior_root.mkdir()
        prior=checkout("T4",prior_root,token,("7fa334aeb693767c40cd6555cf68aadcfb41da72","5c7c09a44ba661cd9adca58f78810ed580dc0c82"))
        freeserp_root=root/"freeserp";freeserp_root.mkdir()
        freeserp=checkout("T4",freeserp_root,token,("186b6d5cb545fa3b8057e099f694f1eda786e268","2c1b926168e883e6f607559cf6cdc5b6031f5a89"))
        token=""
        if t3 is None or t4 is None or prior is None or freeserp is None:return 1
        good=compare(t3,t4,prior,freeserp);output("SEVEN_VENDOR_BLOBS","PASS" if good else "FAIL")
        runtime=sorted(str(p.relative_to(t4)) for p in (t4/"search/runtime").glob("*.test.mjs"))
        ext=sorted(str(p.relative_to(t4)) for p in (t4/"search/browser-extension").glob("*.test.mjs"))
        good=run("T4_RUNTIME",["node","--test","--test-reporter=tap",*runtime],t4) and good
        good=run("T4_EXTENSION",["node","--test","--test-reporter=tap",*ext],t4) and good
        browser=t3/"browser-local-inference"
        good=run("T3_RESEARCH_PANEL",["node","--test","--test-reporter=tap","domain-assistant/web-research/panel.test.mjs"],browser) and good
        good=run("T3_ASSISTANT_SYNTAX",["npm","run","check:domain-assistant"],browser) and good
        deps=run("T3_DEPENDENCIES",["npm","install","--ignore-scripts","--no-audit","--no-fund","--package-lock=false"],browser,300)
        tests=sorted(str(p.relative_to(browser)) for p in (browser/"tests").glob("*.test.mjs"))
        good=run("T3_ORIGINAL_BROWSER_SOURCE",["node","--test","--test-reporter=tap",*tests],browser,180) and good
        if deps:
            built=run("T3_ASSISTANT_BUILD",["npm","run","build:domain-assistant"],browser,300)
            good=built and (browser/"dist-domain-assistant/assistant.js").is_file() and good
        else:output("T3_ASSISTANT_BUILD","BLOCKED");good=False
        # Local evidence ranking changes do not modify the qualified search transport.
        output("LIVE_WEB_PREVIEW","NOT_RUN_UNCHANGED_TRANSPORT")
        output("PAID_REQUESTS",0)
        output("INSTALLED_BROWSER","NOT_RUN")
        output("REAL_LOCAL_MODEL","NOT_RUN")
    except Exception:
        output("INTERNAL","FAIL");good=False
    finally:
        if root is not None:
            shutil.rmtree(root,ignore_errors=True)
            clean=not root.exists();output("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
        output("T4_BROWSER_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
