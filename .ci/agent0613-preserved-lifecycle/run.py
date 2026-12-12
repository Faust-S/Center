"""Execute existing signed qualification on preserved, verified original runtime bytes.
No new Kernel build, private T2/T3 checkout, production signer, release or activation.
Only fixed status, bounded counts and evidence digests are emitted to public CI.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import zipfile

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_PRESERVED_SIGNED_LIFECYCLE","source":"eb99da49e0b653cc6c457eba1af479d3c397638d","tree":"ffa57657197620701c7eac0ee141aba7a5682384","agent":"e928f2019dead68e5466ac863d88b97578ea4683","agentTree":"1862dd2f233e476c909ff1a4df24580471a4d754","kernelBlob":"c1fcaf252a965688cdb95f2e04def89bb4192a02","kernelSha":"fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e","runtimeSha":"0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e","bundleSha":"19ca64d6ac2fa7d5caf05db3124b97e2fc1a740e9df7699d6871f653f3bbe530","observationSha":"984b284b649a786007fcf4c9beed3fe2679790aa70d6f20bfc1a9e66af2fe78b","workspaceSha":"18b6acf7f9d64b122f24845879c78db66e340e8a8aa4e45f0c3f05cff1638518","oneDistSha":"b04e9a21a42f9a172cc0ae3d76b6a6d5562d8d6646b1f04eb9f04e1f35b60a0a","privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false}''')
BASE = "5c9f4589846833013d107447b79cc41ac190048d"
PREFIX = "refs/heads/ci/once/agent0613-preserved-lifecycle/"
REQ = ".github/ci-requests/agent0613-preserved-lifecycle.json"
WF = ".github/workflows/agent0613-preserved-lifecycle.yml"
SCRIPT = ".ci/agent0613-preserved-lifecycle/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-preserved-lifecycle"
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
            stderr=subprocess.STDOUT, check=False, timeout=timeout)
    if not allow_fail:
        need(proc.returncode==0, name+"_FAILED")
    return proc.returncode

def verify():
    admit()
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

    # Same public dependency locks as original writer and pair; no private source build.
    run(["npm","ci","--ignore-scripts","--no-audit","--no-fund"],core,"CORE_NPM")
    dep=read(core/"qualified-runtime-source/k036-security-20261204/package-lock.json")["packages"]["node_modules/fake-indexeddb"]
    need(dep["version"]=="6.2.5" and dep["integrity"]==
        "sha512-CGnyrvbhPlWYMngksqrSSUT1BAVP49dZocrHuK0SvtR0D5TMs5wP0o3j7jexDJW01KSadjBp1M/71o/KR3nD1w==",
        "SUBSTRATE_PIN")
    pkg={"name":"iwxa-preserved-signed-fixture","version":"1.0.0","private":True,"dependencies":{"fake-indexeddb":"6.2.5"}}
    write(fixture/"package.json",pkg)
    locked={k:dep[k] for k in ("version","integrity","license","engines")}
    locked["resolved"]="https://registry.npmjs.org/fake-indexeddb/-/fake-indexeddb-6.2.5.tgz"
    write(fixture/"package-lock.json",dict(name=pkg["name"],version=pkg["version"],lockfileVersion=3,requires=True,
        packages={"":{k:v for k,v in pkg.items() if k!="private"},"node_modules/fake-indexeddb":locked}))
    lock_sha=sha((fixture/"package-lock.json").read_bytes())
    run(["npm","ci","--ignore-scripts","--no-audit","--no-fund"],fixture,"ORIGINAL_WITNESS_SUBSTRATE")
    need(sha((fixture/"package-lock.json").read_bytes())==lock_sha and
        read(fixture/"node_modules/fake-indexeddb/package.json")["version"]=="6.2.5","SUBSTRATE_CHANGED")

    # Preserve all original test bodies and imports. Replace ONLY the original
    # source-tree input loader with a verified archive input loader in a
    # disposable copy; never invent a candidate source marker or change the gate.
    original=core/"scripts/probe-k036-c3-mapping.mjs"
    text=original.read_text(encoding="utf-8")
    start=text.index('    const marker=JSON.parse(readFileSync(join(protectedRoot,"PROTECTED_HISTORY_CANDIDATE.json"),"utf8"));')
    end=text.index('  }else{\n  check("exact archive hash"',start)
    old=text[start:end]
    need(old.count("report.archiveSha256=null")==1 and old.count("require=createRequire")==1,"ORIGINAL_LOADER_SHAPE")
    new='''    const archiveBytes=readFileSync(join(protectedRoot,"kernel.zip"));
    check("exact preserved original accepted component archive",hash(archiveBytes)==="'''+PIN["kernelSha"]+'''");
    const pointer=JSON.parse(readFileSync(join(protectedRoot,"dist","_iwxa","current.json"),"utf8"));
    const version=pointer.runtime_version;
    assert.equal(version,"0.3.6");assert.equal(pointer.contract_version,"1.3.0");
    bytes=readFileSync(join(protectedRoot,"dist","_iwxa","runtime",version,"runtime.js"));
    assert.equal(hash(bytes),"'''+PIN["runtimeSha"]+'''");
    current={runtime_version:version,contract_version:pointer.contract_version,status:"active"};
    require=createRequire(join(protectedRoot,"package.json"));
    report.archiveSha256=hash(archiveBytes);report.runtimeSha256=hash(bytes);
    report.substrate="PRESERVED_EXACT_ORIGINAL_PROTECTED_RUNTIME_NODE_FAKE_INDEXEDDB";
'''
    adapted=text[:start]+new+text[end:]
    adapter=core/"scripts/.agent0613-preserved-probe.mjs"
    need(not adapter.exists(),"ADAPTER_EXISTS")
    adapter.write_text(adapted,encoding="utf-8")
    run(["node","--check",adapter],core,"ADAPTER_SYNTAX")
    result={"schema":"IWXA_AGENT0613_PRESERVED_SIGNED_EVIDENCE_V1","source":PIN["source"],"sourceTree":PIN["tree"],
        "agent":PIN["agent"],"observationSha256":PIN["observationSha"],"kernelSha256":PIN["kernelSha"],
        "runtimeSha256":PIN["runtimeSha"],"workspaceSha256":PIN["workspaceSha"],"oneDistSha256":PIN["oneDistSha"],
        "originalProbeSha256":sha(original.read_bytes()),"adapterSha256":sha(adapter.read_bytes()),
        "substrate":"ORIGINAL_NODE_FAKE_INDEXEDDB_6.2.5_TEST_FIXTURE","productionWriteActivation":False,
        "privateSignerUsed":False,"stageDPassed":False,"productAccepted":False,"installedQualification":"NOT_RUN","checks":{}}
    for name,mode,key,status in [
        ("writer","--protected-personal-signed-write","personalSignedProtectedWrite","PASS_PERSONAL_SIGNED_PROTECTED_WRITE_QUALIFICATION_ONLY"),
        ("lifecycle","--protected-personal-signed-lifecycle","personalSignedProtectedLifecycle","PASS_PERSONAL_SIGNED_PROTECTED_LIFECYCLE_QUALIFICATION_ONLY")]:
        path=OUT/(name+".json")
        code=run(["node",adapter,mode,fixture,path],core,name.upper(),allow_fail=True)
        need(path.is_file(),name.upper()+"_REPORT_MISSING")
        report=read(path)
        if code or report.get("status")!=status:
            error=report.get("error") or {}
            reason=error.get("code")
            if isinstance(reason,str) and re.fullmatch("[A-Z0-9_]{1,100}",reason):
                print(name.upper()+"_FAILURE_CODE="+reason,flush=True)
            print(name.upper()+"_COMPLETED_CHECKS="+str(len(report.get("checks",[]))),flush=True)
            raise ValueError(name.upper()+"_FAILED")
        need(report["runtimeSha256"]==PIN["runtimeSha"] and report["archiveSha256"]==PIN["kernelSha"]
            and report["approval"] is False and report["physicalBrowser"] is False,"REPORT_SCOPE")
        o=report["observations"][key]
        need(o["qualificationHarnessOnly"] is True and o["productionWriteActivation"] is False
            and o["originalRuntimeReconnect"] is True,"ORIGINAL_SIGNED_SCOPE")
        if name=="writer":
            need(o["actualRuntime"] and o["graphDispatches"]==7 and o["partialRevisionRecoveryAfterReconnect"] is True
                and o["retainedExactRequest"] is True and o["productionGrant"] is False,"ORIGINAL_WRITER_INCOMPLETE")
            fields=("graphDispatches","realSignedPersonalProofs","partialRevisionRecoveryAfterReconnect","retainedExactRequest")
        else:
            need(o["sourceFamilies"]==8 and o["sourceRevisions"]==24 and o["tombstones"]==8
                and o["signedFamilyWrites"]==24 and o["signedRouteWrites"]==6
                and o["independentProtectedExchange"] and o["originalMethodRoute"] and o["partialRecovery"]
                and not o["physicalBrowser"],"ORIGINAL_LIFECYCLE_INCOMPLETE")
            fields=("sourceFamilies","sourceRevisions","tombstones","signedFamilyWrites","signedMethodFixtureWrites",
                "signedRouteWrites","signedProofs","signedImportReadProofs","independentProtectedExchange","originalMethodRoute","partialRecovery")
        observed={field:o[field] for field in fields}
        need(all(type(v) in (int,bool) for v in observed.values()),"EVIDENCE_TYPE")
        result["checks"][name]={"status":"PASS","count":len(report["checks"]),"rawReportSha256":sha(path.read_bytes()),"observed":observed}
        print(name.upper()+"=PASS",flush=True)
    adapter.unlink()
    need(not git(core_root,"diff","--name-only","HEAD","--"),"ORIGINAL_SOURCE_CHANGED")
    need(not git(agent,"status","--porcelain","--untracked-files=all"),"PRIVATE_INPUT_CHANGED")
    result["status"]="PASS_SIGNED_QUALIFICATION_ONLY"
    # Public summary contains only exact identity, counts, booleans and digests.
    evidence=json.dumps(result,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_EVIDENCE_SHA256="+sha(evidence.encode()),flush=True)
    print("NORMALIZED_EVIDENCE="+evidence,flush=True)

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--admit"]: admit()
        elif sys.argv[1:]==["--qualify"]: verify()
        else: raise ValueError("MODE_REQUIRED")
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z0-9_]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
