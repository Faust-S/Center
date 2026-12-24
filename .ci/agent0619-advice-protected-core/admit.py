"""Exact single-use Center qualification admission before private checkout."""
import json
import os
from pathlib import Path
import re
import subprocess

REQUEST='.github/ci-requests/agent0619-advice-protected-core.json'
PREFIX='refs/heads/ci/once/agent0619-advice-protected-core/'
CANDIDATE='d07f2d429240a74a6af1f024de7c411b151ba156'
TREE='7e442a9e1b0ccf48e218611bdead446e6cddfae1'
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
def expected(before):
    return {'prepared_sha':before,'commit':CANDIDATE,'tree':TREE,
            'scope':'AGENT0619_PROTECTED_CORE_SCENARIOS','publish':False,'reason':'WINDOWS_LPAC_UNAVAILABLE_LOCALLY'}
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
