"""Exact Obsidian native Windows Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-obsidian-winget.json"
COMMIT="23f645d373a6b32aa26c6549f1a277e638964f51"
TREE="8e91c4a83198dbf6a677d37cd20b2000b97bc9c3"
SHA="218c7d30acc065355ce94719dd996d5e2a2347cde3811ea5dc29380583f02b58"
EXPECTED={"schema":"IWXA_WINDOWS_OBSIDIAN_WINGET_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"agent-winget-user-install-cold-readback-and-disposable-removal","publish":False,"installed_gui":False,"winget_owner":True}
TOKENS={
    "OBSIDIAN_WINGET_ORIGINAL_APP_DETECTED_COLD=PASS",
    "OBSIDIAN_WINGET_DISPOSABLE_INSTALL_REMOVED=PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-obsidian-winget/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("OBSIDIAN_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-obsidian").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-obsidian-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("OBSIDIAN_CI_DEPENDENCIES=FAIL")
    env["IWXA_AGENT0616_OBSIDIAN_WINGET"]="1"
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
                    "tests/test_agent0616_obsidian_windows_winget.py::test_obsidian_online_winget_owner_and_native_readback"],
                   src,env,log,1600)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    witnessed=set()
    for line in lines:
        flag=re.search(r"(?<![A-Z0-9_])(OBSIDIAN_WINGET_HOST_AVAILABILITY=(?:READY|UNAVAILABLE))$",line.strip())
        if flag:
            print(flag[1],flush=True)
        location=re.search(r"(?:^|[\\/])test_agent0616_obsidian_windows_winget\.py:(\d{1,3})(?::|$)",line.strip())
        if location:
            print("OBSIDIAN_LAB_ASSERTION_LINE="+location[1],flush=True)
        match=re.search(r"(?<![A-Z0-9_])(OBSIDIAN_[A-Z0-9_]+=PASS)$",line.strip())
        if match and match[1] in TOKENS and match[1] not in witnessed:
            witnessed.add(match[1])
            print(match[1],flush=True)
    for kind in ("ImportError","ModuleNotFoundError","SyntaxError","TypeError","KeyError","AssertionError","FileNotFoundError","AttributeError","RuntimeError","ValueError","ProgramInstallError","InteractionSurfaceError","ToolDenied","CalledProcessError","ExplorerLocalAIError","OSError","PermissionError","FileExistsError","BadZipFile","ProviderDenied","Failed","StorageAuthorityError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("OBSIDIAN_TEST_EXCEPTION="+kind,flush=True)
    if result or not TOKENS<=witnessed:
        raise SystemExit("OBSIDIAN_WINGET_OWNER_QUALIFICATION=FAIL")
    print("OBSIDIAN_WINGET_OWNER_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
