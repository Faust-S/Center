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

PIN=json.loads(r'''{"agent":"cc0d04d7a56574def4f0c2dfddad10b0dfa0d2ee","agentTree":"388bdc36a4937c9520e1b8996fd6594e2cadc42f","platformSource":"100dcb40bfb95fbdd495a6b91c92dbc379e6e035","platformTree":"6e6ab36a94bfe71fe4104573b7034e85127cc76d","platformArtifact":16537559858,"nativeSource":"7e8a0e76172fba63f8079390da5b52897be06116","nativeTree":"7abcb779001742afdc370e6eb6f6c29c64c7df17","nativePackageTree":"7702fdb1a9bde17397bc10d2642c26c585510960","nativeSourceTree":"324571439433cfb7ffe20877dbec78c56eae1d15","scope":"AGENT0613_FIRST_INTEGRATION_ENGINEERING_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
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
    "tests/test_t3_local_model_share.py",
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
    if (git("-C",str(core),"rev-parse","HEAD")!=PIN["nativeSource"]
            or git("-C",str(core),"rev-parse","HEAD^{tree}")!=PIN["nativeTree"]
            or git("-C",str(core),"rev-parse","HEAD:packages/t3-core")!=PIN["nativePackageTree"]
            or git("-C",str(core),"rev-parse","HEAD:packages/t3-core/src")!=PIN["nativeSourceTree"]
            or git("-C",str(core),"status","--porcelain","--untracked-files=all","--",".")):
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
    if not good:
        # Report only fixed public failure codes, never raw private logs.
        allowed=("PLATFORM_OWNER_PS_PARSE","PLATFORM_OWNER_FUNCTION_IDENTITY",
                 "PLATFORM_OWNER_PIN","PLATFORM_OWNER_STAGE_EXISTS",
                 "PLATFORM_OWNER_BAD_ARCHIVE_NOT_REFUSED","PLATFORM_OWNER_KERNEL_IDENTITY",
                 "PLATFORM_OWNER_DIST_COUNT","original_t3_044_stable_platform_identity_changed",
                 "original_t3_044_platform_archive_hash_changed",
                 "original_t3_044_platform_input_missing",
                 "original_t3_g4_exact_qualified_t2_archive_required",
                 "original_t3_044_platform_manifest_identity_changed",
                 "original_t3_044_archive_inventory","original_t3_044_manifest_path",
                 "original_t3_044_manifest_file_missing","original_t3_044_manifest_file_changed",
                 "original_t3_044_dist_copy_changed","original_t3_044_dist_inventory")
        for reason in allowed:
            if reason in out:status("PLATFORM_OWNER_FAILURE_REASON",reason)
        return False
    status("PLATFORM_OWNER_PIN","PASS")
    node=shutil.which("node")
    npm=shutil.which("npm.cmd")
    if not node or not npm:return False
    cli=Path(npm).parent/"node_modules/npm/bin/npm-cli.js"
    if not cli.is_file():return False
    if q.run("PLATFORM_ORIGINAL_DEPS",[node,cli,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=core,timeout=900)[0]:
        return False
    # Exercise the original owner boundary: the exact portable web Host
    # contains BLI and must not be admitted to the desktop Agent.
    builder=core/"scripts/build-original-agent-one-dist.mjs"
    args=[node,builder,"--qualified-kernel-dist",stage/"kernel",
          "--agent-profile",q.src/"config/original-t2-agent-product.json"]
    code,negative=q.run("PORTABLE_HOST_REFUSAL",args+["--t3-build",stage/"t3-platform-dist",
        "--output",stage/"forbidden-dist","--receipt",stage/"forbidden.json",
        "--desktop-agent-control"],cwd=core,timeout=600,report=False)
    rejected=(code!=0 and "T3_D1_DIST_DESKTOP_AGENT_WEBGPU_WORKER_FORBIDDEN" in negative
              and not (stage/"forbidden-dist").exists() and not (stage/"forbidden.json").exists())
    q.results["PORTABLE_HOST_REFUSAL"]=rejected
    status("PORTABLE_HOST_REFUSAL","PASS" if rejected else "FAIL")
    if not rejected:
        for reason in ("T3_AGENT_ONE_DIST_OWNING_AGENT_PRODUCT_PROFILE_INVALID",
                       "T3_AGENT_ONE_DIST_ORIGINAL_QUALIFIED_ASSEMBLY_REQUIRED",
                       "T3_D1_DIST_DESKTOP_AGENT_WEBGPU_WORKER_FORBIDDEN"):
            if reason in negative:status("OWNER_REFUSAL_REASON",reason)
        return False
    if q.run("T3_044_AUTONOMY_REGRESSION",[node,"--test",
        "tests/t3-domain-offline.test.mjs","tests/t3-domain-storage-permission.test.mjs"],
        cwd=core,timeout=600)[0]:return False
    if q.run("T3_044_EXCHANGE_REGRESSION",[node,core/"node_modules/vitest/vitest.mjs","run",
        "--config","vitest.t3-product.config.mjs","tests/exchange/exchange-entry-scope.dom.test.tsx"],
        cwd=core,timeout=600)[0]:return False
    if q.run("ORIGINAL_NATIVE_HOST_BUILD",[node,cli,"run","build"],cwd=core,timeout=1200)[0]:
        return False
    native_dist=core/"dist"
    if (not all((native_dist/p).is_file() for p in ("signed-workspace.html","isolated-signed-workspace.html","trusted-kernel-realm.html"))
        or any((native_dist/"assets").rglob("model-worker-*.js"))
        or git("-C",str(core),"status","--porcelain","--untracked-files=all","--",".")):
        q.block("NATIVE_HOST_BOUNDARY")
        return False
    status("NATIVE_HOST_BOUNDARY","PASS")
    code,raw=q.run("ORIGINAL_AGENT_ONE_DIST",args+["--t3-build",native_dist,
        "--output",stage/"agent-dist","--receipt",stage/"receipt.json","--desktop-agent-control"],
        cwd=core,timeout=600,report=False)
    q.results["ORIGINAL_AGENT_ONE_DIST"]=code==0
    status("ORIGINAL_AGENT_ONE_DIST","PASS" if code==0 else "FAIL")
    if code:
        for reason in ("T3_AGENT_ONE_DIST_OWNING_AGENT_PRODUCT_PROFILE_INVALID",
                       "T3_AGENT_ONE_DIST_ORIGINAL_QUALIFIED_ASSEMBLY_REQUIRED",
                       "T3_AGENT_ONE_DIST_ORIGINAL_T2_DOMAIN_VALIDATION_FAILED",
                       "T3_D1_DIST_DESKTOP_AGENT_WEBGPU_WORKER_FORBIDDEN",
                       "T3_D1_DIST_ORIGINAL_AGENT_D6_SCHEMA_CONFLICT",
                       "T3_D1_DIST_ORIGINAL_AGENT_D6_ATOMIC_OPERATION_CONFLICT",
                       "T3_D1_DIST_ORIGINAL_KERNEL_CHANGED"):
            if reason in raw:status("OWNER_REFUSAL_REASON",reason)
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
