"""One-shot native T4 browser source and original T3 assistant build. No private source in logs or artifacts."""
import base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
PINS={"T3":("28e8f69c368c8b11af1ce7477bbae57587aa4f07","967cede812d18a31bd2cd66b8a853544eecef474"),"T4":("0a54d1f1fc957c713d5b80f1b3657788e6720c25","5da90fce6ebed2bbdfdadc62fa994f5be6a43c25")}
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
            if re.fullmatch(r"FIXTURE_(?:EXACT_ASSISTANT_FILES|HTTP_FILES)=\d{1,6}|FIXTURE_HTTP=PASS",line.strip()):print(line.strip(),flush=True)
            m=re.fullmatch(r"(?:# )?T4 (?:evidence-model assertions|web research panel): (\d+) (?:PASS|checks passed \(mock DOM and host\))",line.strip())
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
        root=Path(tempfile.mkdtemp(prefix="iwxa-t4-browser-",dir=os.environ["RUNNER_TEMP"]))
        t3=checkout("T3",root,token);t4=checkout("T4",root,token)
        token=""
        if t3 is None or t4 is None:return 1
        # The exact T3 source was already qualified in Center 47551560200.
        output("T3_SOURCE_REGRESSION","REUSED_EXACT_47551560200")
        browser=t3/"browser-local-inference"
        deps=run("T3_DEPENDENCIES",["npm","install","--ignore-scripts","--no-audit","--no-fund","--package-lock=false"],browser,300)
        built=deps and run("T3_ASSISTANT_BUILD",["npm","run","build:domain-assistant"],browser,300)
        if not built:output("FIXTURE_DELIVERY","BLOCKED");return 1
        dist=root/"qualification-dist"
        stage=t4/"search/qualification/stage_browser_fixture.py"
        good=run("FIXTURE_DELIVERY",[sys.executable,str(stage),str(browser/"dist-domain-assistant"),str(dist),"--verify-http"],t4,180)
        if good:
            # Staging must not replace an already created dist.
            def manifest():
                return {p.relative_to(dist).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in dist.rglob("*") if p.is_file()}
            before=manifest()
            replay=capture([sys.executable,str(stage),str(browser/"dist-domain-assistant"),str(dist)],t4,timeout=120)
            exact=before==manifest()
            unchanged=run("FIXTURE_READBACK",[sys.executable,"-c","import importlib.util,sys; from pathlib import Path; spec=importlib.util.spec_from_file_location('stage',sys.argv[1]); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m); print('FIXTURE_HTTP_FILES='+str(m.verify_http(Path(sys.argv[2])))); print('FIXTURE_HTTP=PASS')",str(stage),str(dist)],t4,180)
            output("FIXTURE_NO_OVERWRITE","PASS" if replay.returncode!=0 and exact and unchanged else "FAIL")
            good=good and replay.returncode!=0 and exact and unchanged
        output("INSTALLED_BROWSER","NOT_RUN")
        output("REAL_LOCAL_MODEL","NOT_RUN")
        output("LIVE_WEB_PREVIEW","NOT_RUN")
    except Exception:
        output("INTERNAL","FAIL");good=False
    finally:
        if root is not None:
            shutil.rmtree(root,ignore_errors=True)
            clean=not root.exists();output("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
        output("T4_BROWSER_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
