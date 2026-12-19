import hashlib
import urllib.request
from urllib.parse import urlsplit
import json
import os
from pathlib import Path
import subprocess
import sys

REQUEST=".github/ci-requests/agent0616-qwen-acp-lease.json"
EXPECTED=json.loads(r'''{"schema":"IWXA_WINDOWS_QWEN_ACP_LEASE_REQUEST/1","commit":"e862f62c874575d7f177c60e5360d0d34be6d6dd","tree":"7634e32ae2f6f62474ae2b579746256ad8807733","scope":"official-qwen-acp-initialize-no-prompt-maintenance-lease-and-owned-closure","archive":"81234b13006160d5bd6b9ab2d5a072964d38796c83e23ee3395c626cb141458a","publish":false}''')

def git(*args,cwd=None):
    return subprocess.check_output(["git",*args],cwd=cwd,text=True,stderr=subprocess.DEVNULL).strip()

def admit():
    parent=git("rev-parse","HEAD^")
    head=git("rev-parse","HEAD")
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name=="nt" and event["repository"]["full_name"]=="Faust-S/Center"
    assert event["repository"]["private"] is False
    assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    assert all(event[k] is False for k in ("created","deleted","forced"))
    assert event["ref"]=="refs/heads/ci/once/agent0616-qwen-acp-lease/"+parent
    assert event["before"]==parent and event["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQUEST
    assert json.loads(Path(REQUEST).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("QWEN_LEASE_PUBLIC_ADMISSION=PASS",flush=True)

def qualify():
    admit()
    src=Path("private-qwen-lease").resolve()
    assert git("rev-parse","HEAD",cwd=src)==EXPECTED["commit"]
    assert git("rev-parse","HEAD^{tree}",cwd=src)==EXPECTED["tree"]
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-qwen-lease-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    with (root/"setup.log").open("wb") as log:
        if subprocess.run([sys.executable,"-m","pip","install","-r","requirements.txt","-r","requirements-ci.txt"],cwd=src,stdout=log,stderr=subprocess.STDOUT,timeout=240).returncode:
            raise SystemExit("QWEN_LEASE_TEST_DEPENDENCY=FAIL")
    archive=root/"qwen-code-win-x64.zip"
    digest=hashlib.sha256()
    size=0
    class ApprovedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            p=urlsplit(newurl)
            if p.scheme!="https" or p.hostname not in {"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"}:
                raise ValueError("unapproved vendor redirect")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    req=urllib.request.Request("https://github.com/QwenLM/qwen-code/releases/download/v0.28.4/"+archive.name,
      headers={"User-Agent":"IWXA Windows qualification","Accept-Encoding":"identity"})
    try:
        with urllib.request.build_opener(ApprovedRedirect()).open(req,timeout=60) as stream, archive.open("xb") as f:
            while chunk:=stream.read(1024*1024):
                size+=len(chunk)
                if size>75594158:
                    raise ValueError("vendor size")
                digest.update(chunk)
                f.write(chunk)
    except (ValueError,OSError):
        raise SystemExit("QWEN_LEASE_INPUTS=FAIL") from None
    if size!=75594158 or digest.hexdigest()!=EXPECTED["archive"]:
        raise SystemExit("QWEN_LEASE_INPUTS=FAIL")
    print("QWEN_LEASE_INPUTS=PASS",flush=True)
    env={**os.environ,"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PYTHONDONTWRITEBYTECODE":"1",
         "IWXA_QWEN_LEASE_ZIP":str(archive)}
    with (root/"result.log").open("wb") as log:
        rc=subprocess.run([sys.executable,"-B","-m","pytest","-q","-s","--tb=short","--basetemp",str(root/"fixture"),
            "tests/test_qwen_native_acp_lease.py"],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600).returncode
    lines=(root/"result.log").read_text(encoding="utf-8",errors="replace").splitlines()
    expected={"QWEN_REAL_ACP_INITIALIZE_AND_MAINTENANCE_BLOCK=PASS","QWEN_OWNED_ACP_CLOSURE_RELEASES_LEASE=PASS"}
    for line in lines:
        if line in expected:
            print(line,flush=True)
    import re
    for line in lines:
        m=re.search(r"(?:^|[\\/])test_qwen_native_acp_lease\.py:(\d{1,3})(?::|$)",line.strip())
        if m:
            print("QWEN_LEASE_TEST_LINE="+m.group(1),flush=True)
    for code in ("ACP_UNSUPPORTED_PROTOCOL","ACP_PORT_UNAVAILABLE","acp_process_stop_unconfirmed",
                 "qwen_managed_maintenance_in_progress","qwen_installation_recheck_required"):
        if any(code in line for line in lines):
            print("QWEN_LEASE_TEST_CATEGORY="+code,flush=True)
    if rc or not expected.issubset(set(lines)):
        raise SystemExit("QWEN_LEASE_NATIVE_QUALIFICATION=FAIL")
    print("QWEN_LEASE_NATIVE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
