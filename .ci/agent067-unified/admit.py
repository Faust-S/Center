"""Admit one exact private source check; no private credentials read here."""
import json,os,re,subprocess
from pathlib import Path
CANDIDATE_PIN='fa2f5ee0da238dc0454c87d352f2e0e5b29bd5ea'
CANDIDATE_TREE='b3aa12786efe9fa1f25484e0c643f144a90a88d0'
WORKFLOW='agent067-unified'
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED={"candidate":"fa2f5ee0da238dc0454c87d352f2e0e5b29bd5ea","tree":"b3aa12786efe9fa1f25484e0c643f144a90a88d0","scope":"UNIFIED_067_SOURCE_AND_ORIGINAL_T3_PREVIEW_BUILD","product_accepted":False,"workspace_knowledge":"b214ed6b7d3fc21479b6513d0598bb1e72e9f8ab","stable_platform":"55bce290ae6ae46504ce3952112d9ec80792b2a3"}
def require(ok):
    if not ok: raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF']; prefix='refs/heads/ci/once/'+WORKFLOW+'/'
    require(os.environ['GITHUB_REPOSITORY']=='Faust-S/Center' and os.environ['GITHUB_EVENT_NAME']=='push')
    require(ref.startswith(prefix) and all(event.get(k) is False for k in ('created','deleted','forced')))
    parent=ref[len(prefix):];head=git('rev-parse','HEAD')
    require(re.fullmatch('[0-9a-f]{40}',parent) and head==os.environ['GITHUB_SHA'])
    require(event.get('ref')==ref and event.get('before')==parent and event.get('after')==head)
    require(git('rev-list','--parents','-n','1',head).split()==[head,parent])
    require(git('diff-tree','--no-commit-id','--name-status','-r',parent,head)=='A\t'+REQUEST)
    require(git('ls-tree',head,'--',REQUEST).split(' ',1)[0]=='100644')
    require(json.loads(Path(REQUEST).read_text(encoding='utf-8'))=={**EXPECTED,'prepared_sha':parent})
if __name__=='__main__':
    try: admit()
    except Exception:
        print('UNIFIED_067_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('OWNER_INTEGRATED_ADMISSION=PASS',flush=True)
