"""Exact Rust4PM Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-rust4pm-local-zip.json"
COMMIT="2ade8e0d6848c3392d6a0f5a8fb31ba5b4d9bec8"
TREE="10abdda3a9c6bb59b034b7698731ce9e5107a0b1"
SHA="b118da4957682238b129f20e2e3380f9c3feee4bdfdd93314a14e2b2c620eb71"
EXPECTED={"schema":"IWXA_WINDOWS_RUST4PM_ZIP_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-core-install-task-cold-retained-maintenance","publish":False,"installed_gui":False}
TOKENS={
 "RUST4PM_PC_EXACT_ARCHIVE=PASS",
 "RUST4PM_PC_EXACT_PLAN_CONSENT=PASS","RUST4PM_PC_NATIVE_OFFLINE_INSTALL=PASS",
 "RUST4PM_PC_REAL_TASK=PASS","RUST4PM_PC_COLD_TASK_AND_INSTALL=PASS",
 "RUST4PM_PC_DISCONNECT_AND_HISTORY_PASS","RUST4PM_PC_REMOVE_RETAINED_AND_HISTORY_PASS",
 "RUST4PM_PC_RESTORE_CONFLICT_PASS","RUST4PM_PC_RESTORE_RECONNECT_AND_HISTORY_PASS",
}


def git(*args,**kwargs):
    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL,**kwargs).strip()


def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    e=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and e["repository"]["full_name"]=="Faust-S/Center" and not e["repository"]["private"]
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(e[k] is False for k in ("created","deleted","forced"))
    assert e["ref"]=="refs/heads/ci/once/agent0616-rust4pm-local-zip/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("RUST4PM_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-rust4pm").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-rust4pm-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("RUST4PM_CI_DEPENDENCIES=FAIL")
    archive=root/"Rust4PM-0.6.2-IWXA-Windows-x64-offline.zip"
    build=root/"fixture.log"
    if process([python,"-B","tools/qualify_rust4pm_offline_fixture.py",archive,root/"downloads"],
               src,env,build,180):
        raise SystemExit("RUST4PM_CI_ORIGINAL_ARCHIVE=FAIL")
    assert "RUST4PM_PC_EXACT_ARCHIVE=PASS" in build.read_text(encoding="utf-8").splitlines()
    print("RUST4PM_PC_EXACT_ARCHIVE=PASS",flush=True)
    env.update(IWXA_AGENT0616_RUST4PM_ZIP_TEST="1",IWXA_AGENT0616_RUST4PM_LOCAL_ZIP=str(archive))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=no","--basetemp",root/"native",
        "tests/test_rust4pm_offline_bundle.py",
        "tests/test_agent0616_rust4pm_user_path.py::test_exact_rust4pm_windows_offline_and_cold_task"],src,env,log,1200)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    markers=set()
    for line in lines:
        clean=line.lstrip(".FEs ")
        if clean in TOKENS:
            markers.add(clean)
            print(clean,flush=True)
        if re.fullmatch(r"RUST4PM_MAINTENANCE_PHASE=(DISCONNECT|REMOVE|RESTORE_CONFLICT|RESTORE)",clean):
            print(clean,flush=True)
    if result or not (TOKENS-{"RUST4PM_PC_EXACT_ARCHIVE=PASS"})<=markers:
        raise SystemExit("RUST4PM_EXACT_CORE_QUALIFICATION=FAIL")
    print("RUST4PM_EXACT_CORE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
