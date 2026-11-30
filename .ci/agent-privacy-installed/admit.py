"""One exact disposable private installed browser build; no delivery."""
import json,os,re,subprocess
from pathlib import Path
PIN='b132937b2f40a8f0d61331e257a5069bf7c900be'
TREE='996b073fd372b7dd4a5c935fdb91fb76b2ec282e'
KNOWLEDGE='b1a87b7be4c9a9fa70ae37bb82b61ab339085be8'
PLATFORM='55bce290ae6ae46504ce3952112d9ec80792b2a3'
EXPECTED={"candidate":"b132937b2f40a8f0d61331e257a5069bf7c900be","tree":"996b073fd372b7dd4a5c935fdb91fb76b2ec282e","scope":"P03_INSTALLED_GUI_SOCKS5_INDEPENDENT","workflow":"agent-privacy-installed","workspace_knowledge":"b1a87b7be4c9a9fa70ae37bb82b61ab339085be8","stable_platform":"55bce290ae6ae46504ce3952112d9ec80792b2a3","product_accepted":False,"prior_http_run":46408408801}
REQUEST='.github/ci-requests/agent-privacy-installed.json'
def require(ok):
    if not ok:raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF'];prefix='refs/heads/ci/once/agent-privacy-installed/'
    require(os.environ.get('GITHUB_REPOSITORY')=='Faust-S/Center' and os.environ.get('GITHUB_EVENT_NAME')=='push')
    require(os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and os.environ.get('RUNNER_OS')=='Windows')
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
        print('PRIVACY_INSTALLED_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('PRIVACY_INSTALLED_ADMISSION=PASS',flush=True)
