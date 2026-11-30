import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"core\":\"105738cdba6c4ed6c412e989577ee01b709d50ba\",\"coreTree\":\"6548bed4f8387e4cb05fe77f77ac47bf5b4efb76\",\"t2\":\"0ef367272ce58d9f72d1126ed291590a0a3e45e2\",\"t2Tree\":\"2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10\",\"agent\":\"5493587baffe29c2fb2bd2e8b43b28ded0d99911\",\"agentTree\":\"d2bca092a42440cf1c5854898ddc567f89a00fde\",\"reviewTools\":\"768b1ac256ba8c47c8de49a4342ae14c5f1b38dd\",\"reviewToolsTree\":\"0b890420c50c4c21a38f04f00b3631f1eee5ff99\",\"scope\":\"W08_59_TECHNICAL_D4_MATERIALIZATION_REHEARSAL_ONLY\",\"product_accepted\":false}")
REQUEST='.github/ci-requests/agent067-current-d4-materialization.json'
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
    except Exception:print('EXACT_CURRENT_D4_MATERIALIZATION_ADMISSION=FAIL');raise SystemExit(1)
    print('EXACT_CURRENT_D4_MATERIALIZATION_ADMISSION=PASS')
