"""Joined qualification-only original components. No installed application or production grants."""
import base64,hashlib,os,re,shutil,sys,tempfile
from pathlib import Path
from admit import admit,EXPECTED as P
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status

def checkout(q,folder,repo,pin,tree,auth=None):
    folder.mkdir()
    for args,env in (
        (['git','init','-q'],None),
        (['git','config','--local','core.longpaths','true'],None),
        (['git','config','--local','core.autocrlf','false'],None),
        (['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/'+repo+'.git',pin],auth),
        (['git','checkout','--detach','-q',pin],None)):
        if q.run('CHECKOUT_'+repo,args,cwd=folder,env=env,timeout=480,report=False)[0]:
            status('EXACT_'+repo.upper()+'_SOURCE','FAIL');return False
    for rev,expected in (('HEAD',pin),('HEAD^{tree}',tree)):
        code,out=q.run('CHECKOUT_ID_'+repo,['git','rev-parse',rev],cwd=folder,report=False)
        if code or out.strip()!=expected:
            status('EXACT_'+repo.upper()+'_SOURCE','FAIL');return False
    status('EXACT_'+repo.upper()+'_SOURCE','PASS');return True

def run(q,token):
    if not token:return False
    if q.run('CHECKOUT_NEWLINES',['git','config','--global','core.autocrlf','false'],cwd=q.root,report=False)[0]:return False
    if q.run('CHECKOUT_LONG_PATHS',['git','config','--global','core.longpaths','true'],cwd=q.root,report=False)[0]:return False
    core=q.root/'knowledge';t2=q.root/'t2'
    auth=dict(q.env)
    auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
      'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
    if not q.checkout(token,P['agent'],P['agentTree']):return False
    for name,expected in (
        ('runtime/session_runtime.py','3eb36518243829c3169d3dae630dbcb7442ee925'),
        ('runtime/t3_personal_workflow_composer.py','1b4cdacbae6195973c22e71635b2047c7dc07183'),
        ('runtime/t3_original_personal_workflow_port.mjs','6280043ba209bb0b18b529574623d77971548765')):
        code,value=q.run('ORIGINAL_NATIVE_COMPONENT',['git','rev-parse','HEAD:'+name],cwd=q.src,report=False)
        if code or value.strip()!=expected:return False
    status('THREE_ORIGINAL_AGENT_COMPONENT_IDENTITIES','3/3')
    if not checkout(q,core,'knowledge',P['core'],P['coreTree']):return False
    if not checkout(q,t2,'T2',P['t2'],P['t2Tree'],auth):return False
    del auth,token
    overlay=q.root/'overlay'
    if not checkout(q,overlay,'knowledge','29729fe5575a95b26709cbef7c1d33e4bb85c39e','8a4378c8808bca60750f8eca7055e8b7e071b712'):return False
    core=core/'packages/t3-core'
    source=t2/'t2/current/final-successor';cs=source/'canonical-source/scripts'
    target=q.root/'kernel';target.mkdir()
    def do(label,args,cwd=q.root,timeout=600):
        code,data=q.run(label,args,cwd=cwd,timeout=timeout,report=False)
        status(label,'PASS' if code==0 else 'FAIL')
        if code:
            q.diagnostics(label,data)
            for reason in ('DISPOSABLE_RUNNER','BASE_DIGEST','BASE_FILES','FILE','CHANGE_SCOPE','PINNED_REBUILD_MISMATCH','OUTPUT_EXISTS','ROUNDTRIP','FAILED'):
                marker='PROTECTED_K036_ARCHIVE_'+reason
                if re.search(r'(?m)^'+marker+r'\r?$',data):status(label+'_REASON',marker)
        return code==0
    if not all(do(label,['node',*args]) for label,args in (
        ('K035_MATERIALIZE',[cs/'materialize-k035-atomic-graph-successor.mjs',source/'canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json',t2,target/'k035']),
        ('K036_MATERIALIZE',[cs/'materialize-k036-atomic-graph-qualified.mjs',target/'k035',target/'k036']),
        ('K036_TIMESTAMP',[cs/'create-k036-import-time-candidate.mjs',target/'k036',target/'timestamp']),
        ('K036_HISTORY',[cs/'create-k036-same-store-history-candidate.mjs',target/'timestamp',target/'db8']),
        ('K036_PROTECTED',[source/'kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs',target/'db8',target/'protected']))):return False
    if not do('NATIVE_PYTHON_DEPENDENCIES',[sys.executable,'-m','pip','install','--disable-pip-version-check','-r',q.src/'requirements.txt'],cwd=q.src,timeout=300):return False
    if not do('JOINED_NATIVE_SCRIPT_PARSE',['node','--check',q.src/'qualification/agent067/joined-native-method-recovery.mjs'],cwd=q.src):return False
    if not do('JOINED_PYTHON_SCRIPT_PARSE',[sys.executable,'-B','-c','import ast,sys,pathlib;ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))',q.src/'qualification/agent067/native-method-journal.py'],cwd=q.src):return False
    npm=shutil.which('npm.cmd')
    if npm is None:return False
    npm_cli=Path(npm).parent/'node_modules/npm/bin/npm-cli.js'
    if not npm_cli.is_file():return False
    helper=overlay/'tools/ci/t3-041-original-k036-build.mjs'
    if not do('ORIGINAL_SECURITY_OVERLAY',['node',helper,'prepare',target/'protected',core/'qualified-runtime-source/k036-security-20261204']):return False
    if not do('ORIGINAL_KERNEL_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--include=dev','--no-audit','--no-fund'],cwd=target/'protected'):return False
    if not do('ORIGINAL_KERNEL_BUILD',['node','scripts/build.mjs'],cwd=target/'protected'):return False
    if not do('ORIGINAL_DEPENDENCY_VERIFY',['node',helper,'verify',target/'protected']):return False
    import json
    dist=target/'protected/dist'
    identity=json.loads((core/'scripts/protected-k036-combined-security-candidate-identity.json').read_text(encoding='utf-8'))
    assert identity['artifactId']=='iwxa-kernel-k036-protected-history-20261204-candidate.3'
    assert identity['archiveSha256']=='fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e'
    assert identity['releaseAccepted'] is False and identity['productionActivation'] is False and len(identity['files'])==4
    for f in identity['files']:
        path=dist/f['path']
        assert path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==f['sha256']
    assert hashlib.sha256((dist/'_iwxa/runtime/0.3.6/runtime.js').read_bytes()).hexdigest()=='0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e'
    status('EXACT_PROTECTED_KERNEL_WINDOWS','PASS')
    # Public test-only dependencies required by the original signed owner.
    if not do('T3_CORE_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=core):return False
    harness=q.root/'harness';harness.mkdir()
    for name in ('NativeRecovery.csproj','Program.cs','outer.html','browser.mjs','recover.mjs'):
        shutil.copyfile(Path(__file__).resolve().parent/name,harness/name)
    if not do('NATIVE_RECOVERY_WINDOW_BUILD',['dotnet','build',harness/'NativeRecovery.csproj','-c','Release','--nologo'],cwd=harness):return False
    exe=harness/'bin/Release/net8.0-windows/NativeRecovery.exe'
    assert exe.is_file()
    evidence=q.root/'native-method-evidence.json'
    digest=None
    import json
    for mode,checks,writes in (('checkpoint',20,4),('resume',22,2),('verify',13,0)):
        code,data=q.run('JOINED_'+mode.upper(),['node',harness/'recover.mjs',core,dist,exe,q.root,mode,q.src,sys.executable],cwd=harness,timeout=660,report=False)
        required=(f'JOINED_PHASE_COMPLETE={mode}',f'JOINED_CHECKS={checks}',f'JOINED_GRAPH_COMMITS={writes}',
                  'JOINED_JOURNAL_CHILD_EXIT=PASS','JOINED_BROWSER_EXIT=PASS')
        for marker in required:
            if re.search(r'(?m)^'+re.escape(marker)+r'\r?$',data):
                key,value=marker.split('=',1);status(mode.upper()+'_'+key,value)
        signed=re.findall(r'(?m)^JOINED_SIGNED_PROOFS=([1-9][0-9]{0,7})\r?$',data)
        if len(signed)==1:status(mode.upper()+'_SIGNED_PROOFS',signed[0])
        if code or len(signed)!=1 or not all(re.search(r'(?m)^'+re.escape(m)+r'\r?$',data) for m in required):
            for marker in ('QA_JOURNAL_START_FAILED','QA_JOURNAL_READY_TIMEOUT','QA_JOURNAL_EXIT_TIMEOUT','QA_BROWSER_READY_TIMEOUT',
                'QA_RPC_TIMEOUT','QA_BROWSER_EXIT_TIMEOUT','QA_WINDOW_EXIT_TIMEOUT','QA_CONNECTION_IDENTITY','ERR_ASSERTION',
                'T3_METHOD_ROUTE_CONTEXT_CHANGED','T3_AGENT_PERSONAL_WORKFLOW_CORE_UNAVAILABLE','T3_PROTECTED_OWNER_PRECONDITION_DENIED'):
                if re.search(r'(?m)^JOINED_REASON='+marker+r'\r?$',data):status('JOINED_REASON',marker)
            q.diagnostics('JOINED_'+mode.upper(),data)
            return False
        if mode=='checkpoint':
            assert evidence.is_file() and not evidence.is_symlink() and evidence.stat().st_size<2048
            proof=json.loads(evidence.read_text(encoding='utf-8'))
            assert set(proof)=={'journalDigest','requestSha256','attemptDigest','firstBindingEpoch','initialDraftSha256','targetDraftSha256'}
            assert all(re.fullmatch('[a-f0-9]{64}',x) for x in proof.values())
            digest=hashlib.sha256(evidence.read_bytes()).digest()
            status('NO_REQUEST_SIDECAR','PASS')
        else:
            assert hashlib.sha256(evidence.read_bytes()).digest()==digest
        status(mode.upper()+'_COORDINATOR_EXIT','PASS')
    status('JOINED_REAL_NATIVE_JOURNAL_AND_PROTECTED_OWNER','PASS')
    status('REAL_WEBVIEW2_ORIGINAL_KERNEL','PASS')
    return True

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-joined-',dir=os.environ['RUNNER_TEMP']))
        good=run(Qualification(root),token)
    except Exception as error:
        if type(error).__name__ in ('AssertionError','ValueError','KeyError','OSError','TypeError'):status('PHYSICAL_INTERNAL_REASON',type(error).__name__)
        status('PHYSICAL_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('INSTALLED_CORE_PROCESS_RESTART','NOT_RUN')
    status('INSTALLED_GUI_METHOD_ROUTE','NOT_RUN')
    status('PRODUCTION_WRITE_ACTIVATED','false')
    status('PRODUCT_ACCEPTED','false')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
