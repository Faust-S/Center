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
        label={'knowledge':'PUBLIC_CORE','T3':'PRIVATE_NATIVE','iwxa-personal-agent':'PRIVATE_AGENT'}[repo]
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
        agent=root/'agent';agent.mkdir()
        product=checkout(agent,'iwxa-personal-agent',EXPECTED['agent'],EXPECTED['agentTree'],auth)
        del auth,token
        status('PRIVATE_T3_EXACT_READ','PASS' if private else 'FAIL')
        status('PRIVATE_AGENT_EXACT_READ','PASS' if product else 'FAIL')
        if not private or not public or not product:return False
        # Execute the original private Agent packaging code against the exact
        # Git trees; stage only inside runner temp. No source output/artifacts.
        script=r"""
import json,sys,shutil
from pathlib import Path
from tools import t3_one_core_payload as owner
from tools.t3_kernel_candidate import PROTECTED_HISTORY_CANDIDATE_ID
core,native,stage=map(Path,sys.argv[1:])
lock=json.loads(Path('config/public-module-sources.json').read_text(encoding='utf-8'))
entry=next(row for row in lock['modules'] if row['id']=='t3')
rows=owner._prepared_public_core_sources(core,entry)
native_rows=owner.prepared_original_native_employee_owner_payload(native,qualification_kernel_candidate=PROTECTED_HISTORY_CANDIDATE_ID)
assert owner._WORKFLOW_NATIVE_ENTRIES.issubset(dict(rows))
assert owner._PERSONAL_NATIVE_OWNER_REQUIRED.issubset(dict(native_rows))
for prefix,files in [('t3-one-core/',rows),('',native_rows)]:
    for rel,source in files:
        dest=stage/(prefix+rel)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,dest)
        assert dest.read_bytes()==source.read_bytes()
print('PUBLIC_STAGED_FILES='+str(len(rows)))
print('NATIVE_STAGED_FILES='+str(len(native_rows)))
"""
        stage=root/'stage'
        code,data=q.run('STAGE_EXACT',['python','-c',script,str(core/'packages'/'t3-core'),str(q.src),str(stage)],cwd=agent,timeout=180,report=False)
        for name,count in re.findall(r'(?m)^(PUBLIC_STAGED_FILES|NATIVE_STAGED_FILES)=([0-9]+)$',data):status(name,count)
        status('EXACT_INSTALLED_SOURCE_CLOSURE','PASS' if code==0 else 'FAIL')
        if code:
            for fixed in ('public_original_core_pin_mismatch','public_original_workflow_module_missing_or_changed','public_original_workflow_entrypoints_missing','public_original_core_source_modified','public_original_t3_release_or_workflow_paths_changed','original_employee_owner_pin_changed','original_employee_owner_subtree_changed','original_employee_owner_source_dirty','original_employee_owner_imports_incomplete','original_employee_owner_payload_too_large','public_original_core_payload_too_large'):
                if fixed in data:status('STAGE_DIAGNOSTIC',fixed.upper())
        # Existing package regression and dependency imports, not an EXE or
        # production authority activation.
        code2,data2=q.run('PACKAGE_UNIT',['python','-m','unittest','discover','-s','tests','-p','test_agent06_t3_setup_payload.py'],cwd=agent,timeout=180,report=False)
        for n in re.findall(r'(?m)^Ran ([0-9]+) tests? in ',data2):status('PACKAGE_UNIT_TESTS',n)
        status('PACKAGE_UNIT','PASS' if code2==0 else 'FAIL')
        if code2:
            for n in ('AssertionError','ImportError','ModuleNotFoundError','SyntaxError','TypeError','ValueError','CalledProcessError','InstalledT3PayloadError'):
                if n in data2:status('PACKAGE_UNIT_DIAGNOSTIC',n)
        code3=-1
        if code==0:
            node=r"""
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const stage=process.argv[1];
const required=[
 ['t3-one-core/src/t3/workspace-method-stage-reader.mjs','mountTrustedNativePersonalWorkflow'],
 ['t3-one-core/src/t3/workspace-method-stage-reader.mjs','readInstalledProtectedProjectProcessActivation'],
 ['t3-one-core/src/t3/access/original-personal-workspace-access.mjs','createOriginalPersonalWorkspaceAccess'],
 ['t3-one-core/src/t3/workspace-method-route-port.mjs','deferWorkspaceMethodRoutePort'],
 ['t3-original-owner/interop/native-employee-d3.mjs','openOriginalWindowsPersonalWorkspace'],
 ['t3-original-owner/interop/server.mjs','startInteropServer'],
];
for(const [file,key] of required){
 const module=await import(pathToFileURL(join(stage,file)).href);
 if(typeof module[key]!=='function')throw Error('REQUIRED_EXPORT_MISSING');
}
"""
            code3,out=q.run('STAGED_IMPORTS',['node','--input-type=module','-e',node,str(stage)],timeout=120,report=False)
            if code3:
                for fixed in ('ERR_MODULE_NOT_FOUND','REQUIRED_EXPORT_MISSING','SyntaxError','TypeError'):
                    if fixed in out:status('STAGED_IMPORT_DIAGNOSTIC',fixed)
        status('STAGED_NATIVE_IMPORTS','PASS' if code3==0 else 'FAIL')
        # Real existing SessionRuntime journal, independent reopened owner and
        # original native callback transport; private diagnostics stay local.
        dependency_code,dependency_data=q.run('EDITOR_TEST_DEPENDENCIES',
            ['python','-m','pip','install','--disable-pip-version-check','-r','requirements-ci.txt'],
            cwd=agent,timeout=360,report=False)
        status('EDITOR_TEST_DEPENDENCIES','PASS' if dependency_code==0 else 'FAIL')
        python_code=-1
        if dependency_code==0:
            python_code,python_data=q.run('EDITOR_PYTHON',
                ['python','-m','pytest','-q','tests/test_original_personal_workflow_composer.py',
                 'tests/test_original_personal_workflow_task_owner.py',
                 'tests/test_session_runtime_state_transaction.py',
                 'tests/test_workspace_composer_integration.py',
                 'tests/test_agent06_t3_installed_kernel_origin.py'],
                cwd=agent,timeout=300,report=False)
            for count,outcome in re.findall(r'([0-9]+) (passed|failed|skipped|errors?)',python_data):
                status('EDITOR_PYTHON_'+outcome.upper(),count)
            if python_code:
                for diagnostic in ('method_attempt_storage_invalid','method_attempt_pending','method_attempt_changed',
                    'method_attempt_invalid','method_attempt_identity_invalid','method_attempt_readback_failed',
                    'session_state_recovery_failed','AssertionError','ImportError','ModuleNotFoundError','SyntaxError',
                    'TypeError','ValueError','PermissionError'):
                    if diagnostic in python_data:status('EDITOR_PYTHON_DIAGNOSTIC',diagnostic.upper())
        status('EDITOR_SESSION_RUNTIME','PASS' if python_code==0 else 'FAIL')
        node_code,node_data=q.run('EDITOR_NATIVE_ROUTE',
            ['node','--test','tests/test_agent067_native_method_recovery.test.mjs'],
            cwd=agent,timeout=120,report=False)
        for metric,count in re.findall(r'(?m)^# (tests|pass|fail|skipped) ([0-9]+)$',node_data):
            status('EDITOR_NATIVE_'+metric.upper(),count)
        if node_code:
            for diagnostic in ('T3_METHOD_ATTEMPT_READBACK_INVALID','T3_METHOD_ATTEMPT_NOT_CONFIRMED',
                'T3_METHOD_ROUTE_CONTEXT_CHANGED','ERR_ASSERTION','SyntaxError','TypeError'):
                if diagnostic in node_data:status('EDITOR_NATIVE_DIAGNOSTIC',diagnostic)
        status('EDITOR_NATIVE_CALLBACK','PASS' if node_code==0 else 'FAIL')
        # Test the original private Host wiring using its own regression.
        # The positive wiring spy is not an accepted production receipt.
        host_code,host_data=q.run('ORIGINAL_PERSONAL_HOST',
            ['node','--test','tests/t3-native-personal-workflow-mount.test.mjs',
             'tests/t3-original-personal-workspace-owner.test.mjs'],
            cwd=q.src,timeout=180,report=False)
        for metric,count in re.findall(r'(?m)^# (tests|pass|fail|skipped) ([0-9]+)$',host_data):
            status('ORIGINAL_PERSONAL_HOST_'+metric.upper(),count)
        if host_code:
            for diagnostic in ('ERR_ASSERTION','SyntaxError','TypeError','ERR_MODULE_NOT_FOUND',
                'T3_PROTECTED_PERSONAL_HOST_COMPOSITION_REQUIRED'):
                if diagnostic in host_data:status('ORIGINAL_PERSONAL_HOST_DIAGNOSTIC',diagnostic)
        status('ORIGINAL_PERSONAL_HOST','PASS' if host_code==0 else 'FAIL')
        # Parse the actual existing Windows Setup script, including its
        # new protected-release option. No private AST/source is logged.
        ps=r"""
$tokens=$null
$errors=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile(
 (Join-Path (Get-Location) 'tools/build_setup_core_windows_candidate.ps1'),
 [ref]$tokens,[ref]$errors)
if($errors.Count -ne 0){exit 1}
"""
        ps_code,_=q.run('SETUP_POWERSHELL_PARSE',
            ['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],
            cwd=agent,timeout=120,report=False)
        status('SETUP_POWERSHELL_PARSE','PASS' if ps_code==0 else 'FAIL')
        ok=code==code2==code3==dependency_code==python_code==node_code==host_code==ps_code==0
        status('NATIVE_PERSONAL_QUALIFICATION','PASS' if ok else 'FAIL')
        return ok
    finally:
        status('PRIVATE_CLEANUP','PASS' if cleanup_private(root) else 'FAIL')
if __name__=='__main__':
    try: result=main()
    except Exception:
        status('NATIVE_PERSONAL_QUALIFICATION','FAIL_INTERNAL');result=False
    raise SystemExit(0 if result else 1)
