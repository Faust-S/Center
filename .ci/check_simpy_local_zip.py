"""Exact SimPy Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-simpy-local-zip.json"
COMMIT="37249df46d30c55809ca3c0777622cff7767f9ce"
TREE="9c7103bfa93f445fb3f7891d6f6470464f7b5dad"
SHA="39312a491f431a749387b9a4bf9e7b29573c995ae5424c6217d8ccae952f8c15"
EXPECTED={"schema":"IWXA_WINDOWS_SIMPY_ZIP_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-core-install-task-cold-retained-maintenance","publish":False,"installed_gui":False}
TOKENS={
 "SIMPY_PC_EXACT_ARCHIVE=PASS",
 "SIMPY_PC_EXACT_PLAN_CONSENT=PASS","SIMPY_PC_NATIVE_OFFLINE_INSTALL=PASS",
 "SIMPY_PC_REAL_TASK=PASS","SIMPY_PC_COLD_TASK_AND_INSTALL=PASS",
 "SIMPY_PC_DISCONNECT_AND_HISTORY_PASS","SIMPY_PC_REMOVE_RETAINED_AND_HISTORY_PASS",
 "SIMPY_PC_RESTORE_CONFLICT_PASS","SIMPY_PC_RESTORE_RECONNECT_AND_HISTORY_PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-simpy-local-zip/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("SIMPY_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-simpy").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-simpy-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("SIMPY_CI_DEPENDENCIES=FAIL")
    archive=root/"SimPy-4.1.2-IWXA-Windows-x64-offline.zip"
    build=root/"fixture.log"
    if process([python,"-B","tools/qualify_simpy_offline_fixture.py",archive,root/"downloads"],
               src,env,build,180):
        raise SystemExit("SIMPY_CI_ORIGINAL_ARCHIVE=FAIL")
    assert "SIMPY_PC_EXACT_ARCHIVE=PASS" in build.read_text(encoding="utf-8").splitlines()
    print("SIMPY_PC_EXACT_ARCHIVE=PASS",flush=True)
    env.update(IWXA_AGENT0616_SIMPY_ZIP_TEST="1",IWXA_AGENT0616_SIMPY_LOCAL_ZIP=str(archive))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=no","--basetemp",root/"native",
        "tests/test_simpy_offline_bundle.py",
        "tests/test_agent0616_simpy_user_path.py::test_exact_simpy_windows_offline_and_cold_task"],src,env,log,1200)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    markers=set()
    for line in lines:
        clean=line.lstrip(".FEs ")
        if clean in TOKENS:
            markers.add(clean)
            print(clean,flush=True)
        if re.fullmatch(r"SIMPY_MAINTENANCE_PHASE=(DISCONNECT|REMOVE|RESTORE_CONFLICT|RESTORE)",clean):
            print(clean,flush=True)
    if result or not (TOKENS-{"SIMPY_PC_EXACT_ARCHIVE=PASS"})<=markers:
        raise SystemExit("SIMPY_EXACT_CORE_QUALIFICATION=FAIL")
    print("SIMPY_EXACT_CORE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
