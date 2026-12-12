"""Exact public owner adapter and eleven synthetic browser origins against private native Agent."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status

PIN=json.loads(r'''{"agent":"84a0903963586aebd674d45627580b66cc84c207","agentTree":"a2394e8b2e35fb8460ee22ccb30adf9bd3d0231d","core":"100dcb40bfb95fbdd495a6b91c92dbc379e6e035","coreTree":"6e6ab36a94bfe71fe4104573b7034e85127cc76d","registry":"22bbb5b9d02a2af53c984dd22a748ad1e4e0acef","registryBlob":"320dd7c5bb0b6d9c305368577370d67c2e59a5f0","catalogBlob":"b7b4f25e473d79c80b1a169919b8f727eab9a452","witnessBlob":"362dfe9854983b5c265f61aa55f320f464a9880c","browserBlob":"6f9365060bb1972602f47ef0b949bad079b207cb","priorRun":48949297694,"priorRequest":"0c688a97e2f107a22d7be0c977cea4507ce9940c","originalNativeRun":48887757130,"scope":"AGENT0613_DYNAMIC_LOCAL_MODEL_AND_CANONICAL_LOOPBACK_TLS_BROWSER_ONLY","publish":false,"productAccepted":false,"independentAccepted":false,"modelTestBlob":"bcaef0e96b30352ac6a813e03dd6c885173374fb","sharingUiBlob":"87995fecaaf3899250f0a7b7abb49dc272338f69","failedRun":48950910075}''')
PREFIX="refs/heads/ci/once/agent0613-eleven-browser/"
REQUEST=".github/ci-requests/agent0613-eleven-browser.json"
MARKERS=(
    "ELEVEN_PINNED_REAL_MODEL_READY",
    "ELEVEN_BROWSER_UNGRANTED_11_DENIED",
    "ELEVEN_UNGRANTED_BROWSER_DENIAL",
    "ELEVEN_BROWSER_WARM_121_MATRIX_PASS",
    "ELEVEN_REAL_INFERENCE_CALLS_CONFIRMED",
    "ELEVEN_BROWSER_COLD_11_PASS",
    "ELEVEN_COLD_GRANTS_CONFIRMED",
    "ELEVEN_BROWSER_CHANGED_12_PASS",
    "ELEVEN_REVOKE_ROTATE_ISOLATION_CONFIRMED",
    "ELEVEN_SAME_MODEL_BYTES_CONFIRMED",
    "ELEVEN_TEMPORARY_WITNESS_CLEANUP",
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
    for name,key in (("witness.py","witnessBlob"),("browser.mjs","browserBlob")):
        if git("rev-parse","HEAD:.ci/agent0613-eleven-browser/"+name)!=PIN[key]:
            q.block("BROWSER_WITNESS_IDENTITY")
            return False
    status("BROWSER_WITNESS_IDENTITY","PASS")
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):return False
    if git("-C",str(q.src),"rev-parse","HEAD:desktop/src/domain-integration-control.tsx")!=PIN["catalogBlob"]:
        q.block("CANONICAL_CATALOG_IDENTITY")
        return False
    status("CANONICAL_CATALOG_IDENTITY","PASS")
    for path,key in (("tests/test_t3_local_model_share.py","modelTestBlob"),
                     ("desktop/src/t3-model-sharing.tsx","sharingUiBlob")):
        if git("-C",str(q.src),"rev-parse","HEAD:"+path)!=PIN[key]:
            q.block("MODEL_SELECTION_INPUT_IDENTITY")
            return False
    status("MODEL_SELECTION_INPUT_IDENTITY","PASS")
    if git("-C",str(q.src),"rev-parse","HEAD:runtime/t3_local_model_share.py")!="f9b5d9b4582802ce2d019a139f169e8715be9baa":
        q.block("ORIGINAL_MODEL_PORT_IDENTITY")
        return False
    status("ORIGINAL_MODEL_PORT_IDENTITY","PASS")
    py=q.venv("agentqa",["requirements-ci.txt"])
    if py is None:return False
    label="DYNAMIC_LOCAL_MODEL_HTTP"
    if not q.pytest(label,py,["tests/test_t3_local_model_share.py"],native=True,timeout=600):
        return False
    try:
        cases=list(ET.parse(q.logs/(label+".xml")).iter("testcase"))
        exact=len(cases)==9 and all(c.find("failure") is None and c.find("error") is None and c.find("skipped") is None for c in cases)
    except (OSError,ET.ParseError):
        exact=False
    status("DYNAMIC_LOCAL_MODEL_HTTP_EXACT_CASES","PASS" if exact else "FAIL")
    if not exact:return False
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
    witness=Path(__file__).resolve().with_name("witness.py")
    code,out=q.run("CANONICAL_ELEVEN_NATIVE_MODEL",
        [py,witness,"--agent-root",q.src,"--core-root",core],
        timeout=4200,report=False)
    observed={m for m in MARKERS if m in set(out.splitlines())}
    for m in MARKERS:status(m,"PASS" if m in observed else "NOT_CONFIRMED")
    good=code==0 and observed==set(MARKERS)
    q.results["CANONICAL_ELEVEN_NATIVE_MODEL"]=good
    status("CANONICAL_ELEVEN_NATIVE_MODEL","PASS" if good else "TIMEOUT" if code==-2 else "FAIL")
    if not good:
        # Finite public owner error classes only; never raw model text, token,
        # browser console or private path.
        for reason in ("native_windows_required","original_model_bytes_not_verified",
            "original_model_not_ready","site_permission_not_saved",
            "original_model_restart_readback_failed","site_permissions_restart_readback_failed",
            "weights_changed_or_redownloaded","canonical_desktop_catalog_mismatch",
            "actual_core_http_matrix_mismatch","denial_not_observed_at_core","unexpected_http_observation",
            "unexpected_model_call_count","unexpected_model_route","cold_grant_readback_failed",
            "cold_model_pin_changed","independent_grants_missing","permission_save_failed",
            "plaintext_grant_persisted","model_pin_mismatch","model_bytes_changed",
            "actual_synthetic_https_visits_missing","unexpected_browser_authority",
            "ERR_NAME_NOT_RESOLVED","ERR_CERT_AUTHORITY_INVALID","ERR_CERT_COMMON_NAME_INVALID",
            "expected original adapter success","expected original adapter denial","AGENT_LOCAL_PERMISSION_DENIED",
            "AGENT_LOCAL_UNAVAILABLE","TimeoutError","ERR_CONNECTION_REFUSED"):
            if reason in out:status("ELEVEN_BROWSER_FAILURE_REASON",reason)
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
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-eleven-browser-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        status("NATIVE_MODEL_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("LIVE_SITE_ACCEPTANCE","NOT_RUN")
        status("FULL_ASSISTANT_UI","NOT_RUN")
        status("OTHER_REAL_MODEL_WEIGHTS","NOT_RUN")
        status("REMOTE_MODEL_SHARING","NOT_ENABLED")
        status("DOMAIN_RESULT_EXCHANGE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("ELEVEN_BROWSER_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
