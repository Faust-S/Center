import hashlib
import urllib.request
from urllib.parse import urlsplit
import json
import os
from pathlib import Path
import subprocess
import sys

REQUEST=".github/ci-requests/agent0616-goose-managed-launch.json"
EXPECTED=json.loads(r'''{"schema":"IWXA_WINDOWS_GOOSE_MANAGED_LAUNCH_REQUEST/1","commit":"52ba68db4528516858560212626d1505347ff9b2","tree":"8122d7136082e73006a724237b967fa19ffbb87c","scope":"native-owned-goose-version-and-help-only","archive":"1df27bbe5178123f29246f069865a7451e1d7a70d143cdae6e2f930078ce6a71","publish":false}''')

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
    assert event["ref"]=="refs/heads/ci/once/agent0616-goose-managed-launch/"+parent
    assert event["before"]==parent and event["after"]==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQUEST
    assert json.loads(Path(REQUEST).read_bytes())=={**EXPECTED,"prepared_sha":parent}
    print("GOOSE_LAUNCH_PUBLIC_ADMISSION=PASS",flush=True)

def qualify():
    admit()
    src=Path("private-goose-launch").resolve()
    assert git("rev-parse","HEAD",cwd=src)==EXPECTED["commit"]
    assert git("rev-parse","HEAD^{tree}",cwd=src)==EXPECTED["tree"]
    root=Path(os.environ["RUNNER_TEMP"])/("iwxa-goose-launch-"+os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    with (root/"setup.log").open("wb") as log:
        if subprocess.run([sys.executable,"-m","pip","install","-r","requirements.txt","-r","requirements-ci.txt"],cwd=src,stdout=log,stderr=subprocess.STDOUT,timeout=240).returncode:
            raise SystemExit("GOOSE_LAUNCH_TEST_DEPENDENCY=FAIL")
    archive=root/"goose-x86_64-pc-windows-msvc.zip"
    digest=hashlib.sha256()
    size=0
    class ApprovedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            p=urlsplit(newurl)
            if p.scheme!="https" or p.hostname not in {"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"}:
                raise ValueError("unapproved vendor redirect")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    req=urllib.request.Request("https://github.com/aaif-goose/goose/releases/download/v1.55.0/"+archive.name,
      headers={"User-Agent":"IWXA Windows qualification","Accept-Encoding":"identity"})
    try:
        with urllib.request.build_opener(ApprovedRedirect()).open(req,timeout=60) as stream, archive.open("xb") as f:
            while chunk:=stream.read(1024*1024):
                size+=len(chunk)
                if size>76483830:
                    raise ValueError("vendor size")
                digest.update(chunk)
                f.write(chunk)
    except (ValueError,OSError):
        raise SystemExit("GOOSE_LAUNCH_INPUTS=FAIL") from None
    if size!=76483830 or digest.hexdigest()!=EXPECTED["archive"]:
        raise SystemExit("GOOSE_LAUNCH_INPUTS=FAIL")
    print("GOOSE_LAUNCH_INPUTS=PASS",flush=True)
    env={**os.environ,"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PYTHONDONTWRITEBYTECODE":"1",
         "IWXA_GOOSEREAL_WINDOWS_ZIP":str(archive)}
    with (root/"result.log").open("wb") as log:
        rc=subprocess.run([sys.executable,"-B","-m","pytest","-q","-s","--tb=short","--basetemp",str(root/"fixture"),
            "tests/test_goose_managed_launch_windows.py"],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600).returncode
    lines=(root/"result.log").read_text(encoding="utf-8",errors="replace").splitlines()
    expected={"GOOSE_MANAGED_PROBE_BLOCKED_DURING_MAINTENANCE=PASS","GOOSE_REAL_MANAGED_PROBE_AND_OWNED_CLOSURE=PASS"}
    for line in lines:
        if line in expected:
            print(line,flush=True)
    import re
    for line in lines:
        m=re.search(r"(?:^|[\\/])test_goose_managed_launch_windows\.py:(\d{1,3})(?::|$)",line.strip())
        if m:
            print("GOOSE_LAUNCH_TEST_LINE="+m.group(1),flush=True)
    for code in ("goose_owned_compatibility_probe_unavailable","goose_owned_launch_identity_unverified",
                 "goose_owned_process_tree_stop_unconfirmed","goose_owned_launch_not_confirmed",
                 "managed_executable_busy","goose_install_readback_not_confirmed","program_install_consent_required"):
        if any(code in line for line in lines):
            print("GOOSE_LAUNCH_TEST_CATEGORY="+code,flush=True)
    if rc or not expected.issubset(set(lines)):
        raise SystemExit("GOOSE_LAUNCH_NATIVE_QUALIFICATION=FAIL")
    print("GOOSE_LAUNCH_NATIVE_QUALIFICATION=PASS",flush=True)


if __name__=="__main__":
    {"admit":admit,"qualify":qualify}[sys.argv[1]]()
