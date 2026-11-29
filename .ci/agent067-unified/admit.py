"""Admit one exact private source check; no private credentials read here."""
import json,os,re,subprocess
from pathlib import Path
CANDIDATE_PIN='abd12630f7e5e9e55001b2a256deaf11b8f2661a'
CANDIDATE_TREE='0323b1cfadec05ed5ef3d18f62513f06433be610'
WORKFLOW='agent067-unified'
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED={"candidate":"abd12630f7e5e9e55001b2a256deaf11b8f2661a","tree":"0323b1cfadec05ed5ef3d18f62513f06433be610","scope":"UNIFIED_067_ACTIVITY_SOURCE_REAL_LOCAL_MODEL_AND_ORIGINAL_SETUP","product_accepted":False,"workspace_knowledge":"b1a87b7be4c9a9fa70ae37bb82b61ab339085be8","stable_platform":"55bce290ae6ae46504ce3952112d9ec80792b2a3","activity":"173002a585438615a2695e9beb4ada54fe4c83f2","activity_tree":"856d5723025a98e5592c266021af0b1097f6b71e"}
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
    print('UNIFIED_067_ACTIVITY_ADMISSION=PASS',flush=True)
