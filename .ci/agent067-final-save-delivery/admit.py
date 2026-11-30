import json,os,re,subprocess
from pathlib import Path
WORKFLOW="agent067-final-save-delivery"
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
EXPECTED=json.loads("{\"core\":\"ae994e81b724740a384b86fbd0b523e9396b985a\",\"coreTree\":\"763e5ecc7918be7a3f20550417706740ccc0512a\",\"agent\":\"ee80d94ae95ea296b795fc2ce2fbef8f6e229692\",\"agentTree\":\"8f89a8031f94a1a8f9b58c07618b7e837a3eaa1b\",\"t3\":\"c80df61ca0970b638898e099d45bc74c469d984e\",\"t3Tree\":\"1e70e1301f9583dbd184d31f340843d9dc73228d\",\"t2\":\"0ef367272ce58d9f72d1126ed291590a0a3e45e2\",\"t2Tree\":\"2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10\",\"activationReceiptSha256\":\"d6c2e829d42afa63b9cb346a77ce2a7bbd4d6b7b80ef5ee706b722cf4b697c4c\",\"activationGateSha256\":\"4c27b580e0d2adc24b738eb740521894803916572addb03530dd18d376e9484e\",\"scope\":\"W08_63_BOUND_INSTALLED_SAVE_CONFIRMATION_OWNER_DELIVERY\",\"product_accepted\":false}")
CANDIDATE_PIN=EXPECTED['agent']
CANDIDATE_TREE=EXPECTED['agentTree']
def require(ok):
    if not ok: raise ValueError('ADMISSION_DENIED')
def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref=os.environ['GITHUB_REF']; prefix='refs/heads/ci/once/agent067-protected-history/'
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
        print('EXACT_FINAL_SAVE_DELIVERY_ADMISSION=FAIL',flush=True);raise SystemExit(1)
    print('EXACT_OWNER_DELIVERY_ADMISSION=PASS',flush=True)
