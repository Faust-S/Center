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
    import hashlib, xml.etree.ElementTree as ET
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    token=""
    def exact():
        for rel,sha in P["pins"].items():
            c,out=q.run("T4_ADJACENT_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
            raw=(q.src/rel).read_bytes()
            if c or out.strip()!=sha or hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=sha:return False
        return q.run("T4_ADJACENT_TRACKED_CLEAN",["git","diff","--quiet","HEAD","--"],report=False)[0]==0
    if not exact():return False
    status("T4_ADJACENT_EXACT_BLOBS","PASS")
    c,out=q.run("T4_ADJACENT_HOST_NODE",["node","--version"],report=False)
    if c or out.strip()!="v22.16.0":return False
    py=q.venv("adjacentqa",["requirements-ci.txt"])
    if py is None:return False
    groups=(
        ("T4_ADJACENT_INTEGRATION",["tests/test_agent0612_integration_boundaries.py","tests/test_agent0612_runtime_boundaries.py"],17),
        ("T4_ADJACENT_T3_OWNER",["tests/test_agent0612_t3_shutdown.py","tests/test_agent06_t3_setup_payload.py"],12),
        ("T4_ADJACENT_OFFICE_OWNER",["tests/test_agent0610_powerpoint_borrowed_bundle.py","-k","not test_actual_compact_package_and_u01 and not test_installed_edit_witness_native_command_roundtrip"],16),
    )
    good=True
    for label,files,count in groups:
        ok=q.pytest(label,py,files,timeout=300)
        try:
            cases=list(ET.parse(q.logs/(label+".xml")).iter("testcase"))
            identities={(c.get("classname"),c.get("name")) for c in cases}
            valid=len(cases)==len(identities)==count and all(c.find("failure") is None and c.find("error") is None and c.find("skipped") is None for c in cases)
        except (OSError,ET.ParseError):valid=False
        status(label+"_EXACT_COUNT",count if valid else 0)
        good=good and ok and valid
    clean=exact()
    status("T4_ADJACENT_FINAL_EXACT_BLOBS","PASS" if clean else "FAIL")
    status("PRIVATE_T3_SIGNER","NOT_RUN")
    status("PROTECTED_ACTIVATION","NOT_RUN")
    status("ACTUAL_OFFICE_BUNDLE_AND_U01","NOT_RUN")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return good and clean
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
    status("T4_ADJACENT_OWNER_SOURCE_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
