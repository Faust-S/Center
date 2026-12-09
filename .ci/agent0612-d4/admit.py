import hashlib, json, os, re, subprocess
from pathlib import Path
REQ='.github/ci-requests/agent0612-d4-once.json'
DIR=Path(__file__).parent
def need(ok):
    if not ok:
        raise ValueError('EXACT_D4_ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    ref=os.environ['GITHUB_REF']
    prefix='refs/heads/ci/once/agent067-protected-history/'
    head=os.environ['GITHUB_SHA']
    parent=ref.removeprefix(prefix)
    need(os.environ.get('GITHUB_RUN_ATTEMPT')=='1')
    need(os.environ['GITHUB_REPOSITORY']=='Faust-S/Center' and os.environ['GITHUB_EVENT_NAME']=='push'
         and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ['RUNNER_ENVIRONMENT']=='github-hosted')
    need(ref.startswith(prefix) and re.fullmatch('[a-f0-9]{40}',parent) and re.fullmatch('[a-f0-9]{40}',head))
    need(all(event.get(k) is False for k in ('created','deleted','forced')))
    need((event['before'],event['after'],event['ref'])==(parent,head,ref))
    need(git('rev-list','--parents','-n1','HEAD')==head+' '+parent)
    need(git('diff-tree','--no-commit-id','--name-status','-r',parent,head)=='A\t'+REQ)
    cert=DIR/'recipient.pem'
    need(cert.is_file() and not cert.is_symlink())
    q=dict(prepared_sha=parent, scope='EXACT_POST_DECISION_D4_ENCRYPTED_RESULT_ONLY', productionActivation=False,publish=False,
           agent='8c21a8f4f848913438ceaa320de093f50c969504', core='74efdca457d5ec7b5c79c19e8edefaea022e02fb',
           native='98755b1214e6b0cf4ca775370c62805a505b60c7', kernelSource='2a85af7bb28c84eba3e2a69f4191707d3347c107',
           subject='14fa21323caaffa725eaa887df1798209521c10e83692c3f7ad6018b38723059', execution_subject_sha256='e43f936cb05543e84d74471bacdf7ca86682224b47c3420471b818639a7e7f3b',
           private_data='6dcce0caae5a4564f4d764a5e130da32dd22a546',recipient_sha256=hashlib.sha256(cert.read_bytes()).hexdigest())
    need(json.loads(Path(REQ).read_text())==q)
if __name__=='__main__':
    try: admit()
    except Exception: raise SystemExit('EXACT_D4_ADMISSION_DENIED')
    print('EXACT_D4_ADMISSION=PASS')
    print('APPROVED_EXECUTION_SUBJECT_SHA256=e43f936cb05543e84d74471bacdf7ca86682224b47c3420471b818639a7e7f3b')
