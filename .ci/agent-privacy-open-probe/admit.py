"""One exact disposable private installed browser build; no delivery."""
import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"candidate\":\"036ae2d5668154c7705bb681c1b7f97627ece319\",\"tree\":\"895604bd5f78b11c5eef450b7d9ce276cadc1fc0\",\"scope\":\"P03_AGENT068_WEBVIEW_PROFILE_MATRIX\",\"workflow\":\"agent-privacy-open-probe\",\"prior_run\":46531483519,\"prior_hresult\":\"0x80080005\",\"cargo_lock_blob\":\"6a2ffd1a219945ec251134d3459ab639a79bbb70\",\"product_accepted\":false,\"prior_probe_run\":46598719408}")
PIN=EXPECTED['candidate']
TREE=EXPECTED['tree']
REQUEST='.github/ci-requests/agent-privacy-open-probe.json'
def require(ok):
    if not ok:raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF'];prefix='refs/heads/ci/once/agent-privacy-open-probe/'
    require(os.environ.get('GITHUB_REPOSITORY')=='Faust-S/Center' and os.environ.get('GITHUB_EVENT_NAME')=='push')
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and os.environ.get('RUNNER_OS')=='Windows')
    require(os.environ.get('GITHUB_WORKFLOW_REF')=='Faust-S/Center/.github/workflows/agent-privacy-open-probe.yml@'+ref)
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
        print('OPEN_PROBE_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('OPEN_PROBE_ADMISSION=PASS',flush=True)
