"""Exact Joplin Portable Windows Windows qualification. No private code or artifacts are published."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from urllib.parse import urlsplit
import urllib.request

REQ=".github/ci-requests/agent0616-joplin-windows.json"
COMMIT="3d80079183d068ddcb697610d11c22d1d6daea0f"
TREE="7e3b3b5dedd1c3157677ea6c5160fd3b715fe166"
SHA="e0c4e11a0c5ae00ff93dfa0ca6172bde49c739ed85fdd19a6cfbaad0fa247057"
EXPECTED={"schema":"IWXA_WINDOWS_JOPLIN_PORTABLE_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"original-portable-authenticated-agent-note-read-and-retention","publish":False,"installed_gui":False,"windows_portable":True}
TOKENS={
    "JOPLIN_WINDOWS_PORTABLE_CLIPPER_READY=PASS",
    "JOPLIN_REAL_AGENT_CONNECT_SEARCH_AND_READ=PASS",
    "JOPLIN_WINDOWS_PORTABLE_COLD_NOTE_RETENTION=PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-joplin-windows/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("JOPLIN_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def permitted(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc in {
        "github.com","release-assets.githubusercontent.com","objects.githubusercontent.com",
        "huggingface.co","cdn-lfs.hf.co","cdn-lfs-us-1.hf.co","cas-bridge.xethub.hf.co",
        "transfer.xethub.hf.co","cdn-lfs.huggingface.co","us.aws.cdn.hf.co"
    } and not p.username and not p.password and not p.fragment)


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not permitted(newurl):
            raise ValueError("JOPLIN_RELEASE_ORIGIN_FAILED")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, destination, size, digest):
    count=0
    deadline=monotonic()+650
    h=hashlib.sha256()
    assert permitted(url)
    req=urllib.request.Request(url,headers={"User-Agent":"IWXA Windows qualification","Accept-Encoding":"identity"})
    with urllib.request.build_opener(ReleaseRedirect()).open(req,timeout=60) as response, destination.open("xb") as out:
        assert permitted(response.geturl())
        while chunk:=response.read(1024*1024):
            count+=len(chunk)
            if count>size or monotonic()>deadline:
                raise ValueError("JOPLIN_RELEASE_LIMIT")
            h.update(chunk)
            out.write(chunk)
    assert count==size and h.hexdigest()==digest


def qualify():
    admit()
    src=Path("private-joplin").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-joplin-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("JOPLIN_CI_DEPENDENCIES=FAIL")
    setup=root/"JoplinPortable.exe"
    try:
        fetch("https://github.com/laurent22/joplin/releases/download/v3.7.24/"+setup.name,
              setup,368718896,SHA)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("JOPLIN_EXACT_PORTABLE=FAIL") from None
    print("JOPLIN_EXACT_PORTABLE=PASS",flush=True)
    env.update(IWXA_AGENT0616_JOPLIN_WINDOWS="1",IWXA_AGENT0616_JOPLIN_PORTABLE=str(setup))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
                    "tests/test_agent0616_joplin_windows_portable.py::test_joplin_portable_windows_real_agent_read"],
                   src,env,log,1600)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    witnessed=set()
    for line in lines:
        phase=re.search(r"(?<![A-Z0-9_])(JOPLIN_(?:NATIVE_PHASE=LAUNCH_OWNED|PORTABLE_LAUNCHER_EXIT_KIND=(?:OK|NONZERO)|PORTABLE_PROFILE_DB=(?:PRESENT|ABSENT)))$",line.strip())
        if phase:
            print(phase[1],flush=True)
        location=re.search(r"(?:^|[\\/])test_agent0616_joplin_windows_portable\.py:(\d{1,3})(?::|$)",line.strip())
        if location:
            print("JOPLIN_LAB_ASSERTION_LINE="+location[1],flush=True)
        match=re.search(r"(?<![A-Z0-9_])(JOPLIN_[A-Z0-9_]+=PASS)$",line.strip())
        if match and match[1] in TOKENS and match[1] not in witnessed:
            witnessed.add(match[1])
            print(match[1],flush=True)
    for kind in ("ImportError","ModuleNotFoundError","SyntaxError","TypeError","KeyError","AssertionError","FileNotFoundError","AttributeError","RuntimeError","ValueError","ProgramInstallError","InteractionSurfaceError","ToolDenied","CalledProcessError","JoplinAdapterError","OSError","Failed","ValidationError","ExplorerLocalAIError","OSError","PermissionError","FileExistsError","BadZipFile","ProviderDenied","Failed","StorageAuthorityError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("JOPLIN_TEST_EXCEPTION="+kind,flush=True)
    if result or not TOKENS<=witnessed:
        raise SystemExit("JOPLIN_WINDOWS_PORTABLE_QUALIFICATION=FAIL")
    print("JOPLIN_WINDOWS_PORTABLE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
