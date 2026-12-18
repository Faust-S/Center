"""One bounded Windows group using pinned private Core and public synthetic data."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET

PIN={"commit":"f8c124c20a32b43ab11d3f6ba24d99e7a7d6152a","tree":"3b3f4c9f28d30772ad880b95fe0ec0c46eef7292","scope":"AGENT0616_WINDOWS_SCIENCE_TASKS_AND_FLEET_READBACK","publish":False,"installed_gui":False}
PREFIX="refs/heads/ci/once/agent0616-professional-group/"
REQUEST=".github/ci-requests/agent0616-professional-group.json"
TOPOLOGY=".ci/agent0616-professional-group/topology_fixture.py"
FIXTURE_BLOB="2d7bf649da8ec695880a0c227353ba94b11b062f"
OSMIUM_URL="https://files.pythonhosted.org/packages/be/c5/c72f386d4208d46d1df1fd21aecf7c67e55907cc89d2a05e2cd01d62958f/osmium-4.2.0-cp312-cp312-win_amd64.whl"
OSMIUM_SHA="51e611920959700f3e6760888f1c722cfd074b5bc8aa7d292bd30e1b35f26037"
CASES=(
 ("SIMPY_WORKER","tests/test_agent065_modeling_experiment.py","test_native_simpy_scenarios_uses_actual_worker"),
 ("VALHALLA_ORTOOLS_CORE","tests/test_agent067_professional_install.py","test_native_windows_managed_valhalla_to_ortools_task"),
)
CENTER=Path(__file__).resolve().parents[2]
RUN_ID=os.environ.get("GITHUB_RUN_ID","")

def emit(k,v):
    print(k+"="+v,flush=True)

def git(*args,cwd=CENTER):
    return subprocess.check_output(["git",*args],cwd=cwd,stderr=subprocess.DEVNULL,encoding="utf-8").strip()

def admitted():
    if (os.environ.get("GITHUB_REPOSITORY")!="Faust-S/Center"
        or os.environ.get("GITHUB_EVENT_NAME")!="push"
        or os.environ.get("GITHUB_RUN_ATTEMPT")!="1"
        or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"
        or os.environ.get("RUNNER_OS")!="Windows"
        or not re.fullmatch(r"[0-9]+",RUN_ID)):
        return False
    ref=os.environ.get("GITHUB_REF","")
    parent=ref.removeprefix(PREFIX)
    if not ref.startswith(PREFIX) or not re.fullmatch(r"[a-f0-9]{40}",parent):
        return False
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    head=git("rev-parse","HEAD")
    return (event.get("repository",{}).get("full_name")=="Faust-S/Center"
        and event.get("repository",{}).get("private") is False
        and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent
        and event.get("after")==head==os.environ.get("GITHUB_SHA")
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads((CENTER/REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent}
        and git("rev-parse","HEAD:"+TOPOLOGY)==FIXTURE_BLOB
        and git("hash-object",TOPOLOGY)==FIXTURE_BLOB
        and not git("status","--porcelain","--untracked-files=no"))

def step(binary_and_args,log,cwd,env,timeout):
    try:
        with log.open("wb") as out:
            return subprocess.run(binary_and_args,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        return -100
    except OSError:
        return -101

def verdict(rc,report,expected):
    if rc in (-100,-101):return "TIMEOUT_OR_UNAVAILABLE"
    if not report.is_file():return "NO_JUNIT"
    rows=list(ET.parse(report).iter("testcase"))
    if len(rows)!=1 or rows[0].get("name")!=expected:return "WRONG_TEST"
    if rows[0].find("skipped") is not None:return "SKIPPED"
    if rows[0].find("error") is not None or rows[0].find("failure") is not None:return "TEST_FAILED"
    return "PASS" if rc==0 else "PROCESS_FAILED"

INSTALL_CHECKS=("PLAN","APPLY","WAIT","RECEIPT","DISCOVERY","COLD","CONNECT","INSTALLED_AND_CONNECTED")
ROAD_PHASES={name+"_"+phase for name in ("VALHALLA","ORTOOLS") for phase in INSTALL_CHECKS}|{
    "BUILD_GRAPH","CORE_CREATE","ROAD_CONNECT","GRAPH_PREVIEW",
    "ROAD_SMALL_DRAFT","ROAD_LARGE_DRAFT","ROAD_SMALL_PLAN","ROAD_LARGE_PLAN",
    "ROAD_SMALL_EXECUTE","ROAD_LARGE_EXECUTE","ROAD_SMALL_READBACK","ROAD_LARGE_READBACK",
    "ROAD_RESULT_CONTRACT","FLEET_CONNECT","FLEET_PREVIEW","FLEET_DRAFT","FLEET_EXECUTION_RECEIPT",
    "COLD_CORE","COLD_FLEET_RESULT","FLEET_COLD_CONFIRMED","FLEET_SWITCH",
    "FLEET_CONNECT_NOT_FOUND","FLEET_CONNECT_INSTALLATION_MISMATCH","FLEET_CONNECT_VERSION_UNVERIFIED",
    "FLEET_CONNECT_CLI_TIMED_OUT","FLEET_CONNECT_PROCESS_NOT_RUNNING","FLEET_CONNECT_PROCESS_CHANGED",
    "FLEET_CONNECT_NOT_CONNECTED","FLEET_CONNECT_UNCONFIRMED","FLEET_SELECTION_IDENTITIES",
    "FLEET_HISTORY_QUERY","FLEET_HISTORY_ROWS","FLEET_HISTORY_RECEIPTS","FLEET_HISTORY_GRAPH_BASIS","FLEET_BASE_PROBLEM",
}

def last_road_phase(log):
    phase="NOT_STARTED"
    if not log.is_file():
        return phase
    with log.open("rb") as stream:
        size=log.stat().st_size
        if size>2**19:
            stream.seek(size-2**19);stream.readline()
        lines=stream.read(2**19).splitlines()
    for line in lines:
        match=re.fullmatch(rb"PROFESSIONAL_ROAD_PHASE=([A-Z0-9_]+)",line)
        if match:
            value=match.group(1).decode("ascii")
            if value in ROAD_PHASES:phase=value
    return phase

def build_pbf(out):
    import osmium
    from topology_fixture import write
    xml=out.with_suffix(".osm")
    write(xml)
    with osmium.SimpleWriter(str(out)) as writer:
        for obj in osmium.FileProcessor(str(xml)):writer.add(obj)
    nodes,ways=0,0
    for obj in osmium.FileProcessor(str(out)):
        nodes+=obj.is_node()
        ways+=obj.is_way()
    return out.is_file() and out.stat().st_size>0 and (nodes,ways)==(15,7)

def qualify(private,tmp):
    if git("rev-parse","HEAD",cwd=private)!=PIN["commit"] or git("rev-parse","HEAD^{tree}",cwd=private)!=PIN["tree"] or git("status","--porcelain","--untracked-files=all",cwd=private):
        emit("PROFESSIONAL_GROUP_PRIVATE_SOURCE","FAIL")
        return False
    emit("PROFESSIONAL_GROUP_PRIVATE_SOURCE","PASS")
    env={k:v for k,v in os.environ.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_MESA_","IWXA_VALHALLA_","IWXA_ORTOOLS_","IWXA_AGENT0616_"))}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    env.pop("PYTHONPATH",None)
    if step([sys.executable,"-m","venv",str(tmp/"qa")],tmp/"venv.log",private,env,120)!=0:
        emit("PROFESSIONAL_GROUP_VENV","FAIL");return False
    py=str(tmp/"qa"/"Scripts"/"python.exe")
    wheel=tmp/"osmium-4.2.0-cp312-cp312-win_amd64.whl"
    with urllib.request.urlopen(OSMIUM_URL,timeout=50) as response:
        if response.geturl()!=OSMIUM_URL:return False
        wheel.write_bytes(response.read(2_000_001))
    if hashlib.sha256(wheel.read_bytes()).hexdigest()!=OSMIUM_SHA:
        emit("PROFESSIONAL_GROUP_PBF_CONVERTER","FAIL");return False
    if step([py,"-m","pip","install","-r","requirements-ci.txt","-r","requirements.txt",str(wheel)],
            tmp/"packages.log",private,env,620)!=0:
        emit("PROFESSIONAL_GROUP_DEPENDENCIES","FAIL");return False
    pbf=tmp/"synthetic-road.osm.pbf"
    ready=step([py,"-B",str(Path(__file__)),"--pbf",str(pbf)],tmp/"pbf.log",private,env,70)==0
    emit("PROFESSIONAL_GROUP_PBF","PASS" if ready else "FAIL")
    flint_log=tmp/"flint.log"
    chart_env={**env,"npm_config_cache":str(tmp/"npm-cache")}
    chart_rc=step([py,"-B","tools/qualify_flint_original.py"],flint_log,private,chart_env,450)
    chart_ok=(chart_rc==0 and flint_log.stat().st_size<=2**18 and
              b"FLINT_ORIGINAL_EXTENDED_CASES=11" in flint_log.read_bytes().splitlines())
    emit("PROFESSIONAL_GROUP_FLINT_ORIGINAL","PASS" if chart_ok else "TEST_FAILED")
    simpy_ready=(step([py,"-m","pip","install","simpy==4.1.2"],tmp/"simpy-wheel.log",private,env,210)==0)
    all_ok=chart_ok
    for label,file,test in CASES:
        if label=="VALHALLA_ORTOOLS_CORE":
            if not ready:
                emit("PROFESSIONAL_GROUP_"+label,"FIXTURE_FAILED");all_ok=False;continue
            case_env={**env,"IWXA_PROFESSIONAL_NATIVE_ROAD":"1","IWXA_PUBLIC_VALHALLA_PBF":str(pbf)}
            folder="r"
        else:
            if not simpy_ready:
                emit("PROFESSIONAL_GROUP_"+label,"DEPENDENCY_FAILED");all_ok=False;continue
            case_env={**env,"IWXA_MODELING_NATIVE_REQUIRED":"1","IWXA_SIMPY_TEST_PYTHON":py}
            folder="s"
        report=tmp/(label+".xml")
        log=tmp/(label+".log")
        rc=step([py,"-m","pytest","-q","-s","--tb=no",file+"::"+test,
                 "--basetemp="+str(tmp/folder),"--junitxml="+str(report)],log,private,case_env,1800)
        outcome=verdict(rc,report,test)
        if label=="VALHALLA_ORTOOLS_CORE":
            emit("PROFESSIONAL_GROUP_ROAD_LAST_PHASE",last_road_phase(log))
        emit("PROFESSIONAL_GROUP_"+label,outcome)
        all_ok=all_ok and outcome=="PASS"
    return all_ok

def main():
    if len(sys.argv)==3 and sys.argv[1]=="--pbf":
        dest=Path(sys.argv[2]).resolve()
        temp=Path(os.environ["RUNNER_TEMP"]).resolve()
        return 0 if admitted() and dest.parent==temp/("iwxa-profgroup-"+RUN_ID) and build_pbf(dest) else 1
    ok=admitted()
    if sys.argv[1:]==["--admit"]:
        emit("PROFESSIONAL_GROUP_ADMISSION","PASS" if ok else "FAIL")
        return 0 if ok else 1
    if not ok:return 1
    private=(CENTER/"private-professional").resolve(strict=True)
    if private.parent!=CENTER:return 1
    tmp=Path(os.environ["RUNNER_TEMP"]).resolve()/("iwxa-profgroup-"+RUN_ID)
    tmp.mkdir(exist_ok=False)
    try:return 0 if qualify(private,tmp) else 1
    except Exception:
        emit("PROFESSIONAL_GROUP_RUNNER","UNCLASSIFIED");return 1

if __name__=="__main__":
    sys.exit(main())
