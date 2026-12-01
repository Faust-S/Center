"""One exact disposable private installed browser build; no delivery."""
import json,os,re,subprocess
from pathlib import Path
EXPECTED=json.loads("{\"candidate\":\"d822ca50d676db8cfade2ada2f9865a153388979\",\"tree\":\"dce6befdb18746d79a880a1a7b64f00deccb242d\",\"scope\":\"AGENT068_OWNER_CANDIDATE_WITH_EXPLICIT_PERSONAL_QUALIFICATION_RESULT\",\"workflow\":\"agent-privacy-installed\",\"workspace_knowledge\":\"ae994e81b724740a384b86fbd0b523e9396b985a\",\"stable_platform\":\"55bce290ae6ae46504ce3952112d9ec80792b2a3\",\"coreTree\":\"763e5ecc7918be7a3f20550417706740ccc0512a\",\"t2\":\"0ef367272ce58d9f72d1126ed291590a0a3e45e2\",\"t2Tree\":\"2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10\",\"t3\":\"c80df61ca0970b638898e099d45bc74c469d984e\",\"t3Tree\":\"1e70e1301f9583dbd184d31f340843d9dc73228d\",\"activationReceiptSha256\":\"d6c2e829d42afa63b9cb346a77ce2a7bbd4d6b7b80ef5ee706b722cf4b697c4c\",\"activationGateSha256\":\"4c27b580e0d2adc24b738eb740521894803916572addb03530dd18d376e9484e\",\"product_accepted\":false,\"prior_http_run\":46408408801,\"prior_socks5_run\":46461323905,\"prior_bound_run\":46504717474,\"prior_integrated_run\":46710987590,\"prior_delivery_run\":46715743264}")
PIN=EXPECTED['candidate']
TREE=EXPECTED['tree']
CANDIDATE_PIN=PIN
CANDIDATE_TREE=TREE
KNOWLEDGE=EXPECTED['workspace_knowledge']
PLATFORM=EXPECTED['stable_platform']
REQUEST='.github/ci-requests/agent-privacy-installed.json'
def require(ok):
    if not ok:raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF'];prefix='refs/heads/ci/once/agent067-protected-history/'
    require(os.environ.get('GITHUB_REPOSITORY')=='Faust-S/Center' and os.environ.get('GITHUB_EVENT_NAME')=='push')
    require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted' and os.environ.get('RUNNER_OS')=='Windows')
    require(os.environ.get('GITHUB_WORKFLOW_REF')=='Faust-S/Center/.github/workflows/agent-privacy-installed.yml@'+ref)
    require(os.environ.get('QUALIFICATION_GROUP')=='privacy-installed' and os.environ.get('IWXA_AGENT06_QUALIFICATION_SCOPE')=='PERSONAL_RELEASE')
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
