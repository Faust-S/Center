"""Exact n8n native workflow Windows Windows qualification. No private code or artifacts are published."""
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

REQ=".github/ci-requests/agent0616-n8n-retention.json"
COMMIT="b1c22622191d7c6dbcc9bd2042d888fec245b42a"
TREE="6a33a697d64f189518f000eeba37f083ba198d74"
SHA="97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc"
SQLITE_SHA="7a55f7adb5fc3126156c56253511ec5ac38110531281ecbafbe71244555e93ce"
EXPECTED={"schema":"IWXA_WINDOWS_N8N_GOVERNED_REQUEST/1","commit":COMMIT,"tree":TREE,
          "node_archive_sha256":SHA,"sqlite_archive_sha256":SQLITE_SHA,
          "npm_lock_sha256":"efd6e3571fc806f9a63ea0d1c083a1d422b4d75a723e90d1562cc66f2bcb7b1b",
          "scope":"exact-online-offline-governed-workflow-portable-removal-and-native-profile-restoration",
          "publish":False,"installed_gui":False,"version":"2.50.16"}
PREP={"N8N_FIXED_LOCK_ONLINE_INSTALL=PASS","N8N_FIXED_LOCK_OFFLINE_INSTALL=PASS"}
TOKENS={"N8N_REAL_GOVERNED_AGENT_ARITHMETIC=PASS","N8N_COLD_RECEIPT_WITH_SERVER_STOPPED=PASS"}


def git(*args,**kwargs):
    return subprocess.check_output(["git",*args],text=True,stderr=subprocess.DEVNULL,**kwargs).strip()


def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    e=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and e["repository"]["full_name"]=="Faust-S/Center" and not e["repository"]["private"]
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(e[k] is False for k in ("created","deleted","forced"))
    assert e["ref"]=="refs/heads/ci/once/agent0616-n8n-retention/"+parent
    assert e["before"]==parent and e["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ
    assert json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("N8N_GOVERNED_PUBLIC_ADMISSION=PASS",flush=True)


def process(argv,cwd,env,path,seconds):
    with path.open("w",encoding="utf-8") as out:
        return subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdout=out,
                              stderr=subprocess.STDOUT,timeout=seconds).returncode


def permitted(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc in {"nodejs.org","github.com","release-assets.githubusercontent.com",
            "objects.githubusercontent.com"} and not p.username and not p.password and not p.fragment)


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not permitted(newurl):
            raise ValueError("N8N_GOVERNED_RELEASE_ORIGIN_FAILED")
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
                raise ValueError("N8N_GOVERNED_RELEASE_LIMIT")
            h.update(chunk)
            out.write(chunk)
    assert (exact_size is None or count==exact_size) and h.hexdigest()==digest


def whitelist(log, tokens):
    seen=set()
    for line in log.read_text(encoding="utf-8",errors="replace").splitlines():
        token=re.search(r"(?<![A-Z0-9_])(N8N_[A-Z0-9_]+=PASS)$",line.strip())
        if token and token[1] in tokens and token[1] not in seen:
            print(token[1],flush=True)
            seen.add(token[1])
    return seen==tokens


def qualify():
    admit()
    src=Path("private-n8n").resolve()
    assert git("rev-parse","HEAD",cwd=src)==COMMIT
    assert git("rev-parse","HEAD^{tree}",cwd=src)==TREE
    assert not git("status","--porcelain","--untracked-files=no",cwd=src)
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-n8n-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_AGENT0616_","N8N_","DB_","QUEUE_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    python=sys.executable
    if process([python,"-m","pip","install","--disable-pip-version-check","-r","requirements.txt",
                "-r","requirements-ci.txt"],src,env,root/"deps.log",480):
        raise SystemExit("N8N_GOVERNED_PY_DEPS=FAIL")
    node=root/"node-v24.24.0-win-x64.zip"
    sqlite=root/"sqlite3-v5.1.7-napi-v6-win32-x64.tar.gz"
    try:
        fetch("https://nodejs.org/dist/v24.24.0/"+node.name,node,60_000_000,SHA)
        fetch("https://github.com/TryGhost/node-sqlite3/releases/download/v5.1.7/"+sqlite.name,
              sqlite,1005116,SQLITE_SHA,exact_size=1005116)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("N8N_GOVERNED_NATIVE_DEPENDENCIES=FAIL") from None
    print("N8N_GOVERNED_NATIVE_DEPENDENCIES=PASS",flush=True)
    lab=root/"prepared"
    prep=root/"prepare.log"
    status=process([python,"-B","tools/prepare_n8n_governed_windows_lab.py",lab,node,sqlite],src,env,prep,1875)
    if not whitelist(prep,PREP) or status:
        raise SystemExit("N8N_GOVERNED_FIXED_LOCK_PREPARATION=FAIL")
    env.update(IWXA_AGENT0616_REAL_N8N_NODE=str(lab/"node"/"node-v24.24.0-win-x64"/"node.exe"),
               IWXA_AGENT0616_REAL_N8N_BIN=str(lab/"offline"/"node_modules"/"n8n"/"bin"/"n8n"))
    core=root/"core.log"
    result=process([python,"-m","pytest","-q","-s","--tb=short","--basetemp",root/"native",
            "tests/test_agent0616_n8n_real_local_governed.py::test_agent_n8n_exact_local_governed_arithmetic"],
            src,env,core,650)
    lines=core.read_text(encoding="utf-8",errors="replace").splitlines()
    for line in lines:
        hit=re.search(r"(?:^|[\\/])test_agent0616_n8n_real_local_governed\.py:(\d{1,3})(?::|$)",line.strip())
        if hit:
            print("N8N_GOVERNED_LAB_LINE="+hit[1],flush=True)
    for name in ("AssertionError","FileNotFoundError","RuntimeError","ValueError","ToolDenied","ToolExecutionError","KeyError","PermissionError","Failed"):
        if any(re.search(rf"\b{name}(?=[:(])",line) for line in lines):
            print("N8N_GOVERNED_TEST_EXCEPTION="+name,flush=True)
    if not whitelist(core,TOKENS) or result:
        raise SystemExit("N8N_GOVERNED_QUALIFICATION=FAIL")
    print("N8N_GOVERNED_QUALIFICATION=PASS",flush=True)
    retention=root/"retention.log"
    status=process([python,"-B","tools/qualify_n8n_profile_retention.py",lab,lab/"offline",lab/"online",
                    env["IWXA_AGENT0616_REAL_N8N_NODE"]],src,env,retention,650)
    for line in retention.read_text(encoding="utf-8",errors="replace").splitlines():
        location=re.search(r'qualify_n8n_profile_retention\.py", line (\d{1,3}),',line)
        if location:
            print("N8N_PROFILE_LAB_LINE="+location[1],flush=True)
    if not whitelist(retention,{"N8N_REAL_PROGRAM_REMOVAL_AND_PROFILE_RESTORATION=PASS"}) or status:
        raise SystemExit("N8N_WINDOWS_RETENTION=FAIL")
    print("N8N_WINDOWS_RETENTION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
