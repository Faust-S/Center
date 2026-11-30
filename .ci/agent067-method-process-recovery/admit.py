import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"agent\":\"ee15948b16e65d4d9762dd403db052663eb24e01\",\"agentTree\":\"97a26612d7aa600a51cd7535eaccf787f7e0f093\",\"installedAgent\":\"5493587baffe29c2fb2bd2e8b43b28ded0d99911\",\"scope\":\"W08_52_NATIVE_SESSION_RUNTIME_REAL_PROCESS_CRASH_CUTS\",\"product_accepted\":false}")
REQUEST='.github/ci-requests/agent067-method-process-recovery.json'
def require(ok):
    if not ok:raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF'];prefix='refs/heads/ci/once/agent067-protected-history/'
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
    except Exception:print('EXACT_METHOD_PROCESS_ADMISSION=FAIL');raise SystemExit(1)
    print('EXACT_METHOD_PROCESS_ADMISSION=PASS')
