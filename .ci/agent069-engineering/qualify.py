"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"bf0cb35862dcc763783fcd814bf224a780352ff1\",\"agentTree\":\"5a52579fa7654bfc6b2cda9c17eff93abb0ad0e2\",\"scope\":\"ENGINEERING_COMPACT_AUDIT_IDENTITIES\",\"installed_accepted\":false}")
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
RELEASE_ROUTES = ('workspace_cold', 'workspace', 'task', 'command_preflight', 'full_status')


def release_metrics(out, profile, scale):
    emitted = []
    seen = set()
    for line in out.splitlines():
        if not line.startswith('AGENT069_ROUTE_METRICS '):
            continue
        row = json.loads(line.removeprefix('AGENT069_ROUTE_METRICS '))
        reopen = row['reopen']
        assert row['schema'] == 'IWXA_AGENT069_CORE_ROUTE_MEASUREMENT/1' and row['platform'] == 'linux'
        assert row['release_profile'] == profile and row['fixture_tasks'] == scale
        assert type(row['verified_heads']) is int and row['verified_heads'] == scale
        assert type(reopen) is int and reopen in (1, 2) and reopen not in seen
        assert row['active_tasks'] == min(10, scale)
        seen.add(reopen)
        values = {k.upper(): row[k] for k in ('seed_ms', 'import_ms', 'core_init_ms', 'peak_rss_mib')}
        assert set(row['first']) == {'ready', 'ticket', 'session', 'workspace', 'task'}
        for name in ('ready', 'ticket', 'session', 'workspace', 'task'):
            values['FIRST_'+name.upper()+'_MS'] = row['first'][name]['wall_ms']
        assert set(row['routes']) == set(RELEASE_ROUTES)
        for name in RELEASE_ROUTES:
            metric = row['routes'][name]
            assert metric['samples'] == 7
            assert metric['median_ms'] <= metric['p95_ms'] <= metric['max_ms']
            for key in ('median_ms', 'p95_ms', 'max_ms', 'cpu_median_ms', 'response_bytes_median'):
                values[name.upper()+'_'+key.upper()] = metric[key]
        values['VERIFIED_HEADS'] = row['verified_heads']
        for key, value in values.items():
            assert type(value) in (int, float) and math.isfinite(value) and 0 <= value < 1e10
            emitted.append((f'S{scale}_R{reopen}_'+key, value))
    assert seen == {1, 2}
    return emitted


def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    q.run("ENGINEERING_PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/personal_agent.py","runtime/session_runtime.py","tests/test_agent069_audit_memo.py","tests/test_agent069_link_memo.py","tests/test_agent069_task_history_projection.py"],timeout=90)
    py=q.venv("engineeringqa",["requirements-ci.txt"])
    if py is None:return False
    q.pytest("ENGINEERING_TASK_HISTORY",py,["tests/test_agent069_task_history_projection.py","tests/test_agent069_link_memo.py","tests/test_agent069_context_snapshot_memo.py","tests/test_memory_context_integration.py","tests/test_k01_context_currentness.py","tests/test_interactive_task_list_status.py","tests/test_work_areas_interaction.py::test_area_tasks_filter_before_global_limit","tests/test_work_areas_interaction.py::test_two_areas_tasks_goal_edit_and_restart","tests/test_work_areas_interaction.py::test_exact_workspace_task_readback_restores_old_work_without_exposing_other_area","tests/test_work_areas_interaction.py::test_task_search_before_limit_uses_existing_task_reader"],timeout=300)
    q.pytest("ENGINEERING_SESSION_HISTORY",py,["tests/test_session_runtime_state_transaction.py","tests/test_session_runtime_long_paths.py","tests/cells/test_task_goal_board_automation_session_skill.py::test_public_contracts_exposed_and_task_survives_restart_session_turnover","tests/cells/test_task_goal_board_automation_session_skill.py::test_session_steering_is_explicit_and_never_memory_admission","tests/cells/test_task_goal_board_automation_session_skill.py::test_work_chat_session_recycle_clear_and_search_do_not_mutate_memory"],timeout=300)
    q.pytest("ENGINEERING_CORE_HISTORY",py,["tests/test_personal_agent.py","tests/test_agent069_audit_scope.py","tests/test_agent069_audit_memo.py","tests/test_agent069_task_schema_memo.py","tests/test_agent069_diagnostic_ref_scope.py"],timeout=300)
    q.pytest("ENGINEERING_MEASUREMENT_HELPERS",py,["tests/test_agent069_route_measurement.py"],timeout=120)
    if not all(q.results.values()):return False
    code,out=q.run("ENGINEERING_AUDIT_ROUTE_100",[py,"-B","tools/measure_agent069_core_routes.py","--scales","100","--samples","7","--reopens","2","--release-profile","candidate"],timeout=900)
    try:
        values=release_metrics(out,"candidate",100)
        if code:raise ValueError()
    except (ValueError,TypeError,KeyError,AssertionError):
        status("ENGINEERING_AUDIT_ROUTE_METRICS","FAIL")
        return False
    for key,value in values:status(key,value)
    status("ENGINEERING_AUDIT_ROUTE_METRICS","PASS")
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
