"""Admit one exact private source check; no private credentials read here."""
import json,os,re,subprocess
from pathlib import Path
CANDIDATE_PIN='388ec4f04f91c99d3a5270cc4d5779177bd5c45e'
CANDIDATE_TREE='569c537e94e3b58dbc389a3d10dde5efe379235a'
WORKFLOW='agent066-owner-mode-source'
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED={"candidate":"388ec4f04f91c99d3a5270cc4d5779177bd5c45e","tree":"569c537e94e3b58dbc389a3d10dde5efe379235a","scope":"OWNER_MODE_FOCUSED_SOURCE_ONLY","product_accepted":False}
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
        print('OWNER_MODE_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('OWNER_MODE_ADMISSION=PASS',flush=True)
