"""One exact IWXA Basic offline Windows check; no private files or raw logs."""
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

REQ=".github/ci-requests/agent0616-basic-retain.json"
COMMIT="d5c112301712a7a1a57547d49ac61b2424926f33"
TREE="d1aab6a8f67d76c615478eed2955a9130b83d4ed"
ARCHIVE_SHA="2740eeac6ed9b727a3a1002f5a42e74defa3c4cbb9a8b42b11356a07f969cb13"
MODEL_SHA="9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"
ALT_SHA="4da5a55754e47bb062fd4bb31ce654776f1e25901ff77bad6485a0df5e6be2cc"
EXPECTED={"schema":"IWXA_WINDOWS_BASIC_RETENTION_REQUEST/1","commit":COMMIT,"tree":TREE,
          "archive_sha256":ARCHIVE_SHA,"alternate_sha256":ALT_SHA,"model_sha256":MODEL_SHA,
          "scope":"managed-local-zips-t3-model-retain-restore-and-explicit-rollback",
          "publish":False,"gui":False,"version":"b11827"}
TOKENS={"BASIC_PINNED_ZIP_FROM_PC_T3=PASS","BASIC_REAL_SELECTED_MODEL_AND_COLD_READBACK=PASS",
        "BASIC_ENGINE_RETAIN_AND_RESTORE_MODEL_UNCHANGED=PASS","BASIC_REAL_ALTERNATE_AND_EXPLICIT_ROLLBACK=PASS"}

def git(*args,**kwargs):
    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL,**kwargs).strip()


def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    e=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and e["repository"]["full_name"]=="Faust-S/Center" and not e["repository"]["private"]
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(e[k] is False for k in ("created","deleted","forced"))
    assert e["ref"]=="refs/heads/ci/once/agent0616-basic-retain/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("BASIC_NATIVE_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def permitted(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc in {"nodejs.org","github.com","release-assets.githubusercontent.com",
            "objects.githubusercontent.com","huggingface.co","cdn-lfs.hf.co","cdn-lfs-us-1.hf.co","cas-bridge.xethub.hf.co","transfer.xethub.hf.co","cdn-lfs.huggingface.co","us.aws.cdn.hf.co"} and not p.username and not p.password and not p.fragment)


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not permitted(newurl):
            raise ValueError("BASIC_NATIVE_RELEASE_ORIGIN_FAILED")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, destination, max_size, digest, exact_size=None):
    count=0
    deadline=monotonic()+650
    h=hashlib.sha256()
    assert permitted(url)
    req=urllib.request.Request(url,headers={"User-Agent":"IWXA Windows qualification","Accept-Encoding":"identity"})
    with urllib.request.build_opener(ReleaseRedirect()).open(req,timeout=60) as response, destination.open("xb") as out:
        assert permitted(response.geturl())
        while chunk:=response.read(1024*1024):
            count+=len(chunk)
            if count>max_size or monotonic()>deadline:
                raise ValueError("BASIC_NATIVE_RELEASE_LIMIT")
            h.update(chunk)
            out.write(chunk)
    assert (exact_size is None or count==exact_size) and h.hexdigest()==digest


def whitelist(log, tokens):
    seen=set()
    for line in log.read_text(encoding="utf-8",errors="replace").splitlines():
        token=re.search(r"(?<![A-Z0-9_])(BASIC_[A-Z0-9_]+=PASS)$",line.strip())
        if token and token[1] in tokens and token[1] not in seen:
            print(token[1],flush=True)
            seen.add(token[1])
    return seen==tokens


def qualify():
    admit()
    src=Path("private-basic").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-basic-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_","LLAMA_"))}
    env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",460):
        raise SystemExit("BASIC_PY_DEPS=FAIL")
    archive=root/"llama-b11827-bin-win-cpu-x64.zip"
    alternate=root/"llama-b11836-bin-win-cpu-x64.zip"
    model=root/"Qwen3-0.6B-Q8_0.gguf"
    try:
        fetch("https://github.com/ggml-org/llama.cpp/releases/download/b11827/"+archive.name,
              archive,24074494,ARCHIVE_SHA,exact_size=24074494)
        fetch("https://github.com/ggml-org/llama.cpp/releases/download/b11836/"+alternate.name,
              alternate,24081237,ALT_SHA,exact_size=24081237)
        fetch("https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/23749fefcc72300e3a2ad315e1317431b06b590a/"+model.name,
              model,639446688,MODEL_SHA,exact_size=639446688)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("BASIC_NATIVE_VENDOR_INPUTS=FAIL") from None
    print("BASIC_NATIVE_VENDOR_INPUTS=PASS",flush=True)
    native=root/"native.log"
    env.update(IWXA_BASIC_REAL_MANAGED_ARCHIVE=str(archive),IWXA_BASIC_REAL_MANAGED_GGUF=str(model),IWXA_BASIC_REAL_ALTERNATE_ARCHIVE=str(alternate),PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    result=process([python,"-B","-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
                    "tests/test_agent0616_basic_real_offline_runtime.py"],src,env,native,420)
    for line in native.read_text(encoding="utf-8",errors="replace").splitlines():
        location=re.search(r'(?:^|[\\/])test_agent0616_basic_real_offline_runtime\.py:(\d{1,3})(?::|$)',line.strip())
        if location:
            print("BASIC_NATIVE_LAB_LINE="+location[1],flush=True)
    for line in native.read_text(encoding="utf-8",errors="replace").splitlines():
        if re.fullmatch(r"BASIC_NATIVE_INFERENCE_PHASE=(BASELINE|ALTERNATE|AFTER_ROLLBACK)",line):
            print(line,flush=True)
        if re.fullmatch(r"BASIC_NATIVE_INFERENCE_CATEGORY=(UNCLASSIFIED|basic_(?:runtime|model)_[a-z_]{1,60})",line):
            print(line,flush=True)
        if line=="BASIC_EXPLICIT_ROLLBACK_SELECTION=PASS":
            print(line,flush=True)
    if not whitelist(native,TOKENS) or result:
        raise SystemExit("BASIC_NATIVE_QUALIFICATION=FAIL")
    print("BASIC_NATIVE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
