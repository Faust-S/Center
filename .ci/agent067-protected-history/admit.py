import json,os,re,subprocess
from pathlib import Path
WORKFLOW="agent067-protected-history"
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED=json.loads("{\"core\":\"d34b0866ebdb9f033d0879576902b1dff6ae9a00\",\"coreTree\":\"3ce2e8fbb878de63c78b7530a443a0d0e3f82dbb\",\"agent\":\"ac8cbe9d45900991c574ddd63014ff77545276fc\",\"agentTree\":\"5798a5c592439082bd55ef3d5d8c4b6093537eac\",\"t3\":\"c80df61ca0970b638898e099d45bc74c469d984e\",\"t3Tree\":\"1e70e1301f9583dbd184d31f340843d9dc73228d\",\"t2\":\"0ef367272ce58d9f72d1126ed291590a0a3e45e2\",\"t2Tree\":\"2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10\",\"scope\":\"W08_33_PROTECTED_AGENT_FULL_ORIGINAL_EXCHANGE_AND_WINDOWS_INSTALL_QUALIFICATION\",\"product_accepted\":false}")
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
        print('EXACT_WRITER_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('EXACT_WRITER_ADMISSION=PASS',flush=True)
