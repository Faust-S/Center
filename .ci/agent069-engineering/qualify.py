"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"e32111186898c598940481412eaa4a174dc639d8\",\"agentTree\":\"598fd8a90060ae18675b5918aa38553b5a310b31\",\"baseline\":\"d822ca50d676db8cfade2ada2f9865a153388979\",\"baselineTree\":\"dce6befdb18746d79a880a1a7b64f00deccb242d\",\"scope\":\"ENGINEERING_RELEASE_068_069_ABBA_100\",\"installed_accepted\":false}")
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
    base_root=q.root/'baseline'
    base_root.mkdir()
    baseline=Qualification(base_root)
    if not baseline.checkout(token,P['baseline'],P['baselineTree'],status_prefix='STABLE_'):
        return False
    if not q.checkout(token,P['agent'],P['agentTree'],status_prefix='CANDIDATE_'):
        return False
    rel=Path('tools/measure_agent069_core_routes.py')
    source=q.src/rel
    dest=baseline.src/rel
    if dest.exists() or (baseline.src/'requirements-ci.txt').read_bytes()!=(q.src/'requirements-ci.txt').read_bytes():
        status('RELEASE_INPUT_IDENTITY','FAIL')
        return False
    # Both runs execute exactly the same development-only harness. The
    # baseline's tracked product files are not modified; this temporary copy
    # stays inside the private disposable checkout.
    dest.write_bytes(source.read_bytes())
    if dest.read_bytes()!=source.read_bytes():
        return False
    if baseline.run('STABLE_TRACKED_SOURCE_UNCHANGED',['git','diff','--exit-code','HEAD','--'],timeout=60)[0]:
        return False
    status('RELEASE_INPUT_IDENTITY','PASS')
    py=q.venv('releaseqa',['requirements-ci.txt'])
    if py is None:
        return False
    if not q.pytest('RELEASE_MEASUREMENT_HELPERS',py,['tests/test_agent069_route_measurement.py'],timeout=180):
        return False
    rounds=((('stable',baseline),('candidate',q)),
            (('candidate',q),('stable',baseline)))
    for round_no,order in enumerate(rounds,1):
        for position,(profile,owner) in enumerate(order,1):
            label=f'RELEASE_R{round_no}_{profile.upper()}'
            status(label+'_ORDER',position)
            code,output=owner.run(label,['timeout','--kill-after=30s','1800s',py,'-B',str(rel),
                '--scales','100','--samples','7','--reopens','2','--release-profile',profile],timeout=1860)
            if code:
                for line in output.splitlines():
                    if line.startswith('AGENT069_ROUTE_FAILURE '):
                        reason=line.removeprefix('AGENT069_ROUTE_FAILURE ')
                        if re.fullmatch(r'(WORKER_[A-Z_]{1,90}|DEMO_BINDING_REQUIRED|MEASUREMENT_FAILED|MEASUREMENT_RANGE_INVALID)',reason):
                            status(label+'_FAILURE',reason)
                return False
            try:
                metrics=release_metrics(output,profile,100)
            except (ValueError,TypeError,KeyError,AssertionError):
                status(label+'_METRICS','FAIL')
                return False
            for key,value in metrics:
                status(label+'_'+key,value)
            status(label+'_METRICS','PASS')
    status('RELEASE_PAIR_COMPLETE','PASS')
    status('INSTALLED_WINDOWS_GUI','NOT_RUN')
    return all(q.results.values()) and all(baseline.results.values())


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
