import json,os,re,subprocess
from pathlib import Path
WORKFLOW="agent067-personal-native"
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED=json.loads("{\"agent\":\"d7454462aae0ea54c6efc2a06a3d20ce46484e4c\",\"agentTree\":\"5e836b37aaa1760993ef02de1791c3fb2077d2f9\",\"t3\":\"f2631f562b44fd2871a8e192ef803e2338ea253b\",\"t3Tree\":\"05079746072131260ed84f2b1933c5337d670bc9\",\"core\":\"fa7fb0990ada924e6c6be85fc3ad58bcb5a0dceb\",\"coreTree\":\"ec05e69affd2a884b6edbd65b648df60e210abef\",\"scope\":\"W08_30_EXACT_METHOD_EDITOR_ABANDONMENT_QUALIFICATION\",\"product_accepted\":false}")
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
