"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"bf0cb35862dcc763783fcd814bf224a780352ff1\",\"agentTree\":\"5a52579fa7654bfc6b2cda9c17eff93abb0ad0e2\",\"scope\":\"ENGINEERING_SCALE_10000_COMPACT_AUDIT_IDENTITIES\",\"installed_accepted\":false}")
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


def scale_progress_metrics(out):
    prefix = 'AGENT069_SCALE_PROGRESS '
    rows = []
    for line in out.splitlines():
        if line.startswith(prefix):
            rows.append(json.loads(line.removeprefix(prefix)))
    assert len(rows) <= 10
    previous = {'elapsed_ms': 0, 'chat_ms': 0, 'readback_ms': 0, 'peak_rss_mib': 0}
    keys = tuple(previous)
    emitted = []
    for index, row in enumerate(rows, 1):
        completed = index*1000
        assert type(row) is dict and set(row) == {'completed', *keys}
        assert type(row['completed']) is int and row['completed'] == completed
        for key in keys:
            value = row[key]
            assert type(value) in (int, float) and math.isfinite(value) and previous[key] <= value < 1e10
            emitted.append((f'SCALE_SEED_{completed}_'+key.upper(), value))
        assert row['elapsed_ms'] > 0 and row['peak_rss_mib'] > 0
        assert row['chat_ms'] + row['readback_ms'] <= row['elapsed_ms'] + .002
        previous = row
    return len(rows)*1000, emitted


def run(q,token):
    if not q.checkout(token,P['agent'],P['agentTree']):
        return False
    rel='tools/measure_agent069_core_routes.py'
    if q.run('SCALE_PYTHON_SYNTAX',[sys.executable,'-m','py_compile',rel],timeout=90)[0]:
        return False
    py=q.venv('engineeringqa',['requirements-ci.txt'])
    if py is None:
        return False
    if not q.pytest('SCALE_MEASUREMENT_HELPERS',py,['tests/test_agent069_route_measurement.py'],timeout=180):
        return False
    # Run the exact original Task, Context, Session and Result owners.
    # The inner timeout is shorter than the job; reserve time for cleanup.
    code,output=q.run('ENGINEERING_SCALE_10000',['timeout','--kill-after=30s','17100s',
        py,'-B',rel,'--scales','10000','--samples','7','--reopens','2',
        '--release-profile','candidate'],timeout=17160)
    try:
        reached,progress=scale_progress_metrics(output)
    except (ValueError,TypeError,KeyError,AssertionError):
        status('SCALE_PROGRESS','FAIL')
        return False
    for key,value in progress:
        status(key,value)
    status('SCALE_REACHED_TASKS',reached)
    status('SCALE_PROGRESS','PASS' if reached==10000 else 'PARTIAL')
    if code or reached!=10000:
        for line in output.splitlines():
            if line.startswith('AGENT069_ROUTE_FAILURE '):
                reason=line.removeprefix('AGENT069_ROUTE_FAILURE ')
                if re.fullmatch(r'(WORKER_[A-Z_]{1,90}|DEMO_BINDING_REQUIRED|MEASUREMENT_FAILED|MEASUREMENT_RANGE_INVALID|LARGE_SCALE_PROGRESS_INVALID|LARGE_SCALE_PROGRESS_INCOMPLETE)',reason):
                    status('SCALE_FAILURE',reason)
        status('ENGINEERING_SCALE_10000_METRICS','NOT_COMPLETE')
        return False
    try:
        metrics=release_metrics(output,'candidate',10000)
    except (ValueError,TypeError,KeyError,AssertionError):
        status('ENGINEERING_SCALE_10000_METRICS','FAIL')
        return False
    for key,value in metrics:
        status(key,value)
    status('ENGINEERING_SCALE_10000_METRICS','PASS')
    status('INSTALLED_WINDOWS_GUI','NOT_RUN')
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
