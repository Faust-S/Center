import json,os,re,subprocess
from pathlib import Path
WORKFLOW="agent067-personal-native"
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED=json.loads("{\"agent\":\"8f2cf66de3a059e865c7b23019b3cdacb5080f0d\",\"agentTree\":\"f8c2a8df9a9141eceb0f4504089015f59fb160a5\",\"t3\":\"c80df61ca0970b638898e099d45bc74c469d984e\",\"t3Tree\":\"1e70e1301f9583dbd184d31f340843d9dc73228d\",\"core\":\"3811c9722ffa411f1bf1ec12831feeeb0f96b348\",\"coreTree\":\"c0f70002ace5504da426f5de9c73de654fb79ab5\",\"scope\":\"W08_31_EXACT_INSTALLED_PROTECTED_PERSONAL_HOST_QUALIFICATION\",\"product_accepted\":false}")
def require(ok):
    if not ok: raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF']; prefix='refs/heads/ci/once/'+WORKFLOW+'/'
    require(os.environ['GITHUB_REPOSITORY']=='Faust-S/Center' and os.environ['GITHUB_EVENT_NAME']=='push')
    require(ref.startswith(prefix) and all(event.get(k) is False for k in ('created','deleted','forced')))
    parent=ref[len(prefix):];head=git('rev-parse','HEAD')
    require(re.fullmatch('[0-9a-f]{40}',parent) and head==os.environ['GITHUB_SHA'])
    require(event.get('ref')==ref and event.get('before')==parent and event.get('after')==head)
    require(git('rev-list','--parents','-n','1',head).split()==[head,parent])
    require(git('diff-tree','--no-commit-id','--name-status','-r',parent,head)=='A\t'+REQUEST)
    require(git('ls-tree',head,'--',REQUEST).split(' ',1)[0]=='100644')
    require(json.loads(Path(REQUEST).read_text(encoding='utf-8'))=={**EXPECTED,'prepared_sha':parent})
if __name__=='__main__':
    try: admit()
    except Exception:
        print('PERSONAL_NATIVE_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('PERSONAL_NATIVE_ADMISSION=PASS',flush=True)
