"""Exact Ollama native Windows Windows qualification. No private code or artifacts are published."""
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

REQ=".github/ci-requests/agent0616-ollama-windows.json"
COMMIT="d56231df23b51f6b1d9e9fcf13eac9f762bdd4f2"
TREE="ca16ee51a905cf0bdecf2c5849c60c5ba0aaf56d"
SHA="428c94622a04764b318ddf13a061898edf69e32ffa896f638ed6015fd3f33288"
EXPECTED={"schema":"IWXA_WINDOWS_OLLAMA_GGUF_REQUEST/1","commit":COMMIT,"tree":TREE,"archive_sha256":SHA,
          "scope":"exact-standalone-loopback-gguf-agent-and-model-retention","publish":False,"installed_gui":False,"windows_setup":False}
MODEL_SHA="9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"
EXPECTED["model_sha256"]=MODEL_SHA
TOKENS={
    "OLLAMA_WINDOWS_PC_GGUF_AND_REAL_AGENT_REPLY=PASS",
    "OLLAMA_OWNED_SERVER_STOPPED=PASS",
    "OLLAMA_WINDOWS_RESTART_AND_GGUF_SOURCE_RETENTION=PASS",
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
    assert e["ref"]=="refs/heads/ci/once/agent0616-ollama-windows/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("OLLAMA_PUBLIC_ADMISSION=PASS",flush=True)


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
            raise ValueError("OLLAMA_RELEASE_ORIGIN_FAILED")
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
                raise ValueError("OLLAMA_RELEASE_LIMIT")
            h.update(chunk)
            out.write(chunk)
    assert count==size and h.hexdigest()==digest


def qualify():
    admit()
    src=Path("private-ollama").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-ollama-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("OLLAMA_CI_DEPENDENCIES=FAIL")
    engine=root/"ollama-windows-amd64.zip"
    model=root/"Qwen3-0.6B-Q8_0.gguf"
    try:
        fetch("https://github.com/ollama/ollama/releases/download/v0.34.1/"+engine.name,
              engine,1465014498,SHA)
        print("OLLAMA_EXACT_ENGINE_ZIP=PASS",flush=True)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("OLLAMA_EXACT_ENGINE_ZIP=FAIL") from None
    try:
        fetch("https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/23749fefcc72300e3a2ad315e1317431b06b590a/"+model.name,
              model,639446688,MODEL_SHA)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("OLLAMA_EXACT_MODEL_GGUF=FAIL") from None
    print("OLLAMA_EXACT_MODEL_GGUF=PASS",flush=True)
    print("OLLAMA_EXACT_UPSTREAM_INPUTS=PASS",flush=True)
    env.update(IWXA_AGENT0616_OLLAMA_NATIVE="1",IWXA_AGENT0616_OLLAMA_ZIP=str(engine),
               IWXA_AGENT0616_OLLAMA_GGUF=str(model))
    log=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
                    "tests/test_ollama_local_readiness_probe_limits.py",
                    "tests/test_agent0616_native_ollama_windows_model.py::test_windows_ollama_original_and_imported_model"],
                   src,env,log,1600)
    lines=log.read_text(encoding="utf-8",errors="replace").splitlines()
    witnessed=set()
    for line in lines:
        safe=re.search(r"(?<![A-Z0-9_])(OLLAMA_(?:AGENT_CHECK_(?:TYPE|CODE|DETAIL)|DIAGNOSTIC_NATIVE_(?:STOP|VISIBLE|HTTP))=[A-Za-z0-9_]{1,64})$",line.strip())
        if safe:
            print(safe[1],flush=True)
        phase=re.search(r"(?<![A-Z0-9_])(OLLAMA_NATIVE_PHASE=(?:PINNED_MODEL|ZIP_EXTRACTED|CORE_BUILT|LOOPBACK_READY|SOURCE_CONFIRMED|MODEL_IMPORT_STARTED|MODEL_IN_CATALOG|MODEL_SELECTED))$",line.strip())
        if phase:
            print(phase[1],flush=True)
        location=re.search(r"(?:^|[\\/])test_agent0616_native_ollama_windows_model\.py:(\d{1,3})(?::|$)",line.strip())
        if location:
            print("OLLAMA_LAB_ASSERTION_LINE="+location[1],flush=True)
        match=re.search(r"(?<![A-Z0-9_])(OLLAMA_[A-Z0-9_]+=PASS)$",line.strip())
        if match and match[1] in TOKENS and match[1] not in witnessed:
            witnessed.add(match[1])
            print(match[1],flush=True)
    for kind in ("ImportError","ModuleNotFoundError","SyntaxError","TypeError","KeyError","AssertionError","FileNotFoundError","AttributeError","RuntimeError","ValueError","ProgramInstallError","InteractionSurfaceError","ToolDenied","CalledProcessError","ExplorerLocalAIError","OSError","PermissionError","FileExistsError","BadZipFile","ProviderDenied","Failed","StorageAuthorityError"):
        if any(re.search(rf"\b{kind}(?=[:(])",line) for line in lines):
            print("OLLAMA_TEST_EXCEPTION="+kind,flush=True)
    if result or not TOKENS<=witnessed:
        raise SystemExit("OLLAMA_WINDOWS_NATIVE_GGUF_QUALIFICATION=FAIL")
    print("OLLAMA_WINDOWS_NATIVE_GGUF_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
