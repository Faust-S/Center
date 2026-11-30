import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"agent\":\"dfe66ad0484a7ae49c5dbf517439861519e2fa44\",\"agentTree\":\"abe1fbd5a4559f5e88429600312bf55be68f19a3\",\"installedAgent\":\"5493587baffe29c2fb2bd2e8b43b28ded0d99911\",\"core\":\"a5cf6ed4dae1298db89b6a33a8a488f6def87c75\",\"coreTree\":\"4b7fffbc567411eb1a11bf7a7e90fae3029d6906\",\"scope\":\"W08_57_SOURCE_HISTORY_WITNESS_AND_OBSERVED_REVIEW\",\"product_accepted\":false}")
REQUEST='.github/ci-requests/agent067-final-witness-review.json'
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
    except Exception:print('EXACT_FINAL_WITNESS_REVIEW_ADMISSION=FAIL');raise SystemExit(1)
    print('EXACT_FINAL_WITNESS_REVIEW_ADMISSION=PASS')
