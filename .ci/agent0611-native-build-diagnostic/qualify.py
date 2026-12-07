"""Exact native build and Rust diagnostics. No raw private output or delivery."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status
PIN=json.loads("{\"agent\":\"196e1afa1b417c8a3f91a0a1a6c74fdf9f1bdd88\",\"agentTree\":\"10939033ecc1f57aeba0c59d580c416e69337289\",\"scope\":\"AGENT0611_NATIVE_BUILD_RUST_DIAGNOSTIC\",\"installedAccepted\":false,\"publish\":false}")
REQUEST=".github/ci-requests/agent0611-native-build-diagnostic.json"
PREFIX="refs/heads/ci/once/agent0611-native-build-diagnostic/"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})

def diag(q,label,output,code):
    status(label+"_EXIT",int(code))
    # ANSI removal is local. Never emit arbitrary diagnostic strings.
    out=re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]","",output)
    markers={
        "ACTIVITY_RECEIPT_REQUIRED":r"Original Activity sources required",
        "ACTIVITY_SOURCE_SELECTION":r"SOURCE_(?:SELECTION_EMPTY|REQUIRED_PATH_MISSING|GIT_OPERATION_FAILED|OUTPUT_HAS_UNDECLARED_FILES|BYTES_CHANGED|BLOB_CHANGED)",
        "VITE_RESOLUTION":r"failed to resolve import|Could not resolve|Rollup failed to resolve",
        "VITE_BUILD_ERROR":r"error during build|Build failed",
        "CARGO_LOCK":r"lock file .* needs to be updated|lock file .* needs to be updated but --locked",
        "CARGO_RESOLUTION":r"failed to select a version|no matching package named",
        "CARGO_NETWORK":r"failed to download|failed to get .* as a dependency|failed to fetch",
        "CARGO_CUSTOM_BUILD":r"failed to run custom build command",
        "CARGO_COMPILE":r"could not compile",
        "CARGO_LINK":r"linking with .* failed|fatal error LNK[0-9]+",
        "CARGO_LINKER_MISSING":r"linker .* not found",
        "TAURI_ASSET":r"frontendDist.*(?:does not exist|not found)|The \x60frontendDist\x60",
        "RUST_TEST_FAILURE":r"test result: FAILED",
        "RUST_PANIC":r"panicked at",
        "WINDOWS_PATH_LENGTH":r"filename or extension is too long|os error 206",
        "WINDOWS_DISK_SPACE":r"not enough space on the disk|os error 112",
        "WINDOWS_ACCESS":r"Access is denied|os error 5",
    }
    for key,pattern in markers.items():
        if re.search(pattern,out,re.I):status(label+"_REASON",key)
    for error in sorted(set(re.findall(r"\b(?:TS[0-9]{4,5}|E[0-9]{4}|LNK[0-9]{4})\b",out)))[:25]:
        status(label+"_ERROR_CODE",error)
    if label.startswith(("RUST","TAURI")):
        for result in re.finditer(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",out):
            status(label+"_TEST_COUNTS",":".join(result.groups()))
        locations=set()
        for m in re.finditer(r"(?m)(?:-->\s*|panicked at\s+)([^\r\n]+?):(\d{1,7}):(\d{1,5})(?::|\s|$)",out):
            for cwd in ("desktop/src-tauri","desktop",""):
                val=q.coordinate(*m.groups(),cwd=cwd)
                if val:locations.add(val);break
        for val in sorted(locations)[:50]:status(label+"_LOCATION",val)
        status(label+"_LOCATIONS",len(locations))

def run(q,token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):return False
    if os.environ.get("QUALIFICATION_GROUP")=="python-addressed":
        py=q.venv("addressqa",["requirements-ci.txt"])
        if py is None:return False
        # Recheck the whole corrected modules, not just the formerly failing cases.
        files=["tests/test_interactive_task_retry_claim.py","tests/test_agent05_release_identity.py","tests/test_agent066_installed_python_bytecode.py"]
        if not all(p in q.files for p in files):return False
        q.pytest("ADDRESSED_CORE_REGRESSION",py,files,timeout=600)
        return all(q.results.values())
    desktop=q.src/"desktop"
    node=shutil.which("node"); npm=shutil.which("npm.cmd"); cargo=shutil.which("cargo")
    if not node or not npm or not cargo:
        q.block("NATIVE_TOOLCHAIN");return False
    npmcli=Path(npm).parent/"node_modules/npm/bin/npm-cli.js"
    if not npmcli.is_file():
        q.block("NATIVE_TOOLCHAIN");return False
    def stage(label,args,*,cwd=desktop,timeout=600,env=None):
        code,out=q.run(label,args,cwd=cwd,timeout=timeout,env=env)
        if code or label=="RUST_TESTS":diag(q,label,out,code)
        return code==0
    if not stage("DESKTOP_NPM_CI",[node,npmcli,"ci","--ignore-scripts","--no-audit","--no-fund"]):return False
    if "desktop/modeling-native/package-lock.json" not in q.files:
        q.block("NATIVE_LOCK");return False
    if not stage("NATIVE_INSTALL",[node,npmcli,"run","modeling:ci"]):return False
    if not stage("NATIVE_BUILD_GATE",[node,"--input-type=module","-e","import {requireNativeModeling} from './modeling-native/build-gate.mjs';requireNativeModeling();"]):return False
    if not stage("ACTIVITY_SOURCE_PREPARE",[node,q.src/"scripts/prepare-public-modules.mjs","--only-activity","--fetch"],cwd=q.src):return False
    if not stage("ACTIVITY_SOURCE_VERIFY",[node,q.src/"scripts/prepare-public-modules.mjs","--only-activity","--check"],cwd=q.src):return False
    if not stage("DESKTOP_TYPECHECK",[node,desktop/"node_modules/typescript/bin/tsc","--noEmit"],timeout=300):return False
    if not stage("FULL_DESKTOP_BUILD",[node,npmcli,"run","build"],timeout=1200):return False
    try:
        data=json.loads((desktop/"dist/modeling-native-build.json").read_text(encoding="utf-8"))
        good=data.get("schema")=="IWXA_MODELING_NATIVE_BUILD/1" and data.get("ready") is True and (desktop/"dist/index.html").is_file()
    except (OSError,ValueError,TypeError):
        good=False
    status("FULL_DESKTOP_RECEIPT","PASS" if good else "FAIL")
    q.results["FULL_DESKTOP_RECEIPT"]=good
    if not good:return False
    env=dict(q.env);env.pop("TAURI_CONFIG",None);env["CARGO_TERM_COLOR"]="never"
    status("RUST_FRONTEND_PROFILE","NATIVE")
    tests=stage("RUST_TESTS",[cargo,"test","--locked","--manifest-path",desktop/"src-tauri/Cargo.toml"],timeout=1800,env=env)
    # Native binary build can distinguish compile failure from a failing unit
    # test. It is never treated as compensating for a failed test suite.
    built=stage("TAURI_BUILD",[node,desktop/"node_modules/@tauri-apps/cli/tauri.js","build","--no-bundle","--ci"],timeout=2400,env=env)
    status("INSTALLED_GUI","NOT_RUN")
    return tests and built and all(q.results.values())

def main():
    if not admit():status("ADMISSION","FAIL");return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent0611-build-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root);ok=run(q,token)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        status("NATIVE_BUILD_DIAGNOSTIC","ERROR")
    finally:
        del token
        clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("NATIVE_BUILD_DIAGNOSTIC","PASS" if ok and clean else "FAIL")
    status("PRODUCT_ACCEPTED","false")
    return 0 if ok and clean else 1

if __name__=="__main__":sys.exit(main())
