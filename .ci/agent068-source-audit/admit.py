"""One exact disposable private installed browser build; no delivery."""
import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"candidate\":\"89f9d0fd4d5ba8950663147c5c8f0c2c37bcd6cd\",\"tree\":\"2c7c1e28904592d3eae900821bbd45de0041a72f\",\"scope\":\"AGENT068_FULL_SOURCE_PRODUCT_AUDIT\",\"workflow\":\"agent068-source-audit\",\"prior_integrated_run\":46531483519,\"platform\":\"55bce290ae6ae46504ce3952112d9ec80792b2a3\",\"core\":\"ae994e81b724740a384b86fbd0b523e9396b985a\",\"native_owner\":\"c80df61ca0970b638898e099d45bc74c469d984e\",\"product_accepted\":false}")
PIN=EXPECTED['candidate']
TREE=EXPECTED['tree']
REQUEST='.github/ci-requests/agent068-source-audit.json'
def require(ok):
    if not ok:raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF'];prefix='refs/heads/ci/once/agent068-source-audit/'
    require(os.environ.get('GITHUB_REPOSITORY')=='Faust-S/Center' and os.environ.get('GITHUB_EVENT_NAME')=='push')
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and os.environ.get('RUNNER_OS')=='Windows')
    require(os.environ.get('GITHUB_WORKFLOW_REF')=='Faust-S/Center/.github/workflows/agent068-source-audit.yml@'+ref)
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
        print('AGENT068_AUDIT_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('AGENT068_AUDIT_ADMISSION=PASS',flush=True)
