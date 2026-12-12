"""Run the original joined native recovery witness on exact preserved K036 bytes, with the original Agent and public Core. Qualification only, no production signer, activation, installer or release."""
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

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_PRESERVED_JOINED_NATIVE_RECOVERY","source":"eb99da49e0b653cc6c457eba1af479d3c397638d","tree":"ffa57657197620701c7eac0ee141aba7a5682384","agent":"e928f2019dead68e5466ac863d88b97578ea4683","agentTree":"1862dd2f233e476c909ff1a4df24580471a4d754","kernelBlob":"c1fcaf252a965688cdb95f2e04def89bb4192a02","kernelSha":"fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e","runtimeSha":"0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e","bundleSha":"19ca64d6ac2fa7d5caf05db3124b97e2fc1a740e9df7699d6871f653f3bbe530","observationSha":"984b284b649a786007fcf4c9beed3fe2679790aa70d6f20bfc1a9e66af2fe78b","workspaceSha":"18b6acf7f9d64b122f24845879c78db66e340e8a8aa4e45f0c3f05cff1638518","oneDistSha":"b04e9a21a42f9a172cc0ae3d76b6a6d5562d8d6646b1f04eb9f04e1f35b60a0a","privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"nativeSource":"98755b1214e6b0cf4ca775370c62805a505b60c7","nativeTree":"d33299f7c7b84d1a208863402286921e38dfdccc","originalGraphAlgorithmBlob":"a812f5ef998cfc675ac6b3ffbce9a20583a4b3c8","originalSealAlgorithmBlob":"f8d7e76968f3e480e9ea7e0e09f90aaf799f4408","originalPredecessorBlob":"7d9e1af4e4a486cac693f337c85d03b5ffd5b056","originalPredecessorBinding":"98e9562c0b255274c467567b23f555bc703c4f25b99b4ae54f25ca654387f680","preservedAssemblyAgent":"ee719bfb37954d53b79f2fbccb895f194339264d","historicalHarnessCommit":"9e7e0d2c73b4969ac23f059b959ab168ca78dab0","historicalRun":48183070668,"originalAssemblyAgentTree":"287d9d71adc97aaf7d71932e3b1016220afecfab","harnessBlobs":{"NativeRecovery.csproj":"20c9a3e2b808ccca47fa5ab0caf8512073c20fa2","Program.cs":"b441c24b7b0a9ccf43543f284db9d8f48c4a2d1d","outer.html":"153cccab3f7b203efbcd12773dbc9296abf43bb5","browser.mjs":"b6a6720a0d12b55fe06d0ccbe57919d0984196d6","recover.mjs":"3f5a862e931425adf60695f53f228ef20d2752ee"},"agentComponents":{"runtime/session_runtime.py":"3eb36518243829c3169d3dae630dbcb7442ee925","runtime/t3_personal_workflow_composer.py":"1b4cdacbae6195973c22e71635b2047c7dc07183","runtime/t3_original_personal_workflow_port.mjs":"6280043ba209bb0b18b529574623d77971548765","qualification/agent067/joined-native-method-recovery.mjs":"a23af98c9d6aef17631a69732165854aaaa3afaa","qualification/agent067/native-method-journal.py":"1a30404fa73722e13068399fcc420ea5610bea39","requirements.txt":"fd09c5c906c6f8bd6813f050c3f4f97469162bf6"}}''')
BASE = "80eb5a8d229dff23c1cab9781deda62f2bd233eb"
PREFIX = "refs/heads/ci/once/agent067-protected-history/"
REQ = ".github/ci-requests/agent0613-preserved-native-recovery.json"
WF = ".github/workflows/agent0613-preserved-native-recovery.yml"
SCRIPT = ".ci/agent0613-preserved-native-recovery/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-preserved-native-recovery"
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
            == {"A\t"+WF,"A\t"+SCRIPT, *("A\t.ci/agent0613-preserved-native-recovery/"+name for name in PIN["harnessBlobs"])}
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
            stderr=subprocess.STDOUT, check=False, timeout=timeout)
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



    # The original journal runner requires a private Agent checkout named
    # source under RUNNER_TEMP. Move the exact separately checked-out tree,
    # not the sparse binary-preservation checkout. No source is modified.
    source=WORK/"agent-source"
    exact(source,PIN["preservedAssemblyAgent"],PIN["originalAssemblyAgentTree"])
    for name,blob in PIN["agentComponents"].items():
        need(git(source,"rev-parse","HEAD:"+name)==blob,"ORIGINAL_AGENT_COMPONENT")
    src=OUT/"source"
    shutil.move(str(source),str(src))
    exact(src,PIN["preservedAssemblyAgent"],PIN["originalAssemblyAgentTree"])
    npm=shutil.which("npm.cmd")
    need(npm is not None,"NPM_REQUIRED")
    npm_cli=Path(npm).parent/"node_modules/npm/bin/npm-cli.js"
    need(npm_cli.is_file(),"NPM_CLI_REQUIRED")
    run([sys.executable,"-m","pip","install","--disable-pip-version-check","-r",src/"requirements.txt"],src,"NATIVE_PYTHON_DEPENDENCIES")
    run(["node",npm_cli,"ci","--ignore-scripts","--no-audit","--no-fund"],core,"ORIGINAL_CORE_DEPENDENCIES")
    run(["node","--check",src/"qualification/agent067/joined-native-method-recovery.mjs"],src,"ORIGINAL_JOINED_SYNTAX")
    run([sys.executable,"-B","-c","import ast,sys,pathlib;ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))",
        src/"qualification/agent067/native-method-journal.py"],src,"ORIGINAL_JOURNAL_SYNTAX")
    harness=OUT/"harness";harness.mkdir()
    for name,blob in PIN["harnessBlobs"].items():
        path=REQUEST/".ci/agent0613-preserved-native-recovery"/name
        need(git(REQUEST,"rev-parse","HEAD:.ci/agent0613-preserved-native-recovery/"+name)==blob
            and git(REQUEST,"hash-object","--no-filters",str(path))==blob,"HISTORICAL_HARNESS_CHANGED")
        shutil.copyfile(path,harness/name)
    run(["dotnet","build",harness/"NativeRecovery.csproj","-c","Release","--nologo"],harness,"ORIGINAL_WEBVIEW2_FIXTURE_BUILD",timeout=600)
    exe=harness/"bin/Release/net8.0-windows/NativeRecovery.exe"
    need(exe.is_file(),"ORIGINAL_WEBVIEW2_FIXTURE_MISSING")
    result={"schema":"IWXA_AGENT0613_JOINED_NATIVE_RECOVERY_EVIDENCE_V1",
        "source":PIN["source"],"sourceTree":PIN["tree"],"agent":PIN["preservedAssemblyAgent"],
        "agentTree":PIN["originalAssemblyAgentTree"],"preservationCommit":PIN["agent"],"observationSha256":PIN["observationSha"],
        "runtimeSha256":PIN["runtimeSha"],"kernelArchiveSha256":PIN["kernelSha"],"oneDistSha256":PIN["oneDistSha"],
        "workspaceSha256":PIN["workspaceSha"],"historicalHarnessCommit":PIN["historicalHarnessCommit"],
        "harnessBlobs":PIN["harnessBlobs"],"agentComponents":PIN["agentComponents"],
        "substrate":"PHYSICAL_WINDOWS_WEBVIEW2_ORIGINAL_INDEXEDDB_AND_NATIVE_PYTHON_JOURNAL",
        "qualificationHarnessOnly":True,"privateSignerUsed":False,"productionWriteActivation":False,
        "stageDPassed":False,"productAccepted":False,"installedQualification":"NOT_RUN","phases":{}}
    evidence=OUT/"native-method-evidence.json"
    checkpoint_hash=None
    for mode,checks,writes in (("checkpoint",20,4),("resume",22,2),("verify",13,0)):
        label="JOINED_"+mode.upper()
        code=run(["node",harness/"recover.mjs",core,fixture/"dist",exe,OUT,mode,src,sys.executable],
            harness,label,timeout=660,allow_fail=True)
        raw=(OUT/(label+".log")).read_text(encoding="utf-8",errors="replace")
        required={"JOINED_PHASE_COMPLETE":mode,"JOINED_CHECKS":str(checks),
            "JOINED_GRAPH_COMMITS":str(writes),"JOINED_JOURNAL_CHILD_EXIT":"PASS","JOINED_BROWSER_EXIT":"PASS"}
        signed=re.findall(r"(?m)^JOINED_SIGNED_PROOFS=([1-9][0-9]{0,7})\r?$",raw)
        if code or len(signed)!=1 or not all(re.search(r"(?m)^"+re.escape(k+"="+v)+r"\r?$",raw) for k,v in required.items()):
            for reason in re.findall(r"(?m)^JOINED_REASON=([A-Z_0-9]{1,100})\r?$",raw):
                print(label+"_REASON="+reason,flush=True)
            raise ValueError(label+"_FAILED")
        need(evidence.is_file() and not evidence.is_symlink() and evidence.stat().st_size<2048,"CHECKPOINT_REQUIRED")
        proof=read(evidence)
        need(set(proof)=={"journalDigest","requestSha256","attemptDigest","firstBindingEpoch","initialDraftSha256","targetDraftSha256"}
            and all(isinstance(x,str) and re.fullmatch("[a-f0-9]{64}",x) for x in proof.values()),"CHECKPOINT_SCOPE")
        actual=sha(evidence.read_bytes())
        if mode=="checkpoint":checkpoint_hash=actual
        else:need(actual==checkpoint_hash,"CHECKPOINT_MUTATED")
        result["phases"][mode]={"status":"PASS","checks":checks,"graphCommits":writes,
            "signedProofs":int(signed[0]),"journalChildExited":True,"browserExited":True}
        print(label+"=PASS",flush=True)
    need(not git(src,"diff","--name-only","HEAD","--") and not git(core_root,"diff","--name-only","HEAD","--")
        and not git(agent,"status","--porcelain","--untracked-files=all"),"ORIGINAL_SOURCE_CHANGED")
    result["checkpointSha256"]=checkpoint_hash
    result["status"]="PASS_JOINED_NATIVE_RECOVERY_QUALIFICATION_ONLY"
    result["originalPhysicalKernelDatabaseCount"]=1
    result["actualNativeJournalProcessRestarts"]=2
    result["originalPhysicalWebViewRestarts"]=2
    data=json.dumps(result,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_RECOVERY_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_RECOVERY="+data,flush=True)

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--admit"]:admit()
        elif sys.argv[1:]==["--qualify"]:verify()
        else:raise ValueError("MODE_REQUIRED")
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
