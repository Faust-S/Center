"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"4f209da29b5bfc075aee00bf5ede915f11bbfa09\",\"agentTree\":\"eb109d73f5ced03a1ea751c603b161287282a512\",\"baseline\":\"9426b2ea5f1184951719d045988a42a32a22cf92\",\"baselineTree\":\"0d3bb89eb8a551c1fe50b282d254e22e801f332c\",\"scope\":\"ENGINEERING_SCALE_1000_PAIRED_ABBA\",\"installed_accepted\":false}")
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
def report_route_metrics(q,out,scales=(0,100),result_label='ENGINEERING_ROUTE_METRICS',prefix_tag=''):
    # Only known numerical metrics, with exact scale and reopen identity.
    # Never forward arbitrary source output or test data to the public log.
    seen=set()
    emitted=[]
    try:
        for line in out.splitlines():
            if line.startswith("AGENT069_ROUTE_FAILURE "):
                reason=line.removeprefix("AGENT069_ROUTE_FAILURE ")
                if re.fullmatch(r"(WORKER_[A-Z_]{1,90}|DEMO_BINDING_REQUIRED|MEASUREMENT_FAILED|MEASUREMENT_RANGE_INVALID)",reason):
                    status(prefix_tag+"ENGINEERING_ROUTE_FAILURE",reason)
            if not line.startswith("AGENT069_ROUTE_METRICS "):
                continue
            row=json.loads(line.removeprefix("AGENT069_ROUTE_METRICS "))
            scale,reopen=row["fixture_tasks"],row["reopen"]
            assert type(scale) is int and scale in scales and type(reopen) is int and reopen in (1,2)
            assert (scale,reopen) not in seen and row["active_tasks"]==min(10,scale)
            assert row["schema"]=="IWXA_AGENT069_CORE_ROUTE_MEASUREMENT/1" and row["platform"]=="linux"
            seen.add((scale,reopen))
            prefix=f"{prefix_tag}ROUTE_S{scale}_R{reopen}_"
            values={"IMPORT_MS":row["import_ms"],"CORE_INIT_MS":row["core_init_ms"],"PEAK_RSS_MIB":row["peak_rss_mib"],"SEED_MS":row["seed_ms"]}
            for name in ("ready","ticket","session","workspace","preferences","composer"):
                values["FIRST_"+name.upper()+"_MS"]=row["first"][name]["wall_ms"]
            for name in ("workspace","legacy_workspace","command_revision","full_status"):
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
    base_root=q.root/'baseline'
    base_root.mkdir()
    baseline=Qualification(base_root)
    if not baseline.checkout(token,P['baseline'],P['baselineTree'],status_prefix='BASE_'):
        return False
    if not q.checkout(token,P['agent'],P['agentTree'],status_prefix='CANDIDATE_'):
        return False
    # The same runner and one actual Python environment serve both revisions.
    # Refuse different measurement or dependency declarations rather than
    # comparing different experiments.
    same_inputs=('requirements-ci.txt','tools/measure_agent069_core_routes.py',
                 'tests/test_agent069_route_measurement.py')
    if any((baseline.src/p).read_bytes()!=(q.src/p).read_bytes() for p in same_inputs):
        status('PAIR_INPUT_IDENTITY','FAIL')
        return False
    status('PAIR_INPUT_IDENTITY','PASS')
    py=q.venv('engineeringqa',['requirements-ci.txt'])
    if py is None:
        return False
    for tag,owner in (('BASE',baseline),('CANDIDATE',q)):
        if owner.run(tag+'_PYTHON_SYNTAX',[sys.executable,'-m','py_compile',
                'tools/measure_agent069_core_routes.py','runtime/personal_agent.py'],timeout=90)[0]:
            return False
        if not owner.pytest(tag+'_MEASUREMENT_HELPERS',py,
                ['tests/test_agent069_route_measurement.py'],timeout=120):
            return False
    rounds=((('BASE',baseline),('CANDIDATE',q)),
            (('CANDIDATE',q),('BASE',baseline)))
    for round_no,order in enumerate(rounds,1):
        for tag,owner in order:
            label=f'PAIR_R{round_no}_{tag}'
            status(label+'_ORDER',1 if order[0][0]==tag else 2)
            code,metrics=owner.run(label,['timeout','--kill-after=30s','1800s',py,'-B',
                'tools/measure_agent069_core_routes.py','--scales','1000',
                '--samples','7','--reopens','2'],timeout=1860)
            if code:
                return False
            report_route_metrics(owner,metrics,scales=(1000,),
                                 result_label=label+'_METRICS',prefix_tag=label+'_')
            if not owner.results.get(label+'_METRICS'):
                return False
    good=all(q.results.values()) and all(baseline.results.values())
    status('PAIR_COMPLETE','PASS' if good else 'FAIL')
    status('INSTALLED_WINDOWS_GUI','NOT_RUN')
    return good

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
