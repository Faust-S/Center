"""Exact native owner qualification. No private source or raw diagnostics leave the runner."""
import base64,os,re,sys,tempfile
from pathlib import Path
from admit import admit,EXPECTED
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status
def main():
    admit()
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-personal-native-')).resolve()
    q=Qualification(root)
    ok=False
    def checkout(folder,repo,pin,tree,auth=None):
        label='PUBLIC_CORE' if repo=='knowledge' else 'PRIVATE_NATIVE'
        remote='https://github.com/Faust-S/'+repo+'.git'
        def command(stage,args,env=None):
            code,data=q.run(label+'_'+stage,args,cwd=folder,env=env,timeout=300,report=False)
            status(label+'_'+stage,'PASS' if code==0 else 'FAIL')
            if code:
                # Fixed diagnostic categories only. Never emit Git output,
                # URLs containing credentials, token values or source text.
                lower=data.lower()
                for marker,category in (
                    ('repository not found','REPOSITORY_NOT_FOUND'),
                    ('authentication failed','AUTHENTICATION_FAILED'),
                    ('could not read username','CREDENTIAL_UNAVAILABLE'),
                    ('requested url returned error: 403','HTTP_403'),
                    ('requested url returned error: 401','HTTP_401'),
                    ('not our ref','COMMIT_NOT_REACHABLE'),
                    ('couldn\'t find remote ref','REF_NOT_FOUND'),
                    ('could not resolve host','DNS_FAILED'),
                    ('failed to connect','CONNECTION_FAILED'),
                    ('early eof','TRANSFER_INTERRUPTED'),
                    ('index-pack failed','INDEX_PACK_FAILED'),
                    ('filename too long','WINDOWS_PATH_TOO_LONG'),
                    ('invalid path','WINDOWS_PATH_INVALID')):
                    if marker in lower:status(label+'_'+stage+'_DIAGNOSTIC',category)
                status(label+'_'+stage+'_EXIT_CODE',code)
            return code,data
        if command('INIT',['git','init','-q'])[0]:return False
        # Windows checkout may include long historical paths. Set only
        # local Git config; no change to machine or repository permissions.
        if command('PATHS',['git','config','--local','core.longpaths','true'])[0]:return False
        if command('REMOTE',['git','ls-remote','--exit-code',remote,'HEAD'],auth)[0]:return False
        if command('FETCH',['git','fetch','--no-tags','--depth','1',remote,pin],auth)[0]:return False
        if command('CHECKOUT',['git','checkout','--detach','-q',pin])[0]:return False
        head=command('HEAD',['git','rev-parse','HEAD'])
        actual=command('TREE',['git','rev-parse','HEAD^{tree}'])
        head_ok=head[0]==0 and head[1].strip()==pin
        tree_ok=actual[0]==0 and actual[1].strip()==tree
        status(label+'_PIN_MATCH','PASS' if head_ok else 'FAIL')
        status(label+'_TREE_MATCH','PASS' if tree_ok else 'FAIL')
        return head_ok and tree_ok
    try:
        # Public One Core is independently fetched and verified without
        # a private token, even if the Windows native owner is unavailable.
        core=root/'knowledge';core.mkdir()
        public=checkout(core,'knowledge',EXPECTED['core'],EXPECTED['coreTree'])
        status('PUBLIC_T3_EXACT_READ','PASS' if public else 'FAIL')
        if not token:
            status('PRIVATE_READ','TOKEN_UNAVAILABLE');return False
        auth=dict(q.env)
        auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
         'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
        private=checkout(q.src,'T3',EXPECTED['t3'],EXPECTED['t3Tree'],auth)
        del auth,token
        status('PRIVATE_T3_EXACT_READ','PASS' if private else 'FAIL')
        if not private or not public:return False
        q.env['IWXA_T3_ONE_CORE_ROOT']=str(core/'packages'/'t3-core')
        suites=[
          ('PERSONAL_OWNER','tests/t3-original-personal-workspace-owner.test.mjs'),
          ('PERSONAL_HOST','tests/t3-native-personal-workflow-mount.test.mjs'),
          ('CORPORATE_HISTORY','tests/t3-signed-workspace-history-owner.test.mjs'),
          ('CORPORATE_EXCHANGE','tests/t3-signed-workspace-exchange-owner.test.mjs'),
          ('CORPORATE_INTEROP','tests/control-admin-interop.test.mjs'),
          ('MULTI_ORGANIZATION','tests/multi-organization-control.test.mjs')]
        ok=True
        for label,file in suites:
            code,data=q.run(label,['node','--test','--test-reporter=tap',file],timeout=600,report=False)
            counts={k:int(v) for k,v in re.findall(r'(?m)^# (pass|fail|skipped) ([0-9]+)$',data)}
            good=code==0 and counts.get('pass',0)>0 and counts.get('fail')==0 and (label not in ('PERSONAL_OWNER','PERSONAL_HOST') or counts.get('skipped')==0)
            for k in ('pass','fail','skipped'):status(label+'_'+k.upper(),counts.get(k,-1))
            status(label,'PASS' if good else 'FAIL')
            if not good:
                for number in re.findall(r'(?m)^not ok ([0-9]+) ',data):status(label+'_FAILED_ORDINAL',number)
                for fixed in ('ERR_ASSERTION','ERR_MODULE_NOT_FOUND','ERR_INVALID_ARG_TYPE','IWXA_STORE_RECOVERY_REQUIRED','IWXA_STORE_ANCHOR_MISSING','IWXA_STORE_ANCHOR_INVALID','PERSON_RECIPIENT_WINDOWS_REQUIRED','DPAPI_UNLOCK_OR_BINDING_FAILED','T3_PERSONAL_OWNER_TRUST_CHANGED','T3_PERSONAL_OWNER_STATUS_SCOPE_CHANGED','T3_PERSONAL_OWNER_GRANT_SCOPE_CHANGED','T3_PERSONAL_WORKSPACE_PROFILE_INVALID','T3_PERSONAL_OWNER_PROOF_TIME_DENIED','T3_PERSONAL_OWNER_PROOF_SCOPE_DENIED','T3_METHOD_ROUTE_OWNER_UNAVAILABLE','MALFORMED_INPUT','INVALID_IDENTIFIER','INVALID_PUBLIC_KEY','INVALID_ASSURANCE_LIMIT','INVALID_TTL','INVALID_GRANT','GRANT_LIMIT_EXCEEDED','UNSUPPORTED_PROFILE','RIGHT_CLASS_MISMATCH','IWXA_IMPORT_SAME_REVISION_DIVERGENCE','IWXA_ADMIN_REALM_REQUIRED'):
                    if re.search(r'(?<![A-Za-z0-9_])'+fixed+r'(?![A-Za-z0-9_])',data):status(label+'_DIAGNOSTIC',fixed)
            ok=ok and good
        status('NATIVE_PERSONAL_QUALIFICATION','PASS' if ok else 'FAIL')
        return ok
    finally:
        status('PRIVATE_CLEANUP','PASS' if cleanup_private(root) else 'FAIL')
if __name__=='__main__':
    try: result=main()
    except Exception:
        status('NATIVE_PERSONAL_QUALIFICATION','FAIL_INTERNAL');result=False
    raise SystemExit(0 if result else 1)
