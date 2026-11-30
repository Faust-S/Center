"""One exact disposable private installed browser build; no delivery."""
import json,os,re,subprocess
from pathlib import Path
PIN='b5a8048163f1ffbcc6904640af085326e21180a2'
TREE='a96c95df5ef6b244e55dea92e7ff5fbde55c30ea'
KNOWLEDGE='b1a87b7be4c9a9fa70ae37bb82b61ab339085be8'
PLATFORM='55bce290ae6ae46504ce3952112d9ec80792b2a3'
EXPECTED={"candidate":"b5a8048163f1ffbcc6904640af085326e21180a2","tree":"a96c95df5ef6b244e55dea92e7ff5fbde55c30ea","scope":"P03_INSTALLED_GUI_HTTP_AND_SOCKS5_FIXTURES","workflow":"agent-privacy-installed","workspace_knowledge":"b1a87b7be4c9a9fa70ae37bb82b61ab339085be8","stable_platform":"55bce290ae6ae46504ce3952112d9ec80792b2a3","product_accepted":False}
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
