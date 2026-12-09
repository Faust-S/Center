import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"core\":\"74efdca457d5ec7b5c79c19e8edefaea022e02fb\",\"coreTree\":\"6f18559cdff138391de25a3368b3f185ea581969\",\"t2\":\"2a85af7bb28c84eba3e2a69f4191707d3347c107\",\"t2Tree\":\"d90cdfea6604e303e87aa97304a95d3173386d24\",\"agent\":\"8c21a8f4f848913438ceaa320de093f50c969504\",\"agentTree\":\"8b293ece6671fa96fb0389c6e3a0b8b01e5a6618\",\"scope\":\"W08_56_JOINED_NATIVE_JOURNAL_AND_PROTECTED_OWNER_NONPROMOTING\",\"product_accepted\":false}")
WORKFLOW='agent067-joined-method'
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
def require(ok):
    if not ok:raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    # Use the original admitted protected candidate lane; the separate
    # physical request remains exact and cannot start the full Setup workflow.
    prefix='refs/heads/ci/once/agent067-protected-history/'
    ref=os.environ['GITHUB_REF']
    require(os.environ['GITHUB_REPOSITORY']=='Faust-S/Center' and os.environ['GITHUB_EVENT_NAME']=='push')
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted')
    require(ref.startswith(prefix) and all(event.get(k) is False for k in ('created','deleted','forced')))
    parent=ref[len(prefix):];head=git('rev-parse','HEAD')
    require(re.fullmatch('[0-9a-f]{40}',parent) and head==os.environ['GITHUB_SHA'])
    require(event.get('ref')==ref and event.get('before')==parent and event.get('after')==head)
    require(git('rev-list','--parents','-n','1',head).split()==[head,parent])
    require(git('diff-tree','--no-commit-id','--name-status','-r',parent,head)=='A\t'+REQUEST)
    require(git('ls-tree',head,'--',REQUEST).split(' ',1)[0]=='100644')
    require(json.loads(Path(REQUEST).read_text(encoding='utf-8'))=={**EXPECTED,'prepared_sha':parent})
if __name__=='__main__':
    try:admit()
    except Exception:
        print('EXACT_JOINED_METHOD_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('EXACT_JOINED_METHOD_ADMISSION=PASS',flush=True)
