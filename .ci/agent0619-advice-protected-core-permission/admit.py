"""Exact single-use Center qualification admission before private checkout."""
import json
import os
from pathlib import Path
import re
import subprocess

REQUEST='.github/ci-requests/agent0619-advice-protected-core-permission.json'
PREFIX='refs/heads/ci/once/agent0619-advice-protected-core-permission/'
CANDIDATE='fe29f4a28d4d589bd1a84e7388ecb5146bc47fb6'
TREE='966a6ae9e7dc0b94a6784f66032abc8bd31627c0'
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
def expected(before):
    return {'prepared_sha':before,'commit':CANDIDATE,'tree':TREE,
            'scope':'AGENT0619_PROTECTED_CORE_PERMISSION','publish':False,'reason':'PERMISSION_LOCATION_RECHECK'}
def main():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    before=event['before'];after=event['after']
    assert re.fullmatch(r'[a-f0-9]{40}',before) and re.fullmatch(r'[a-f0-9]{40}',after)
    assert os.environ['GITHUB_REPOSITORY']=='Faust-S/Center'
    assert os.environ['GITHUB_RUN_ATTEMPT']=='1'
    assert event['repository']['full_name']=='Faust-S/Center' and event['repository']['private'] is False
    assert all(event[k] is False for k in ('created','deleted','forced'))
    assert event['ref']==PREFIX+before and os.environ['GITHUB_SHA']==after
    assert git('rev-parse','HEAD')==after
    assert git('rev-list','--parents','-n','1','HEAD').split()==[after,before]
    assert git('diff-tree','--no-commit-id','--name-status','-r','HEAD')=='A\t'+REQUEST
    assert json.loads(Path(REQUEST).read_text())==expected(before)
    print('EXACT_REQUEST_ADMISSION=PASS',flush=True)
if __name__=='__main__':
    try:main()
    except Exception:
        print('EXACT_REQUEST_ADMISSION=FAILED',flush=True)
        raise SystemExit(1)

