"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"2db78881362d6a71a1eb94b4a7293f08661387c2\",\"agentTree\":\"756e5d4d01da23497cada7d627a9946d1b29af15\",\"priorSourceRun\":49016131758,\"priorPackageRun\":49023117089,\"priorFullRun\":49018738913,\"pins\":{\"runtime/personal_agent.py\":\"b4dcbd22688ea829f15f4a7acdbe716479daa180\",\"runtime/daily_driver_engine.py\":\"6086463de0b4bc6c13c25a1dcd2c34ba79e41aaa\",\"runtime/powerpoint_borrowed_bundle.py\":\"48ee502d5d3bd88cd6586bd98789a30811966f49\",\"tests/test_agent0612_integration_boundaries.py\":\"dc78e7a2bfbb93c2504faa744e4ecf4f3b439490\",\"tests/test_agent0612_runtime_boundaries.py\":\"f6da7b860c921e8471d73595459bbda80ae9bf35\",\"tests/test_agent0612_t3_shutdown.py\":\"ebad1134466fc9867d314b3ae13f9bde3d667f74\",\"tests/test_agent06_t3_setup_payload.py\":\"5ee1ddd3ef44c2091b113207ffde74b90ef8cadf\",\"tests/test_agent0610_powerpoint_borrowed_bundle.py\":\"4c8d1a6efe74966ae1a328d728f1db890808c4cb\"},\"scope\":\"T4_EXACT_ORDINARY_CANDIDATE_ADJACENT_OWNER_BOUNDARIES_SOURCE_ONLY\",\"installed_accepted\":false}")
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
