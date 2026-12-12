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

PIN=json.loads(r'''{"agent":"7127b06c2c46ef4fa158d8ddbbf5184f5a243bd9","agentTree":"7c1c356e2079e25c5a8947b93a003630c22749d7","core":"100dcb40bfb95fbdd495a6b91c92dbc379e6e035","coreTree":"6e6ab36a94bfe71fe4104573b7034e85127cc76d","registry":"22bbb5b9d02a2af53c984dd22a748ad1e4e0acef","registryBlob":"320dd7c5bb0b6d9c305368577370d67c2e59a5f0","catalogBlob":"b7b4f25e473d79c80b1a169919b8f727eab9a452","witnessBlob":"68ad536d9b23255e30ff3e5f0594de2722d473eb","browserBlob":"a9370ededd5ac957950a62e8e39d94246de68824","modelTestBlob":"bcaef0e96b30352ac6a813e03dd6c885173374fb","sharingUiBlob":"87995fecaaf3899250f0a7b7abb49dc272338f69","secondModelRevision":"8637628433dc3df4a2d363adc89e4c3917f299dc","secondModelSha":"c4a3dd037301b6ecea31d6da37f5cd793ead920dd5ddfe6d589294628d6ce66a","secondModelBytes":144811072,"priorRun":48951860900,"priorRequest":"bfe471309b2497b4d58e5f774a7e7980d9c99aca","finalSourceRun":48996301328,"finalSourceRequest":"6c3ce44437386041c84a1966b42203af691bb524","scope":"AGENT0613_TWO_REAL_LOCAL_GGUF_MODELS_SAME_ELEVEN_GRANTS_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
PREFIX="refs/heads/ci/once/agent0613-real-model-switch/"
REQUEST=".github/ci-requests/agent0613-real-model-switch.json"
MARKERS=(
    "TWO_PINNED_REAL_WEIGHT_FILES_READY",
    "FIRST_REAL_MODEL_TWO_CALLS",
    "SECOND_REAL_MODEL_TWO_CALLS_AND_STALE_REFUSAL",
    "SECOND_REAL_MODEL_COLD_TWO_CALLS",
    "FIRST_REAL_MODEL_RETURN_TWO_CALLS_AND_STALE_REFUSAL",
    "TWO_WEIGHT_FILES_UNCHANGED",
    "SWITCH_TEMPORARY_WITNESS_CLEANUP",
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
        if git("rev-parse","HEAD:.ci/agent0613-real-model-switch/"+name)!=PIN[key]:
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
    if q.run("SWITCH_WITNESS_PYTHON_PARSE",[py,"-m","py_compile",witness],timeout=60)[0]:return False
    if q.run("SWITCH_WITNESS_JS_PARSE",[node,"--check",witness.with_name("browser.mjs")],timeout=60)[0]:return False
    code,out=q.run("TWO_REAL_MODELS_NATIVE_SWITCH",
        [py,witness,"--agent-root",q.src,"--core-root",core],
        timeout=4200,report=False)
    observed={m for m in MARKERS if m in set(out.splitlines())}
    for m in MARKERS:status(m,"PASS" if m in observed else "NOT_CONFIRMED")
    good=code==0 and observed==set(MARKERS)
    q.results["TWO_REAL_MODELS_NATIVE_SWITCH"]=good
    status("TWO_REAL_MODELS_NATIVE_SWITCH","PASS" if good else "TIMEOUT" if code==-2 else "FAIL")
    if not good:
        # Finite public owner error classes only; never raw model text, token,
        # browser console or private path.
        for reason in ("native_windows_required","original_model_bytes_not_verified",
            "original_model_not_ready","site_permission_not_saved",
            "original_model_restart_readback_failed","site_permissions_restart_readback_failed",
            "weights_changed_or_redownloaded","canonical_desktop_catalog_mismatch",
            "actual_switch_http_matrix_mismatch","second_architecture_mismatch","first_architecture_mismatch",
            "model_response_pin_mismatch","selected_pin_mismatch","switched_model_not_ready",
            "grant_changed_by_selection","grant_changed_on_restart","model_identity_unchanged",
            "cold_model_identity_changed","original_model_return_pin_changed",
            "basic_model_download_transport_failed","basic_model_download_size_invalid",
            "basic_model_download_digest_invalid",
            "unexpected_model_call_count","unexpected_model_route","cold_grant_readback_failed",
            "cold_model_pin_changed","independent_grants_missing","permission_save_failed",
            "plaintext_grant_persisted","model_pin_mismatch","model_bytes_changed",
            "actual_synthetic_https_visits_missing","unexpected_browser_authority",
            "ERR_NAME_NOT_RESOLVED","ERR_CERT_AUTHORITY_INVALID","ERR_CERT_COMMON_NAME_INVALID",
            "expected original adapter success","expected original adapter denial","AGENT_LOCAL_PERMISSION_DENIED",
            "AGENT_LOCAL_UNAVAILABLE","TimeoutError","ERR_CONNECTION_REFUSED"):
            if reason in out:status("REAL_MODEL_SWITCH_FAILURE_REASON",reason)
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
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-real-model-switch-",dir=os.environ["RUNNER_TEMP"]))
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
        status("ADDITIONAL_MODEL_REAL_WEIGHT_SWITCH","PASS" if ok and clean else "NOT_CONFIRMED")
        status("REMOTE_MODEL_SHARING","NOT_ENABLED")
        status("DOMAIN_RESULT_EXCHANGE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("REAL_MODEL_SWITCH_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
