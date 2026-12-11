"""Use the existing qualification owner for the first 0.6.13 source delta."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status

PIN=json.loads(r'''{"agent":"37a64792acc9e97418ef66e668fa2907bb6a26b7","agentTree":"585c6b53112370dceffa512f60ab0c9689bb7a5b","platformSource":"100dcb40bfb95fbdd495a6b91c92dbc379e6e035","platformTree":"6e6ab36a94bfe71fe4104573b7034e85127cc76d","platformArtifact":16537559858,"scope":"AGENT0613_FIRST_INTEGRATION_ENGINEERING_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
PREFIX="refs/heads/ci/once/agent0613-first-integration/"
REQUEST=".github/ci-requests/agent0613-first-integration.json"
CORE_TESTS=(
    "tests/test_agent04_product_version.py",
    "tests/test_setup_core_release.py",
    "tests/test_agent0610_t3_041_adoption.py",
    "tests/test_agent06_t3_setup_payload.py",
    "tests/test_agent06_t3_installed_kernel_origin.py",
    "tests/test_t3_kernel_candidate.py",
    "tests/test_t2_domain_atomic_workspace.py",
    "tests/test_t2_domain_exchange_v1.py",
    "tests/test_t2_domain_file_bridge.py",
    "tests/test_t2_domain_receipt_match.py",
)

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL,encoding="utf-8").strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]
    head=git("rev-parse","HEAD")
    if (os.environ.get("GITHUB_REPOSITORY")!="Faust-S/Center"
        or os.environ.get("GITHUB_EVENT_NAME")!="push"
        or os.environ.get("GITHUB_RUN_ATTEMPT")!="1"
        or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"
        or not ref.startswith(PREFIX)):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent))
        and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent
        and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})

def run(q,token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):
        return False
    if sys.version_info[:2]!=(3,12) or os.name!="nt":
        return False
    group=os.environ["QUALIFICATION_GROUP"]
    if group=="desktop":
        return q.desktop()
    if group not in ("core","platform"):
        return False
    py=q.venv("agentqa",["requirements-ci.txt"])
    if py is None:
        return False
    if group=="core":
        return q.pytest("ADDRESSED_CORE_REGRESSION",py,CORE_TESTS,timeout=1800)
    core=Path(os.environ["GITHUB_WORKSPACE"])/"knowledge-owner/packages/t3-core"
    if (git("-C",str(core),"rev-parse","HEAD")!=PIN["platformSource"]
            or git("-C",str(core),"rev-parse","HEAD^{tree}")!=PIN["platformTree"]
            or git("-C",str(core),"rev-parse","HEAD:packages/t3-core")!="a1ea4a5939b409572f8c5c6b4410031728e70665"):
        q.block("PLATFORM_SOURCE_IDENTITY")
        return False
    stage=q.root/"t3-platform"
    archive=Path(os.environ["RUNNER_TEMP"])/"iwxa0613-platform-inputs.zip"
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    helper=Path(__file__).with_name("verify-platform.ps1")
    code,out=q.run("PLATFORM_OWNER_IMPORT",[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",helper,"-Agent",q.src,"-Platform",archive,"-Core",core,"-Stage",stage],timeout=180,report=False)
    good=code==0 and {"PLATFORM_OWNER_IMPORT=PASS","PLATFORM_OWNER_TAMPER_REFUSAL=PASS"}.issubset(set(out.splitlines()))
    q.results["PLATFORM_OWNER_IMPORT"]=good
    status("PLATFORM_OWNER_IMPORT","PASS" if good else "FAIL")
    status("PLATFORM_OWNER_TAMPER_REFUSAL","PASS" if good else "NOT_CONFIRMED")
    if not good:return False
    node=shutil.which("node")
    npm=shutil.which("npm.cmd")
    if not node or not npm:return False
    cli=Path(npm).parent/"node_modules/npm/bin/npm-cli.js"
    if not cli.is_file():return False
    if q.run("PLATFORM_ORIGINAL_DEPS",[node,cli,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=core,timeout=900)[0]:
        return False
    if q.run("ORIGINAL_AGENT_ONE_DIST",[node,core/"scripts/build-original-agent-one-dist.mjs","--qualified-kernel-dist",stage/"kernel","--agent-profile",q.src/"config/original-t2-agent-product.json","--t3-build",stage/"t3-platform-dist","--output",stage/"agent-dist","--receipt",stage/"receipt.json","--desktop-agent-control"],cwd=core,timeout=600)[0]:
        return False
    q.env.update(IWXA_T3_044_ASSEMBLY_ROOT=str(stage),IWXA_T3_044_SOURCE_ROOT=str(core))
    return q.pytest("ORIGINAL_AGENT_PLATFORM_ADMISSION",py,["tests/test_agent0610_t3_041_adoption.py"],native=True,timeout=1200) and all(q.results.values())

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None
    ok=False
    clean=True
    try:
        if not admit():
            status("ADMISSION","FAIL")
            return 1
        status("ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        status("FIRST_INTEGRATION_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("GROUP_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
