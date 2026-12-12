"""Exact component-only Agent 0.6.13 hosted qualification.
Only bounded statuses appear in public logs. Never acquires a signer,
grants writes, publishes a product or writes a private repository.
"""
from __future__ import annotations
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
import zipfile

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_PROTECTED_READ_ONLY_PAIR","source":"eb99da49e0b653cc6c457eba1af479d3c397638d","tree":"ffa57657197620701c7eac0ee141aba7a5682384","agent":"ee719bfb37954d53b79f2fbccb895f194339264d","agentTree":"287d9d71adc97aaf7d71932e3b1016220afecfab","kernelBlob":"c1fcaf252a965688cdb95f2e04def89bb4192a02","kernelArchiveSha256":"fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e","kernelArchiveBytes":1655637,"agentProfileBlob":"e5523dcc7076a9139e906535ebb42fcabe7e0fd4","platformArtifact":16537559858,"platformRun":48812869587,"platformOuterSha256":"3d452d512611c5f2c50cfac2903cba8dd6f5a8986c4c22753fa1ce36803c5a3a","platformArchiveSha256":"9cc30f526d0ac4dd217a22fa9d5f735c1ff2a2bfbc7a0d97b869e3e64a83b0eb","platformManifestSha256":"59960c6aed47a6aebbb55c9958c7282b70a7e13213a86c1ee715ea9ae37097c6","recipientSha256":"6b50b5237aa29acf6dd61b52257644bafa2db0d870b979abbb18f96a7d30acef","privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"transfer":"CMS_ENCRYPTED_ONLY"}''')
BASE = "6c3ce44437386041c84a1966b42203af691bb524"
PREFIX = "refs/heads/ci/once/agent0613-protected-prebind/"
REQ = ".github/ci-requests/agent0613-protected-prebind.json"
WF = ".github/workflows/agent0613-protected-prebind.yml"
SCRIPT = ".ci/agent0613-protected-prebind/run.py"
CERT = ".ci/agent0613-protected-prebind/recipient.pem"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-protected-prebind"
CMS = OUT.with_suffix(".cms")
ARCHIVE = "iwxa-kernel-k036-protected-history-20261204-candidate.3.zip"
INPUT = "qualification/agent0613/original-inputs/" + ARCHIVE
RECEIPT = "qualification/agent0613/original-inputs/original-k036-receipt.json"
PROFILE = "config/original-t2-agent-product.json"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
        stderr=subprocess.DEVNULL, encoding="utf-8", timeout=30).strip()

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write("\n")

def admit():
    env=os.environ
    head=git(REQUEST,"rev-parse","HEAD")
    ref=env["GITHUB_REF"]
    parent=ref[len(PREFIX):]
    event=read(Path(env["GITHUB_EVENT_PATH"]))
    need(env.get("GITHUB_ACTIONS")=="true" and env.get("RUNNER_ENVIRONMENT")=="github-hosted"
        and env.get("GITHUB_REPOSITORY")=="Faust-S/Center" and env.get("GITHUB_EVENT_NAME")=="push"
        and env.get("GITHUB_RUN_ATTEMPT")=="1" and sys.version_info[:2]==(3,12)
        and ref.startswith(PREFIX) and bool(re.fullmatch("[a-f0-9]{40}",parent))
        and event.get("before")==parent and event.get("after")==head==env["GITHUB_SHA"]
        and event.get("ref")==ref and all(event.get(k) is False for k in ("created","deleted","forced"))
        and git(REQUEST,"rev-list","--parents","-n","1","HEAD")==head+" "+parent
        and git(REQUEST,"rev-parse",parent+"^")==BASE
        and set(git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent).splitlines())
            =={"A\t"+WF,"A\t"+SCRIPT,"A\t"+CERT}
        and git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQ
        and git(REQUEST,"diff","--name-only","HEAD","--")==""
        and read(REQUEST/REQ)==dict(PIN,preparedSha=parent)
        and sha((REQUEST/CERT).read_bytes())==PIN["recipientSha256"], "ADMISSION_REFUSED")
    print("ADMISSION=PASS",flush=True)

def run(args,cwd,label,log,timeout=420):
    with log.open("wb") as stream:
        proc=subprocess.run([str(a) for a in args],cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,
            check=False,timeout=timeout)
    if proc.returncode:
        # Never output private log lines. Only fixed error identifiers.
        raw=log.read_text(encoding="utf-8",errors="replace")
        known=sorted(set(re.findall(r"\b(?:CURRENT_D4_[A-Z_]+|T3_LOCAL_PROTECTED_READ_ONLY_[A-Z_]+|T3_AGENT_ONE_DIST_[A-Z_]+|T3_D1_DIST_[A-Z_]+|PROJECT_PROCESS_SOURCE_WRITE_ACTIVATION_PENDING|ERR_MODULE_NOT_FOUND|AssertionError|SyntaxError)\b",raw)))
        print(label+"_FAILURE_CODES="+",".join(known[:10]),flush=True)
        if label=="TARGETED_SOURCE_TESTS":
            # The test identifiers are public, but do not expose source
            # snippets, stack traces, paths, fixtures or private data.
            failures=re.findall(r"^not ok (\d+) - ([A-Za-z0-9 ._/-]{1,150})$",raw,re.M)
            for number,title in failures[:5]:
                print("TARGETED_FAILED_TEST="+number+":"+title,flush=True)
        if label.endswith("_RUNTIME_WITNESS"):
            try:
                summary=json.loads(raw.splitlines()[-1])
                if summary.get("status")=="FAIL_ACTUAL_AGENT_ONE_DIST":
                    print(label+"_CHECKS_COMPLETED="+str(int(summary["checks"])),flush=True)
                    code=summary.get("code")
                    if isinstance(code,str) and re.fullmatch("[A-Z_0-9]+",code):
                        print(label+"_CODE="+code,flush=True)
            except (ValueError,KeyError,IndexError,TypeError):
                pass
        raise ValueError(label+"_FAILED")
    print(label+"=PASS",flush=True)

def exact(root,commit,tree):
    need(git(root,"rev-parse","HEAD")==commit and git(root,"rev-parse","HEAD^{tree}")==tree
         and not git(root,"status","--porcelain","--untracked-files=all"),"CHECKOUT_IDENTITY")

def platform():
    admit()
    need(not OUT.exists(),"FRESH_OUTPUT_REQUIRED")
    OUT.mkdir(mode=0o700)
    token=os.environ.pop("PUBLIC_ARTIFACT_READ_TOKEN","")
    need(bool(token),"PUBLIC_ARTIFACT_TOKEN_REQUIRED")
    # curl drops the Authorization header on cross-host redirects.
    target=OUT/"platform.outer.zip"
    result=subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2",
        "--max-time","180","--header","Authorization: Bearer "+token,
        "--header","Accept: application/vnd.github+json","--output",str(target),
        "https://api.github.com/repos/Faust-S/knowledge/actions/artifacts/16537559858/zip"],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False,timeout=240)
    del token
    need(result.returncode==0 and target.is_file(),"PLATFORM_DOWNLOAD_FAILED")
    raw=target.read_bytes()
    need(len(raw)==10294072 and sha(raw)==PIN["platformOuterSha256"],"PLATFORM_OUTER_IDENTITY")
    with zipfile.ZipFile(target) as archive:
        need(archive.testzip() is None and len(archive.namelist())==len(set(archive.namelist())),"PLATFORM_OUTER_ZIP")
        inner=archive.read("platform-inputs.zip")
    need(sha(inner)==PIN["platformArchiveSha256"] and len(inner)==15344017,"PLATFORM_ARCHIVE_IDENTITY")
    (OUT/"platform-inputs.zip").write_bytes(inner)
    with zipfile.ZipFile(OUT/"platform-inputs.zip") as archive:
        need(archive.testzip() is None and len(archive.namelist())==len(set(archive.namelist())),"PLATFORM_INNER_ZIP")
        manifest=archive.read("t3-platform-inputs.json")
    need(sha(manifest)==PIN["platformManifestSha256"],"PLATFORM_MANIFEST_IDENTITY")
    (OUT/"t3-platform-inputs.json").write_bytes(manifest)
    print("EXACT_PUBLIC_PLATFORM_BYTES=PASS",flush=True)

def build():
    admit()
    need(OUT.is_dir() and not CMS.exists(),"EXACT_OUTPUT_REQUIRED")
    need(sha((OUT/"platform-inputs.zip").read_bytes())==PIN["platformArchiveSha256"]
         and sha((OUT/"t3-platform-inputs.json").read_bytes())==PIN["platformManifestSha256"],"PLATFORM_CHANGED")
    agent=WORK/"private-agent"
    exact(agent,PIN["agent"],PIN["agentTree"])
    need(git(agent,"rev-parse","HEAD:"+INPUT)==PIN["kernelBlob"] and git(agent,"rev-parse","HEAD:"+PROFILE)==PIN["agentProfileBlob"],"PRIVATE_INPUT_BLOB")
    receipt=read(agent/RECEIPT)
    need(receipt["archiveGitBlob"]==PIN["kernelBlob"] and receipt["archiveSha256"]==PIN["kernelArchiveSha256"]
        and receipt["archiveBytes"]==PIN["kernelArchiveBytes"] and receipt["productionActivation"] is False
        and receipt["privateReadback"]["status"]=="PASS_FULL_BYTE_READBACK_FROM_COMMITTED_GITHUB_FILE","PRIVATE_INPUT_RECEIPT")
    archive=agent/INPUT
    need(archive.is_file() and not archive.is_symlink() and archive.stat().st_size==PIN["kernelArchiveBytes"]
        and sha(archive.read_bytes())==PIN["kernelArchiveSha256"],"PRIVATE_KERNEL_ARCHIVE")
    first=WORK/"first"
    second=WORK/"second"
    for root in (first,second):
        exact(root,PIN["source"],PIN["tree"])
    need(first.resolve()!=second.resolve(),"BUILD_ROOT_ALIAS")
    core=first/"packages/t3-core"
    decision=read(core/"docs/K036_COMBINED_PROTECTED_COMPONENT_ACCEPTANCE_2026_12_09.json")
    need(decision["releaseAccepted"] is True and decision["productionActivation"] is False
        and decision["archiveSha256"]==PIN["kernelArchiveSha256"] and decision["files"]==receipt["files"],"ORIGINAL_COMPONENT_DECISION")
    expected={x["path"]:x["sha256"] for x in decision["files"]}
    need(set(expected)=={"_iwxa/loader.js","_iwxa/validator.js","_iwxa/current.json","_iwxa/runtime/0.3.6/runtime.js"},"ORIGINAL_COMPONENT_INVENTORY")
    kernel=OUT/"kernel"
    kernel.mkdir(mode=0o700)
    with zipfile.ZipFile(archive) as z:
        need(len(z.infolist())==4 and set(z.namelist())==set(expected) and z.testzip() is None,"EXACT_KERNEL_ZIP")
        for row in z.infolist():
            need(stat.S_IFMT(row.external_attr>>16) in (0,stat.S_IFREG),"KERNEL_ZIP_TYPE")
            data=z.read(row)
            need(sha(data)==expected[row.filename],"KERNEL_MEMBER_DIGEST")
            path=kernel/row.filename
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
    print("PRESERVED_PRIVATE_KERNEL_READBACK=PASS",flush=True)
    tests=["tests/c3-current-stage-d-materialization.test.mjs","tests/current-build-reproducibility.test.mjs",
        "tests/c3-current-t3-readiness-review.test.mjs","tests/t3-current-protected-activation.test.mjs",
        "tests/t3-protected-history-agent-passport.test.mjs","tests/t3-current-activation-binding-plan.test.mjs"]
    witnesses=[]
    for name,root in (("first",first),("second",second)):
        c=root/"packages/t3-core"
        run(["npm","ci","--ignore-scripts","--no-audit","--no-fund"],c,name.upper()+"_NPM_CI",OUT/(name+"-npm.log"))
        if name=="first":
            run(["node","--experimental-strip-types","--test",*tests],c,"TARGETED_SOURCE_TESTS",OUT/"tests.log")
            raw=(OUT/"tests.log").read_text(encoding="utf-8")
            match=re.search(r"^# pass (\d+)$",raw,re.M)
            need(match and re.search(r"^# fail 0$",raw,re.M),"TEST_COUNTS")
            tests_passed=int(match.group(1))
            need(tests_passed>=43,"TEST_COUNT_TOO_SMALL")
            print("TARGETED_PASS="+str(tests_passed),flush=True)
        run(["npm","run","typecheck"],c,name.upper()+"_TYPECHECK",OUT/(name+"-type.log"))
        run(["npm","run","build"],c,name.upper()+"_WORKSPACE_BUILD",OUT/(name+"-workspace.log"))
        run(["node","scripts/verify-dist.mjs"],c,name.upper()+"_WORKSPACE_VERIFY",OUT/(name+"-verify.log"))
        run(["node","scripts/build-original-agent-one-dist.mjs","--qualified-kernel-dist",kernel,
            "--agent-profile",agent/PROFILE,"--t3-build",c/"dist","--output",OUT/name,
            "--receipt",OUT/(name+".json"),"--desktop-agent-control","--local-protected-read-only"],
            c,name.upper()+"_ORIGINAL_ONE_DIST",OUT/(name+"-assembly.log"))
        # Use the exact original Kernel lock's public test-only substrate.
        # Keep both product package.json/lock and product dependency tree
        # unchanged. The witness's existing createRequire accepts this root.
        fixture=OUT/(name+"-runtime-fixture")
        fixture.mkdir(mode=0o700)
        original_lock=read(c/"qualified-runtime-source/k036-security-20261204/package-lock.json")
        dependency=original_lock["packages"]["node_modules/fake-indexeddb"]
        need(dependency["version"]=="6.2.5" and dependency["integrity"]==
            "sha512-CGnyrvbhPlWYMngksqrSSUT1BAVP49dZocrHuK0SvtR0D5TMs5wP0o3j7jexDJW01KSadjBp1M/71o/KR3nD1w==",
            "ORIGINAL_TEST_SUBSTRATE_PIN")
        pkg={"name":"iwxa-original-runtime-witness-fixture","version":"1.0.0",
             "private":True,"dependencies":{"fake-indexeddb":"6.2.5"}}
        locked={"version":dependency["version"],"integrity":dependency["integrity"],
                "resolved":"https://registry.npmjs.org/fake-indexeddb/-/fake-indexeddb-6.2.5.tgz",
                "license":dependency["license"],"engines":dependency["engines"]}
        write(fixture/"package.json",pkg)
        write(fixture/"package-lock.json",dict(name=pkg["name"],version=pkg["version"],
            lockfileVersion=3,requires=True,packages={"":{k:v for k,v in pkg.items() if k!="private"},
                "node_modules/fake-indexeddb":locked}))
        before=sha((fixture/"package-lock.json").read_bytes())
        run(["npm","ci","--ignore-scripts","--no-audit","--no-fund"],fixture,
            name.upper()+"_PINNED_WITNESS_SUBSTRATE",OUT/(name+"-fixture.log"))
        need(sha((fixture/"package-lock.json").read_bytes())==before
            and read(fixture/"node_modules/fake-indexeddb/package.json")["version"]=="6.2.5",
            "ORIGINAL_TEST_SUBSTRATE_CHANGED")
        run(["node","scripts/verify-protected-agent-one-dist.mjs",OUT/name,OUT/(name+".json"),fixture,
            "--local-protected-read-only"],c,name.upper()+"_RUNTIME_WITNESS",OUT/(name+"-witness.log"))
        observed=json.loads((OUT/(name+"-witness.log")).read_text().splitlines()[-1])
        need(observed["status"]=="PASS_ACTUAL_AGENT_ONE_DIST" and observed["actualProductPassport"] is True
            and observed["originalRuntime"] is True and observed["protectedHistoryRead"] is True
            and observed["protectedHistoryWriteActivation"] is False and observed["installedWindows"] is False
            and observed["archiveSha256"]==PIN["kernelArchiveSha256"],"ORIGINAL_RUNTIME_WITNESS")
        witnesses.append(observed)
        print(name.upper()+"_RUNTIME_CHECKS="+str(observed["checks"]),flush=True)
        need(git(root,"diff","--name-only","HEAD","--")=="","SOURCE_CHANGED")
    need(witnesses[0]==witnesses[1],"RUNTIME_WITNESS_PAIR")
    paths=dict(platformArchive=str(OUT/"platform-inputs.zip"),platformManifest=str(OUT/"t3-platform-inputs.json"),
        kernelArchive=str(archive),workspaceFirst=str(first/"packages/t3-core/dist"),
        workspaceSecond=str(second/"packages/t3-core/dist"),oneDistFirst=str(OUT/"first"),
        oneDistSecond=str(OUT/"second"),receiptFirst=str(OUT/"first.json"),receiptSecond=str(OUT/"second.json"))
    write(OUT/"materialized.private.json",paths)
    run(["node","scripts/verify-c3-current-stage-d-materialization.mjs","--observe-local-044",
         OUT/"materialized.private.json",OUT/"observation.json"],core,"EXACT_PROTECTED_PAIR_OBSERVATION",OUT/"observe.log")
    obs=read(OUT/"observation.json")
    need(obs["status"]=="EXACT_BYTE_PAIR_OBSERVED_NOT_ACCEPTED" and obs["productionWriteActivation"] is False
        and obs["productAccepted"] is False and obs["stageDPassed"] is False
        and obs["artifacts"]["kernelArchiveSha256"]==PIN["kernelArchiveSha256"],"OBSERVATION_SCOPE")
    print("PROTECTED_WORKSPACE_PAIR="+json.dumps(obs["artifacts"]["workspace"],separators=(",",":")),flush=True)
    print("PROTECTED_ONE_DIST_PAIR="+json.dumps(obs["artifacts"]["oneDist"],separators=(",",":")),flush=True)
    print("PROTECTED_SIGNED_ATTACHMENT="+json.dumps(obs["workspaceAttachments"][0],separators=(",",":")),flush=True)
    # Export the exact deterministic archives observed above. Existing codec,
    # no reimplementation of Workspace/One Dist packaging.
    zip_js=r'''
import {collectDirectoryEntries,createStoredZip} from './scripts/zip-store.mjs';
import {writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const [dir,out,expected]=process.argv.slice(1),raw=createStoredZip(collectDirectoryEntries(dir));
if(createHash('sha256').update(raw).digest('hex')!==expected)throw Error('ARCHIVE_DIGEST');
writeFileSync(out,raw,{flag:'wx'});
'''
    for key,directory in (("workspace",first/"packages/t3-core/dist"),("oneDist",OUT/"first")):
        run(["node","--input-type=module","-e",zip_js,directory,OUT/(key+".zip"),obs["artifacts"][key]["sha256"]],
            core,key.upper()+"_ARCHIVE_EXPORT",OUT/(key+"-export.log"))
    write(OUT/"runtime-witnesses.json",witnesses)
    write(OUT/"execution.json",dict(schema="IWXA_AGENT0613_HOSTED_PROTECTED_PAIR_EXECUTION_V1",
        request=os.environ["GITHUB_SHA"],source=PIN["source"],tree=PIN["tree"],agent=PIN["agent"],
        agentTree=PIN["agentTree"],kernelBlob=PIN["kernelBlob"],runId=int(os.environ["GITHUB_RUN_ID"]),
        independentBuilds=2,targetedTestsPassed=tests_passed,originalRuntimeWitnesses=2,
        actualIndependentBuildExecution=True,fullStageDExecuted=False,stageDPassed=False,
        productionActivation=False,productAccepted=False,publicationAuthorized=False,privateSignerUsed=False,
        observationSha256=obs["observationSha256"],scope="READ_ONLY_COMPONENT_QUALIFICATION"))
    items=["workspace.zip","oneDist.zip","platform-inputs.zip","t3-platform-inputs.json",
           "observation.json","first.json","second.json","runtime-witnesses.json","execution.json"]
    manifest=dict(schema="IWXA_AGENT0613_PROTECTED_PREBIND_PRESERVATION_V1",source=PIN["source"],
        request=os.environ["GITHUB_SHA"],files=[dict(path=name,bytes=(OUT/name).stat().st_size,
        sha256=sha((OUT/name).read_bytes())) for name in items],productAccepted=False,productionActivation=False)
    write(OUT/"preservation.json",manifest)
    bundle=OUT/"protected-prebinding.zip"
    with zipfile.ZipFile(bundle,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in sorted([*items,"preservation.json"]):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,(OUT/name).read_bytes(),compresslevel=9)
    with zipfile.ZipFile(bundle) as z:
        need(z.testzip() is None and all(sha(z.read(row["path"]))==row["sha256"] for row in manifest["files"]),"PRESERVATION_READBACK")
    print("PRESERVATION_ZIP_BYTES="+str(bundle.stat().st_size),flush=True)
    print("PRESERVATION_ZIP_SHA256="+sha(bundle.read_bytes()),flush=True)
    run(["openssl","cms","-encrypt","-binary","-aes-256-gcm","-outform","DER","-in",bundle,"-out",CMS,REQUEST/CERT],
        OUT,"AUTHENTICATED_CMS_ENCRYPTION",OUT/"encrypt.log")
    need(CMS.is_file() and CMS.stat().st_size>bundle.stat().st_size,"CMS_OUTPUT")
    print("EXACT_PROTECTED_READ_ONLY_PAIR=PASS",flush=True)
    print("PROTECTED_WRITE_ACTIVATION=false",flush=True)

def transport():
    admit()
    token=os.environ.pop("TRANSPORT_TOKEN","")
    need(bool(token),"TRANSPORT_TOKEN_REQUIRED")
    root=Path(os.environ["RUNNER_TEMP"])/"encrypted-input"
    f=root/"agent0613-protected-prebind.cms"
    need(list(root.iterdir())==[f] and f.is_file() and not f.is_symlink(),"CMS_INVENTORY")
    raw=f.read_bytes()
    need(0<len(raw)<32*1024*1024,"CMS_SIZE")
    check=subprocess.run(["openssl","cms","-cmsout","-inform","DER","-in",str(f),"-noout"],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,check=False)
    need(check.returncode==0,"CMS_STRUCTURE")
    def api(path,obj):
        req=urllib.request.Request("https://api.github.com/repos/Faust-S/Center"+path,
            data=json.dumps(obj).encode(),method="POST",headers={"Authorization":"Bearer "+token,
                "Accept":"application/vnd.github+json","Content-Type":"application/json",
                "X-GitHub-Api-Version":"2022-11-28"})
        with urllib.request.urlopen(req,timeout=60) as response:
            return json.load(response)
    head=os.environ["GITHUB_SHA"]
    manifest=dict(schema="IWXA_CMS_CIPHERTEXT_TRANSPORT/1",request=head,source=PIN["source"],
        recipientSha256=PIN["recipientSha256"],cmsSha256=sha(raw),cmsBytes=len(raw),parts=[],
        format="OpenSSL CMS DER AES-256-GCM")
    entries=[]
    for index,offset in enumerate(range(0,len(raw),524288)):
        part=raw[offset:offset+524288]
        name=f"ciphertext/part-{index:04d}.cms"
        b=api("/git/blobs",dict(content=base64.b64encode(part).decode(),encoding="base64"))["sha"]
        need(b==hashlib.sha1(b"blob "+str(len(part)).encode()+bytes([0])+part).hexdigest(),"TRANSPORT_BLOB")
        entries.append(dict(path=name,mode="100644",type="blob",sha=b))
        manifest["parts"].append(dict(path=name,bytes=len(part),sha256=sha(part),blob=b))
    entries.append(dict(path="transport.json",mode="100644",type="blob",content=json.dumps(manifest,indent=2)+"\n"))
    tree=api("/git/trees",dict(tree=entries))["sha"]
    commit=api("/git/commits",dict(message="Temporary CMS-only protected prebinding transport [skip ci]",tree=tree,parents=[head]))["sha"]
    branch="refs/heads/transport/agent0613-protected-prebind/"+head
    result=api("/git/refs",dict(ref=branch,sha=commit))
    need(result["ref"]==branch and result["object"]["sha"]==commit,"TRANSPORT_REF")
    print("EXACT_CMS_TRANSPORT_COMMIT="+commit)
    print("EXACT_CMS_SHA256="+manifest["cmsSha256"])
    print("EXACT_CMS_BYTES="+str(manifest["cmsBytes"]))
    print("EXACT_CMS_PARTS="+str(len(manifest["parts"])))
    print("PRIVATE_REPOSITORY_WRITE=false")

if __name__=="__main__":
    try:
        {"--admit":admit,"--platform":platform,"--build":build,"--transport":transport}[sys.argv[1]]()
    except ValueError as e:
        code=str(e)
        print("PREBIND_FAILURE="+(code if re.fullmatch("[A-Z_0-9]+",code) else "INTERNAL"))
        sys.exit(1)
    except Exception:
        print("PREBIND_FAILURE=INTERNAL")
        sys.exit(1)
