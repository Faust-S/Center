"""Combined package safeguards and original Windows installed-witness source preparation on the exact preserved composition. No private T3 checkout, native signer, installed EXE, activation or release."""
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
import xml.etree.ElementTree as ET

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_COMBINED_WINDOWS_WITNESS_PREPARATION","source":"eb99da49e0b653cc6c457eba1af479d3c397638d","tree":"ffa57657197620701c7eac0ee141aba7a5682384","agent":"f5fc8dffeac5e5347d518df3a3c94eb96700be0b","agentTree":"0f8f8b745ea26af9d68f7603846b27095634f11f","agentParent":"d6cf20990eb44cdeded4a8b8ff1b65824f67b1b8","kernelBlob":"c1fcaf252a965688cdb95f2e04def89bb4192a02","kernelSha":"fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e","runtimeSha":"0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e","bundleSha":"19ca64d6ac2fa7d5caf05db3124b97e2fc1a740e9df7699d6871f653f3bbe530","observationSha":"984b284b649a786007fcf4c9beed3fe2679790aa70d6f20bfc1a9e66af2fe78b","workspaceSha":"18b6acf7f9d64b122f24845879c78db66e340e8a8aa4e45f0c3f05cff1638518","oneDistSha":"b04e9a21a42f9a172cc0ae3d76b6a6d5562d8d6646b1f04eb9f04e1f35b60a0a","agentProfileBlob":"e5523dcc7076a9139e906535ebb42fcabe7e0fd4","candidate":"iwxa-kernel-k036-protected-history-20261204-candidate.3","packageAdmissionBlob":"45e2b7bf2d7853637445f993e447a0a029d6de12","testBlob":"a29bec87de460d7ec87df792fe19a5a970926c78","privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"changes":{"tools/t3_one_core_payload.py":"45e2b7bf2d7853637445f993e447a0a029d6de12","tests/test_agent06_t3_setup_payload.py":"e1c5b9a618b1599f01b9d80c004032b3374c1eb7","tests/test_agent0613_protected_prebind_package.py":"a29bec87de460d7ec87df792fe19a5a970926c78","qualification/agent0613/protected-lifecycle-graph-checkpoint.json":"f4eb6d1d940e9d8e1c52cc54a8b81ce9ae932cbe"},"sourceWitnessBlobs":{"tests/qualify_agent067_saved_method_witness.ps1":"b302ae6a898a8b98afb653c1e76653a4e5e2523b","tests/test_agent06_setup_core_script_integrity.py":"edcfd6f4c83262bb4d624c4e1f030ff9f90d152c","tests/test_agent067_installed_personal_workspace.py":"a47aca11aad09fcee43e9dbba5d5a9d1a755b3e8","tools/build_setup_core_windows_candidate.ps1":"d4c0baa70dee67c8ee6052e6108a4c0b74d730eb"},"privateT3Checkout":false,"installedQualification":false,"qualificationOnly":true}''')
BASE = "42b62765d15968c51b7bbe5b2306652f761143ed"
PREFIX = "refs/heads/ci/once/agent067-protected-history/"
REQ = ".github/ci-requests/agent0613-protected-windows-witness-preparation.json"
WF = ".github/workflows/agent0613-protected-windows-witness-preparation.yml"
SCRIPT = ".ci/agent0613-protected-windows-witness-preparation/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-protected-windows-witness-preparation"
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
    core_root=WORK/"core"
    agent=WORK/"private-agent"
    exact(core_root,PIN["source"],PIN["tree"])
    exact(agent,PIN["agent"],PIN["agentTree"])
    core=core_root/"packages/t3-core"
    receipt=read(agent/INPUTS/"original-k036-receipt.json")
    decision=read(core/"docs/K036_COMBINED_PROTECTED_COMPONENT_ACCEPTANCE_2026_12_09.json")
    need(decision["releaseAccepted"] is True and decision["productionActivation"] is False
        and receipt["files"]==decision["files"] and decision["archiveSha256"]==PIN["kernelSha"]
        and receipt["archiveGitBlob"]==PIN["kernelBlob"]
        and git(agent,"rev-parse","HEAD:"+ARCHIVE)==PIN["kernelBlob"],"COMPONENT_ACCEPTANCE")
    archive=agent/ARCHIVE
    raw=archive.read_bytes()
    need(len(raw)==1655637 and sha(raw)==PIN["kernelSha"],"ARCHIVE_IDENTITY")
    # Independently restore the preserved pair from exact Git objects, not Actions.
    restored=OUT/"restored"
    run([sys.executable,"-B",agent/"qualification/agent0613/restore-protected-prebinding.py",
        agent/INPUTS/"protected-prebinding/parts.json",restored],agent,"PRESERVED_PAIR_RESTORE")
    obs=read(restored/"observation.json")
    need(obs["observationSha256"]==PIN["observationSha"]
        and sha((restored/"protected-prebinding.zip").read_bytes())==PIN["bundleSha"]
        and sha((restored/"workspace.zip").read_bytes())==PIN["workspaceSha"]
        and sha((restored/"oneDist.zip").read_bytes())==PIN["oneDistSha"],"PAIR_IDENTITY")
    expected={row["path"]:row["sha256"] for row in decision["files"]}
    need(set(expected)=={"_iwxa/loader.js","_iwxa/validator.js","_iwxa/current.json","_iwxa/runtime/0.3.6/runtime.js"},
        "COMPONENT_INVENTORY")
    fixture=OUT/"fixture"
    fixture.mkdir(mode=0o700)
    (fixture/"kernel.zip").write_bytes(raw)
    with zipfile.ZipFile(archive) as z, zipfile.ZipFile(restored/"oneDist.zip") as dist:
        need(len(z.infolist())==4 and set(z.namelist())==set(expected) and z.testzip() is None,"KERNEL_ZIP")
        for row in z.infolist():
            data=z.read(row)
            need(stat.S_IFMT(row.external_attr>>16) in (0,stat.S_IFREG) and sha(data)==expected[row.filename]
                and data==dist.read(row.filename),"KERNEL_MEMBER_OR_DIST_MISMATCH")
            p=fixture/"dist"/row.filename
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(data)
    pointer=read(fixture/"dist/_iwxa/current.json")
    need(pointer["runtime_version"]=="0.3.6" and pointer["contract_version"]=="1.3.0"
        and expected["_iwxa/runtime/0.3.6/runtime.js"]==PIN["runtimeSha"],"RUNTIME_IDENTITY")
    print("PRESERVED_GIT_PAIR_AND_FOUR_KERNEL_FILES=PASS",flush=True)




    need(git(agent,"rev-parse","HEAD^")==PIN["agentParent"]
        and set(git(agent,"diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines())
          == set(PIN["changes"])
        and all(git(agent,"rev-parse","HEAD:"+name)==blob for name,blob in {**PIN["changes"],**PIN["sourceWitnessBlobs"]}.items())
        and git(agent,"rev-parse","HEAD:tools/t3_one_core_payload.py")==PIN["packageAdmissionBlob"]
        and git(agent,"rev-parse","HEAD:tests/test_agent0613_protected_prebind_package.py")==PIN["testBlob"]
        and git(agent,"rev-parse","HEAD:config/original-t2-agent-product.json")==PIN["agentProfileBlob"],
        "EXACT_PRIVATE_PACKAGE_CHANGE")
    compiled=OUT/"compiled"
    compiled.mkdir()
    with zipfile.ZipFile(restored/"workspace.zip") as archive:
        need(len(archive.infolist())==54 and len(set(archive.namelist()))==54
             and archive.testzip() is None,"WORKSPACE_INVENTORY")
        for row in archive.infolist():
            name=row.filename
            need(re.fullmatch(r"[A-Za-z0-9_.@/-]+",name)
                 and not any(x in ("",".","..") for x in name.split("/"))
                 and stat.S_IFMT(row.external_attr>>16) in (0,stat.S_IFREG),"WORKSPACE_FILE_TYPE")
            dst=compiled/name
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(archive.read(row))
    # Reuse the exact original assembler. Only candidate witness metadata
    # may change: the product bytes must match the already preserved pair.
    npm=shutil.which("npm.cmd")
    need(npm is not None,"NPM_REQUIRED")
    npm_cli=Path(npm).parent/"node_modules/npm/bin/npm-cli.js"
    need(npm_cli.is_file(),"NPM_CLI_REQUIRED")
    run(["node",npm_cli,"ci","--ignore-scripts","--no-audit","--no-fund"],core,"ORIGINAL_CORE_DEPENDENCIES")
    dist=OUT/"candidate-dist"; witness=OUT/"candidate-receipt.json"
    run(["node",core/"scripts/build-original-agent-one-dist.mjs",
        "--qualified-kernel-dist",fixture/"dist","--agent-profile",agent/"config/original-t2-agent-product.json",
        "--t3-build",compiled,"--output",dist,"--receipt",witness,
        "--desktop-agent-control","--qualification-kernel-candidate",PIN["candidate"]],
        core,"ORIGINAL_CANDIDATE_ASSEMBLY",timeout=180)
    with zipfile.ZipFile(restored/"oneDist.zip") as archive:
        files={p.relative_to(dist).as_posix():p for p in dist.rglob("*") if p.is_file()}
        need(len(files)==63 and set(files)==set(archive.namelist())
             and all(not p.is_symlink() and p.read_bytes()==archive.read(name) for name,p in files.items()),
             "CANDIDATE_DIST_NOT_IDENTICAL")
    original=read(restored/"first.json")
    actual=read(witness)
    need(original.get("original_qualified_artifact")==PIN["candidate"]
        and original.get("original_protected_local_read_only_qualification") is True
        and original.get("original_protected_history_write_activated") is False
        and actual.get("original_qualified_artifact") is None
        and actual.get("original_kernel_candidate_artifact")==PIN["candidate"]
        and actual.get("original_kernel_candidate_archive_sha256")==PIN["kernelSha"]
        and actual.get("original_kernel_release_accepted") is False
        and actual.get("original_protected_history_read_registered") is True
        and actual.get("original_protected_history_write_activated") is False,"CANDIDATE_RECEIPT_SCOPE")
    base_original=dict(original);base_actual=dict(actual)
    for key in ("output","original_qualified_artifact","original_protected_local_read_only_qualification",
                "original_kernel_candidate_artifact","original_kernel_candidate_archive_sha256","original_kernel_release_accepted"):
        base_original.pop(key,None);base_actual.pop(key,None)
    need(base_original==base_actual,"CANDIDATE_RECEIPT_EXTRA_CHANGES")
    print("PRESERVED_ONE_DIST_BYTES_AND_ORIGINAL_CANDIDATE_WITNESS=PASS",flush=True)
    # Original Python packaging admission, not a substitute installer.
    check = r'''
import hashlib,json,sys
from pathlib import Path
from tools.t3_one_core_payload import prepared_original_one_core_payload, InstalledT3PayloadError
core,dist,lock,witness,output=map(Path,sys.argv[1:6]);candidate=sys.argv[6]
rows=prepared_original_one_core_payload(core,dist,lock,witness,qualification_kernel_candidate=candidate)
payload={name:path for name,path in rows}
assert len(payload)==len(rows)
assert len([name for name in payload if name.startswith("t3-one-dist/")])==63
assert "t3-one-core/one-dist-receipt.json" in payload
assert "t3-one-dist/_iwxa/protected-project-process-activation.json" not in payload
try:
    prepared_original_one_core_payload(core,dist,lock,witness)
except InstalledT3PayloadError:
    pass
else:
    raise AssertionError("ORDINARY_PACKAGE_ADMITTED")
# Change an otherwise unrelated signed asset, keeping Kernel bytes intact.
# The original deterministic full-byte gate must refuse it.
asset=next(p for p in (dist/"workspace/assets").rglob("*") if p.is_file())
saved=asset.read_bytes()
try:
    asset.write_bytes(saved+b"\n")
    try:
        prepared_original_one_core_payload(core,dist,lock,witness,qualification_kernel_candidate=candidate)
    except InstalledT3PayloadError as exc:
        assert str(exc).endswith("protected_prebind_dist_bytes_changed")
    else:
        raise AssertionError("CHANGED_DIST_ADMITTED")
finally:
    asset.write_bytes(saved)
assert len(prepared_original_one_core_payload(core,dist,lock,witness,qualification_kernel_candidate=candidate))==len(rows)
inventory=[{"path":name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"bytes":path.stat().st_size}
           for name,path in sorted(rows)]
# No private paths, payload bytes or test data in public output.
output.write_text(json.dumps({"payloadFiles":len(rows),"distFiles":63,
    "coreAndReceiptFiles":len(rows)-63,"ordinaryRefused":True,"changedAssetRefused":True,
    "restoredReadback":True,"payloadInventorySha256":hashlib.sha256(
        json.dumps(inventory,sort_keys=True,separators=(",",":")).encode()).hexdigest()}),encoding="utf-8")
'''
    package=OUT/"package-evidence.json"
    run([sys.executable,"-B","-c",check,core,dist,agent/"config/public-module-sources.json",witness,package,PIN["candidate"]],
        agent,"ORIGINAL_PACKAGE_ADMISSION")
    tests={}
    for pattern in ("test_agent0613_protected_prebind_package.py","test_agent06_t3_setup_payload.py","test_t3_kernel_candidate.py",
                    "test_agent067_installed_personal_workspace.py"):
        label="TEST_"+pattern[:-3].upper()
        run([sys.executable,"-B","-m","unittest","discover","-s","tests","-p",pattern],agent,label)
        log=(OUT/(label+".log")).read_text(encoding="utf-8",errors="replace")
        count=re.findall(r"(?m)^Ran ([1-9][0-9]*) tests? in ",log)
        need(len(count)==1 and re.search(r"(?m)^OK\s*$",log),"UNIT_TEST_COUNTS")
        tests[pattern]=int(count[0])
    need(tests=={"test_agent0613_protected_prebind_package.py":3,"test_agent06_t3_setup_payload.py":7,
        "test_t3_kernel_candidate.py":11,"test_agent067_installed_personal_workspace.py":7},"EXACT_UNIT_TEST_INVENTORY")
    # Original native witness source preparation: parse the real functions
    # with Windows PowerShell 5.1 and run their existing synthetic controls.
    # Neither these source controls nor static Setup tests count as installed PASS.
    ps=str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe")
    run([ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",
        agent/"tests/qualify_agent067_saved_method_witness.ps1","-AgentRoot",agent],
        agent,"ORIGINAL_POWERSHELL_WITNESS_SOURCE_CONTROLS")
    data=(OUT/"ORIGINAL_POWERSHELL_WITNESS_SOURCE_CONTROLS.log").read_bytes()
    raw=data.decode("utf-16" if data.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig",errors="replace")
    counts=re.findall(r"(?m)^SAVED_METHOD_SOURCE_CONTROLS=([1-9][0-9]*)/([1-9][0-9]*)\r?$",raw)
    need(len(counts)==1 and counts[0][0]==counts[0][1]
        and "SAVED_METHOD_POWERSHELL_PARSE=4/4" in raw.splitlines()
        and "INSTALLED_CORE_END_TO_END=NOT_RUN" in raw.splitlines()
        and "PRODUCTION_WRITE_ACTIVATED=false" in raw.splitlines(),"ORIGINAL_WITNESS_SCOPE")
    # Reuse the existing static Setup source and native staging tests.
    run([sys.executable,"-m","pip","install","--disable-pip-version-check","-r",agent/"requirements-ci.txt"],
        agent,"ORIGINAL_TEST_DEPENDENCIES",timeout=300)
    xml=OUT/"setup-source-results.xml"
    run([sys.executable,"-B","-m","pytest","-p","no:cacheprovider","-q","tests/test_agent06_setup_core_script_integrity.py",
        "--junitxml",xml],agent,"ORIGINAL_SETUP_SOURCE_TESTS",timeout=180)
    rows=ET.parse(xml).getroot().findall(".//testcase")
    need(len(rows)==14 and all(not list(row) or not any(c.tag in ("failure","error","skipped") for c in row) for row in rows),
        "SETUP_SOURCE_TEST_INVENTORY")
    tests["test_agent06_setup_core_script_integrity.py"]=len(rows)
    need(not git(agent,"status","--porcelain","--untracked-files=all")
        and not git(core_root,"diff","--name-only","HEAD","--"),"SOURCE_CHANGED")
    result={"schema":"IWXA_AGENT0613_WINDOWS_WITNESS_PREPARATION_V1","status":"PASS_COMBINED_PACKAGE_AND_WINDOWS_WITNESS_SOURCE_PREPARATION_ONLY",
        "source":PIN["source"],"sourceTree":PIN["tree"],"agent":PIN["agent"],"agentTree":PIN["agentTree"],
        "oneDistSha256":PIN["oneDistSha"],"workspaceSha256":PIN["workspaceSha"],"kernelSha256":PIN["kernelSha"],
        "observationSha256":PIN["observationSha"],"runtimeSha256":PIN["runtimeSha"],
        "same63DistFiles":True,"originalCandidateAssemblyReceiptSha256":sha(witness.read_bytes()),
        "normalizedOriginalReceiptSha256":sha(json.dumps(base_actual,sort_keys=True,separators=(",",":")).encode()),
        "originalReceiptMetadataOnlyChanged":True,"package":read(package),"tests":tests,
        "windowsPowerShellParsedScripts":4,"windowsPowerShellWitnessSourceControls":int(counts[0][0]),
        "privateT3Checkout":False,"installedReadOnlyQualification":"NOT_RUN","witnessPreparationOnly":True,
        "kernelRebuilt":False,"workspaceRebuilt":False,"privateSignerUsed":False,
        "productionWriteActivation":False,"stageDPassed":False,"installedQualification":"NOT_RUN","productAccepted":False}
    data=json.dumps(result,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_WINDOWS_WITNESS_PREPARATION_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_WINDOWS_WITNESS_PREPARATION="+data,flush=True)

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--admit"]:admit()
        elif sys.argv[1:]==["--qualify"]:verify()
        else:raise ValueError("MODE_REQUIRED")
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
