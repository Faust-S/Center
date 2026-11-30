import json,os,re,subprocess
from pathlib import Path
WORKFLOW="agent067-personal-native"
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED=json.loads("{\"agent\":\"1961090d5baf8b96f8eb6d87a90920e02cc215e3\",\"agentTree\":\"8454f61c9f9912917d6de3781cbf907d9f936a30\",\"t3\":\"f2631f562b44fd2871a8e192ef803e2338ea253b\",\"t3Tree\":\"05079746072131260ed84f2b1933c5337d670bc9\",\"core\":\"2ad5cd3b9557a3a05c285748e380b2c9223d142f\",\"coreTree\":\"79c1e2c9998da6c7ee4f7a2090cb6311db910d9c\",\"scope\":\"W08_29_EXACT_DURABLE_METHOD_EDITOR_NATIVE_QUALIFICATION\",\"product_accepted\":false}")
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
