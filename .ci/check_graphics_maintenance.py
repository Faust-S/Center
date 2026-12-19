"""Exact Graphics CPU Windows qualification. No private code or artifacts are published."""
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

REQ=".github/ci-requests/agent0616-graphics-maintenance.json"
COMMIT="be0cd98067b1bd6d92f5ae4c50565ee4f0beb6d2"
TREE="11df951dce96650b2678cfb1b249e5e2e293fdcc"
SHA="dae8a190227736d987486ab7d7697616ad1dea872f758e5ca550ad7e6692311c"
EXPECTED={"schema":"IWXA_WINDOWS_GRAPHICS_MAINTENANCE_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-cpu-reviewed-x4-cold-retained-maintenance","publish":False,"installed_gui":False,"retained_maintenance":True}
MODEL_SHA="4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1"
EXPECTED["model_sha256"]=MODEL_SHA
TOKENS={
    "GRAPHICS_CPU_NATIVE_OFFLINE_INSTALL=PASS",
    "GRAPHICS_CPU_REAL_REVIEWED_X4=PASS",
    "GRAPHICS_CPU_COLD_AND_DISCONNECTED_RESULT=PASS",
    "GRAPHICS_CPU_ADMITTED_USE_BLOCKS_MOVE=PASS",
    "GRAPHICS_CPU_RETAINED_INSTALL_AND_HISTORY=PASS",
    "GRAPHICS_CPU_RESTORED_RECONNECTED_AND_HISTORY=PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-graphics-maintenance/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("GRAPHICS_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def permitted(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc in {
        "github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"
    } and not p.username and not p.password and not p.fragment)


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not permitted(newurl):
            raise ValueError("GRAPHICS_RELEASE_ORIGIN_FAILED")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, destination, size, digest):
    count=0
    deadline=monotonic()+300
    h=hashlib.sha256()
    assert permitted(url)
    req=urllib.request.Request(url,headers={"User-Agent":"IWXA Windows qualification","Accept-Encoding":"identity"})
    with urllib.request.build_opener(ReleaseRedirect()).open(req,timeout=60) as response, destination.open("xb") as out:
        assert permitted(response.geturl())
        while chunk:=response.read(1024*1024):
            count+=len(chunk)
            if count>size or monotonic()>deadline:
                raise ValueError("GRAPHICS_RELEASE_LIMIT")
            h.update(chunk)
            out.write(chunk)
    assert count==size and h.hexdigest()==digest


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
    engine=root/"sd-master-e637c7b-bin-win-cpu-x64.zip"
    model=root/"RealESRGAN_x4plus.pth"
    try:
        fetch("https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1141-e637c7b/"+engine.name,
              engine,19123577,SHA)
        fetch("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/"+model.name,
              model,67040989,MODEL_SHA)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("GRAPHICS_EXACT_UPSTREAM_INPUTS=FAIL") from None
    print("GRAPHICS_EXACT_UPSTREAM_INPUTS=PASS",flush=True)
    env.update(IWXA_AGENT0616_GRAPHICS_NATIVE="1",IWXA_AGENT0616_GRAPHICS_ZIP=str(engine),
               IWXA_AGENT0616_GRAPHICS_MODEL=str(model))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
                    "tests/test_graphics_install_use.py",
                    "tests/test_agent0616_graphics_cpu_native.py::test_graphics_offline_original_cpu_and_reviewed_x4"],
                   src,env,log,1600)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    witnessed=set()
    for line in lines:
        match=re.search(r"(?<![A-Z0-9_])(GRAPHICS_[A-Z0-9_]+=PASS)$",line.strip())
        if match and match[1] in TOKENS and match[1] not in witnessed:
            witnessed.add(match[1])
            print(match[1],flush=True)
    for kind in ("ImportError","ModuleNotFoundError","SyntaxError","TypeError","KeyError","AssertionError","FileNotFoundError","AttributeError","RuntimeError","ValueError","ProgramInstallError","InteractionSurfaceError","ToolDenied","CalledProcessError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("GRAPHICS_TEST_EXCEPTION="+kind,flush=True)
    if result or not TOKENS<=witnessed:
        raise SystemExit("GRAPHICS_CPU_EXACT_QUALIFICATION=FAIL")
    print("GRAPHICS_CPU_EXACT_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
