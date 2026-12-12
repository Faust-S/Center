"""Qualify exact tracked-byte admission using synthetic Git owners only. No private T3 access or product assembly."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import zipfile
import base64
import urllib.request
import xml.etree.ElementTree as ET

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_NATIVE_OWNER_TRACKED_BYTES_SOURCE_ONLY","agent":"d64580ac778eb7add8c1636d4be52453cf109e45","agentTree":"34054b0d29263bc7dd7e2e01a35a24ef159ac2dd","agentParent":"a00f290df626f8e39ba9e2bb435c4a0704823036","blobs":{"tests/test_agent0613_native_owner_exact_bytes.py":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","qualification/agent0613/protected-lifecycle-graph-checkpoint.json":"ad3fba722c367c56df4191c3cf5d93232983d975"},"tests":{"test_agent0613_native_owner_exact_bytes.py":7,"test_agent06_t3_setup_payload.py":7,"test_agent0613_protected_prebind_package.py":3,"test_t3_kernel_candidate.py":11},"privateT3Checkout":false,"privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"installedQualification":false,"productionGuardBlob":"772cd65ef8ff7308dcf451b7600d565fdd3379b5","diagnosticRun":49032428185}''')
BASE = "a1d3046f0534363afa24397c864daaf094d6d373"
PREFIX = "refs/heads/ci/once/agent067-protected-history/"
REQ = ".github/ci-requests/agent0613-exact-native-owner-payload-crlf.json"
WF = ".github/workflows/agent0613-exact-native-owner-payload-crlf.yml"
SCRIPT = ".ci/agent0613-exact-native-owner-payload-crlf/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-exact-native-owner-payload-crlf"
INPUTS = "qualification/agent0613/original-inputs"
ARCHIVE = INPUTS + "/iwxa-kernel-k036-protected-history-20261204-candidate.3.zip"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2)
        stream.write("\n")

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
        stderr=subprocess.DEVNULL, encoding="utf-8", timeout=30).strip()

def admit():
    env = os.environ
    ref = env["GITHUB_REF"]
    parent = ref[len(PREFIX):]
    head = git(REQUEST, "rev-parse", "HEAD")
    event = read(Path(env["GITHUB_EVENT_PATH"]))
    need(env.get("GITHUB_ACTIONS") == "true" and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and env.get("GITHUB_REPOSITORY") == "Faust-S/Center" and env.get("GITHUB_EVENT_NAME") == "push"
        and env.get("GITHUB_RUN_ATTEMPT") == "1" and sys.version_info[:2] == (3,12)
        and ref.startswith(PREFIX) and bool(re.fullmatch("[a-f0-9]{40}", parent))
        and event.get("before") == parent and event.get("after") == head == env["GITHUB_SHA"]
        and event.get("ref") == ref and all(event.get(k) is False for k in ("created","deleted","forced"))
        and git(REQUEST,"rev-list","--parents","-n","1","HEAD") == head+" "+parent
        and git(REQUEST,"rev-parse",parent+"^") == BASE
        and set(git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent).splitlines())
            == {"A\t"+WF,"A\t"+SCRIPT}
        and git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent,head) == "A\t"+REQ
        and not git(REQUEST,"status","--porcelain","--untracked-files=all")
        and read(REQUEST/REQ) == dict(PIN,preparedSha=parent), "ADMISSION_REFUSED")
    print("ADMISSION=PASS", flush=True)

def exact(root, commit, tree):
    need(git(root,"rev-parse","HEAD")==commit and git(root,"rev-parse","HEAD^{tree}")==tree
        and not git(root,"status","--porcelain","--untracked-files=all"), "EXACT_CHECKOUT_REQUIRED")

def run(args, cwd, name, timeout=360, allow_fail=False):
    with (OUT/(name+".log")).open("xb") as log:
        proc = subprocess.run([str(a) for a in args], cwd=cwd, stdout=log,
            stderr=subprocess.STDOUT, check=False, timeout=timeout,
            env={k:v for k,v in os.environ.items() if k.lower()!="psmodulepath"} if str(args[0]).lower().endswith("powershell.exe") else None)
    if not allow_fail:
        need(proc.returncode==0, name+"_FAILED")
    return proc.returncode




def verify():
    admit()
    need(os.name=="nt","WINDOWS_REQUIRED")
    OUT.mkdir(mode=0o700)
    agent=WORK/"private-agent"
    exact(agent,PIN["agent"],PIN["agentTree"])
    need(git(agent,"rev-parse","HEAD^")==PIN["agentParent"]
        and set(git(agent,"diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines())==set(PIN["blobs"])
        and all(git(agent,"rev-parse","HEAD:"+k)==v for k,v in PIN["blobs"].items()),"EXACT_CHANGED_FILES")
    need(git(agent,"rev-parse","HEAD:tools/t3_one_core_payload.py")==PIN["productionGuardBlob"],"ORIGINAL_GUARD_CHANGED")
    counts={}
    for pattern,count in PIN["tests"].items():
        label="TEST_"+pattern[:-3].upper()
        rc=run([sys.executable,"-B","-m","unittest","discover","-s","tests","-p",pattern],agent,label,allow_fail=True)
        raw=(OUT/(label+".log")).read_text(encoding="utf-8",errors="replace")
        if rc:
            # Never print raw private traceback, paths, source, or values.
            # The new suite exercises only synthetic Git fixture names.
            print("FAILED_SUITE="+pattern,flush=True)
            for kind,name in re.findall(r"(?m)^(FAIL|ERROR): (test_[a-z0-9_]+)\b",raw):
                print("FAILED_TEST="+kind+":"+name,flush=True)
            for kind in sorted(set(re.findall(r"(?m)^([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)):",raw))):
                print("FAILURE_CLASS="+kind,flush=True)
            for code in sorted(set(re.findall(r"agent06_original_t3_[a-z0-9_]+",raw))):
                print("ADMISSION_REASON="+code,flush=True)
            for count_line in re.findall(r"(?m)^FAILED \(.*?\)$",raw):
                if re.fullmatch(r"FAILED \((?:(?:failures|errors|skipped)=[0-9]+(?:, )?)+\)",count_line):
                    print(count_line,flush=True)
            print("ASSERTION_NOT_RAISED="+str("not raised" in raw).lower(),flush=True)
            need(False,label+"_FAILED")
        values=re.findall(r"(?m)^Ran ([1-9][0-9]*) tests? in ",raw)
        need(values==[str(count)] and re.search(r"(?m)^OK\s*$",raw),"UNIT_TEST_INVENTORY")
        counts[pattern]=count
        print(label+"=PASS:"+str(count),flush=True)
    exact(agent,PIN["agent"],PIN["agentTree"])
    record={"schema":"IWXA_AGENT0613_NATIVE_OWNER_EXACT_BYTES_V1","status":"PASS_SOURCE_ADMISSION_ONLY",
        "agent":PIN["agent"],"agentTree":PIN["agentTree"],"blobs":PIN["blobs"],"tests":counts,
        "fixture":"DISPOSABLE_SYNTHETIC_GIT_OWNER_NOT_ORIGINAL_T3",
        "checks":{"allOriginalProfileSelections":5,"ignoredSourceRefused":True,
            "nonPayloadIgnoredFileExcluded":True,"rootPackageMetadataMutationRefused":True,
            "assumeUnchangedMutationRefused":True,"checkoutFilterMutationRefused":True,"skipWorktreeMissingFileRefused":True},
        "originalNativeOwnerPayloadQualification":"NOT_RUN","privateT3Checkout":False,"privateSignerUsed":False,
        "productionWriteActivation":False,"stageDPassed":False,"installedQualification":"NOT_RUN",
        "productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(record,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_NATIVE_OWNER_BYTES_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_NATIVE_OWNER_BYTES="+data,flush=True)

if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
