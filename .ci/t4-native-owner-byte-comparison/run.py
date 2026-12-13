"""Compare the exact selected and owner-hardened Agent on the same original synthetic Git fixture tests. Diagnostic only."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"T4_ORDINARY_NATIVE_OWNER_TRACKED_BYTE_COMPARISON","selected":{"agent":"2db78881362d6a71a1eb94b4a7293f08661387c2","tree":"756e5d4d01da23497cada7d627a9946d1b29af15","blobs":{"runtime/__init__.py":"8c584580a704f397abc27d8e386968d5a98704af","runtime/t3_candidate_identity.py":"ab5a0ab4111002d17f66ffe2dcf78f38536b94fc","tools/k03_public_sources.py":"9457bcc42a6efc4f0e76574316c9d3e85da12a1d","tools/t3_kernel_candidate.py":"1d083d4719e86974cd6fa36c943a4e45bc68ca3a","tools/t3_one_core_payload.py":"55e0818c7ce49a187dee22b1ada58ac3185e86d2"}},"reference":{"agent":"d64580ac778eb7add8c1636d4be52453cf109e45","tree":"34054b0d29263bc7dd7e2e01a35a24ef159ac2dd","blobs":{"runtime/__init__.py":"8c584580a704f397abc27d8e386968d5a98704af","runtime/t3_candidate_identity.py":"ab5a0ab4111002d17f66ffe2dcf78f38536b94fc","tools/k03_public_sources.py":"9457bcc42a6efc4f0e76574316c9d3e85da12a1d","tools/t3_kernel_candidate.py":"1d083d4719e86974cd6fa36c943a4e45bc68ca3a","tools/t3_one_core_payload.py":"772cd65ef8ff7308dcf451b7600d565fdd3379b5","tests/test_agent0613_native_owner_exact_bytes.py":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd"}},"testPath":"tests/test_agent0613_native_owner_exact_bytes.py","testBlob":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","originalTests":7,"priorRuns":[49032580629,49105049720],"scope":"Synthetic local Git fixtures only; separate sparse source-only checkouts; no T3 owner, Office, Kernel archive, setup, activation or product acceptance.","privateT3Checkout":false,"privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"installedQualification":false}''')
BASE = "9ccfd991248e22aac92518fe9619f18ccfb8a6bb"
PREFIX = "refs/heads/ci/once/t4-native-owner-byte-comparison/"
REQ = ".github/ci-requests/t4-native-owner-byte-comparison.json"
WF = ".github/workflows/t4-native-owner-byte-comparison.yml"
SCRIPT = ".ci/t4-native-owner-byte-comparison/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "t4-native-owner-byte-comparison"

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





def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data).hexdigest()


def exact_sparse(root, record):
    exact(root,record["agent"],record["tree"])
    expected=record["blobs"]
    for path,digest in expected.items():
        file=root/path
        need(file.is_file() and not file.is_symlink()
             and git(root,"rev-parse","HEAD:"+path)==digest
             and blob(file.read_bytes())==digest,"SPARSE_SOURCE_BYTE_IDENTITY")
    # No private preserved binary payloads or other source files may be present.
    actual=set()
    for directory in ("tools","runtime","tests","qualification"):
        folder=root/directory
        if folder.exists():
            for item in folder.rglob("*"):
                if item.is_file():
                    actual.add(item.relative_to(root).as_posix())
    need(actual==set(expected),"SPARSE_SOURCE_INVENTORY")


def execute(root, test_file, label):
    # Load the original suite unchanged. Imports resolve only against the
    # selected checkout's own modules, not the reference checkout.
    loader = (
        "import importlib.util, json, sys, unittest; from pathlib import Path; "
        "root=Path(sys.argv[1]).resolve(); sys.path.insert(0,str(root)); "
        "from tools import t3_one_core_payload as payload; "
        "assert Path(payload.__file__).resolve()==root/'tools/t3_one_core_payload.py'; "
        "spec=importlib.util.spec_from_file_location('original_owner_tests',sys.argv[2]); "
        "module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); "
        "suite=unittest.defaultTestLoader.loadTestsFromModule(module); "
        "result=unittest.TextTestRunner(verbosity=2).run(suite); "
        "print('RESULT='+json.dumps({'ran':result.testsRun,"
        "'failures':[x.id().rsplit('.',1)[-1] for x,_ in result.failures],"
        "'errors':[x.id().rsplit('.',1)[-1] for x,_ in result.errors],"
        "'skips':[x.id().rsplit('.',1)[-1] for x,_ in result.skipped],"
        "'unexpectedSuccesses':[x.id().rsplit('.',1)[-1] for x in result.unexpectedSuccesses],"
        "'expectedFailureCount':len(result.expectedFailures)},sort_keys=True)); "
        "sys.exit(0 if result.wasSuccessful() else 1)"
    )
    env={k:v for k,v in os.environ.items() if k not in ("PYTHONPATH","PYTHONHOME")}
    env["PYTHONDONTWRITEBYTECODE"]="1"
    fixture=OUT/(label+"-tmp")
    fixture.mkdir()
    for key in ("TEMP","TMP","TMPDIR"):
        env[key]=str(fixture)
    with (OUT/(label+".log")).open("xb") as stream:
        proc=subprocess.run([sys.executable,"-B","-I","-c",loader,str(root),str(test_file)],
                            cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=300)
    raw=(OUT/(label+".log")).read_text(encoding="utf-8",errors="replace")
    matches=re.findall(r"(?m)^RESULT=(\{[^\r\n]+\})$",raw)
    need(len(matches)==1,"ORIGINAL_SUITE_RESULT_MISSING")
    result=json.loads(matches[0])
    need(result["ran"]==PIN["originalTests"] and not result["skips"]
         and not result["unexpectedSuccesses"] and result["expectedFailureCount"]==0,
         "ORIGINAL_SUITE_INVENTORY")
    for key in ("failures","errors"):
        need(all(re.fullmatch(r"test_[a-z0-9_]+",x) for x in result[key]),"ORIGINAL_SUITE_NAME")
    need(not any(fixture.iterdir()),"SYNTHETIC_FIXTURE_CLEANUP")
    result["exitCode"]=proc.returncode
    result["passed"]=result["ran"]-len(result["failures"])-len(result["errors"])
    print(label.upper()+"_ORIGINAL_SUITE="+json.dumps(result,sort_keys=True),flush=True)
    return result


def verify():
    admit()
    need(os.name=="nt","WINDOWS_REQUIRED")
    OUT.mkdir(mode=0o700)
    selected=WORK/"selected-agent"
    reference=WORK/"reference-agent"
    exact_sparse(selected,PIN["selected"])
    exact_sparse(reference,PIN["reference"])
    test_file=reference/PIN["testPath"]
    need(blob(test_file.read_bytes())==PIN["testBlob"],"ORIGINAL_TEST_BYTES")
    old=execute(selected,test_file,"selected")
    fixed=execute(reference,test_file,"reference")
    exact_sparse(selected,PIN["selected"])
    exact_sparse(reference,PIN["reference"])
    need(fixed["exitCode"]==0 and fixed["passed"]==7 and not fixed["failures"]
         and not fixed["errors"],"REFERENCE_REGRESSION")
    # A missing new helper in the older implementation is not itself a
    # behavioral failure. Keep errors separate from observed assertions.
    record={"schema":"IWXA_T4_NATIVE_OWNER_BYTE_COMPARISON_V1",
        "status":"COMPARISON_COMPLETE_NOT_PRODUCT_QUALIFICATION",
        "selectedCommit":PIN["selected"]["agent"],"selectedTree":PIN["selected"]["tree"],
        "selectedGuardBlob":PIN["selected"]["blobs"]["tools/t3_one_core_payload.py"],
        "referenceCommit":PIN["reference"]["agent"],"referenceTree":PIN["reference"]["tree"],
        "referenceGuardBlob":PIN["reference"]["blobs"]["tools/t3_one_core_payload.py"],
        "originalTestBlob":PIN["testBlob"],"selected":old,"reference":fixed,
        "originalTestFilesModified":False,"syntheticOnly":True,"privateT3Checkout":False,
        "privateSignerUsed":False,"privateOfficeAccess":False,"productionWriteActivation":False,
        "installedQualification":"NOT_RUN","productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(record,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_T4_NATIVE_OWNER_COMPARISON_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_T4_NATIVE_OWNER_COMPARISON="+data,flush=True)


if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,150}",code) else type(error).__name__),flush=True)
        sys.exit(1)
