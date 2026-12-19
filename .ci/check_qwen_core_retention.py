import hashlib
import urllib.request
from urllib.parse import urlsplit
import json
import os
from pathlib import Path
import subprocess
import sys

REQUEST=".github/ci-requests/agent0616-qwen-core-retention.json"
EXPECTED=json.loads(r'''{"schema":"IWXA_WINDOWS_QWEN_CORE_RETENTION_REQUEST/1","commit":"af5c3e0ade26e1e00e6b50d66c5ccaf3c2f87525","tree":"b564352fdff845d3ab45c70badaedc06ac6d502c","scope":"exact-managed-qwen-acp-closed-retention-and-cold-restore","archive":"81234b13006160d5bd6b9ab2d5a072964d38796c83e23ee3395c626cb141458a","publish":false}''')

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
    assert event["ref"]=="refs/heads/ci/once/agent0616-qwen-core-retention/"+parent
    assert event["before"]==parent and event["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQUEST
    assert json.loads(Path(REQUEST).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("QWEN_RETENTION_PUBLIC_ADMISSION=PASS",flush=True)

def qualify():
    admit()
    src=Path("private-qwen-retention").resolve()
    assert git("rev-parse","HEAD",cwd=src)==EXPECTED["commit"]
    assert git("rev-parse","HEAD^{tree}",cwd=src)==EXPECTED["tree"]
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-qwen-retention-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    with (root/"setup.log").open("wb") as log:
        if subprocess.run([sys.executable,"-m","pip","install","-r","requirements.txt","-r","requirements-ci.txt"],cwd=src,stdout=log,stderr=subprocess.STDOUT,timeout=240).returncode:
            raise SystemExit("QWEN_RETENTION_TEST_DEPENDENCY=FAIL")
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
        raise SystemExit("QWEN_RETENTION_INPUTS=FAIL") from None
    if size!=75594158 or digest.hexdigest()!=EXPECTED["archive"]:
        raise SystemExit("QWEN_RETENTION_INPUTS=FAIL")
    print("QWEN_RETENTION_INPUTS=PASS",flush=True)
    env={**os.environ,"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PYTHONDONTWRITEBYTECODE":"1",
         "IWXA_QWEN_LEASE_ZIP":str(archive)}
    with (root/"result.log").open("wb") as log:
        rc=subprocess.run([sys.executable,"-B","-m","pytest","-q","-s","--tb=short","--basetemp",str(root/"fixture"),
            "tests/test_qwen_managed_retention_windows.py"],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600).returncode
    lines=(root/"result.log").read_text(encoding="utf-8",errors="replace").splitlines()
    expected={"QWEN_CORE_REJECTS_REMOVE_DURING_REAL_ACP=PASS","QWEN_REAL_CORE_REMOVE_RETENTION=PASS","QWEN_REAL_CORE_RESTORE_AND_PROFILE=PASS","QWEN_REAL_CORE_RESTORE_AND_ACP=PASS"}
    for line in lines:
        if line in expected:
            print(line,flush=True)
    import re
    for line in lines:
        m=re.search(r"(?:^|[\\/])test_qwen_managed_retention_windows\.py:(\d{1,3})(?::|$)",line.strip())
        if m:
            print("QWEN_RETENTION_TEST_LINE="+m.group(1),flush=True)
    for code in ("program_install_plan_changed_or_blocked","qwen_local_maintenance_refused","qwen_maintenance_needs_readback","ACP_UNSUPPORTED_PROTOCOL","ACP_PORT_UNAVAILABLE","acp_process_stop_unconfirmed",
                 "qwen_managed_maintenance_in_progress","qwen_installation_recheck_required"):
        if any(code in line for line in lines):
            print("QWEN_RETENTION_TEST_CATEGORY="+code,flush=True)
    if rc or not expected.issubset(set(lines)):
        raise SystemExit("QWEN_RETENTION_NATIVE_QUALIFICATION=FAIL")
    print("QWEN_RETENTION_NATIVE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
