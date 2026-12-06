"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"fc8d1c9493acb8ade895e3c9cb32f40e466cb6dc\",\"agentTree\":\"2bc8940f4e6b5741c432c22cc84d0ba00625b5c0\",\"scope\":\"T4_AGENT_GAP_PLAN_TYPED_UI_SURFACE_AND_BASELINE_CATALOG_COMPARISON\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-agent-discovery.json"
PREFIX="refs/heads/ci/once/t4-agent-discovery/"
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
def qualify_ui(q):
    node=shutil.which("node")
    npm=shutil.which("npm.cmd")
    if not node or not npm:
        status("T4_UI_TOOLCHAIN","BLOCKED");return False
    npmcli=Path(npm).parent/"node_modules"/"npm"/"bin"/"npm-cli.js"
    if not npmcli.is_file():
        status("T4_UI_TOOLCHAIN","BLOCKED");return False
    desktop=q.src/"desktop"
    if q.run("T4_UI_NPM_CI",[node,npmcli,"ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=900)[0]:return False
    tests=["tests/research-followup-control.test.mjs","tests/combined-research-control.test.mjs","tests/web-research-entry.test.mjs","tests/tools-read-execution-route.test.mjs","tests/task-composer-workspace.test.mjs","tests/browser-pane-model.test.mjs"]
    code,out=q.run("T4_UI_NODE",[node,"--test","--test-reporter=tap",*tests],cwd=desktop,timeout=240)
    counts={}
    for key in ("tests","pass","fail","skipped","cancelled","todo"):
        found=re.findall(r"(?m)^# "+key+r" (\d+)\s*$",out)
        if len(found)==1:
            counts[key]=int(found[0]);status("T4_UI_"+key.upper(),counts[key])
    if code:q.node_locations(out)
    test_ok=code==0 and len(counts)==6 and counts["tests"]>0 and counts["pass"]==counts["tests"] and not any(counts[k] for k in ("fail","skipped","cancelled","todo"))
    status("T4_UI_COMPLETE","PASS" if test_ok else "FAIL")
    tc,ts_output=q.run("T4_UI_TYPECHECK",[node,desktop/"node_modules"/"typescript"/"bin"/"tsc","--noEmit","--pretty","false"],cwd=desktop,timeout=300)
    check=tc==0
    if not check:
        for match in re.finditer(r"(?m)^([^\r\n]+)\((\d{1,7}),(\d{1,5})\): error (TS[0-9]{4,5}):",ts_output):
            location=q.coordinate(match[1],match[2],match[3],cwd="desktop")
            if location:status("T4_UI_TYPECHECK_LOCATION",match[4]+":"+location)
    build=q.run("T4_UI_CORE_VITE",[node,desktop/"node_modules"/"vite"/"bin"/"vite.js","build","--mode","core-only"],cwd=desktop,timeout=600)[0]==0
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return test_ok and check and build and all(q.results.values())
def catalog_signature(q,label):
    # Compare only the private XML failure message, never print it.
    import xml.etree.ElementTree as ET
    try:
        failures=[node for row in ET.parse(q.logs/(label+".xml")).iter("testcase")
                  for node in row if node.tag in ("error","failure")]
        return failures[0].get("message") if len(failures)==1 else None
    except (OSError,ValueError,ET.ParseError):
        return None

def qualify_source(q,token):
    syntax=q.run("PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/t4_gap_task.py","runtime/t4_research_task.py","runtime/daily_driver_engine.py","cells/interaction_surface.py","tests/test_t4_quantities_tool.py"],timeout=120)[0]==0
    py=q.venv("t4qa",["requirements-ci.txt"])
    if py is None:
        q.block("T4_QUANTITY_PRODUCT_ROUTE","CURRENT_PROGRAM_CATALOG","PARENT_PROGRAM_CATALOG");return False
    product=q.pytest("T4_QUANTITY_PRODUCT_ROUTE",py,["tests/test_t4_quantities_tool.py"],timeout=480)
    target=["tests/cells/test_interaction_surface.py::test_program_management_routes_come_from_original_owners"]
    q.env["PYTHONHASHSEED"]="0"
    current=q.pytest("CURRENT_PROGRAM_CATALOG",py,target,timeout=120)
    current_signature=catalog_signature(q,"CURRENT_PROGRAM_CATALOG")
    parent_read=q.checkout(token,"5f5c17cf0aeb6bb8c112d620d94af39195ad629c","6e6eaec041b3fbc39d578cd025bd6378684d38e5",status_prefix="PARENT_")
    baseline=q.pytest("PARENT_PROGRAM_CATALOG",py,target,timeout=120) if parent_read else None
    baseline_signature=catalog_signature(q,"PARENT_PROGRAM_CATALOG") if parent_read else None
    equivalent=not current and baseline is False and current_signature is not None and current_signature==baseline_signature
    status("PROGRAM_CATALOG_SAME_FAILURE", "PASS" if equivalent else "NOT_ESTABLISHED")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    status("LIVE_PROVIDER_CALLS","NOT_RUN")
    return syntax and product and parent_read and (current or equivalent)

def run(q,token):
    case=os.environ["T4_PRODUCT_CASE"]
    if case not in ("UI","SOURCE"):return False
    status("T4_PRODUCT_CASE",case)
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if case=="UI":return qualify_ui(q)
    if case=="SOURCE":return qualify_source(q,token)
    return False
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():
            status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("SOURCE_QUALIFICATION_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_AGENT_DIRECT_PAGE_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
