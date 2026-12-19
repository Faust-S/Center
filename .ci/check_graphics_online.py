"""Exact Graphics CPU Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-graphics-online.json"
COMMIT="a87af03bffeea8d628fadcf768198db38c65d466"
TREE="71c6b75fcfb6983399f632d15289c6bfc6c42849"
SHA="dae8a190227736d987486ab7d7697616ad1dea872f758e5ca550ad7e6692311c"
EXPECTED={"schema":"IWXA_WINDOWS_GRAPHICS_ONLINE_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-cpu-online-owner-install-and-recheck","publish":False,"installed_gui":False,"network_engine_install":True}
TOKEN="GRAPHICS_CPU_NATIVE_ONLINE_INSTALL=PASS"


def git(*args,**kwargs):
    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL,**kwargs).strip()


def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    e=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and e["repository"]["full_name"]=="Faust-S/Center" and not e["repository"]["private"]
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(e[k] is False for k in ("created","deleted","forced"))
    assert e["ref"]=="refs/heads/ci/once/agent0616-graphics-online/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("GRAPHICS_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-graphics").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-graphics-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("GRAPHICS_CI_DEPENDENCIES=FAIL")
    env["IWXA_AGENT0616_GRAPHICS_ONLINE_NATIVE"]="1"
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
                 "tests/test_agent0616_graphics_cpu_online.py::test_original_graphics_package_download_via_agent"],
                 src,env,log,1000)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    for kind in ("ImportError","ModuleNotFoundError","TypeError","KeyError","AssertionError","RuntimeError","ValueError","ProgramInstallError","InteractionSurfaceError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("GRAPHICS_ONLINE_TEST_EXCEPTION="+kind,flush=True)
    if result or not any(re.search(r"(?<![A-Z0-9_])"+TOKEN+r"$",line.strip()) for line in lines):
        raise SystemExit("GRAPHICS_CPU_ONLINE_QUALIFICATION=FAIL")
    print(TOKEN,flush=True)
    print("GRAPHICS_CPU_ONLINE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
