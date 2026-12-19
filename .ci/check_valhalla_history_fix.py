"""Exact Valhalla Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-valhalla-history-fix.json"
COMMIT="192efe9065fec9f2467e8ef0035a9e3ddd8bd1ef"
TREE="19576441d9a721c293db18bc5db4b4ab3bab7f1d"
SHA="5c8b5410710e21f02861d907970d24abad01c3919eecaa034f83bdb592453c3a"
EXPECTED={"schema":"IWXA_WINDOWS_VALHALLA_ZIP_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-core-install-task-cold-retained-maintenance","publish":False,"installed_gui":False}
TOKENS={
 "VALHALLA_PC_EXACT_ARCHIVE=PASS",
 "VALHALLA_PC_EXACT_PLAN_CONSENT=PASS","VALHALLA_PC_NATIVE_OFFLINE_INSTALL=PASS",
 "VALHALLA_PC_NATIVE_GRAPH=PASS",
 "VALHALLA_PC_REAL_TASK=PASS","VALHALLA_PC_COLD_TASK_AND_INSTALL=PASS",
 "VALHALLA_PC_DISCONNECT_AND_HISTORY_PASS","VALHALLA_PC_REMOVE_RETAINED_AND_HISTORY_PASS",
 "VALHALLA_PC_RESTORE_CONFLICT_PASS","VALHALLA_PC_RESTORE_RECONNECT_AND_HISTORY_PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-valhalla-history-fix/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("VALHALLA_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-valhalla").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-valhalla-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("VALHALLA_CI_DEPENDENCIES=FAIL")
    archive=root/"Valhalla-3.8.2-IWXA-Windows-x64-offline.zip"
    build=root/"fixture.log"
    if process([python,"-B","tools/qualify_valhalla_offline_fixture.py",archive,root/"downloads"],
               src,env,build,180):
        raise SystemExit("VALHALLA_CI_ORIGINAL_ARCHIVE=FAIL")
    assert "VALHALLA_PC_EXACT_ARCHIVE=PASS" in build.read_text(encoding="utf-8").splitlines()
    print("VALHALLA_PC_EXACT_ARCHIVE=PASS",flush=True)
    env.update(IWXA_AGENT0616_VALHALLA_ZIP_TEST="1",IWXA_AGENT0616_VALHALLA_LOCAL_ZIP=str(archive))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=no","--basetemp",root/"native",
        "tests/test_valhalla_offline_bundle.py",
        "tests/test_agent0616_valhalla_user_path.py::test_exact_valhalla_windows_offline_and_cold_task"],src,env,log,1200)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    markers=set()
    for line in lines:
        clean=line.lstrip(".FEs ")
        if clean in TOKENS:
            markers.add(clean)
            print(clean,flush=True)
        if re.fullmatch(r"VALHALLA_MAINTENANCE_PHASE=(DISCONNECT|REMOVE|RESTORE_CONFLICT|RESTORE)",clean):
            print(clean,flush=True)
        if (re.fullmatch(r"VALHALLA_COLD_PHASE=(OWNER_OPEN|REPORT|PROBE|RECHECK|FILES|RESULT|HISTORY)",clean)
            or re.fullmatch(r"VALHALLA_COLD_STATUS=(RECHECKED_INSTALLED|INSTALL_RECHECK_INCONCLUSIVE|RECHECKED_NOT_DETECTED|INSTALL_INTERRUPTED_OUTCOME_UNKNOWN)",clean)):
            print(clean,flush=True)
    if result or not (TOKENS-{"VALHALLA_PC_EXACT_ARCHIVE=PASS"})<=markers:
        raise SystemExit("VALHALLA_EXACT_CORE_QUALIFICATION=FAIL")
    print("VALHALLA_EXACT_CORE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
