import json,os,re,subprocess
from pathlib import Path
WORKFLOW="agent067-personal-native"
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED=json.loads("{\"agent\":\"688479390d0139c9c4eeaf278dd3caab1cfbdadf\",\"agentTree\":\"8f2338a5a1164afb3fd3e3dc114d415bf68aa8c0\",\"t3\":\"f2631f562b44fd2871a8e192ef803e2338ea253b\",\"t3Tree\":\"05079746072131260ed84f2b1933c5337d670bc9\",\"core\":\"70b17618303ab1d35c920f45fcdfa3d6c2df6139\",\"coreTree\":\"1e9bbfa01f36d2bc412a0440e0e2ea3e6d988432\",\"scope\":\"W08_23_EXACT_AGENT_T3_INSTALL_SOURCE_CLOSURE\",\"product_accepted\":false}")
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
