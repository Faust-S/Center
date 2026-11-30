import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"core\":\"9921da67c75813481b7fdfd82887b6b76047d1a9\",\"coreTree\":\"eb415ff0d8d962fdaa6bbf3e8560b01fb5007cf6\",\"t2\":\"0ef367272ce58d9f72d1126ed291590a0a3e45e2\",\"t2Tree\":\"2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10\",\"scope\":\"W08_48_INDEPENDENT_COORDINATOR_PHYSICAL_RECOVERY\",\"product_accepted\":false}")
WORKFLOW='agent067-physical-recovery'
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
        print('EXACT_PHYSICAL_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('EXACT_PHYSICAL_ADMISSION=PASS',flush=True)
