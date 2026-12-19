"""Exact Flint-Chart Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-flint-preflight.json"
COMMIT="93210eb06e410c483e2b86a942579ec19bfe0f60"
TREE="773e58bd8cfc5401319db05e019211a1c1ca42aa"
SHA="5194931d0c981fa28ddf53dfd73b37f8c52f138ba1065fffc6321378f7371a50"
EXPECTED={"schema":"IWXA_WINDOWS_FLINT_ZIP_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-core-install-task-cold-retained-maintenance","publish":False,"installed_gui":False}
TOKENS={
 "FLINT_PC_EXACT_ARCHIVE=PASS",
 "FLINT_PC_EXACT_PLAN_CONSENT=PASS","FLINT_PC_NATIVE_OFFLINE_INSTALL=PASS",
 "FLINT_PC_REAL_TASK=PASS","FLINT_PC_COLD_TASK_AND_INSTALL=PASS",
 "FLINT_PC_DISCONNECT_AND_HISTORY_PASS","FLINT_PC_REMOVE_RETAINED_AND_HISTORY_PASS",
 "FLINT_PC_RESTORE_CONFLICT_PASS","FLINT_PC_RESTORE_RECONNECT_AND_HISTORY_PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-flint-preflight/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("FLINT_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-flint").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-flint-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("FLINT_CI_DEPENDENCIES=FAIL")
    archive=root/"Flint-Chart-1.1.1-IWXA-Windows-x64-offline.zip"
    build=root/"fixture.log"
    if process([python,"-B","tools/qualify_flint_offline_fixture.py",archive,root/"downloads",COMMIT,TREE],
               src,env,build,720):
        raise SystemExit("FLINT_CI_ORIGINAL_ARCHIVE=FAIL")
    assert "FLINT_PC_VERIFIED_FIXTURE_NODE=PASS" in build.read_text(encoding="utf-8").splitlines()
    print("FLINT_PC_VERIFIED_FIXTURE_NODE=PASS",flush=True)
    assert "FLINT_PC_EXACT_ARCHIVE=PASS" in build.read_text(encoding="utf-8").splitlines()
    print("FLINT_PC_EXACT_ARCHIVE=PASS",flush=True)
    env.update(IWXA_AGENT0616_FLINT_ZIP_TEST="1",IWXA_AGENT0616_FLINT_LOCAL_ZIP=str(archive))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
        "tests/test_flint_professional_lifecycle.py","tests/test_flint_offline_bundle.py","tests/test_flint_chart_output.py",
        "tests/test_agent0616_flint_user_path.py::test_exact_flint_windows_offline_and_cold_task"],src,env,log,1200)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    markers=set()
    for line in lines:
        match=re.match(r"^[.FEs ]*(FLINT_.*)$",line.strip())
        clean=match.group(1) if match else ""
        if clean in TOKENS:
            markers.add(clean)
            print(clean,flush=True)
        if re.fullmatch(r"FLINT_MAINTENANCE_PHASE=(DISCONNECT|REMOVE|RESTORE_CONFLICT|RESTORE|RESTORE_FILES|RESTORE_RECHECK|RESTORE_CONNECT)",clean):
            print(clean,flush=True)
        if (re.fullmatch(r"FLINT_PREFLIGHT=(ENTER|VERIFIED_NODE|AUTHORITY|OWNER|PREFERENCES|PLAN|CONSENT)",clean)
            or re.fullmatch(r"FLINT_PLAN_BLOCKER=(NONE|professional_flint_shared_node_unavailable|professional_software_folder_unavailable|professional_flint_offline_archive_mismatch|local_only_network_forbidden|windows_required|OTHER)",clean)):
            print(clean,flush=True)
    for kind in ("ImportError","ModuleNotFoundError","SyntaxError","TypeError","KeyError","AssertionError","FileNotFoundError","AttributeError","RuntimeError","ValueError","ProgramInstallError","CalledProcessError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("FLINT_TEST_EXCEPTION="+kind,flush=True)
    if result or not (TOKENS-{"FLINT_PC_EXACT_ARCHIVE=PASS"})<=markers:
        raise SystemExit("FLINT_EXACT_CORE_QUALIFICATION=FAIL")
    print("FLINT_EXACT_CORE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
