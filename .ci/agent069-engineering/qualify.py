"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"7ef235b37c4dedf4f94f35c3c8cf0b9c4afa4dd8\",\"agentTree\":\"23e7fd71032b75fc902a11c64c857336178bae73\",\"baseline\":\"d822ca50d676db8cfade2ada2f9865a153388979\",\"baselineTree\":\"dce6befdb18746d79a880a1a7b64f00deccb242d\",\"scope\":\"ENGINEERING_068_069_DURABLE_HISTORY_MIGRATION\",\"installed_accepted\":false,\"product\":\"b50530ecafbe425ab3b53af0670ea007a6761c62\"}")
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
def run(q,token):
    base_root=q.root/'baseline'
    base_root.mkdir()
    baseline=Qualification(base_root)
    if not baseline.checkout(token,P['baseline'],P['baselineTree'],status_prefix='STABLE_'):
        return False
    if not q.checkout(token,P['agent'],P['agentTree'],status_prefix='CANDIDATE_'):
        return False
    token=""
    rc,parents=q.run('MIGRATION_PRODUCT_PARENT',['git','cat-file','-p','HEAD'],report=False,timeout=60)
    if rc or re.findall(r'(?m)^parent ([0-9a-f]{40})$',parents.split('\n\n',1)[0])!=[P['product']]:
        status('MIGRATION_PRODUCT_PARENT','FAIL');return False
    if (baseline.src/'requirements-ci.txt').read_bytes()!=(q.src/'requirements-ci.txt').read_bytes():
        status('MIGRATION_REQUIREMENTS_IDENTITY','FAIL');return False
    status('MIGRATION_REQUIREMENTS_IDENTITY','PASS')
    py=q.venv('migrationqa',['requirements-ci.txt'])
    if py is None:return False
    rc,out=q.run('HISTORY_MIGRATION',[
        py,'-B','tools/qualify_agent069_history_upgrade.py',
        '--baseline',baseline.src,'--root',q.root/'migration-fixture'
    ],report=False,timeout=1500)
    # Never forward private subprocess output. Verify an exact finite receipt.
    expected={
        'AGENT069_MIGRATION_PHASE=SEED:PASS',
        'AGENT069_MIGRATION_PHASE=READBACK:PASS',
        'AGENT069_MIGRATION_PHASE=CONTINUE:PASS',
        'AGENT069_MIGRATION_PHASE=COLD:PASS',
        'AGENT069_MIGRATION_TASKS=12',
        'AGENT069_MIGRATION_OLD_STATES=54',
        'AGENT069_MIGRATION_NEW_STATES=55',
        'AGENT069_MIGRATION_CHECKPOINTS=12',
        'AGENT069_MIGRATION_WORKSPACES=3',
        'AGENT069_MIGRATION_LEGACY_EXCHANGE=PASS',
        'AGENT069_MIGRATION_HISTORY=PASS',
    }
    failure={
        'AGENT069_MIGRATION_PHASE='+phase+':FAIL' for phase in ('SEED','READBACK','CONTINUE','COLD')
    } | {'AGENT069_MIGRATION_REASON='+reason for reason in (
        'WORKSPACE_COUNT','WORKSPACE_DUPLICATE','STATE_READBACK','CORE_INTEGRITY',
        'FIXTURE_LINK','DEMO_BINDING','SEED_PENDING','SEED_REVISION','SEED_REVIEW','SEED_COUNTS',
        'LEGACY_EXPORT','HISTORY_READBACK_CHANGED','GOAL_CHANGED','ARCHIVE_CHANGED',
        'CONTINUED_TASK_INVALID','UNRELATED_TASK_CHANGED','ORIGINAL_ARTIFACT_CHANGED',
        'AUDIT_PREFIX_CHANGED','CONTINUATION_COUNTS','LEGACY_INSPECT','LEGACY_IMPORT',
        'LEGACY_IMPORT_IDENTITY','LEGACY_IMPORT_COUNTS','LEGACY_IMPORT_REPLAY',
        'NEW_COLD_READBACK','IMPORT_COLD_READBACK','ISOLATION','SOURCE_IMPORT','WORKER_ADMISSION')}
    lines=out.splitlines()
    good=rc==0 and len(lines)==len(expected) and set(lines)==expected
    for line in lines:
        if line in expected or line in failure:print(line,flush=True)
    status('HISTORY_MIGRATION_RECEIPT','PASS' if good else 'FAIL')
    for owner,label in ((baseline,'STABLE'),(q,'CANDIDATE')):
        rc2,observed=owner.run(label+'_TRACKED_SOURCE_UNCHANGED',
            ['git','status','--porcelain','--untracked-files=no'],report=False,timeout=60)
        clean=rc2==0 and not observed.strip()
        status(label+'_TRACKED_SOURCE_UNCHANGED','PASS' if clean else 'FAIL')
        good=good and clean
    status('NATIVE_WINDOWS_UPGRADE','NOT_RUN')
    status('REAL_MODEL','NOT_RUN')
    return good and all(q.results.values()) and all(baseline.results.values())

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
