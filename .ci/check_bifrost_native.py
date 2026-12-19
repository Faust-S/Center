"""One exact portable Windows llama.cpp check; no private files or raw logs."""
import hashlib
import json
import stat
import zipfile
from pathlib import PurePosixPath
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from urllib.parse import urlsplit
import urllib.request

REQ=".github/ci-requests/agent0616-bifrost-native.json"
COMMIT="26a9eb7d25e95042c41b74d1482656d670a282c5"
TREE="22d96c4707f7d8a5b06716652a245395b14cbccf"
EXPECTED=json.loads(r'''{"schema":"IWXA_WINDOWS_BIFROST_NATIVE_REQUEST/1","commit":"26a9eb7d25e95042c41b74d1482656d670a282c5","tree":"22d96c4707f7d8a5b06716652a245395b14cbccf","gateway_sha256":"4990c27284706bef2c6193650b7c6d7dec8b2f086e051ffccdc9aa1d16043feb","pricing_sha256":"63c5c7392802f03d7d004a0140babce141ce17afad87c22c785843e2a081fda5","params_sha256":"c4af97bb2c471e62e16c5a631c918b889167840f129c7b9f155311d9771c6a44","upstream_sha256":"6ddc1b22f4d41c191097cb1474e6ccc64d76f006c2b178cb04c61e64cddc103f","model_sha256":"9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031","scope":"native-loopback-gateway-direct-model-and-in-place-recovery","publish":false}''')
TOKENS={"BIFROST_NATIVE_GATEWAY_INITIAL_REPLY=PASS","BIFROST_NATIVE_RESTARTED_MODEL_DIRECT_REPLY=PASS","BIFROST_NATIVE_IN_PLACE_RESTART=PASS","BIFROST_NATIVE_ALIAS_AND_STOPPED_MODEL_REFUSED=PASS","BIFROST_LOCAL_CATALOG_REAL_GATEWAY_REINSTALL=PASS"}


def git(*args,**kwargs):
    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL,**kwargs).strip()


def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    e=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and e["repository"]["full_name"]=="Faust-S/Center" and not e["repository"]["private"]
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(e[k] is False for k in ("created","deleted","forced"))
    assert e["ref"]=="refs/heads/ci/once/agent0616-bifrost-native/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("BIFROST_NATIVE_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def permitted(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc in {"nodejs.org","github.com","release-assets.githubusercontent.com",
            "objects.githubusercontent.com","downloads.getmaxim.ai","raw.githubusercontent.com","huggingface.co","cdn-lfs.hf.co","cdn-lfs-us-1.hf.co","cas-bridge.xethub.hf.co","transfer.xethub.hf.co","cdn-lfs.huggingface.co","us.aws.cdn.hf.co"} and not p.username and not p.password and not p.fragment)


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not permitted(newurl):
            raise ValueError("BIFROST_NATIVE_RELEASE_ORIGIN_FAILED")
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
                raise ValueError("BIFROST_NATIVE_RELEASE_LIMIT")
            h.update(chunk)
            out.write(chunk)
    assert (exact_size is None or count==exact_size) and h.hexdigest()==digest


def whitelist(log, tokens):
    seen=set()
    for line in log.read_text(encoding="utf-8",errors="replace").splitlines():
        token=re.search(r"(?<![A-Z0-9_])(BIFROST_[A-Z0-9_]+=PASS)$",line.strip())
        if token and token[1] in tokens and token[1] not in seen:
            print(token[1],flush=True)
            seen.add(token[1])
    return seen==tokens


def qualify():
    admit()
    src=Path("private-bifrost").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-bifrost-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_","LLAMA_"))}
    env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",460):
        raise SystemExit("LLAMACPP_PY_DEPS=FAIL")
    exe=root/"bifrost-http.exe"
    upstream=root/"llama-b13368-bin-win-cpu-x64.zip"
    model=root/"Qwen3-0.6B-Q8_0.gguf"
    catalog=root/"catalog"
    catalog.mkdir()
    vendor_catalog="https://raw.githubusercontent.com/maximhq/bifrost/8dd4e5ce78e8571546a0020561ae66b141cc4ceb/examples/configs/withlocalpricingfiles/"
    try:
        fetch("https://downloads.getmaxim.ai/bifrost/v2.9.2/windows/amd64/bifrost-http.exe",exe,173266432,EXPECTED["gateway_sha256"],exact_size=173266432)
        fetch("https://github.com/ggml-org/llama.cpp/releases/download/b13368/"+upstream.name,upstream,27446602,EXPECTED["upstream_sha256"],exact_size=27446602)
        fetch("https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/23749fefcc72300e3a2ad315e1317431b06b590a/"+model.name,model,639446688,EXPECTED["model_sha256"],exact_size=639446688)
        fetch(vendor_catalog+"pricing.json",catalog/"pricing.json",4775,EXPECTED["pricing_sha256"],exact_size=4775)
        fetch(vendor_catalog+"model-parameters.json",catalog/"model-parameters.json",24872,EXPECTED["params_sha256"],exact_size=24872)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("BIFROST_NATIVE_VENDOR_INPUTS=FAIL") from None
    print("BIFROST_NATIVE_VENDOR_INPUTS=PASS",flush=True)
    native_upstream=root/"engine"
    native_upstream.mkdir()
    with zipfile.ZipFile(upstream) as z:
        rows=z.infolist()
        assert 0<len(rows)<500 and sum(r.file_size for r in rows)<180_000_000
        for r in rows:
            rel=PurePosixPath(r.filename)
            assert rel.parts and not rel.is_absolute() and ".." not in rel.parts
            assert ":" not in r.filename and "\\" not in r.filename and not stat.S_ISLNK(r.external_attr>>16)
        z.extractall(native_upstream)
    servers=list(native_upstream.rglob("llama-server.exe"))
    assert len(servers)==1 and servers[0].is_file()
    env.update(IWXA_BIFROST_HTTP=str(exe),IWXA_LLAMA_SERVER=str(servers[0]),IWXA_LLAMA_GGUF=str(model),
               IWXA_BIFROST_LOCAL_CATALOG=str(catalog),PYTHONPATH=str(src),PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    native=root/"native.log"
    result=process([python,"-B","qualification/agent0616/check_bifrost_windows_restart_matrix.py"],src,env,native,550)
    lines=native.read_text(encoding="utf-8",errors="replace").splitlines()
    for line in lines:
        location=re.search(r'check_bifrost_windows_restart_matrix\.py", line (\d{1,3}),',line)
        if location:
            print("BIFROST_NATIVE_LAB_LINE="+location[1],flush=True)
    for line in lines:
        if re.fullmatch(r"BIFROST_NATIVE_READINESS_CATEGORY=(PRICING_LOCAL_FILE|PARAMETERS_LOCAL_FILE|INVALID_CLI_FLAG|PORT_BUSY|PANIC|PROCESS_EXIT|READINESS_TIMEOUT)",line):
            print(line,flush=True)
    for line in lines:
        if re.fullmatch(r"BIFROST_NATIVE_HOT_RECONNECT=(PASS|NOT_CONFIRMED)|BIFROST_NATIVE_IN_PLACE_RESTART=NOT_CONFIRMED",line):
            print(line,flush=True)
        if re.fullmatch(r"BIFROST_NATIVE_HOT_RECONNECT_CATEGORY=http_[1-5][0-9]{2}",line):
            print(line,flush=True)
    for line in lines:
        if re.fullmatch(r"BIFROST_NATIVE_(REMOVAL|DIRECTORY)_CATEGORY=(win|errno)_\d{1,5}",line):
            print(line,flush=True)
    if not whitelist(native,TOKENS) or result:
        raise SystemExit("BIFROST_NATIVE_QUALIFICATION=FAIL")
    print("BIFROST_NATIVE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
