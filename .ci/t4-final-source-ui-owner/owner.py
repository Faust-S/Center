"""Compare the exact selected and owner-hardened Agent on the same original synthetic Git fixture tests. Diagnostic only."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"T4_FINAL_ORDINARY_NATIVE_OWNER_INTEGRITY_REGRESSION","candidate":{"agent":"480dd59f535f0be5a4c04b49624e84d6c037ffb7","tree":"148de7789a442a39b6f99c9257e6daa41f222f6b","blobs":{"runtime/__init__.py":"8c584580a704f397abc27d8e386968d5a98704af","runtime/t3_candidate_identity.py":"ab5a0ab4111002d17f66ffe2dcf78f38536b94fc","tools/k03_public_sources.py":"9457bcc42a6efc4f0e76574316c9d3e85da12a1d","tools/t3_kernel_candidate.py":"1d083d4719e86974cd6fa36c943a4e45bc68ca3a","tools/t3_one_core_payload.py":"3528cdea62b6d07dabf34146e22bfd6c4de17676","tests/test_agent0613_native_owner_exact_bytes.py":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","tests/test_agent06_t3_setup_payload.py":"5ee1ddd3ef44c2091b113207ffde74b90ef8cadf","tests/test_t3_kernel_candidate.py":"f4f5b2c15513ddbe6681eba235ca5c45320fc0ab","tools/build_setup_core_windows_candidate.ps1":"d4c0baa70dee67c8ee6052e6108a4c0b74d730eb"}},"baseAgent":"2db78881362d6a71a1eb94b4a7293f08661387c2","referenceAgent":"d64580ac778eb7add8c1636d4be52453cf109e45","originalTests":24,"tests":{"tests/test_agent0613_native_owner_exact_bytes.py":7,"tests/test_agent06_t3_setup_payload.py":6,"tests/test_t3_kernel_candidate.py":11},"priorRuns":[49016131758,49017100889,49109049308,49112238575,49113269450,49159439929,49250855405],"scope":"Original synthetic owner/package/Kernel identity unit tests only; no actual owner or binary payload","privateT3Checkout":false,"privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"installedQualification":false}''')
P={"agent":"480dd59f535f0be5a4c04b49624e84d6c037ffb7","agentTree":"148de7789a442a39b6f99c9257e6daa41f222f6b","parent":"9a2b169cfde1bf567a4578e5da339835ab39f80d","coreBlob":"d834a1ddd2e16005120ebecf60eae0235837ed10","testBlob":"26c743716f1f0e0565041c9f613d75c6c311f414","guardBlob":"3528cdea62b6d07dabf34146e22bfd6c4de17676","ownerTestBlob":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","t4":"e1af2d98109fee97d454e8f6bdc6e41b718b0337","t4Tree":"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f","priorRuns":[49016131758,49017100889,49109049308,49112238575,49113269450,49159439929,49250855405],"scope":"T4_FINAL_EXACT_SOURCE_UI_OWNER_465_224_185_24","installed_accepted":False,"expectedPython":465,"expectedOriginalNode":224,"expectedUi":185,"expectedOwner":24,"changedBlobs":{"runtime/personal_agent.py":"d834a1ddd2e16005120ebecf60eae0235837ed10","runtime/daily_driver_engine.py":"de87b53241048b1e699ce5ebe0e667b1e4495dd9","runtime/durable_automation.py":"a3772f60ef0826e5293ea7aa60b667e92c419933","tests/test_t4_latest_projection_schema_readback.py":"9cb0d59a9861210f3e9c55ebd5eba644f26b916f","tests/test_t4_automation_task_readback.py":"35a55854816607ac1f39a71828579270dad7a3b7"},"ownerBlobs":{"runtime/__init__.py":"8c584580a704f397abc27d8e386968d5a98704af","runtime/t3_candidate_identity.py":"ab5a0ab4111002d17f66ffe2dcf78f38536b94fc","tools/k03_public_sources.py":"9457bcc42a6efc4f0e76574316c9d3e85da12a1d","tools/t3_kernel_candidate.py":"1d083d4719e86974cd6fa36c943a4e45bc68ca3a","tools/t3_one_core_payload.py":"3528cdea62b6d07dabf34146e22bfd6c4de17676","tests/test_agent0613_native_owner_exact_bytes.py":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","tests/test_agent06_t3_setup_payload.py":"5ee1ddd3ef44c2091b113207ffde74b90ef8cadf","tests/test_t3_kernel_candidate.py":"f4f5b2c15513ddbe6681eba235ca5c45320fc0ab","tools/build_setup_core_windows_candidate.ps1":"d4c0baa70dee67c8ee6052e6108a4c0b74d730eb"}}
BASE = "2c8607de76aa4d871c70df86cbed3716fe20ab2e"
PREFIX = "refs/heads/ci/once/t4-final-source-ui-owner/"
REQ = ".github/ci-requests/t4-final-source-ui-owner.json"
WF = ".github/workflows/t4-final-source-ui-owner.yml"
SCRIPT = ".ci/t4-final-source-ui-owner/owner.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "t4-final-source-ui-owner"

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
            == {"A\t"+path for path in [".ci/t4-final-source-ui-owner/source.py",".ci/t4-final-source-ui-owner/ui.py",".ci/t4-final-source-ui-owner/owner.py",".github/workflows/t4-final-source-ui-owner.yml"]}
        and git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent,head) == "A\t"+REQ
        and not git(REQUEST,"status","--porcelain","--untracked-files=all")
        and read(REQUEST/REQ) == dict(P,prepared_sha=parent), "ADMISSION_REFUSED")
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


def local_git(root, label, *args):
    env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"}
    try:
        proc=subprocess.run(["git","-C",str(root),*args],capture_output=True,
                            env=env,timeout=30)
    except subprocess.SubprocessError:
        raise ValueError("SPARSE_GIT_"+label+"_EXECUTION")
    need(proc.returncode==0,"SPARSE_GIT_"+label+"_FAILED")
    try:
        return proc.stdout.decode("utf-8").strip()
    except UnicodeError:
        raise ValueError("SPARSE_GIT_"+label+"_ENCODING")


def exact_sparse(root, record):
    # Sparse partial clones may require omitted attribute blobs for git
    # status. Validate the complete materialized source set instead, without
    # network reads or relying on status/filter behavior.
    need(root.is_dir() and not root.is_symlink(),"SPARSE_ROOT")
    head=local_git(root,"HEAD","rev-parse","HEAD")
    tree=local_git(root,"TREE","rev-parse","HEAD^{tree}")
    need(head==record["agent"] and tree==record["tree"],"SPARSE_COMMIT_TREE_IDENTITY")
    expected=record["blobs"]
    actual=set()
    for directory, dirs, names in os.walk(root,followlinks=False):
        here=Path(directory)
        if here==root and ".git" in dirs:
            dirs.remove(".git")
        for name in dirs:
            need(not (here/name).is_symlink(),"SPARSE_DIRECTORY_TYPE")
        for name in names:
            file=here/name
            need(file.is_file() and not file.is_symlink(),"SPARSE_FILE_TYPE")
            actual.add(file.relative_to(root).as_posix())
    need(actual==set(expected),"SPARSE_SOURCE_INVENTORY")
    for path,digest in expected.items():
        file=root/path
        pinned=local_git(root,"TRACKED_BLOB","rev-parse","HEAD:"+path)
        index=local_git(root,"INDEX_ENTRY","ls-files","--stage","--",path)
        need(pinned==digest and index in ("100644 "+digest+" 0\t"+path,
             "100755 "+digest+" 0\t"+path),"SPARSE_TRACKED_SOURCE_IDENTITY")
        need(blob(file.read_bytes())==digest,"SPARSE_SOURCE_BYTE_IDENTITY")
    print("SPARSE_SOURCE_IDENTITY=PASS:"+str(len(expected)),flush=True)


def execute(root, test_file, label, count):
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
    need(result["ran"]==count and not result["skips"]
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
    candidate=WORK/"candidate-agent"
    exact_sparse(candidate,PIN["candidate"])
    totals={}
    for path,count in PIN["tests"].items():
        label=Path(path).stem
        result=execute(candidate,candidate/path,label,count)
        need(result["exitCode"]==0 and result["passed"]==count
             and not result["failures"] and not result["errors"],"ORIGINAL_SUITE_REGRESSION")
        totals[path]=result["passed"]
    exact_sparse(candidate,PIN["candidate"])
    need(sum(totals.values())==24,"ORIGINAL_TOTALS")
    record={"schema":"IWXA_T4_NATIVE_OWNER_INTEGRITY_REGRESSION_V1",
        "status":"PASS_ORIGINAL_SOURCE_ADMISSION_ONLY",
        "candidate":PIN["candidate"]["agent"],"candidateTree":PIN["candidate"]["tree"],
        "baseAgent":PIN["baseAgent"],"referenceAgent":PIN["referenceAgent"],
        "guardBlob":PIN["candidate"]["blobs"]["tools/t3_one_core_payload.py"],
        "testBlobs":{p:PIN["candidate"]["blobs"][p] for p in PIN["tests"]},
        "tests":totals,"passed":24,"failed":0,"skipped":0,"fixtureCleanup":"PASS",
        "sourceByteIdentity":"PASS","originalTestFilesModified":False,
        "syntheticOnly":True,"privateT3Checkout":False,"privateSignerUsed":False,
        "privateOfficeAccess":False,"productionWriteActivation":False,
        "installedQualification":"NOT_RUN","productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(record,sort_keys=True,separators=(",",":"))
    print("T4_NATIVE_OWNER_INTEGRITY_REGRESSION=PASS:24",flush=True)
    print("NORMALIZED_T4_NATIVE_OWNER_INTEGRITY_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_T4_NATIVE_OWNER_INTEGRITY="+data,flush=True)


if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,150}",code) else type(error).__name__),flush=True)
        sys.exit(1)
