"""Physical WebView2 qualification only. No Agent build or production grants."""
import base64,hashlib,os,re,shutil,sys,tempfile,zipfile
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
    if not checkout(q,core,'knowledge',P['core'],P['coreTree']):return False
    if not checkout(q,t2,'T2',P['t2'],P['t2Tree'],auth):return False
    del auth,token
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
    npm=shutil.which('npm.cmd')
    if npm is None:return False
    npm_cli=Path(npm).parent/'node_modules/npm/bin/npm-cli.js'
    if not npm_cli.is_file():return False
    if not do('ORIGINAL_KERNEL_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=target/'protected'):return False
    if not do('ORIGINAL_KERNEL_BUILD',['node','scripts/build.mjs'],cwd=target/'protected'):return False
    staged=q.root/'candidate-archive'
    if not do('ORIGINAL_KERNEL_ARCHIVE',[sys.executable,core/'scripts/prepare-protected-k036-candidate.py','--rebuild',
        core/'qualified-runtime/iwxa-kernel-k036-same-store-history-20261019-qualified.1.zip',
        target/'protected/dist',staged]):return False
    archive=staged/'iwxa-kernel-k036-protected-history-20261129-candidate.1.zip'
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=='97e59135e6cc692107ef3082c89ef23c79b48b454f3885f7a3d7014f81ac38e3'
    dist=q.root/'qualified-kernel';dist.mkdir()
    with zipfile.ZipFile(archive) as z:z.extractall(dist)
    status('EXACT_PROTECTED_KERNEL_WINDOWS','PASS')
    # Public test-only dependencies required by the original signed owner.
    if not do('T3_CORE_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=core):return False
    harness=q.root/'harness';harness.mkdir()
    for name in ('NativeRecovery.csproj','Program.cs','outer.html','browser.mjs','recover.mjs'):
        shutil.copyfile(Path(__file__).resolve().parent/name,harness/name)
    if not do('NATIVE_RECOVERY_WINDOW_BUILD',['dotnet','build',harness/'NativeRecovery.csproj','-c','Release','--nologo'],cwd=harness):return False
    exe=harness/'bin/Release/net8.0-windows/NativeRecovery.exe'
    assert exe.is_file()
    def phase(mode,fields,required):
        code,data=q.run('PHYSICAL_'+mode.upper(),['node',harness/'recover.mjs',core,dist,exe,q.root,mode],cwd=harness,timeout=660,report=False)
        for key in fields+('PHYSICAL_COMPLETED_CHECKS',):
            values=re.findall(r'(?m)^'+key+r'=([0-9]{1,8})\r?$',data)
            if len(values)==1:status(key,values[0])
        for key,allowed in (
            ('PHYSICAL_MODE',('checkpoint','resume')),
            ('PHYSICAL_PHASE',('SERVER','WEBVIEW2_LAUNCH','WEBVIEW2_CLOSE','SIGNED_OWNER_RECOVERY','SIGNED_OWNER_REOPEN')),
            ('PHYSICAL_REASON',('QA_RPC_TIMEOUT','QA_BROWSER_READY_TIMEOUT','QA_BROWSER_EXIT_TIMEOUT','QA_WINDOW_EXIT_TIMEOUT','QA_BROWSER_OPERATION_FAILED','PERMISSION_DENIED','CONFLICT','ERR_ASSERTION','T3_PROTECTED_OWNER_PRECONDITION_DENIED','PROJECT_PROCESS_SOURCE_HEAD_MISMATCH','T3_KERNEL_REVISION_RECEIPT_MISMATCH')),
            ('CHECKPOINT_COMPLETE',('PASS',)),('FRESH_COORDINATOR_RECOVERY',('PASS',)),
            ('ACTUAL_NATIVE_INDEXEDDB',('PASS',)),('PHYSICAL_SAVED_METHOD_RECOVERY',('FAIL',))):
            for value in allowed:
                if re.search(r'(?m)^'+key+'='+re.escape(value)+r'\r?$',data):status(key,value)
        good=code==0 and all(re.search(r'(?m)^'+marker+r'\r?$',data) for marker in required)
        if not good:q.diagnostics('PHYSICAL_'+mode.upper(),data)
        return good
    if not phase('checkpoint',('CHECKPOINT_SIGNED_CHECKS','CHECKPOINT_SIGNED_PROOFS','CHECKPOINT_GRAPH_DISPATCHES','CHECKPOINT_BROWSER_EXITS'),
        ('CHECKPOINT_COMPLETE=PASS','CHECKPOINT_SIGNED_CHECKS=15','CHECKPOINT_GRAPH_DISPATCHES=5','CHECKPOINT_BROWSER_EXITS=2')):return False
    # q.run has waited for the first Node process to exit, and the first
    # process only succeeds after both original WebView2 processes exited.
    checkpoint=q.root/'retained-request.json'
    assert checkpoint.is_file() and not checkpoint.is_symlink() and checkpoint.stat().st_size<100000
    import json
    saved=json.loads(checkpoint.read_text(encoding='utf-8'))
    assert set(saved)=={'request','attemptDigest'}
    del saved
    digest=hashlib.sha256(checkpoint.read_bytes()).digest()
    status('CHECKPOINT_COORDINATOR_EXIT','PASS')
    if not phase('resume',('RESUME_SIGNED_CHECKS','RESUME_SIGNED_PROOFS','RESUME_GRAPH_DISPATCHES','RESUME_BROWSER_EXITS'),
        ('FRESH_COORDINATOR_RECOVERY=PASS','ACTUAL_NATIVE_INDEXEDDB=PASS','RESUME_SIGNED_CHECKS=12','RESUME_GRAPH_DISPATCHES=2','RESUME_BROWSER_EXITS=1')):return False
    assert hashlib.sha256(checkpoint.read_bytes()).digest()==digest
    status('RETAINED_EXACT_REQUEST_UNCHANGED','PASS')
    status('RESUME_COORDINATOR_EXIT','PASS')
    status('EXACT_INDEPENDENT_COORDINATOR_RECOVERY','PASS')
    return True

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-physical-',dir=os.environ['RUNNER_TEMP']))
        good=run(Qualification(root),token)
    except Exception as error:
        if type(error).__name__ in ('AssertionError','ValueError','KeyError','OSError','TypeError'):status('PHYSICAL_INTERNAL_REASON',type(error).__name__)
        status('PHYSICAL_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('INSTALLED_CORE_PROCESS_RESTART','NOT_RUN')
    status('PRODUCTION_WRITE_ACTIVATED','false')
    status('PRODUCT_ACCEPTED','false')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
