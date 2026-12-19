"""Exact Word companion Windows qualification. No private code or artifacts are published."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REQ=".github/ci-requests/agent0616-word-local.json"
COMMIT="792a0acd483d1ce17bc85f4cce246f57a8d9029a"
TREE="c048b1ada642a58025fa1bc86897d56d293cdd62"
SHA="3b22edc81e81dd03b24086adbaaca1c57076200f4f89aae4edd0cc3551502e6f"
EXPECTED={"schema":"IWXA_WINDOWS_WORD_ZIP_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-companion-install-cold-retained-windows-no-com","publish":False,"installed_gui":False,"native_word_com":False}
TOKENS={
    "WORD_PC_CONSENT_AND_PLAN=PASS", "WORD_PC_NATIVE_INSTALL=PASS",
    "WORD_PC_COLD_AND_RETAINED_LIFECYCLE=PASS", "WORD_ORIGINAL_SERVER_WRONG_PATH=PASS",
    "WORD_REAL_COM=NOT_RUN",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-word-local/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("WORD_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def qualify():
    admit()
    src=Path("private-word").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-word-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_WORD_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("WORD_CI_DEPENDENCIES=FAIL")
    archive=root/"Word-MCP-1.6.22-IWXA-Windows-x64-offline.zip"
    build=root/"fixture.log"
    if process([python,"-B","tools/qualify_word_offline_fixture.py",archive,root/"downloads"],
               src,env,build,720) or "WORD_PC_EXACT_ARCHIVE=PASS" not in build.read_text(encoding="utf-8").splitlines():
        raise SystemExit("WORD_CI_ORIGINAL_ARCHIVE=FAIL")
    print("WORD_PC_EXACT_ARCHIVE=PASS",flush=True)
    env.update(IWXA_AGENT0616_WORD_ZIP_TEST="1",IWXA_AGENT0616_WORD_LOCAL_ZIP=str(archive))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
        "tests/test_word_offline_bundle.py",
        "tests/test_agent0616_word_offline_user_path.py::test_exact_word_companion_local_install_and_lifecycle"],
        src,env,log,1200)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    witnessed=set()
    for line in lines:
        match=re.match(r"^[.FEs ]*(WORD_.*)$",line.strip())
        if match and match[1] in TOKENS:
            witnessed.add(match[1])
            print(match[1],flush=True)
    for kind in ("ImportError","ModuleNotFoundError","SyntaxError","TypeError","KeyError","AssertionError","FileNotFoundError","AttributeError","RuntimeError","ValueError","ProgramInstallError","CalledProcessError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("WORD_TEST_EXCEPTION="+kind,flush=True)
    if result or not TOKENS<=witnessed:
        raise SystemExit("WORD_EXACT_COMPANION_QUALIFICATION=FAIL")
    print("WORD_EXACT_COMPANION_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
