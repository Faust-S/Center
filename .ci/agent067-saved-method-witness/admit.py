import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"agent\":\"252d500088b625b074982990a1abc34dde66a48a\",\"agentTree\":\"8987ff181c85755e6c96ba2c89fa535a9ba41027\",\"installedAgent\":\"5493587baffe29c2fb2bd2e8b43b28ded0d99911\",\"scope\":\"W08_55_NATIVE_WITNESS_SOURCE_ONLY\",\"product_accepted\":false}")
REQUEST='.github/ci-requests/agent067-saved-method-witness.json'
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
    except Exception:print('EXACT_SAVED_METHOD_WITNESS_ADMISSION=FAIL');raise SystemExit(1)
    print('EXACT_SAVED_METHOD_WITNESS_ADMISSION=PASS')
