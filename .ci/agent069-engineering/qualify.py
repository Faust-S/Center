"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"4e0fc23639ddf7898054503e5e78becbd24562d6\",\"agentTree\":\"d600271d928dae121bb0b486b7096c0908067a2c\",\"scope\":\"ENGINEERING_MIXED_LIFECYCLE_100_1000\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/agent069-engineering.json"
PREFIX="refs/heads/ci/once/agent069-engineering/"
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
def mixed_metric_values(row, scale):
    # Fixed public labels and exact model population; never emit task IDs,
    # content, path names or arbitrary diagnostics from a private run.
    modes = ('pending', 'approved', 'rejected', 'revised')
    profile = row['mixed_lifecycle']
    assert scale >= 100 and scale % 4 == 0
    assert set(profile) == {'modes', 'states', 'checkpoints', 'audit_events',
                            'artifact_refs_verified', 'validation_ms', 'validation_peak_rss_mib'}
    assert set(profile['modes']) == set(modes)
    assert all(type(profile['modes'][m]) is int and profile['modes'][m] == scale//4 for m in modes)
    assert type(profile['states']) is int and profile['states'] == scale*18//4
    assert type(profile['checkpoints']) is int and profile['checkpoints'] == scale
    values = {'MIXED_'+m.upper()+'_COUNT': profile['modes'][m] for m in modes}
    for key in ('states', 'checkpoints', 'audit_events', 'artifact_refs_verified'):
        assert type(profile[key]) is int and profile[key] >= scale
        values['MIXED_'+key.upper()] = profile[key]
    for key in ('validation_ms', 'validation_peak_rss_mib'):
        v = profile[key]
        assert type(v) in (int, float) and math.isfinite(v) and 0 < v < 1e10
        values['MIXED_'+key.upper()] = v
    detail = tuple('task_'+m for m in modes)
    assert set(row['routes']) == {'workspace', 'legacy_workspace', 'command_revision', 'full_status', *detail}
    assert set(row['first']) == {'ready', 'ticket', 'session', 'workspace', 'preferences', 'composer', *detail}
    return values, detail


def report_route_metrics(q,out,scales=(100,),result_label='ENGINEERING_MIXED_PREFLIGHT_METRICS'):
    # Only known numerical metrics, with exact scale and reopen identity.
    # Never forward arbitrary source output or test data to the public log.
    seen=set()
    emitted=[]
    try:
        for line in out.splitlines():
            if line.startswith("AGENT069_ROUTE_FAILURE "):
                reason=line.removeprefix("AGENT069_ROUTE_FAILURE ")
                if re.fullmatch(r"(WORKER_[A-Z_]{1,90}|DEMO_BINDING_REQUIRED|MEASUREMENT_FAILED|MEASUREMENT_RANGE_INVALID)",reason):
                    status("ENGINEERING_ROUTE_FAILURE",reason)
            if not line.startswith("AGENT069_ROUTE_METRICS "):
                continue
            row=json.loads(line.removeprefix("AGENT069_ROUTE_METRICS "))
            scale,reopen=row["fixture_tasks"],row["reopen"]
            assert type(scale) is int and scale in scales and type(reopen) is int and reopen in (1,2)
            assert (scale,reopen) not in seen and row["active_tasks"]==min(10,scale)
            assert row["schema"]=="IWXA_AGENT069_CORE_ROUTE_MEASUREMENT/1" and row["platform"]=="linux"
            seen.add((scale,reopen))
            prefix=f"ROUTE_S{scale}_R{reopen}_"
            values={"IMPORT_MS":row["import_ms"],"CORE_INIT_MS":row["core_init_ms"],"PEAK_RSS_MIB":row["peak_rss_mib"],"SEED_MS":row["seed_ms"]}
            extra, detail = mixed_metric_values(row, scale)
            values.update(extra)
            for name in ("ready","ticket","session","workspace","preferences","composer", *detail):
                values["FIRST_"+name.upper()+"_MS"]=row["first"][name]["wall_ms"]
            for name in ("workspace","legacy_workspace","command_revision","full_status", *detail):
                metric=row["routes"][name]
                assert metric["samples"]==7
                for key in ("median_ms","p95_ms","max_ms","cpu_median_ms","response_bytes_median"):
                    values[name.upper()+"_"+key.upper()]=metric[key]
                assert metric["median_ms"]<=metric["p95_ms"]<=metric["max_ms"]
            profile=row["revision_profile"]
            assert profile["samples"]==3
            owners=profile["owners"]
            labels=("tasks","goals","boards","automations","tool_plans","tool_approvals","tool_repairs","tool_receipts","memory_integrity","providers")
            labels=(*labels,"user_setup_snapshot","local_ai_setup","operational_control","user_instructions","node_topology","mcp_user_tools","runtime_adoption")
            assert set(owners)==set(labels)|{"software_lifecycle"}
            for label in (*labels,"software_lifecycle"):
                if label not in owners:continue
                metric=owners[label]
                assert set(metric)=={"calls","self_ms_per_revision","inclusive_ms_per_revision"}
                assert type(metric["calls"]) is int and (metric["calls"]>=3 or label=="software_lifecycle")
                assert 0<=metric["self_ms_per_revision"]<=metric["inclusive_ms_per_revision"]
                for key in ("calls","self_ms_per_revision","inclusive_ms_per_revision"):
                    values["PROFILE_"+label.upper()+"_"+key.upper()]=metric[key]
            layers=profile["layers"]
            layer_names=("lifecycle_revision","user_setup","exit_readiness","binding_evidence","mobile_projection","integration_control","graph_control","data_plane","lifecycle_projection","base_owners")
            assert set(layers)==set(layer_names)
            total=profile["revision_total_ms_per_revision"]
            values["PROFILE_REVISION_TOTAL_MS"]=total
            layer_total=0
            for label in layer_names:
                metric=layers[label]
                assert set(metric)=={"calls","inclusive_ms_per_revision","own_layer_ms_per_revision"}
                assert type(metric["calls"]) is int and metric["calls"]==3
                assert 0<=metric["own_layer_ms_per_revision"]<=metric["inclusive_ms_per_revision"]<=total
                layer_total+=metric["own_layer_ms_per_revision"]
                for key in ("own_layer_ms_per_revision","inclusive_ms_per_revision"):
                    values["LAYER_"+label.upper()+"_"+key.upper()]=metric[key]
            assert abs(layer_total-layers["lifecycle_revision"]["inclusive_ms_per_revision"])<=0.02
            for key,value in values.items():
                assert type(value) in (int,float) and math.isfinite(value) and 0<=value<1e10
                emitted.append((prefix+key,value))
        good=seen=={(s,r) for s in scales for r in (1,2)}
    except (ValueError,TypeError,KeyError,AssertionError):
        good=False
    if good:
        for key,value in emitted:status(key,value)
    q.results[result_label]=good
    status(result_label,"PASS" if good else "FAIL")
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    q.run("ENGINEERING_PYTHON_SYNTAX",[sys.executable,"-m","py_compile","tools/measure_agent069_core_routes.py","runtime/personal_agent.py"],timeout=90)
    py=q.venv("engineeringqa",["requirements-ci.txt"])
    if py is None:
        q.block("ENGINEERING_MEASUREMENT_HELPERS","ENGINEERING_MIXED_PREFLIGHT","ENGINEERING_MIXED_PREFLIGHT_METRICS","ENGINEERING_MIXED_1000","ENGINEERING_MIXED_1000_METRICS")
        return False
    q.pytest("ENGINEERING_MEASUREMENT_HELPERS",py,["tests/test_agent069_route_measurement.py"],timeout=120)
    if not all(q.results.values()):
        q.block("ENGINEERING_MIXED_PREFLIGHT","ENGINEERING_MIXED_PREFLIGHT_METRICS","ENGINEERING_MIXED_1000","ENGINEERING_MIXED_1000_METRICS")
        return False
    _,metrics=q.run("ENGINEERING_MIXED_PREFLIGHT",["timeout","--kill-after=30s","900s",py,"-B","tools/measure_agent069_core_routes.py","--scales","100","--samples","7","--reopens","2","--mixed-lifecycle"],timeout=960)
    report_route_metrics(q,metrics)
    if not all(q.results.values()):
        q.block("ENGINEERING_MIXED_1000","ENGINEERING_MIXED_1000_METRICS")
        return False
    # Bound the entire subprocess tree before the outer runner's timeout.
    # Private fixture state and logs stay in the existing disposable root.
    _,metrics=q.run("ENGINEERING_MIXED_1000",["timeout","--kill-after=30s","7800s",py,"-B","tools/measure_agent069_core_routes.py","--scales","1000","--samples","7","--reopens","2","--mixed-lifecycle"],timeout=7900)
    report_route_metrics(q,metrics,scales=(1000,),result_label="ENGINEERING_MIXED_1000_METRICS")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return all(q.results.values())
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
    status("AGENT069_ENGINEERING_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
