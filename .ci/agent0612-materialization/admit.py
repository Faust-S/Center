import hashlib, json, os, re, subprocess
from pathlib import Path
REQ='.github/ci-requests/agent0612-materialization.json'
DIR=Path(__file__).parent
def need(ok):
    if not ok:
        raise ValueError('EXACT_MATERIALIZATION_ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    ref=os.environ['GITHUB_REF']
    prefix='refs/heads/ci/once/agent067-protected-history/'
    head=os.environ['GITHUB_SHA']
    parent=ref.removeprefix(prefix)
    need(os.environ['GITHUB_REPOSITORY']=='Faust-S/Center' and os.environ['GITHUB_EVENT_NAME']=='push'
         and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ['RUNNER_ENVIRONMENT']=='github-hosted')
    need(ref.startswith(prefix) and re.fullmatch('[a-f0-9]{40}',parent) and re.fullmatch('[a-f0-9]{40}',head))
    need(all(event.get(k) is False for k in ('created','deleted','forced')))
    need((event['before'],event['after'],event['ref'])==(parent,head,ref))
    need(git('rev-list','--parents','-n1','HEAD')==head+' '+parent)
    need(git('diff-tree','--no-commit-id','--name-status','-r',parent,head)=='A\t'+REQ)
    cert=DIR/'recipient.pem'
    need(cert.is_file() and not cert.is_symlink())
    q=dict(prepared_sha=parent, scope='EXACT_MATERIALIZATION_ONLY', productionActivation=False,publish=False,
           agent='70b6c7d16d82fab202ac327485ca4eb1d05ed426', core='cba2c4b6d09f0665ae07091f632602b280ed222a',
           native='98755b1214e6b0cf4ca775370c62805a505b60c7', kernelSource='2a85af7bb28c84eba3e2a69f4191707d3347c107',
           subject='089bc5cbee255810e8c872bbd766045bf23d0707a82ec1919e1204fc0a47b7f9',
           recipient_sha256=hashlib.sha256(cert.read_bytes()).hexdigest())
    need(json.loads(Path(REQ).read_text())==q)
if __name__=='__main__':
    try: admit()
    except Exception: raise SystemExit('EXACT_MATERIALIZATION_ADMISSION_DENIED')
    print('EXACT_MATERIALIZATION_ADMISSION=PASS')
