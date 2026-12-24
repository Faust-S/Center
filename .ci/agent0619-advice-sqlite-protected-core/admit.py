"""Exact single-use Center qualification admission before private checkout."""
import json
import os
from pathlib import Path
import re
import subprocess

REQUEST='.github/ci-requests/agent0619-advice-sqlite-protected-core.json'
PREFIX='refs/heads/ci/once/agent0619-advice-sqlite-protected-core/'
CANDIDATE='469e80ae22b9153412ec348c4fb38c29cbfe02da'
TREE='117495da9e0c73b9104de3230c87a0b1c1fea98d'
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
def expected(before):
    return {'prepared_sha':before,'commit':CANDIDATE,'tree':TREE,
            'advice_commit':'765968cb1a42c99167d3e98373300b62f317a84a','advice_tree':'b5ce443cf47e756bc7bbba2872349fe934961bdc','database_sha256':'9f2a336a2eb36e7656d042edf269f09d55730555293d0f8afba7d52140c5d6e4',
            'scope':'AGENT0619_ADVICE_SQLITE_PROTECTED_CORE','publish':False,'reason':'EXACT_SQLITE_BINDING_RECHECK'}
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

