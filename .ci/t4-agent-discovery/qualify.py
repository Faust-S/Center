"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"t4\":\"a49a9f6627b536c55e567044838e47a93f2cc1b1\",\"t4Tree\":\"24ba892b218774771ede61956755b75cb95d0e2d\",\"agent\":\"2db78881362d6a71a1eb94b4a7293f08661387c2\",\"agentTree\":\"756e5d4d01da23497cada7d627a9946d1b29af15\",\"files\":{\"native_t4_readback.py\":\"499d3a56e4070044e894c7f1d3b6b848cb6a2804\",\"test_native_t4_readback.py\":\"7795bfd49c988859f1af39099d04e409f33c80f7\",\"native_engineering_evidence.py\":\"0e18927b058ab656470789665106617732099988\",\"test_native_engineering_evidence.py\":\"049114fbb54f735ccf3412d0462e284eadfb6cc7\"},\"priorFullRun\":49018738913,\"priorPackageRun\":49023117089,\"scope\":\"T4_NATIVE_REPIN_FIXTURE_CRLF_DIAGNOSTIC_AND_PORTABLE_REGRESSION_ONLY\",\"installed_accepted\":false,\"baselineT4\":\"a70346d2b355a456eebb0c0858ca348d7cdf57df\",\"baselineTree\":\"4feaab8209990b4c90bb350cbce52b8d163f8e88\",\"baselineTest\":\"187d0b3b5e7603beacb34d9bdfbab4c76b273e48\",\"priorRepinRun\":49024876269}")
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
def run(q,token):
    if not token:return False
    import hashlib
    target=q.root/"t4";target.mkdir()
    if q.run("T4_INIT",["git","init","-q"],cwd=target,report=False)[0]:return False
    auth=dict(q.env)
    auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
                 "GIT_CONFIG_VALUE_0":"Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
    if q.run("T4_FETCH",["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/T4.git",P["t4"]],cwd=target,env=auth,report=False,timeout=180)[0]:return False
    if os.name=="nt":
        if q.run("T4_BASELINE_FETCH",["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/T4.git",P["baselineT4"]],cwd=target,env=auth,report=False,timeout=180)[0]:return False
    del auth,token
    if q.run("T4_CHECKOUT",["git","-c","core.autocrlf=false","checkout","--detach","-q",P["t4"]],cwd=target,report=False)[0]:return False
    c,h=q.run("T4_HEAD",["git","rev-parse","HEAD"],cwd=target,report=False)
    d,t=q.run("T4_TREE",["git","rev-parse","HEAD^{tree}"],cwd=target,report=False)
    exact=c==d==0 and h.strip()==P["t4"] and t.strip()==P["t4Tree"]
    status("T4_REPIN_EXACT_SOURCE","PASS" if exact else "FAIL")
    if not exact:return False
    folder=target/"search"/"qualification"
    for name,expected in P["files"].items():
        raw=(folder/name).read_bytes()
        c,h=q.run("T4_REPIN_FILE",["git","rev-parse","HEAD:search/qualification/"+name],cwd=target,report=False)
        if c or h.strip()!=expected or hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=expected:
            status("T4_REPIN_EXACT_BLOBS","FAIL");return False
    status("T4_REPIN_EXACT_BLOBS","PASS")
    # Diagnostic of the exact old synthetic fixture, never installed evidence.
    allowed=set(["test_exact_receipts_read_only","test_wrong_fields_and_exact_types","test_absent_input","test_invalid_json","test_hash_and_expected_identity","test_marker_must_be_complete_line","test_rollback_identity_and_scope","test_package_identity_and_owner_flags","test_manifest_inventory","test_marker_order_and_uniqueness","test_bounds","test_symlink_refused","test_changed_earlier_file_at_final_recheck"])
    def outcomes(prefix,out):
        for name in sorted(allowed):
            matches=re.findall(r"(?m)^\s*"+name+r" \([^\r\n]*\) \.\.\. (ok|FAIL|ERROR|skipped)[^\r\n]*$",out)
            for state in ("ERROR","FAIL","skipped","ok"):
                if state in matches:
                    status(prefix+"_"+name.upper(),state.upper())
                    break
    if os.name=="nt":
        c,h=q.run("T4_BASELINE_TREE",["git","rev-parse",P["baselineT4"]+"^{tree}"],cwd=target,report=False)
        if c or h.strip()!=P["baselineTree"]:return False
        rel="search/qualification/test_native_engineering_evidence.py"
        raw=subprocess.check_output(["git","show",P["baselineT4"]+":"+rel],cwd=target,env=q.env)
        if hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=P["baselineTest"]:return False
        baseline=q.root/"baseline_engineering.py";baseline.write_bytes(raw)
        env=dict(q.env);env["PYTHONPATH"]=str(folder)
        # Read exact old fixture through its own helper and count newline sequences.
        diagnostic="import importlib.util,tempfile,pathlib; s=importlib.util.spec_from_file_location('baseline',r'"+str(baseline)+"'); m=importlib.util.module_from_spec(s);s.loader.exec_module(m); t=tempfile.TemporaryDirectory(); root=pathlib.Path(t.name)/'output';m.fixture(root); raw=m.check.text((root/m.LOG).read_bytes()); print('OLD_CRCRLF='+str(raw.count(chr(13)+chr(13)+chr(10)))); t.cleanup()"
        c,out=q.run("T4_BASELINE_CRLF",[sys.executable,"-B","-c",diagnostic],cwd=folder,env=env,report=False,timeout=30)
        matches=re.findall(r"(?m)^OLD_CRCRLF=(\d+)\s*$",out)
        if c or len(matches)!=1:return False
        status("T4_OLD_FIXTURE_CRCRLF",int(matches[0]))
        c,out=q.run("T4_BASELINE_ENGINEERING",[sys.executable,"-B",baseline,"-v"],cwd=folder,env=env,timeout=180,report=False)
        outcomes("T4_OLD_ENGINEERING",out)
        status("T4_OLD_ENGINEERING_EXIT",c)
    # Only synthetic unittest fixtures; no installed owner or Windows session.
    if q.run("T4_REPIN_SYNTAX",[sys.executable,"-m","py_compile",*P["files"]],cwd=folder,timeout=60)[0]:return False
    good=True
    for module,count,label in (("test_native_t4_readback",12,"READBACK"),("test_native_engineering_evidence",13,"ENGINEERING")):
        c,out=q.run("T4_REPIN_"+label,[sys.executable,"-B","-m","unittest","-v",module],cwd=folder,timeout=180,report=False)
        passed=c==0 and re.findall(r"(?m)^Ran (\d+) tests? in ",out)==[str(count)] and re.search(r"(?m)^OK\s*$",out) is not None and not re.search(r"(?mi)^.*\.\.\. (?:skipped|expected failure|unexpected success)",out)
        if label=="ENGINEERING":outcomes("T4_NEW_ENGINEERING",out)
        status("T4_REPIN_"+label+"_COUNT",count if passed else 0)
        status("T4_REPIN_"+label,"PASS" if passed else "FAIL")
        good=good and passed
    sandbox=q.root/"guard-sandbox";sandbox.mkdir()
    # Actual CLI must refuse CI/hosted execution on both operating systems.
    guard_env=dict(q.env);guard_env["GITHUB_ACTIONS"]="true";guard_env["RUNNER_ENVIRONMENT"]="github-hosted"
    refusals=0
    for history in ("short","extended"):
        for phase in ("warm","cold"):
            c,out=q.run("T4_REPIN_CLI_GUARD",[sys.executable,"-B",folder/"native_t4_readback.py","--sandbox-root",sandbox,"--roles",sandbox/"absent.json","--history",history,"--phase",phase,"--confirmed-disposable-windows"],cwd=folder,env=guard_env,timeout=30,report=False)
            if c==1 and out.strip()=="T4_NATIVE_READBACK_FAIL:private_windows_required" and not list(sandbox.iterdir()):
                refusals+=1
    status("T4_REPIN_CI_REFUSALS",refusals)
    clean=q.run("T4_REPIN_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"],cwd=target)[0]==0
    status("T4_NATIVE_ACTUAL","NOT_RUN")
    return good and refusals==4 and clean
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
    status("T4_NATIVE_REPIN_PORTABLE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
