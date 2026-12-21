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

REQ=".github/ci-requests/agent0616-qwen4b-offline.json"
COMMIT="e3e56325541a6f82da3aea0d5ef0afe38a8a0052"
TREE="da32c76891cd77eb4f298250bbab8ff72ef660e8"
EXPECTED=json.loads("{\"schema\":\"IWXA_QWEN4B_OFFLINE/1\",\"commit\":\"e3e56325541a6f82da3aea0d5ef0afe38a8a0052\",\"tree\":\"da32c76891cd77eb4f298250bbab8ff72ef660e8\",\"archive_sha256\":\"4da5a55754e47bb062fd4bb31ce654776f1e25901ff77bad6485a0df5e6be2cc\",\"model_sha256\":\"8cdb57cbb880d313736a9bc4e3d3d2485f145b5e19cf33783746e753e82641fc\",\"scope\":\"windows_cpu_local_zip_real_core_restart_deselect\",\"publish\":false,\"desktop_gui\":false}")
TOKENS={"QWEN4B_OFFLINE_EXPLICIT_SELECTION=PASS","QWEN4B_REAL_LOCAL_ANSWER=PASS","QWEN4B_COLD_READBACK_DESELECT_AND_ORIGINALS=PASS"}
TEST="qualification/agent0616/local-model-packs/test_qwen4b_offline_core.py"
def git(*args,**kwargs):
    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL,**kwargs).strip()


def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    e=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and e["repository"]["full_name"]=="Faust-S/Center" and not e["repository"]["private"]
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(e[k] is False for k in ("created","deleted","forced"))
    assert e["ref"]=="refs/heads/ci/once/agent0616-qwen4b-offline/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("QWEN4B_PUBLIC_ADMISSION=PASS",flush=True)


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
        token=re.search(r"(?<![A-Z0-9_])(QWEN4B_[A-Z0-9_]+=PASS)$",line.strip())
        if token and token[1] in tokens and token[1] not in seen:
            print(token[1],flush=True)
            seen.add(token[1])
    return seen==tokens



def qualify():
    admit()
    src=Path("private-qwen4b").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-qwen4b-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_","LLAMA_"))}
    env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    py=sys.executable
    if process([py,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",460):
        raise SystemExit("QWEN4B_DEPENDENCIES=FAIL")
    archive=root/"llama-b11836-bin-win-cpu-x64.zip"
    weights=root/"Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
    try:
        fetch("https://github.com/ggml-org/llama.cpp/releases/download/b11836/llama-b11836-bin-win-cpu-x64.zip",archive,24081237,"4da5a55754e47bb062fd4bb31ce654776f1e25901ff77bad6485a0df5e6be2cc",exact_size=24081237)
        fetch("https://huggingface.co/lmstudio-community/Qwen3-4B-Instruct-2507-GGUF/resolve/4edb920b6f14e3b9284d4502a6485103d72cde05/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",weights,2497280448,"8cdb57cbb880d313736a9bc4e3d3d2485f145b5e19cf33783746e753e82641fc",exact_size=2497280448)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("QWEN4B_PUBLIC_INPUTS=FAIL") from None
    print("QWEN4B_PUBLIC_INPUTS=PASS",flush=True)
    env.update(IWXA_QWEN4B_OFFLINE_ARCHIVE=str(archive),IWXA_QWEN4B_OFFLINE_MODEL=str(weights))
    log=root/"native.log"
    rc=process([py,"-B","-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",TEST],src,env,log,420)
    for line in log.read_text(encoding="utf-8",errors="replace").splitlines():
        location=re.search(r'(?:^|[\\/])test_qwen4b_offline_core\.py:(\d{1,3})(?::|$)',line.strip())
        if location:
            print("QWEN4B_FIXTURE_LINE="+location[1],flush=True)
    if not whitelist(log,TOKENS) or rc:
        raise SystemExit("QWEN4B_CORE_QUALIFICATION=FAIL")
    print("QWEN4B_CORE_QUALIFICATION=PASS",flush=True)

if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
