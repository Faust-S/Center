import json
import os
from pathlib import Path
import subprocess
import sys

REQUEST=".github/ci-requests/agent0616-goose-lease.json"
EXPECTED=json.loads(r'''{"schema":"IWXA_WINDOWS_GOOSE_LEASE_REQUEST/1","commit":"575b3d103ec8aed176debbd4226a918c9b5a84c4","tree":"8f5acb9af50ab38f2554e1af7878ec46bbebbd2f","scope":"native-shared-exclusive-lease-semantics-only","publish":false}''')

def git(*args,cwd=None):
    return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.DEVNULL).strip()

def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and event["repository"]["full_name"]=="Faust-S/Center"
    assert event["repository"]["private"] is False
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(event[k] is False for k in ("created","deleted","forced"))
    assert event["ref"]=="refs/heads/ci/once/agent0616-goose-lease/"+parent
    assert event["before"]==parent and event["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQUEST
    assert json.loads(Path(REQUEST).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("GOOSE_LEASE_PUBLIC_ADMISSION=PASS",flush=True)

def qualify():
    admit()
    src=Path("private-goose-lease").resolve()
    assert git("rev-parse","HEAD",cwd=src)==EXPECTED["commit"]
    assert git("rev-parse","HEAD^{tree}",cwd=src)==EXPECTED["tree"]
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-goose-lease-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    with (root/"setup.log").open("wb") as log:
        if subprocess.run([sys.executable,"-m","pip","install","pytest==8.4.2"],stdout=log,stderr=subprocess.STDOUT,timeout=140).returncode:
            raise SystemExit("GOOSE_LEASE_TEST_DEPENDENCY=FAIL")
    env={**os.environ,"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PYTHONDONTWRITEBYTECODE":"1"}
    with (root/"result.log").open("wb") as log:
        rc=subprocess.run([sys.executable,"-B","-m","pytest","-q","-s","--basetemp",str(root/"fixture"),
            "qualification/agent0616/goose-retention-model/test_model_goose_windows_lease.py"],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=150).returncode
    lines=(root/"result.log").read_text(encoding="utf-8",errors="replace").splitlines()
    if rc or "GOOSE_WINDOWS_SHARED_AND_EXCLUSIVE_LEASE=PASS" not in lines:
        for code in ("lease_open_failed","lease_attributes_unavailable","lease_object_not_regular",
                     "managed_executable_busy","lease_lock_failed","not_local_managed_fixture"):
            if any(code in line for line in lines):
                print("GOOSE_LEASE_TEST_CATEGORY="+code,flush=True)
        raise SystemExit("GOOSE_LEASE_NATIVE_MODEL=FAIL")
    print("GOOSE_WINDOWS_SHARED_AND_EXCLUSIVE_LEASE=PASS",flush=True)
    print("GOOSE_LEASE_NATIVE_MODEL=PASS",flush=True)

if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
