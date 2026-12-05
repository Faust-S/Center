"""Disposable original Agent repair diagnostics; emit no private logs or source."""
import json, os, re, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status

PIN = "526389c0f7234ba4d7a00165beefcbfcf4e09102"
TREE = "5414ca93ed96cca5669d16674b8d9b64521a0144"
FILES = [885,890,901,905,927,960,965,1021,1040,1045,1053,1057,1059,1079,1081,1085]

def frontend(q):
    desktop=q.src/"desktop"
    if q.run("DESKTOP_DEPS",["npm.cmd","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)[0]:
        return False
    code,out=q.run("DESKTOP_TYPECHECK",["node","node_modules/typescript/bin/tsc","--noEmit"],cwd=desktop,timeout=180,report=False)
    status("DESKTOP_TYPECHECK","PASS" if code==0 else "FAIL")
    for path,line,col,err in re.findall(r"(?m)^([a-zA-Z0-9_./-]+)\((\d+),(\d+)\): error (TS\d+):",out):
        if "desktop/"+path in q.coordinates:
            status("DESKTOP_TYPECHECK_LOCATION",f"{q.coordinates['desktop/'+path]}:{line}:{col}:{err}")
    for prop in sorted(set(re.findall(r"Property '([A-Za-z_][A-Za-z0-9_]{0,63})' is missing",out))):
        status("DESKTOP_REQUIRED_PROP",prop)
    suite=[q.files[i-1][len("desktop/"):] for i in FILES]
    if not all(re.fullmatch(r"tests/[A-Za-z0-9_.-]+\.test\.mjs",p) for p in suite):
        status("FAILED_CATALOGUE","FAIL");return False
    rc,out=q.run("AFFECTED_DESKTOP",["node","--test","--test-reporter=tap",*suite,"tests/trajectory-publication.test.mjs"],cwd=desktop,timeout=240,report=False)
    for name,count in re.findall(r"(?m)^# (tests|pass|fail|skipped|cancelled) (\d+)$",out):
        status("AFFECTED_DESKTOP_"+name.upper(),count)
    q.node_locations(out)
    # Only test and assertion coordinates plus a finite error kind. No values.
    for part in re.split(r"(?m)^not ok \d+ - ",out)[1:]:
        loc=re.search(r"(?m)^\s*location: '[^'\n]*[/\\]tests[/\\]([A-Za-z0-9_.-]+\.test\.mjs):(\d+):(\d+)'",part)
        if loc:
            i=q.coordinates.get("desktop/tests/"+loc.group(1))
            if i:status("AFFECTED_FAILED_CASE",f"{i}:{loc.group(2)}:{loc.group(3)}")
        for path,line,col in re.findall(r"[/\\]tests[/\\]([A-Za-z0-9_.-]+\.test\.mjs):(\d+):(\d+)",part)[:4]:
            i=q.coordinates.get("desktop/tests/"+path)
            if i:status("AFFECTED_ASSERTION",f"{i}:{line}:{col}")
        kind=re.search(r"(?m)^\s*name: '(AssertionError|ReferenceError|TypeError|Error)'",part)
        if kind:status("AFFECTED_FAILURE_KIND",kind.group(1))
    # Keep the affected report, then execute the complete original Desktop
    # test catalogue with no selection or skipped failing tests.
    full_suite=[p[len("desktop/"):] for p in q.files if re.fullmatch(r"desktop/tests/[A-Za-z0-9_.-]+\.test\.mjs",p)]
    status("FULL_DESKTOP_TEST_FILES",len(full_suite))
    full_rc,full_out=q.run("FULL_DESKTOP_REGRESSION",["node","--test","--test-reporter=tap",*full_suite],cwd=desktop,timeout=600,report=False)
    for name,count in re.findall(r"(?m)^# (tests|pass|fail|skipped|cancelled) (\d+)$",full_out):
        status("FULL_DESKTOP_"+name.upper(),count)
    q.node_locations(full_out)
    full_counts=dict(re.findall(r"(?m)^# (tests|pass|fail|skipped|cancelled) (\d+)$",full_out))
    full_ok=full_rc==0 and int(full_counts.get("tests","0"))>0 and int(full_counts.get("fail","1"))==0 and int(full_counts.get("cancelled","1"))==0
    status("FULL_DESKTOP_REGRESSION","PASS" if full_ok else "FAIL")
    return code==0 and rc==0 and full_ok

def bootstrap(q):
    p=q.venv("qa",["requirements-ci.txt"])
    if p is None:return False
    good=q.pytest("RUNTIME_LOCK",p,["tests/test_runtime_release_manifest_authority.py","tests/test_runtime_dependency_boundaries.py"],timeout=180)
    exact=q.pytest("EXACT_WHEELHOUSE_CONTRACT",p,["tests/test_runtime_release_manifest_authority.py","tests/test_runtime_dependency_boundaries.py::test_runtime_requirements_are_exactly_pinned_and_windows_wheelhouse_is_authoritative"],timeout=180)
    graph_rc,graph_out=q.run("DEPENDENCY_GRAPH",[p,q.src/"tools/dependency_graph_check.py"],timeout=120,report=False)
    status("DEPENDENCY_GRAPH","PASS" if graph_rc==0 else "FAIL")
    try:
        for issue in json.loads(graph_out).get("issues",[]):
            rule=issue.get("rule","")
            coord=q.coordinates.get(issue.get("path",""))
            if coord and re.fullmatch(r"(?:FD|CR)-[0-9]{2}",rule):
                status("DEPENDENCY_GRAPH_ISSUE",f"{rule}:{coord}")
    except (ValueError,TypeError,AttributeError):
        status("DEPENDENCY_GRAPH_REPORT","INVALID")
    runtime=q.root/"managed-python"
    cache=q.root/"release-cache"
    env=dict(q.env);env.pop("PSModulePath",None)
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    rc,out=q.run("ORIGINAL_MANAGED_PYTHON",[ps,"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",q.src/"tools/ensure_windows_python_runtime.ps1","-RuntimeRoot",runtime,"-ManifestPath",q.src/"config/runtime-bootstrap/windows-python.json","-CacheRoot",cache,"-RuntimeWheelManifest",q.src/"config/runtime-bootstrap/windows-runtime-wheels.json"],env=env,timeout=300,report=False)
    status("ORIGINAL_MANAGED_PYTHON","PASS" if rc==0 else "FAIL")
    if rc:
        status("ORIGINAL_MANAGED_PYTHON_EXIT",rc)
        raw=(q.logs/"ORIGINAL_MANAGED_PYTHON.log").read_bytes()
        if b"\x00" in raw:
            out=out+"\n"+raw.decode("utf-16-le",errors="replace")
        out=out.replace("\x00","")
        # The product emits a finite stage code before the local error text.
        stages=("RUNTIME_ROOT","EXISTING_IDENTITY","STAGING_ROOT","PYTHON_ARCHIVE_FETCH","PIP_ARCHIVE_FETCH","PYTHON_ARCHIVE_EXPAND","PIP_ARCHIVE_EXPAND","PYTHON_PATH_CONFIGURATION","RUNTIME_REPLACE","POST_PROVISION_IDENTITY","POINTER_WRITE")
        for stage in stages:
            if "IWXA_MANAGED_PYTHON_FAILED_STAGE="+stage in out:
                status("ORIGINAL_MANAGED_PYTHON_FAILED_STAGE",stage)
        for kind in ("MethodInvocationException","FileNotFoundException","FileLoadException","IOException","InvalidDataException","UnauthorizedAccessException","DirectoryNotFoundException","CommandNotFoundException","TypeLoadException","RuntimeException"):
            if "IWXA_MANAGED_PYTHON_FAILURE_TYPE="+kind in out:
                status("ORIGINAL_MANAGED_PYTHON_FAILURE_TYPE",kind)
        status("ORIGINAL_PYTHON_EXE_PRESENT",int(any(runtime.glob("python-*-embed/python.exe"))))
        status("ORIGINAL_PYTHON_PTH_PRESENT",int(any(runtime.glob("python-*-embed/python*._pth"))))
        status("ORIGINAL_PIP_MODULE_PRESENT",int(any(runtime.glob("python-*-embed/Lib/site-packages/pip/__init__.py"))))
        # Emit only known error classes, original fixed code vocabulary and
        # cache-stage counts. Never publish raw PowerShell exceptions.
        for kind in ("CommandNotFoundException","ParameterBindingException","InvalidOperationException","UnauthorizedAccessException","IOException","PathTooLongException","WebException","ItemNotFoundException","DirectoryNotFoundException","FileNotFoundException","NativeCommandError","Expand-Archive","Invoke-WebRequest","Get-Command","ConvertFrom-Json","Access is denied","Cannot find path","The term","PSModulePath","Cannot bind argument","The remote server returned an error","The operation has timed out","Unable to find type"):
            if kind in out:status("ORIGINAL_MANAGED_PYTHON_KIND",kind.replace(" ","_"))
        manifest=json.loads((q.src/"config/runtime-bootstrap/windows-runtime-wheels.json").read_text())
        status("ORIGINAL_CACHED_WHEELS",sum((cache/(v["sha256"]+"-"+v["artifact"])).is_file() for v in manifest["wheels"]))
        status("ORIGINAL_PYTHON_ARCHIVE_PRESENT",int(any(cache.glob("*-python-*-embed-amd64.zip"))))
        status("ORIGINAL_PIP_ARCHIVE_PRESENT",int(any(cache.glob("*-pip-*-wheel.zip"))))
        status("ORIGINAL_PYTHON_POINTER_PRESENT",int((runtime/"current-python.txt").is_file()))
        for code in sorted(set(re.findall(r"\bwindows_(?:python|runtime|release)_[a-z0-9_]{4,90}\b",out)))[:20]:
            status("ORIGINAL_MANAGED_PYTHON_CODE",code)
        return False
    managed=Path((runtime/"current-python.txt").read_text(encoding="utf-8-sig").strip())
    wheels=json.loads((q.src/"config/runtime-bootstrap/windows-runtime-wheels.json").read_text())["wheels"]
    import hashlib
    wheelhouse=q.root/"verified-wheelhouse";wheelhouse.mkdir()
    for w in wheels:
        f=cache/(w["sha256"]+"-"+w["artifact"])
        if hashlib.sha256(f.read_bytes()).hexdigest()!=w["sha256"]:return False
        shutil.copyfile(f,wheelhouse/w["artifact"])
    status("VERIFIED_OFFLINE_WHEELS",len(wheels))
    install=q.run("ORIGINAL_OFFLINE_DEPENDENCIES",[managed,"-I","-m","pip","install","--no-index","--find-links",wheelhouse,"-r",q.src/"requirements.txt"],env=env,timeout=300)[0]==0
    if not install:return False
    smoke=q.run("INSTALLED_PILLOW_NATIVE",[managed,"-I","-c","from PIL import Image;import PIL,pypdfium2;assert PIL.__version__=='12.3.0';assert Image.new('RGB',(16,16),'red').getpixel((0,0))==(255,0,0)"],env=env,timeout=60)[0]==0
    # Reuse must also pass without a second interpreter installation.
    reused=q.run("ORIGINAL_MANAGED_PYTHON_REUSE",[ps,"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",q.src/"tools/ensure_windows_python_runtime.ps1","-RuntimeRoot",runtime,"-ManifestPath",q.src/"config/runtime-bootstrap/windows-python.json","-CacheRoot",cache,"-RuntimeWheelManifest",q.src/"config/runtime-bootstrap/windows-runtime-wheels.json"],env=env,timeout=180)[0]==0
    return good and exact and graph_rc==0 and smoke and reused

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
    good=False
    try:
        q=Qualification(root)
        if q.checkout(token,PIN,TREE):
            good={"frontend":frontend,"bootstrap":bootstrap}[os.environ["QUALIFICATION_GROUP"]](q)
    except Exception:
        status("ADMIN06_DIAGNOSTIC_INTERNAL","FAIL")
    finally:
        clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    return 0 if good and clean else 1
if __name__=="__main__":sys.exit(main())
