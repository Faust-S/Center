"""Original component compiler witness. Not a Setup build or an owner-admission route."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"T4_EXACT_ORDINARY_NATIVE_DESKTOP_COMPONENT_COMPILE_ONLY","agent":"2db78881362d6a71a1eb94b4a7293f08661387c2","agentTree":"756e5d4d01da23497cada7d627a9946d1b29af15","desktopTree":"f5ab3f96b38a75e8f518b34a79636fbe4463aec4","originalPhaseBlob":"07dfd9330807ecb47fb3a247ec570a6cca163fac","publicSourcePrepBlob":"7e597da3ab418a564b056662dfbeaa22495c5786","candidate":"","node":"22.16.0","rust":"1.100.1","sourceQualificationRuns":[49016131758,49017100889,49018738913,49023117089,49026141840,49093282615],"privateT3Checkout":false,"privateSigner":false,"packageBuild":false,"installerBuild":false,"productionActivation":false,"installedQualification":false,"publish":false,"productAccepted":false,"privateBinaryUpload":false}''')
BASE = "e87f4e4b120d8a4d98e002a34f7177ed71c0e8b1"
PREFIX = "refs/heads/ci/once/t4-native-desktop-component/"
REQ = ".github/ci-requests/t4-native-desktop-component.json"
WF = ".github/workflows/t4-native-desktop-component.yml"
SCRIPT = ".ci/t4-native-desktop-component/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "t4-native-desktop-component"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def read(path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig"))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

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

def exact(agent):
    need(git(agent,"rev-parse","HEAD")==PIN["agent"]
        and git(agent,"rev-parse","HEAD^{tree}")==PIN["agentTree"]
        and git(agent,"rev-parse","HEAD:desktop")==PIN["desktopTree"]
        and git(agent,"rev-parse","HEAD:qualification/phase1/build_native_windows_setup_candidate.ps1")==PIN["originalPhaseBlob"]
        and git(agent,"rev-parse","HEAD:scripts/prepare-public-modules.mjs")==PIN["publicSourcePrepBlob"]
        and not git(agent,"status","--porcelain","--untracked-files=all"),"EXACT_AGENT_INPUT_REQUIRED")

def tool_output(args):
    return subprocess.check_output(args,stderr=subprocess.DEVNULL,encoding="utf-8",timeout=30).strip()

def pe(path):
    need(path.is_file() and path.stat().st_size>1024,"NATIVE_BINARY_MISSING")
    with path.open("rb") as f:
        header=f.read(64)
        need(header[:2]==b"MZ","NATIVE_BINARY_DOS_HEADER")
        f.seek(struct.unpack_from("<I",header,60)[0])
        need(f.read(4)==b"PE\x00\x00","NATIVE_BINARY_PE_HEADER")
        machine=struct.unpack("<H",f.read(2))[0]
        need(machine in (0x8664,0x14c),"NATIVE_BINARY_MACHINE")
    return {"bytes":path.stat().st_size,"sha256":file_sha(path),"machine":hex(machine)}

def plain(p):
    info=p.lstat()
    need(not stat.S_ISLNK(info.st_mode) and not
         (getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)),
         "COMPONENT_LINK")

def verify():
    admit()
    need(os.name=="nt","WINDOWS_REQUIRED")
    agent=WORK/"private-agent"
    exact(agent)
    need(tool_output(["node","--version"])=="v"+PIN["node"]
         and tool_output(["rustc","--version"]).split()[1]==PIN["rust"],
         "EXACT_TOOLCHAIN_REQUIRED")
    # Confirm that this original component's only fetched module owners are
    # the two public, already pinned source modules, not native private T3.
    modules=read(agent/"config/public-module-sources.json")["modules"]
    need({m["id"]:(m["repository"],m["revision"]) for m in modules if m["id"] in ("u04","activity")}
         =={"u04":("Faust-S/Br-test","1548cf607616904f78085e1e6f32a984022efa5b"),
            "activity":("Faust-S/knowledge","173002a585438615a2695e9beb4ada54fe4c83f2")},"PUBLIC_MODULE_PINS")
    OUT.mkdir(mode=0o700)
    build=OUT/"build"; logs=OUT/"logs"; cache=OUT/"cache"
    for path in (build,logs,cache):
        path.mkdir()
    # Take an exact prefix of the original, pinned phase-1 builder only in
    # this disposable witness. Stop BEFORE its first product-package line.
    # Do not change the original script or its native-owner/installer gates.
    source=(agent/"qualification/phase1/build_native_windows_setup_candidate.ps1").read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(source)).encode()+b"\x00"+source).hexdigest()
    need(blob==PIN["originalPhaseBlob"],"ORIGINAL_PHASE_BYTES")
    marker=b"$packageBuild=Join-Path $BuildRoot 'package'"
    need(source.count(marker)==1,"ORIGINAL_PHASE_BOUNDARY")
    prefix=source.split(marker,1)[0]
    need(b"Invoke-NativeNpm @('run','tauri:build','--','--no-bundle')" in prefix
         and b"'native_candidate_rust_test_compile_failed'" in prefix
         and b"'native_candidate_tauri_artifacts_missing'" in prefix
         and b"$packageBuild=" not in prefix,"ORIGINAL_COMPILE_STAGES")
    witness=OUT/"native-component-stage.ps1"
    witness.write_bytes(prefix+b"\nWrite-Output 'NATIVE_DESKTOP_STAGE_ONLY=PASS'\n")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    parser=OUT/"parse.ps1"
    parser.write_text("$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$t,[ref]$e);if($e.Count -ne 0){exit 1}",encoding="ascii")
    env={k:v for k,v in os.environ.items() if k.lower() not in ("psmodulepath","cargo_target_dir")}
    def run(args,name,timeout):
        path=logs/(name+".log")
        with path.open("xb") as log:
            result=subprocess.run([str(x) for x in args],cwd=agent,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=timeout)
        raw=path.read_bytes()
        text=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig",errors="replace")
        if result.returncode:
            for code in sorted(set(re.findall(r"\bnative_candidate_[a-z0-9_]{1,100}\b",text))):
                print("BOUNDED_REASON="+code,flush=True)
        need(result.returncode==0,name+"_FAILED")
        print(name+"=PASS",flush=True)
        return text
    run([ps,"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",parser,witness],"ORIGINAL_PHASE_PARSE",60)
    print("ORIGINAL_NATIVE_COMPONENT_COMPILATION=STARTED",flush=True)
    out=run([ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",witness,
         "-RepoRoot",agent,"-BuildRoot",build,"-LogsRoot",logs,"-ReleaseCache",cache,
         "-SourceCommit",PIN["agent"],"-SourceTree",PIN["agentTree"]],"ORIGINAL_NATIVE_COMPONENT_COMPILE",6200)
    need("NATIVE_DESKTOP_STAGE_ONLY=PASS" in out,"ORIGINAL_STAGE_NOT_COMPLETED")
    stage=read(logs/"native-desktop-source-stage.json")
    need(stage["status"]=="READY" and stage["source_commit"]==PIN["agent"]
         and stage["source_tree"]==PIN["agentTree"],"DESKTOP_STAGE_IDENTITY")
    dist=build/"native-desktop/dist"
    model=read(dist/"modeling-native-build.json")
    modelstage=read(logs/"native-modeling-stage.json")
    need(model["schema"]=="IWXA_MODELING_NATIVE_BUILD/1" and model["ready"] is True
         and model["lock_sha256"]==modelstage["lock_sha256"],"MODELING_BUILD_IDENTITY")
    exe=build/"native-desktop/src-tauri/target/release/iwxa-personal.exe"
    binary=pe(exe)
    need(binary["machine"]=="0x8664","DESKTOP_NOT_X64")
    stub=pe(build/"IWXA Personal Setup.stub.exe")
    rows=[]
    for path in sorted(dist.rglob("*")):
        plain(path)
        if path.is_file():
            rows.append({"path":path.relative_to(dist).as_posix(),"bytes":path.stat().st_size,"sha256":file_sha(path)})
    need(len(rows)>2 and len({x["path"].casefold() for x in rows})==len(rows)
         and (dist/"index.html").is_file() and (dist/"modeling-native/index.html").is_file(),
         "DESKTOP_DIST_INVENTORY")
    need(not (build/"package").exists(),"PRODUCT_PACKAGE_NOT_PERMITTED")
    need(not (build/"IWXA Personal Setup.exe").exists(),"FINAL_SETUP_NOT_PERMITTED")
    exact(agent)
    result={"schema":"IWXA_T4_NATIVE_DESKTOP_COMPONENT_COMPILE_V1","status":"PASS_COMPONENT_COMPILATION_ONLY",
        "agent":PIN["agent"],"agentTree":PIN["agentTree"],"desktopTree":PIN["desktopTree"],
        "originalPhaseBlob":PIN["originalPhaseBlob"],"originalCompilePrefixSha256":sha(prefix),
        "node":PIN["node"],"rust":PIN["rust"],"stagedSourceFiles":stage["files"],
        "nativeDesktop":binary,"historicalSetupStub":stub,
        "distFiles":len(rows),"distBytes":sum(x["bytes"] for x in rows),
        "distInventorySha256":sha(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()),
        "modelingLockSha256":model["lock_sha256"],"nativeRustTestCompile":"PASS",
        "corporateWorkflowSourceTests":"NOT_APPLICABLE_ORDINARY","originalFrontendModelingBuild":"PASS",
        "privateT3Checkout":False,"privateSignerUsed":False,"privateBinaryUploaded":False,
        "componentBinaryRetained":False,"kernelRebuilt":False,"workspaceRebuilt":False,
        "oneDistRebuilt":False,"powerPointRebuilt":False,"productPackageBuilt":False,
        "finalSetupBuilt":False,"installedQualification":"NOT_RUN","productionWriteActivation":False,
        "stageDPassed":False,"productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(result,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_NATIVE_DESKTOP_COMPONENT_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_NATIVE_DESKTOP_COMPONENT="+data,flush=True)

if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,150}",code) else type(error).__name__),flush=True)
        sys.exit(1)
