"""Qualification only: restored bytes, receipt relocation and original Setup refusal. No native T3 checkout or build."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_PRESERVED_CANDIDATE_SETUP_ADMISSION","agent":"403db7f095b9b4089f447b1a80ab324ee3ace424","agentTree":"f1cc2a14e82bff9f2698fc6df0d9251a1ae8a894","agentParent":"9d4d034b33dced09c75047638221ed814f665e10","core":"eb99da49e0b653cc6c457eba1af479d3c397638d","coreTree":"ffa57657197620701c7eac0ee141aba7a5682384","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d","blobs":{"tools/build_setup_core_windows_candidate.ps1":"2c5b9c5593ab8811e7b9a41bcf44c2eca384e1b4","qualification/agent0613/prepare-preserved-candidate-dist.py":"69aed1e9266e5ea2451feca7a461a6ee41fb21e7"},"productionGuardBlob":"772cd65ef8ff7308dcf451b7600d565fdd3379b5","candidate":"iwxa-kernel-k036-protected-history-20261204-candidate.3","originalReceiptNormalization":"5695795fe9810e03bd041b55d61b84c923d98bc0d6f5e1d33882f49676e29b1b","privateT3Checkout":false,"privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"installedQualification":false}''')
BASE = "9873da2e016e77206f8a1eb736beb2e588306805"
PREFIX = "refs/heads/ci/once/agent067-protected-history/"
REQ = ".github/ci-requests/agent0613-preserved-candidate-setup-admission.json"
WF = ".github/workflows/agent0613-preserved-candidate-setup-admission.yml"
SCRIPT = ".ci/agent0613-preserved-candidate-setup-admission/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-preserved-candidate-setup-admission"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def git(root, *args):
    return subprocess.check_output(["git","-C",str(root),*args],
        stderr=subprocess.DEVNULL,encoding="utf-8",timeout=30).strip()

def admit():
    env=os.environ
    ref=env["GITHUB_REF"]
    parent=ref[len(PREFIX):]
    head=git(REQUEST,"rev-parse","HEAD")
    event=read(Path(env["GITHUB_EVENT_PATH"]))
    need(env.get("GITHUB_ACTIONS")=="true" and env.get("RUNNER_ENVIRONMENT")=="github-hosted"
        and env.get("GITHUB_REPOSITORY")=="Faust-S/Center" and env.get("GITHUB_EVENT_NAME")=="push"
        and env.get("GITHUB_RUN_ATTEMPT")=="1" and sys.version_info[:2]==(3,12)
        and ref.startswith(PREFIX) and bool(re.fullmatch("[a-f0-9]{40}",parent))
        and event.get("before")==parent and event.get("after")==head==env["GITHUB_SHA"]
        and event.get("ref")==ref and all(event.get(k) is False for k in ("created","deleted","forced"))
        and git(REQUEST,"rev-list","--parents","-n","1","HEAD")==head+" "+parent
        and git(REQUEST,"rev-parse",parent+"^")==BASE
        and set(git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent).splitlines())=={"A\t"+WF,"A\t"+SCRIPT}
        and git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQ
        and not git(REQUEST,"status","--porcelain","--untracked-files=all")
        and read(REQUEST/REQ)==dict(PIN,preparedSha=parent),"ADMISSION_REFUSED")
    print("ADMISSION=PASS",flush=True)

def exact(root,commit,tree):
    need(git(root,"rev-parse","HEAD")==commit and git(root,"rev-parse","HEAD^{tree}")==tree
         and not git(root,"status","--porcelain","--untracked-files=all"),"EXACT_CHECKOUT_REQUIRED")

def run(args,cwd,name,timeout=300,env=None,refuse=None):
    with (OUT/(name+".log")).open("xb") as log:
        result=subprocess.run([str(x) for x in args],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,
            env=env,timeout=timeout,check=False)
    raw=(OUT/(name+".log")).read_bytes()
    text=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig",errors="replace")
    if refuse:
        need(result.returncode!=0 and refuse in text,name+"_REFUSAL_MISSING")
    else:
        if result.returncode:
            # No raw private paths, sources, receipt values or tracebacks.
            for code in sorted(set(re.findall(r"(?:PRESERVED_CANDIDATE_REFUSED=|PRESERVED_CANDIDATE_|agent06_original_t3_)[A-Za-z0-9_]{1,150}",text))):
                print("BOUNDED_REASON="+code,flush=True)
        need(result.returncode==0,name+"_FAILED")
    print(name+"=PASS",flush=True)
    return text

def verify():
    admit()
    need(os.name=="nt","WINDOWS_REQUIRED")
    OUT.mkdir(mode=0o700)
    agent=WORK/"private-agent"; coreRepo=WORK/"core"; core=coreRepo/"packages/t3-core"; center=WORK/"setup-core"
    exact(agent,PIN["agent"],PIN["agentTree"]); exact(coreRepo,PIN["core"],PIN["coreTree"]); exact(center,PIN["setup"],PIN["setupTree"])
    need(git(agent,"rev-parse","HEAD^")==PIN["agentParent"]
         and set(git(agent,"diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines())==set(PIN["blobs"])
         and all(git(agent,"rev-parse","HEAD:"+p)==v for p,v in PIN["blobs"].items())
         and git(agent,"rev-parse","HEAD:tools/t3_one_core_payload.py")==PIN["productionGuardBlob"],"EXACT_CHANGE_REQUIRED")
    qual=agent/"qualification/agent0613"; inputs=OUT/"inputs"; inputs.mkdir()
    run([sys.executable,"-B",qual/"restore-protected-prebinding.py",
         qual/"original-inputs/protected-prebinding/parts.json",inputs/"pair"],agent,"RESTORE_SAVED_PAIR")
    helper=qual/"prepare-preserved-candidate-dist.py"
    def prep(path,label):
        t=run([sys.executable,"-B",helper,"prepare","--inputs",inputs,"--core",core,"--output",path],agent,label)
        need("PRESERVED_CANDIDATE_DIST=PASS:135" in t,label+"_INVENTORY")
    first=OUT/"first"; second=OUT/"second"
    prep(first,"PREPARE_FIRST")
    prep(second,"PREPARE_RELOCATED")
    dist=first/"dist"; receipt=first/"candidate-receipt.json"
    raw=receipt.read_bytes()
    def files(root):
        return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
    one=files(dist)
    need(len(one)==63 and one==files(second/"dist") and sha((first/"oneDist.zip").read_bytes())=="b04e9a21a42f9a172cc0ae3d76b6a6d5562d8d6646b1f04eb9f04e1f35b60a0a","DIST_RELOCATION_IDENTITY")
    rec1=read(receipt);rec2=read(second/"candidate-receipt.json")
    need(rec1.pop("output")==str(dist) and rec2.pop("output")==str(second/"dist") and rec1==rec2,"RECEIPT_RELOCATION_IDENTITY")
    verify_args=[sys.executable,"-B",helper,"verify","--core",core,"--dist",dist,"--receipt",receipt]
    controls=[]
    for label,key,value,reason in (
        ("RECEIPT_OUTPUT","output",str(second/"dist"),"PRESERVED_CANDIDATE_RECEIPT_RELOCATION"),
        ("RECEIPT_RELEASE","original_kernel_release_accepted",True,"receipt_identity_invalid"),
        ("RECEIPT_WRITE","original_protected_history_write_activated",True,"PRESERVED_CANDIDATE_RECEIPT_OBSERVED_DIGEST"),
        ("RECEIPT_EXTRA","unexpected_field",True,"PRESERVED_CANDIDATE_RECEIPT_OBSERVED_DIGEST"),
        ("RECEIPT_ARCHIVE","original_kernel_candidate_archive_sha256","0"*64,"receipt_identity_invalid")):
        record=read(receipt);record[key]=value
        try:
            receipt.write_text(json.dumps(record),encoding="utf-8")
            run(verify_args,agent,label,refuse=reason)
            controls.append(label)
        finally:
            receipt.write_bytes(raw)
    asset=next(p for p in (dist/"workspace/assets").rglob("*") if p.is_file())
    saved=asset.read_bytes()
    try:
        asset.write_bytes(saved+b"\n")
        run(verify_args,agent,"DIST_ASSET",refuse="protected_prebind_dist_bytes_changed")
        controls.append("DIST_ASSET")
    finally:
        asset.write_bytes(saved)
    run(verify_args,agent,"READBACK")
    need(files(dist)==one and receipt.read_bytes()==raw,"READBACK_CHANGED")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    script=agent/"tools/build_setup_core_windows_candidate.ps1"
    parser="$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$t,[ref]$e);if($e.Count -ne 0){exit 1}"
    # File argument avoids ambiguous Windows PowerShell -Command quoting.
    parse=OUT/"parse.ps1";parse.write_text(parser,encoding="ascii")
    run([ps,"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",parse,script],agent,"ORIGINAL_SETUP_PARSE")
    empty_owner=OUT/"not-native-owner";empty_owner.mkdir()
    output=OUT/"not-created-setup"
    args=[ps,"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",script,
          "-CenterRoot",center,"-CenterCommit",PIN["setup"],"-OutputRoot",output,
          "-PublicT3CoreRoot",core,"-PublicT3OneDistRoot",dist,"-PublicT3OneDistReceipt",receipt,
          "-RequireOriginalT3","-OriginalT3OwnerRoot",empty_owner,
          "-QualificationKernelCandidate",PIN["candidate"]]
    env=dict(os.environ,QUALIFICATION_GROUP="protected-history-owner-preview",
             IWXA_AGENT06_QUALIFICATION_SCOPE="PERSONAL_RELEASE")
    env.pop("PSModulePath",None)
    for label,extra,custom,reason in (
        ("NO_EXPLICIT_REUSE",[],env,"original_t3_candidate_disposable_public_qualification_required"),
        ("WRONG_GROUP",["-PreservedProtectedPrebinding"],dict(env,QUALIFICATION_GROUP="owner-preview"),"original_t3_preserved_prebinding_scope_denied"),
        ("ACTIVATION_REFUSED",["-PreservedProtectedPrebinding","-ProtectedProjectProcessActivationReceipt",receipt],env,"original_t3_preserved_prebinding_scope_denied"),
        ("ORIGINAL_NATIVE_OWNER_REQUIRED",["-PreservedProtectedPrebinding"],env,"original_t3_preserved_prebinding_admission_failed")):
        run(args+extra,agent,label,env=custom,refuse=reason)
        need(not output.exists(),"SETUP_OUTPUT_CREATED_ON_REFUSAL")
        controls.append(label)
    # Verify the unchanged original Setup source tests.
    run([sys.executable,"-m","pip","install","--disable-pip-version-check","-r",agent/"requirements-ci.txt"],agent,"TEST_DEPS")
    xml=OUT/"setup-tests.xml"
    run([sys.executable,"-B","-m","pytest","-p","no:cacheprovider","-q",
        "tests/test_agent06_setup_core_script_integrity.py","--junitxml",xml],agent,"SETUP_SOURCE_REGRESSION")
    cases=ET.parse(xml).getroot().findall(".//testcase")
    need(len(cases)==14 and all(not any(c.tag in ("failure","error","skipped") for c in row) for row in cases),"TEST_INVENTORY")
    exact(agent,PIN["agent"],PIN["agentTree"]);exact(coreRepo,PIN["core"],PIN["coreTree"])
    result={"schema":"IWXA_AGENT0613_PRESERVED_CANDIDATE_SETUP_ADMISSION_V1","status":"PASS_SOURCE_ADMISSION_ONLY",
        "agent":PIN["agent"],"agentTree":PIN["agentTree"],"restoredDistFiles":63,"originalPackageFiles":135,
        "receiptRelocations":2,"normalizedOriginalReceiptSha256":PIN["originalReceiptNormalization"],
        "oneDistSha256":sha((first/"oneDist.zip").read_bytes()),"negativeControls":controls,
        "setupSourceTests":len(cases),"originalSetupParse":"PASS","setupOutputCreated":False,
        "kernelRebuilt":False,"workspaceRebuilt":False,"oneDistRebuilt":False,"privateT3Checkout":False,
        "privateSignerUsed":False,"productionWriteActivation":False,"stageDPassed":False,
        "installedQualification":"NOT_RUN","productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(result,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_PRESERVED_CANDIDATE_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_PRESERVED_CANDIDATE="+data,flush=True)

if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,150}",code) else type(error).__name__),flush=True)
        sys.exit(1)
