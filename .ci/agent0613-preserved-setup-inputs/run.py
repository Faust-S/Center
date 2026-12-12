"""Verify the actual Git-only installer input restoration, with exact archive pins, tamper controls and unchanged original native-owner denial. No compilation or install."""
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

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_PRESERVED_INSTALL_INPUT_RESTORATION_ONLY","agent":"a3c1c85c2a5b74061df15cf3a485246fe04abde4","agentTree":"d2552bdc0d575576aba214ad2ab02c1dc68d21aa","core":"eb99da49e0b653cc6c457eba1af479d3c397638d","coreTree":"ffa57657197620701c7eac0ee141aba7a5682384","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d","blobs":{"qualification/agent0613/prepare-preserved-setup-inputs.py":"561183a6bc9a4bed6459a11a7b557c87f6786cb0","qualification/agent0613/restore-preserved-office.py":"f7a3b759c34ab166a80f8ea63dee7f6020708107","qualification/agent0613/restore-protected-prebinding.py":"5339b3891ebfafbeb15a8d1460a1f4a9c543ac87","qualification/agent0613/original-inputs/protected-prebinding/parts.json":"3b21daa6e085106ea64e92820232ade80c501cbf","qualification/agent0613/original-inputs/powerpoint-borrowed/parts.json":"7ea935c9562d8060a7a42ba969a0f97ac391e621","qualification/agent0613/original-inputs/iwxa-kernel-k036-protected-history-20261204-candidate.3.zip":"c1fcaf252a965688cdb95f2e04def89bb4192a02","runtime/powerpoint_borrowed_bundle.py":"48ee502d5d3bd88cd6586bd98789a30811966f49","tools/build_setup_core_windows_candidate.ps1":"d4c0baa70dee67c8ee6052e6108a4c0b74d730eb","qualification/agent0613/protected-finalization-input-lock.json":"0f64958e3b7866530c6e7d06a138998001bf6bf0"},"candidate":"iwxa-kernel-k036-protected-history-20261204-candidate.3","kernelSha256":"fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e","workspaceSha256":"18b6acf7f9d64b122f24845879c78db66e340e8a8aa4e45f0c3f05cff1638518","oneDistSha256":"b04e9a21a42f9a172cc0ae3d76b6a6d5562d8d6646b1f04eb9f04e1f35b60a0a","prebindingArchiveSha256":"19ca64d6ac2fa7d5caf05db3124b97e2fc1a740e9df7699d6871f653f3bbe530","officeBundleSha256":"c52af03d62f8b1dc471c4c9022d2e8b100586752ae19c82d0d99b42d7c827fe3","officeTargetSha256":"3af83b63440d7213f8f3409168812ab8abc06cdcd7ff564984c2afac601654dc","platformArchiveSha256":"9cc30f526d0ac4dd217a22fa9d5f735c1ff2a2bfbc7a0d97b869e3e64a83b0eb","platformManifestSha256":"59960c6aed47a6aebbb55c9958c7282b70a7e13213a86c1ee715ea9ae37097c6","privateT3Checkout":false,"privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"installedQualification":false}''')
BASE = "b2a012aca57cd222626cf5c9f0ed17844dff79fe"
PREFIX = "refs/heads/ci/once/agent067-protected-history/"
REQ = ".github/ci-requests/agent0613-preserved-setup-inputs.json"
WF = ".github/workflows/agent0613-preserved-setup-inputs.yml"
SCRIPT = ".ci/agent0613-preserved-setup-inputs/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-preserved-setup-inputs"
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
    core=WORK/"core"
    setup=WORK/"setup-owner"
    exact(agent,PIN["agent"],PIN["agentTree"])
    exact(core,PIN["core"],PIN["coreTree"])
    exact(setup,PIN["setup"],PIN["setupTree"])
    need(all(git(agent,"rev-parse","HEAD:"+k)==v for k,v in PIN["blobs"].items()),"INPUT_SOURCE_BLOB")
    qual=agent/"qualification/agent0613"
    helper=qual/"prepare-preserved-setup-inputs.py"
    proof_expected={"schema":"IWXA_AGENT0613_PRESERVED_SETUP_INPUTS_V1",
        "status":"EXACT_INPUTS_PREPARED_NOT_INSTALLED",
        **{k:PIN[k] for k in ("kernelSha256","workspaceSha256","oneDistSha256","officeBundleSha256",
          "prebindingArchiveSha256","officeTargetSha256")},
        "kernelFiles":4,"workspaceFiles":54,"oneDistFiles":63,"privateT3Checkout":False,
        "productionWriteActivation":False,"stageDPassed":False,"productAccepted":False}
    def inventory(root):
        result=[]
        for p in sorted(root.rglob("*")):
            need(not p.is_symlink() and not p.is_junction(),"RESTORED_LINK")
            if p.is_file():
                result.append({"path":p.relative_to(root).as_posix(),"bytes":p.stat().st_size,
                    "sha256":sha(p.read_bytes())})
        return sorted(result,key=lambda x:x["path"])
    first=OUT/"first"
    second=OUT/"second"
    for name,dest in (("FIRST_GIT_RESTORE",first),("SECOND_GIT_RESTORE",second)):
        run([sys.executable,"-B",helper,dest],agent,name)
        need(read(dest/"input-receipt.json")==proof_expected,"RESTORED_RECEIPT")
        for name2,key in (("pair/protected-prebinding.zip","prebindingArchiveSha256"),
                ("pair/workspace.zip","workspaceSha256"),("pair/oneDist.zip","oneDistSha256"),
                ("pair/platform-inputs.zip","platformArchiveSha256"),
                ("pair/t3-platform-inputs.json","platformManifestSha256"),
                ("powerpoint-borrowed.zip","officeBundleSha256")):
            need(sha((dest/name2).read_bytes())==PIN[key],"RESTORED_PIN")
    rows=inventory(first)
    need(len(rows)==71 and rows==inventory(second),"REPEATED_INPUT_RESTORE_MISMATCH")
    need(len([r for r in rows if r["path"].startswith("kernel/")])==4
        and len([r for r in rows if r["path"].startswith("workspace/")])==54,"EXTRACTED_FILE_INVENTORY")
    print("REPEATED_COMPLETE_GIT_RESTORE=PASS",flush=True)
    # Test mutations only on a disposable copy of inputs. No original Git
    # checkout, authority, executable or protected runtime is changed.
    mirror=OUT/"mirror"
    mq=mirror/"qualification/agent0613"
    mq.mkdir(parents=True)
    shutil.copytree(qual/"original-inputs",mq/"original-inputs")
    for name in ("prepare-preserved-setup-inputs.py","restore-preserved-office.py","restore-protected-prebinding.py"):
        shutil.copyfile(qual/name,mq/name)
    (mirror/"runtime").mkdir()
    shutil.copyfile(agent/"runtime/powerpoint_borrowed_bundle.py",mirror/"runtime/powerpoint_borrowed_bundle.py")
    mi=mq/"original-inputs"
    controls=[]
    def refused(label,marker,dest=None):
        out=dest if dest is not None else OUT/("reject-"+label.lower())
        rc=run([sys.executable,"-B",mq/"prepare-preserved-setup-inputs.py",out],
            mirror,"CONTROL_"+label,allow_fail=True)
        log=(OUT/("CONTROL_"+label+".log")).read_text(encoding="utf-8",errors="replace")
        need(rc!=0 and marker in log,"EXPECTED_REFUSAL_"+label)
        if dest is None:
            need(not out.exists(),"PARTIAL_OUTPUT_"+label)
        controls.append(label)
        print("CONTROL_"+label+"=PASS",flush=True)
    existing=OUT/"occupied";existing.mkdir()
    sentinel=existing/"sentinel.txt";sentinel.write_bytes(b"unchanged")
    refused("EXISTING_OUTPUT","PROTECTED_SETUP_INPUT_OUTPUT",existing)
    need(list(existing.iterdir())==[sentinel] and sentinel.read_bytes()==b"unchanged","EXISTING_OUTPUT_CHANGED")
    office=mi/"powerpoint-borrowed/parts.json"
    moved=office.with_suffix(".absent")
    office.rename(moved)
    try:
        refused("MISSING_OFFICE","PROTECTED_SETUP_INPUT_PRESERVED_INPUTS_REQUIRED")
    finally:
        moved.rename(office)
    def flip(path,label,marker):
        original=path.read_bytes()
        try:
            path.write_bytes(bytes([original[0]^1])+original[1:])
            refused(label,marker)
        finally:
            path.write_bytes(original)
    flip(mi/"protected-prebinding/parts/part-0000.bin","PREBIND_PART","PREBIND_PRESERVED_PART_DIGEST")
    flip(mi/"iwxa-kernel-k036-protected-history-20261204-candidate.3.zip","KERNEL_ARCHIVE","PROTECTED_SETUP_INPUT_ARCHIVE_HASH")
    flip(mi/"powerpoint-borrowed/parts/part-0000.bin","OFFICE_PART","OFFICE_PRESERVED_PART_DIGEST")
    def replace_pin(path,key,label):
        raw=path.read_bytes()
        changed=read(path);changed[key]="0"*64
        try:
            path.write_text(json.dumps(changed),encoding="utf-8")
            refused(label,"PROTECTED_SETUP_INPUT_PRESERVED_ARCHIVE_PIN")
        finally:
            path.write_bytes(raw)
    replace_pin(office,"bundleSha256","OFFICE_MANIFEST_PIN")
    replace_pin(mi/"protected-prebinding/parts.json","archiveSha256","PREBIND_MANIFEST_PIN")
    # Independently exercise the Office helper's own exact ZIP lock,
    # not merely the outer aggregate lock.
    raw=office.read_bytes();changed=read(office);changed["bundleSha256"]="0"*64
    dst=OUT/"reject-office-direct.zip"
    try:
        office.write_text(json.dumps(changed),encoding="utf-8")
        rc=run([sys.executable,"-B",mq/"restore-preserved-office.py",office,dst],
            mirror,"CONTROL_OFFICE_DIRECT_PIN",allow_fail=True)
        need(rc!=0 and not dst.exists() and "OFFICE_PRESERVED_MANIFEST_SCOPE" in
             (OUT/"CONTROL_OFFICE_DIRECT_PIN.log").read_text(encoding="utf-8",errors="replace"),"OFFICE_DIRECT_PIN")
        controls.append("OFFICE_DIRECT_PIN")
        print("CONTROL_OFFICE_DIRECT_PIN=PASS",flush=True)
    finally:
        office.write_bytes(raw)
    # The original Setup owner must still refuse the exact real inputs
    # without the original native T3 owner. No fabricated checkout or grant.
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    missing=OUT/"setup-without-native-owner"
    rc=run([ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",
        agent/"tools/build_setup_core_windows_candidate.ps1","-CenterRoot",setup,"-CenterCommit",PIN["setup"],
        "-OutputRoot",missing,"-ReleaseCacheRoot",OUT/"release-cache","-PublicT3CoreRoot",core/"packages/t3-core",
        "-OriginalQualifiedKernelDist",first/"kernel","-CompiledT3Ui",first/"workspace",
        "-PowerPointBorrowedBundle",first/"powerpoint-borrowed.zip","-PowerPointBorrowedSha256",PIN["officeBundleSha256"],
        "-QualificationKernelCandidate",PIN["candidate"],"-RequireOriginalT3"],
        agent,"CONTROL_ORIGINAL_NATIVE_OWNER_REQUIRED",allow_fail=True)
    data=(OUT/"CONTROL_ORIGINAL_NATIVE_OWNER_REQUIRED.log").read_bytes()
    texts=[data.decode(enc,errors="replace") for enc in ("utf-8-sig","utf-16-le","utf-16-be")]
    need(rc!=0 and not missing.exists() and any("original_t3_candidate_disposable_public_qualification_required" in t for t in texts),
         "ORIGINAL_NATIVE_OWNER_DENIAL")
    controls.append("ORIGINAL_NATIVE_OWNER_REQUIRED")
    print("CONTROL_ORIGINAL_NATIVE_OWNER_REQUIRED=PASS",flush=True)
    need(len(controls)==9,"CONTROL_INVENTORY")
    exact(agent,PIN["agent"],PIN["agentTree"])
    exact(core,PIN["core"],PIN["coreTree"])
    exact(setup,PIN["setup"],PIN["setupTree"])
    record={"schema":"IWXA_AGENT0613_GIT_RESTORE_QUALIFICATION_V1",
        "status":"PASS_EXACT_GIT_INPUT_RESTORE_ONLY","agent":PIN["agent"],"agentTree":PIN["agentTree"],
        "core":PIN["core"],"setup":PIN["setup"],"inputReceipt":proof_expected,
        "independentFreshRestoreCount":2,"restoredFilesPerRun":len(rows),"negativeControls":controls,
        "inventorySha256":sha(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()),
        "platformArchiveSha256":PIN["platformArchiveSha256"],"platformManifestSha256":PIN["platformManifestSha256"],
        "sourceUnchanged":True,"originalSetupMissingNativeOwnerRefused":True,"networkBuild":False,
        "kernelRebuilt":False,"workspaceRebuilt":False,"officeRebuilt":False,"privateT3Checkout":False,
        "privateSignerUsed":False,"productionWriteActivation":False,"stageDPassed":False,
        "installedQualification":"NOT_RUN","productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(record,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_GIT_RESTORE_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_GIT_RESTORE="+data,flush=True)

if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("RESTORE_QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
