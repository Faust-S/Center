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
        for args,env in (
          (['git','init','-q'],None),
          (['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/'+repo+'.git',pin],auth),
          (['git','checkout','--detach','-q',pin],None)):
            if q.run('SOURCE_READ',args,cwd=folder,env=env,timeout=300,report=False)[0]:return False
        head=q.run('SOURCE_HEAD',['git','rev-parse','HEAD'],cwd=folder,report=False)
        actual=q.run('SOURCE_TREE',['git','rev-parse','HEAD^{tree}'],cwd=folder,report=False)
        return head[0]==actual[0]==0 and head[1].strip()==pin and actual[1].strip()==tree
    try:
        if not token:
            status('PRIVATE_READ','TOKEN_UNAVAILABLE');return False
        auth=dict(q.env)
        auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
         'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
        private=checkout(q.src,'T3',EXPECTED['t3'],EXPECTED['t3Tree'],auth)
        del auth,token
        status('PRIVATE_T3_EXACT_READ','PASS' if private else 'FAIL')
        if not private:return False
        core=root/'knowledge';core.mkdir()
        public=checkout(core,'knowledge',EXPECTED['core'],EXPECTED['coreTree'])
        status('PUBLIC_T3_EXACT_READ','PASS' if public else 'FAIL')
        if not public:return False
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
