"""One exact public request; no private token read during admission."""
import json, os, re, subprocess
from pathlib import Path
CANDIDATE_PIN='4200fff758158d8d9d3fb82638559a26f95fc3ee'
CANDIDATE_TREE='623db38ee7db439d9f32b0b47063ea8541e8cc44'
WORKFLOW='agent066-owner-preview'
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED={"candidate":"4200fff758158d8d9d3fb82638559a26f95fc3ee","tree":"623db38ee7db439d9f32b0b47063ea8541e8cc44","scope":"OWNER_PREVIEW_BUILD_ONLY","manual_upload":"NOT_QUALIFIED","product_accepted":False}
def require(ok):
    if not ok: raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF']
    prefix='refs/heads/ci/once/'+WORKFLOW+'/'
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
        print('OWNER_PREVIEW_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('OWNER_PREVIEW_ADMISSION=PASS',flush=True)
