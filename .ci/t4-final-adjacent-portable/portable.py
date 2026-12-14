"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"480dd59f535f0be5a4c04b49624e84d6c037ffb7\",\"agentTree\":\"148de7789a442a39b6f99c9257e6daa41f222f6b\",\"parent\":\"9a2b169cfde1bf567a4578e5da339835ab39f80d\",\"t4\":\"b62dcbf855af30c14052b6dcb73f3f9b37afa7c0\",\"t4Tree\":\"091746d502496a3001648ea5fb278cf425638f36\",\"files\":{\"native_t4_readback.py\":\"e5b80cd9b93dcb6c96342ab2dfb49987a29e8217\",\"test_native_t4_readback.py\":\"e98c953bec41591f04d388df378084ba64c47152\",\"native_engineering_evidence.py\":\"caccd341eebe4740cc7441430051264fd775adee\",\"test_native_engineering_evidence.py\":\"186068ced7c93cd035fe2a495e163223b503e0e4\"},\"pins\":{\"runtime/personal_agent.py\":\"d834a1ddd2e16005120ebecf60eae0235837ed10\",\"runtime/daily_driver_engine.py\":\"de87b53241048b1e699ce5ebe0e667b1e4495dd9\",\"runtime/powerpoint_borrowed_bundle.py\":\"48ee502d5d3bd88cd6586bd98789a30811966f49\",\"tests/test_agent0612_integration_boundaries.py\":\"dc78e7a2bfbb93c2504faa744e4ecf4f3b439490\",\"tests/test_agent0612_runtime_boundaries.py\":\"f6da7b860c921e8471d73595459bbda80ae9bf35\",\"tests/test_agent0612_t3_shutdown.py\":\"ebad1134466fc9867d314b3ae13f9bde3d667f74\",\"tests/test_agent06_t3_setup_payload.py\":\"5ee1ddd3ef44c2091b113207ffde74b90ef8cadf\",\"tests/test_agent0610_powerpoint_borrowed_bundle.py\":\"4c8d1a6efe74966ae1a328d728f1db890808c4cb\",\"tools/t3_one_core_payload.py\":\"3528cdea62b6d07dabf34146e22bfd6c4de17676\",\"tests/test_agent0613_native_owner_exact_bytes.py\":\"a6a61d2962ec101fbc2c29c5333752dcb74cdafd\",\"runtime/durable_automation.py\":\"a3772f60ef0826e5293ea7aa60b667e92c419933\",\"schemas/automation-job.schema.json\":\"e47c3e430cd9ee448ba44e2e32b54b0dbef61e35\"},\"priorSourceRun\":49275330513,\"priorPackageRun\":49276460687,\"priorFullRun\":49250855405,\"priorRepinRun\":49025945499,\"priorRuns\":[49250855405,49275330513,49276460687,49113269450,49109049308,49093282615,49026141840],\"scope\":\"T4_FINAL_EXACT_ADJACENT_45_AND_REPINNED_PORTABLE_58_NO_INSTALL\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-final-adjacent-portable.json"
PREFIX="refs/heads/ci/once/t4-final-adjacent-portable/"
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
        and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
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
    allowed=set(["test_exact_receipts_read_only","test_wrong_fields_and_exact_types","test_absent_input","test_invalid_json","test_hash_and_expected_identity","test_marker_must_be_complete_line","test_rollback_identity_and_scope","test_package_identity_and_owner_flags","test_manifest_inventory","test_marker_order_and_uniqueness","test_bounds","test_symlink_refused","test_changed_earlier_file_at_final_recheck","test_path_ctime_is_not_used_as_handle_identity","test_reopened_handle_checks_each_identity_field","test_same_handle_checks_each_identity_field","test_replacement_with_same_bytes_and_mtime_rejected"])
    # Only synthetic unittest fixtures; no installed owner or Windows session.
    if q.run("T4_REPIN_SYNTAX",[sys.executable,"-m","py_compile",*P["files"]],cwd=folder,timeout=60)[0]:return False
    good=True
    c,out=q.run("T4_REPIN_READBACK",[sys.executable,"-B","-m","unittest","-v","test_native_t4_readback"],cwd=folder,timeout=180,report=False)
    passed=c==0 and re.findall(r"(?m)^Ran (\d+) tests? in ",out)==["12"] and re.search(r"(?m)^OK\s*$",out) is not None and not re.search(r"(?mi)^.*\.\.\. (?:skipped|expected failure|unexpected success)",out)
    status("T4_REPIN_READBACK_COUNT",12 if passed else 0)
    status("T4_REPIN_READBACK","PASS" if passed else "FAIL")
    good=passed
    script=Path(__file__).resolve().with_name("portable_evidence_diagnostic.py")
    c,out=q.run("T4_REPIN_ENGINEERING",[sys.executable,"-B",script,folder],cwd=folder,timeout=180,report=False)
    counts={}
    for line in out.splitlines():
        m=re.fullmatch(r"METHOD (test_[a-z_]+) (PASS|FAIL|ERROR|SKIP|UNEXPECTED)",line)
        if m and m[1] in allowed:
            if m[1] in counts:return False
            counts[m[1]]=m[2]
            status("T4_ENGINEERING_"+m[1].upper(),m[2])
        m=re.fullmatch(r"DETAIL (test_[a-z_]+) (Rejected|AssertionError|FileNotFoundError|PermissionError|OSError|ValueError|TypeError|UnicodeError|OTHER|SKIP_SYMLINK|SKIP_OTHER) (CHECKER|TEST|NONE) ([0-9]{1,4}) (path_not_canonical|reparse_path|input_changed|lifecycle_markers_invalid|file_invalid|wrong_file_type|path_outside_output|OTHER) (-?[0-9]{1,5}) (-?[0-9]{1,5})",line)
        if m and m[1] in allowed:status("T4_ENGINEERING_DETAIL"," ".join(m.groups()))
        m=re.fullmatch(r"FIXTURE_CRCRLF=([0-9]{1,3})",line)
        if m:status("T4_FIXED_FIXTURE_CRCRLF",int(m[1]))
        m=re.fullmatch(r"FIXTURE_CRLF=([0-9]{1,3})",line)
        if m:status("T4_FIXED_FIXTURE_CRLF",int(m[1]))
    count=sum(v=="PASS" for v in counts.values())
    passed=c==0 and set(counts)==allowed and count==17
    status("T4_REPIN_ENGINEERING_COUNT",count)
    status("T4_REPIN_ENGINEERING","PASS" if passed else "FAIL")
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
    final=all(hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()==expected
              for name,expected in P["files"].items() for raw in [(folder/name).read_bytes()])
    status("T4_REPIN_FINAL_EXACT_BLOBS","PASS" if final else "FAIL")
    status("T4_NATIVE_ACTUAL","NOT_RUN")
    return good and refusals==4 and clean and final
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
