"""Run the existing original two-HTTPS-origin native witness, no private output."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status

PIN=json.loads(r'''{"agent":"cc0d04d7a56574def4f0c2dfddad10b0dfa0d2ee","agentTree":"388bdc36a4937c9520e1b8996fd6594e2cadc42f","core":"100dcb40bfb95fbdd495a6b91c92dbc379e6e035","coreTree":"6e6ab36a94bfe71fe4104573b7034e85127cc76d","priorRun":48884594033,"priorRequest":"df984f50ab3a9bab8871b69027d0fca3000cd20c","scope":"AGENT0613_ORIGINAL_LOCAL_MODEL_TRANSPORT_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
PREFIX="refs/heads/ci/once/agent0613-shared-model-native/"
REQUEST=".github/ci-requests/agent0613-shared-model-native.json"
MARKERS=(
    "T3_SHARED_MODEL_ORIGINAL_WINDOWS_GGUF_READY",
    "T3_SHARED_MODEL_TWO_HTTPS_ORIGINS_REAL_INFERENCE_PASS",
    "T3_SHARED_MODEL_COLD_SNAPSHOT_AND_REVOKED_ORIGIN_PASS",
    "T3_SHARED_MODEL_SAME_WEIGHTS_AND_CORE_RESTART_PASS",
)

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL,
                                   encoding="utf-8").strip()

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
    if os.name!="nt" or sys.version_info[:2]!=(3,12):return False
    core=Path(os.environ["GITHUB_WORKSPACE"])/"public-core/packages/t3-core"
    if (git("-C",str(core),"rev-parse","HEAD")!=PIN["core"]
        or git("-C",str(core),"rev-parse","HEAD^{tree}")!=PIN["coreTree"]
        or git("-C",str(core),"status","--porcelain","--untracked-files=all","--",".")):
        q.block("ORIGINAL_CORE_IDENTITY")
        return False
    for name,blob in (
        ("tests/t3-shared-agent-model-native.py","0110f04892fd324da4f9ae4a6cc40e8cf6338bc2"),
        ("tests/t3-shared-agent-model.browser.mjs","10f167d9e900fa489fa5408afcecf7142b66f1b6"),
        ("tests/t3-agent-local-model.test.mjs","f277933ef2268afae7224c47bfe6b6f0b1fdeb86"),
        ("integration-sources/bli1/policy.mjs","1b8e5ed3465d67a4f2528a23aa1b4af4a25efac7"),
    ):
        if git("-C",str(core),"rev-parse","HEAD:packages/t3-core/"+name)!=blob:
            q.block("ORIGINAL_CORE_WITNESS_IDENTITY")
            return False
    status("ORIGINAL_CORE_WITNESS_IDENTITY","PASS")
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):return False
    if git("-C",str(q.src),"rev-parse","HEAD:runtime/t3_local_model_share.py")!="f9b5d9b4582802ce2d019a139f169e8715be9baa":
        q.block("ORIGINAL_MODEL_PORT_IDENTITY")
        return False
    status("ORIGINAL_MODEL_PORT_IDENTITY","PASS")
    py=q.venv("agentqa",["requirements-ci.txt"])
    if py is None:return False
    node=shutil.which("node")
    npm=shutil.which("npm.cmd")
    if not node or not npm:return False
    cli=Path(npm).parent/"node_modules/npm/bin/npm-cli.js"
    if not cli.is_file():return False
    q.env["PLAYWRIGHT_BROWSERS_PATH"]=str(q.root/"playwright")
    if q.run("ORIGINAL_ADAPTER_REGRESSION",[node,"--test","tests/t3-agent-local-model.test.mjs"],
             cwd=core,timeout=180)[0]:return False
    if q.run("ORIGINAL_CORE_DEPS",[node,cli,"ci","--ignore-scripts","--no-audit","--no-fund"],
             cwd=core,timeout=900)[0]:return False
    if q.run("ORIGINAL_BROWSER_INSTALL",[node,core/"node_modules/playwright/cli.js","install","chromium"],
             cwd=core,timeout=900)[0]:return False
    if git("-C",str(core),"status","--porcelain","--untracked-files=all","--","."):
        q.block("ORIGINAL_CORE_SOURCE_CLEAN")
        return False
    status("ORIGINAL_CORE_SOURCE_CLEAN","PASS")
    code,out=q.run("ORIGINAL_SHARED_NATIVE_MODEL",
        [py,core/"tests/t3-shared-agent-model-native.py","--agent-root",q.src,"--core-root",core],
        timeout=2400,report=False)
    observed={m for m in MARKERS if m in set(out.splitlines())}
    for m in MARKERS:status(m,"PASS" if m in observed else "NOT_CONFIRMED")
    good=code==0 and observed==set(MARKERS)
    q.results["ORIGINAL_SHARED_NATIVE_MODEL"]=good
    status("ORIGINAL_SHARED_NATIVE_MODEL","PASS" if good else "TIMEOUT" if code==-2 else "FAIL")
    if not good:
        # Finite public owner error classes only; never raw model text, token,
        # browser console or private path.
        for reason in ("native_windows_required","original_model_bytes_not_verified",
            "original_model_not_ready","site_permission_not_saved",
            "original_model_restart_readback_failed","site_permissions_restart_readback_failed",
            "weights_changed_or_redownloaded","AGENT_LOCAL_PERMISSION_DENIED",
            "AGENT_LOCAL_UNAVAILABLE","TimeoutError","ERR_CONNECTION_REFUSED"):
            if reason in out:status("NATIVE_MODEL_FAILURE_REASON",reason)
    return good and all(q.results.values())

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
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-model-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        status("NATIVE_MODEL_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("REAL_SITE_ACCEPTANCE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("NATIVE_MODEL_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
