"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,hashlib,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"45cbe5a533a6d6a3f030f26999b66164ee27535b\",\"agentTree\":\"32013a16a93976555159394ffac268d6ece7e091\",\"t4\":\"5caaf7e3fd10f034c416e806f7abbbdfd212de98\",\"t4Tree\":\"2e02e3a9a3f517a01394593c959f5f7517c0bd76\",\"knowledge\":\"ce2ad361fc8db2b106062606bd108b76d9058ffe\",\"knowledgeTree\":\"88ccbb96addad54ced121ad008079756810d297e\",\"atlas\":\"649ceccec0aeb104f0d92d026d1ef2c0e2b96f49\",\"atlasTree\":\"e266b7166ce9eeb580351db8795289222d644fd0\",\"setup\":\"029c43c203cb2198e5ede8d482a3ffcdd9256c33\",\"setupTree\":\"b41aa615f660acf319efe764197b9fa9197a266d\",\"sourceRun\":47656559325,\"liveRun\":47656774169,\"scope\":\"EXACT_T4_ARCHIVE_EXTRACTION_COMPARISON\",\"installed_accepted\":false,\"wheelFix\":\"f06d23274ccfb19804daff8883a7f923b27c8d61\",\"retryOf\":47662263117}")
REQUEST=".github/ci-requests/t4-installed-research.json"
PREFIX="refs/heads/ci/once/agent067-unified/"
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})

def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    token=""
    script=q.src/"tools/ensure_windows_python_runtime.ps1"
    manifest=q.src/"config/runtime-bootstrap/windows-runtime-wheels.json"
    release=q.src/"config/runtime-bootstrap/windows-python.json"
    expected=json.loads(manifest.read_text(encoding="utf-8-sig"))
    data=json.loads(release.read_text(encoding="utf-8-sig"))
    rows=expected["wheels"]
    requirements=dict(s.strip().split("==") for s in (q.src/"requirements.txt").read_text(encoding="utf-8-sig").splitlines() if s.strip())
    if len(rows)!=len(requirements) or {v["name"]:v["version"] for v in rows}!=requirements:return False
    status("WHEEL_REQUIREMENTS_PARITY","PASS")
    env=dict(q.env);env.pop("PSModulePath",None);env.pop("CARGO_TARGET_DIR",None)
    runtime=q.root/"runtime";cache=q.root/"release-cache"
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    wrapper=q.root/"bootstrap-observe.ps1"
    wrapper.write_text("""param([string]$Original,[string]$Runtime,[string]$Release,[string]$Cache,[string]$Manifest)
$ErrorActionPreference='Stop'
try {
    & $Original -RuntimeRoot $Runtime -ManifestPath $Release -CacheRoot $Cache -RuntimeWheelManifest $Manifest
    exit $LASTEXITCODE
} catch {
    # A line in a pinned source file, not a private exception or path.
    $kind=$_.Exception.GetType().Name
    if($kind -cmatch '^[A-Za-z]{1,64}$'){[Console]::Out.WriteLine('BOOT_ERROR_TYPE='+$kind)}
    if($_.InvocationInfo.ScriptLineNumber -gt 0){[Console]::Out.WriteLine('BOOT_ERROR_LINE='+$_.InvocationInfo.ScriptLineNumber)}
    $message=[string]$_.Exception.Message
    $classes=@{
        'ARCHIVE_ACCESS'='(?i)access.*denied|access.*path|permission'
        'ARCHIVE_MISSING'='(?i)could not find|cannot find|does not exist|not found'
        'PATH_TOO_LONG'='(?i)path.{0,20}too long|260 characters|path length|filename.{0,20}too long'
        'ARCHIVE_INVALID'='(?i)central directory|invalid archive|archive file|zip file|compression'
        'PYTHON_VERIFICATION'='windows_python_release_post_provision_verification_failed'
        'MOVE_CONFLICT'='(?i)already exists|being used by another process'
        'MODULE_UNAVAILABLE'='(?i)could not be loaded|not recognized as the name|could not load'
    }
    foreach($key in $classes.Keys){if($message -match $classes[$key]){[Console]::Out.WriteLine('BOOT_ERROR_CATEGORY='+$key)}}
    exit 1
}
""",encoding="ascii")
    code,out=q.run("MANAGED_PYTHON_BOOTSTRAP",[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",wrapper,
        "-Original",script,"-Runtime",runtime,"-Release",release,"-Cache",cache,"-Manifest",manifest],
        env=env,timeout=1500,report=False)
    for line in out.splitlines():
        if re.fullmatch(r"BOOT_ERROR_(?:LINE=[1-9]\d{0,4}|TYPE=(?:RuntimeException|WriteErrorException|InvalidOperationException|ActionPreferenceStopException|NativeCommandError|MethodInvocationException|IOException|CommandNotFoundException|ParameterBindingException|ErrorRecord|Exception)|CATEGORY=(?:ARCHIVE_ACCESS|ARCHIVE_MISSING|PATH_TOO_LONG|ARCHIVE_INVALID|PYTHON_VERIFICATION|MOVE_CONFLICT|MODULE_UNAVAILABLE))",line.strip()):
            print(line.strip(),flush=True)
    stage=runtime/("python-"+data["python"]["version"]+"-embed-staging")
    final=runtime/("python-"+data["python"]["version"]+"-embed")
    for label,folder in (("STAGING",stage),("FINAL",final)):
        for key,rel in (("ROOT",""),("EXE","python.exe"),("STDLIB",data["python"]["stdlib_zip"]),
            ("PTH",data["python"]["pth_filename"]),("SITE","Lib/site-packages"),("PIP","Lib/site-packages/pip/__init__.py")):
            status("BOOTSTRAP_"+label+"_"+key,"PRESENT" if (folder/rel).exists() else "ABSENT")
    for label,folder in (("STAGING",stage),("FINAL",final)):
        exe=folder/"python.exe"
        if exe.is_file():
            rc,check=q.run("BOOT_"+label+"_PROBE",[exe,"-I","-c","import json,sys,sysconfig;print(json.dumps({'implementation':sys.implementation.name,'version':'.'.join(map(str,sys.version_info[:3])),'platform':sysconfig.get_platform()}))"],env=env,timeout=60,report=False)
            status("BOOTSTRAP_"+label+"_PYTHON_PROCESS","PASS" if rc==0 else "FAIL")
            rc,check=q.run("BOOT_"+label+"_PIP_PROBE",[exe,"-I","-c","import pip;print(pip.__version__)"],env=env,timeout=60,report=False)
            status("BOOTSTRAP_"+label+"_PIP_IMPORT","PASS" if rc==0 and check.strip()==data["pip"]["version"] else "FAIL")
    # Only source-owned error identifiers, explicitly enumerated Windows error
    # types and public pinned wheel names may leave this disposable runner.
    allowed=set(re.findall(r"'(windows_(?:python|runtime|release)_[a-z_]+)(?::|')",script.read_text(encoding="utf-8-sig")))
    for reason in sorted(allowed):
        if reason in out:status("BOOTSTRAP_REASON",reason)
    for reason in ("CommandNotFoundException","NativeCommandError","InvalidOperationException",
                   "WebException","IOException","UnauthorizedAccessException","PathTooLongException",
                   "CouldNotAutoloadMatchingModule","ParameterBindingException","ParameterBindingValidationException",
                   "RuntimeException","MethodInvocationException","PropertyNotFoundStrict","TypeNotFound",
                   "InvalidCastException","ExpandArchive","InvalidDataException","ParameterArgumentTransformationError",
                   "SecurityException","ArgumentException","FileNotFoundException","DirectoryNotFoundException"):
        if reason in out:status("BOOTSTRAP_ERROR_CLASS",reason)
    for w in rows:
        if ("windows_runtime_wheel_fetch_failed:"+w["name"]) in out or ("windows_runtime_wheel_identity_invalid:"+w["name"]) in out:status("BOOTSTRAP_WHEEL_REASON",w["name"])
    status("BOOTSTRAP_EXIT",code)
    def sha(path):
        with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
    good=True
    for w in rows:
        artifact=cache/(w["sha256"]+"-"+w["artifact"])
        valid=artifact.is_file() and artifact.stat().st_size<=w.get("max_bytes",5242880) and sha(artifact)==w["sha256"]
        status("BOOTSTRAP_WHEEL_"+w["name"].upper().replace("-","_"),"PASS" if valid else "MISSING_OR_CHANGED")
        good=good and valid
    for name,path,digest in (
        ("PYTHON",cache/(data["python"]["archive_sha256"]+"-python-"+data["python"]["version"]+"-embed-amd64.zip"),data["python"]["archive_sha256"]),
        ("PIP",cache/(data["pip"]["wheel_sha256"]+"-pip-"+data["pip"]["version"]+"-wheel.zip"),data["pip"]["wheel_sha256"])):
        valid=path.is_file() and sha(path)==digest
        status("BOOTSTRAP_ARCHIVE_"+name,"PASS" if valid else "MISSING_OR_CHANGED")
        good=good and valid
    pointer=runtime/"current-python.txt"
    py=runtime/("python-"+data["python"]["version"]+"-embed")/"python.exe"
    ok=code==0 and good and pointer.is_file() and Path(pointer.read_text(encoding="utf-8-sig").strip()).resolve()==py.resolve() and py.is_file()
    if ok:
        result,out=q.run("MANAGED_PYTHON_IDENTITY",[py,"-I","-c","import json,pip,sys,sysconfig; print(json.dumps({'python':'.'.join(map(str,sys.version_info[:3])),'pip':pip.__version__,'platform':sysconfig.get_platform()}))"],env=env,timeout=60,report=False)
        ok=result==0 and json.loads(out)=={"python":data["python"]["version"],"pip":data["pip"]["version"],"platform":"win-amd64"}
    status("MANAGED_PYTHON_BOOTSTRAP","PASS" if ok else "FAIL")
    if not ok and good:
        # Compare the native extraction operation with the existing .NET
        # ZIP API on the SAME verified public archives. No product fix here.
        import zipfile
        archive=cache/(data["python"]["archive_sha256"]+"-python-"+data["python"]["version"]+"-embed-amd64.zip")
        with zipfile.ZipFile(archive) as z:
            members=z.namelist()
            status("BOOTSTRAP_PYTHON_ZIP_ENTRIES",len(members))
            status("BOOTSTRAP_PYTHON_ZIP_INTEGRITY","PASS" if z.testzip() is None and "python.exe" in members else "FAIL")
        status("BOOTSTRAP_ARCHIVE_PATH_LENGTH",len(str(archive)))
        status("BOOTSTRAP_STAGE_PATH_LENGTH",len(str(stage)))
        extract=q.root/"extract-observe.ps1"
        extract.write_text("""param([string]$Archive,[string]$Destination,[string]$Method)
$ErrorActionPreference='Stop'
try {
    [Console]::Out.WriteLine('EXTRACT_ARCHIVE_READABLE='+[string](Test-Path -LiteralPath $Archive -PathType Leaf))
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    if($Method -ceq 'PS'){
        Expand-Archive -LiteralPath $Archive -DestinationPath $Destination -Force
    }elseif($Method -ceq 'DOTNET'){
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($Archive,$Destination)
    }else{exit 2}
    if(Test-Path -LiteralPath (Join-Path $Destination 'python.exe') -PathType Leaf){exit 0}else{exit 3}
}catch{
    $e=$_.Exception
    $allowed=@('DirectoryNotFoundException','FileNotFoundException','PathTooLongException','IOException',
        'UnauthorizedAccessException','ArgumentException','InvalidDataException','MethodInvocationException',
        'RuntimeException','CommandNotFoundException','ItemNotFoundException','InvalidOperationException')
    while($null -ne $e){
        if($e.GetType().Name -cin $allowed){[Console]::Out.WriteLine('EXTRACT_CLASS='+$e.GetType().Name)}
        $e=$e.InnerException
    }
    $m=[string]$_.Exception.Message
    $signals=@{
        'MISSING_PART'='(?i)could not find a part of the path'
        'INVALID_PATH'='(?i)not a valid file system path|cannot find path'
        'INVALID_ARCHIVE'='(?i)not a supported archive|invalid zip|central directory'
        'MODULE'='(?i)not recognized as the name|could not be loaded|could not load'
        'LONG_PATH'='(?i)too long|260 characters|path length'
        'ACCESS'='(?i)access.*denied|permission'
    }
    foreach($k in $signals.Keys){if($m -match $signals[$k]){[Console]::Out.WriteLine('EXTRACT_CATEGORY='+$k)}}
    exit 1
}
""",encoding="ascii")
        short=q.root/"a.zip"
        import shutil
        shutil.copyfile(archive,short)
        for label,source,method in (("ORIGINAL_PS",archive,"PS"),("SHORT_PS",short,"PS"),("ORIGINAL_DOTNET",archive,"DOTNET")):
            dest=q.root/("extract-"+label.lower())
            rc,log=q.run("EXTRACT_"+label,[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",extract,
                "-Archive",source,"-Destination",dest,"-Method",method],env=env,timeout=240,report=False)
            status("BOOTSTRAP_EXTRACT_"+label,"PASS" if rc==0 else "FAIL")
            for line in log.splitlines():
                if re.fullmatch(r"EXTRACT_(?:ARCHIVE_READABLE=(?:True|False)|CLASS=(?:DirectoryNotFoundException|FileNotFoundException|PathTooLongException|IOException|UnauthorizedAccessException|ArgumentException|InvalidDataException|MethodInvocationException|RuntimeException|CommandNotFoundException|ItemNotFoundException|InvalidOperationException)|CATEGORY=(?:MISSING_PART|INVALID_PATH|INVALID_ARCHIVE|MODULE|LONG_PATH|ACCESS))",line.strip()):
                    status("BOOTSTRAP_"+label+"_"+line.strip().split("=")[0],line.strip().split("=")[1])
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return ok
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-t4-python-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("MANAGED_PYTHON_DIAGNOSTIC_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
