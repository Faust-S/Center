"""Exact source-only Flint qualification. No private source/logs published."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P="{\"agent\":\"76dbdbf079cd9324123bda0cd29e4ef7076c879c\",\"agentTree\":\"be0c1b0f2015b467718ddb524a71c50b3c9c4f21\",\"scope\":\"AGENT0611_CONSOLIDATED_VISUALIZATION_SOURCE\",\"installed_accepted\":false}"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()

REQUEST=".github/ci-requests/agent-flint-source.json"
PREFIX="refs/heads/ci/once/agent-flint-source/"
P=json.loads(P)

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
    q.run("PYTHON_COMPILE",[sys.executable,"-m","compileall","-q","adapters","runtime","cells","providers","surfaces"],timeout=180)
    py=q.venv("flintqa",["requirements-ci.txt"])
    if py is None:
        q.block("FLINT_SOURCE_TESTS","U01_REGRESSION","ORIGINAL_FLINT_EXTENDED")
    else:
        files=[p for p in q.files if re.fullmatch(r"tests/test_flint_.*\.py",p)]
        status("FLINT_TEST_FILES",len(files))
        q.pytest("FLINT_SOURCE_TESTS",py,files,timeout=600)
        code,out=q.run("ORIGINAL_FLINT_EXTENDED",[str(py),"tools/qualify_flint_original.py"],cwd=q.src,timeout=300)
        if code==0 and "FLINT_ORIGINAL_EXTENDED_CASES=11" in out.splitlines():
            status("ORIGINAL_FLINT_CASES",11)
        elif code==0:
            q.results["ORIGINAL_FLINT_EXTENDED"]=False
            status("ORIGINAL_FLINT_CASES","UNCONFIRMED")
        regress=["tests/test_u01_owner_program_connection.py","tests/test_u01_saved_output_projection.py","tests/test_programs_center_task_use.py","tests/test_graphics_program_output.py"]
        existing=[p for p in regress if p in q.files]
        status("U01_REGRESSION_FILES",len(existing))
        q.pytest("U01_REGRESSION",py,existing,timeout=600)
        q.pytest("EXISTING_TASK_REGRESSION",py,["tests/test_daily_driver.py::test_demo_daily_driver_full_core_lifecycle","tests/test_daily_driver.py::test_plain_local_dialogue_is_not_replaced_by_automatic_operational_skill","tests/test_daily_driver.py::test_attachment_becomes_exact_context_source","tests/test_u01_cli_core_roundtrip.py"],timeout=600)
        q.pytest("CONVERSATION_REGRESSION",py,["tests/cells/test_conversation_catalog.py","tests/cells/test_conversation_groups_062.py"],timeout=600)
        q.pytest("RUNTIME_WHEEL_AUTHORITY",py,["tests/test_runtime_release_manifest_authority.py","tests/test_runtime_dependency_boundaries.py::test_runtime_requirements_are_exactly_pinned_and_windows_wheelhouse_is_authoritative"],timeout=300)
    desktop=q.src/"desktop"
    if q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)[0]==0:
        tests=["tests/trajectory-publication.test.mjs","tests/modeling-stl-mesh.test.mjs","tests/preview-dock-model.test.mjs","tests/modeling-trajectory-volume.test.mjs","tests/modeling-trajectory-result.test.mjs","tests/modeling-dashboard-result.test.mjs","tests/modeling-large-results.test.mjs","scripts/startup-bundle-report.test.mjs","tests/flint-interactive.test.mjs","tests/flint-chart-result.test.mjs","tests/graphics-result.test.mjs","tests/public-program-result-readback.test.mjs","tests/program-management-model.test.mjs","tests/public-program-operation-fields.test.mjs","tests/dialog-conversation.test.mjs","tests/task-review-readback.test.mjs","tests/conversation-groups-062.test.mjs"]
        selected=[p for p in tests if (desktop/p).is_file()]
        status("NODE_TEST_FILES",len(selected))
        code,out=q.run("NODE_REGRESSION",["node","--test",*selected],cwd=desktop,timeout=300)
        for field in ("tests","pass","fail","skipped"):
            match=re.search(r"(?m)^# "+field+r" (\d+)\s*$",out)
            if match:status("NODE_"+field.upper(),int(match.group(1)))
        if code:q.node_locations(out)
        q.run("DESKTOP_TYPECHECK",["node","node_modules/typescript/bin/tsc","--noEmit"],cwd=desktop,timeout=300)
        q.run("DESKTOP_CORE_BUILD",["node","node_modules/vite/bin/vite.js","build","--mode","core-only"],cwd=desktop,timeout=300)
        if q.results.get("DESKTOP_CORE_BUILD"):
            code,out=q.run("PLOTLY_DEFERRED",["node","-e","const r=require('./dist-core-check/startup-bundle-report.json');if(!(r.plotly_js_chunks>0&&r.plotly_initial_js_chunks===0&&r.plotly_js_bytes>0&&r.three_js_chunks>0&&r.three_initial_js_chunks===0&&r.three_js_bytes>0))process.exit(1);console.log('THREE_BYTES='+r.three_js_bytes);console.log('THREE_STARTUP_CHUNKS='+r.three_initial_js_chunks);console.log('PLOTLY_BYTES='+r.plotly_js_bytes);console.log('PLOTLY_STARTUP_CHUNKS='+r.plotly_initial_js_chunks)"],cwd=desktop,timeout=60)
            if code==0:
                for line in out.splitlines():
                    if re.fullmatch(r"(?:PLOTLY|THREE)_(?:BYTES|STARTUP_CHUNKS)=\d+",line):
                        key,value=line.split("=");status(key,int(value))
        else:q.block("PLOTLY_DEFERRED")
    else:q.block("NODE_REGRESSION","DESKTOP_TYPECHECK","DESKTOP_CORE_BUILD","PLOTLY_DEFERRED")
    return bool(q.results) and all(q.results.values())

def main():
    if not admit():
        status("ADMISSION","FAIL");return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-flint-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root)
        ok=run(q,token)
    except Exception:
        status("QUALIFICATION","ERROR")
    finally:
        del token
        clean=cleanup_private(root)
        status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("SOURCE_QUALIFICATION","PASS" if ok and clean else "FAIL")
    status("INSTALLED_ACCEPTED","false")
    return 0 if ok and clean else 1

if __name__=="__main__":sys.exit(main())
