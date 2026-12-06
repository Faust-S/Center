"""Addressed original Windows native owner qualification without Setup or GUI.
Only exact disposable private source; no artifacts, publication or activation.
"""
import base64,hashlib,json,os,re,shutil,sys,tempfile
from pathlib import Path
from admit import admit,EXPECTED as P
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def checkout(q,folder,repo,pin,tree,auth=None):
    folder.mkdir()
    for args,env in (
        (['git','init','-q'],None),
        (['git','config','--local','core.longpaths','true'],None),
        (['git','config','--local','core.autocrlf','false'],None),
        (['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/'+repo+'.git',pin],auth),
        (['git','checkout','--detach','-q',pin],None)):
        if q.run('CHECKOUT_'+repo,args,cwd=folder,env=env,timeout=480,report=False)[0]:
            status('EXACT_'+repo.upper()+'_SOURCE','FAIL')
            return False
    for rev,expected in (('HEAD',pin),('HEAD^{tree}',tree)):
        code,out=q.run('CHECKOUT_ID_'+repo,['git','rev-parse',rev],cwd=folder,report=False)
        if code or out.strip()!=expected:
            status('EXACT_'+repo.upper()+'_SOURCE','FAIL')
            return False
    status('EXACT_'+repo.upper()+'_SOURCE','PASS')
    return True

def run(q,token):
    if not token:return False
    # Disable checkout newline conversion only in this disposable runner.
    # The original deterministic Runtime build must match Linux bytes.
    if q.run('CHECKOUT_NEWLINES',['git','config','--global','core.autocrlf','false'],cwd=q.root,report=False)[0]:return False
    if q.run('CHECKOUT_LONG_PATHS',['git','config','--global','core.longpaths','true'],cwd=q.root,report=False)[0]:return False
    core=q.root/'knowledge';t2=q.root/'t2';native=q.root/'native';overlay=q.root/'overlay'
    auth=dict(q.env)
    auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
        'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
    if not q.checkout(token,P['agent'],P['agentTree']):return False
    if not checkout(q,core,'knowledge',P['core'],P['coreTree']):return False
    if not checkout(q,t2,'T2',P['t2'],P['t2Tree'],auth):return False
    if not checkout(q,native,'T3',P['t3'],P['t3Tree'],auth):return False
    del auth,token
    if not checkout(q,overlay,'knowledge',P['overlay'],P['overlayTree']):return False
    code,test_out=q.run('PERSONAL_WORKSPACE_UNIT',[sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_agent067_installed_personal_workspace.py'],cwd=q.src,timeout=120,report=False)
    import re
    counts=re.findall(r'(?m)^Ran ([0-9]+) tests? in ',test_out)
    test_ok=code==0 and len(counts)==1 and int(counts[0])>0
    status('PERSONAL_WORKSPACE_UNIT','PASS' if test_ok else 'FAIL')
    if test_ok:status('PERSONAL_WORKSPACE_UNIT_TESTS',int(counts[0]))
    else:return False
    code,test_out=q.run('KERNEL_SETUP_IDENTITY_REGRESSION',[sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_t3_kernel_candidate.py'],cwd=q.src,timeout=120,report=False)
    counts=re.findall(r'(?m)^Ran ([0-9]+) tests? in ',test_out)
    good=code==0 and len(counts)==1 and int(counts[0])>0
    status('KERNEL_SETUP_IDENTITY_REGRESSION','PASS' if good else 'FAIL')
    if not good:return False
    status('KERNEL_SETUP_IDENTITY_TESTS',int(counts[0]))
    py=q.venv('coreqa',['requirements-ci.txt'])
    if py is None:return False
    if not q.pytest('INSTALLED_ORIGIN_NODE_REGRESSION',py,[
        'tests/test_agent06_t3_installed_kernel_origin.py',
        'tests/test_browser_mcp_bundle.py',
        'tests/test_atlas_planning_tool.py'],timeout=300):return False
    core=core/'packages'/'t3-core'
    source=t2/'t2'/'current'/'final-successor'
    cs=source/'canonical-source'/'scripts'
    target=q.root/'kernel';target.mkdir()
    def do(label,args,cwd=q.root,timeout=600):
        code,data=q.run(label,args,cwd=cwd,timeout=timeout,report=False)
        status(label,'PASS' if code==0 else 'FAIL')
        if code:
            q.diagnostics(label,data)
            for marker in ('PROTECTED_K036_ARCHIVE_PINNED_REBUILD_MISMATCH','PROTECTED_K036_ARCHIVE_CHANGE_SCOPE','PROTECTED_K036_ARCHIVE_DISPOSABLE_RUNNER','PROTECTED_HISTORY_CANDIDATE_'):
                if marker in data:status(label+'_REASON',marker)
        return code==0
    if not all(do(label,['node',*args]) for label,args in (
        ('K035_MATERIALIZE',[cs/'materialize-k035-atomic-graph-successor.mjs',source/'canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json',t2,target/'k035']),
        ('K036_MATERIALIZE',[cs/'materialize-k036-atomic-graph-qualified.mjs',target/'k035',target/'k036']),
        ('K036_TIMESTAMP',[cs/'create-k036-import-time-candidate.mjs',target/'k036',target/'timestamp']),
        ('K036_HISTORY',[cs/'create-k036-same-store-history-candidate.mjs',target/'timestamp',target/'db8']),
        ('K036_PROTECTED',[source/'kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs',target/'db8',target/'protected']))):
        return False
    npm=shutil.which('npm.cmd')
    if npm is None:return False
    npm_cli=Path(npm).parent/'node_modules'/'npm'/'bin'/'npm-cli.js'
    if not npm_cli.is_file():return False
    helper=overlay/'tools/ci/t3-041-original-k036-build.mjs'
    q.env['RUNNER_TEMP']=str(q.root/'temp')
    if not do('ORIGINAL_DEPENDENCY_OVERLAY',['node',helper,'prepare',target/'protected',core/'qualified-runtime-source/k036-security-20261204']):return False
    if not do('ORIGINAL_KERNEL_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--include=dev','--no-audit','--no-fund'],cwd=target/'protected'):return False
    if not do('ORIGINAL_KERNEL_BUILD',['node','scripts/build.mjs'],cwd=target/'protected'):return False
    if not do('ORIGINAL_DEPENDENCY_VERIFY',['node',helper,'verify',target/'protected']):return False
    artifact='iwxa-kernel-k036-protected-history-20261204-candidate.3'
    pin=read_json(core/'scripts/protected-k036-combined-security-candidate-identity.json')
    assert pin['artifactId']==artifact and pin['archiveSha256']=='fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e'
    assert pin['releaseAccepted'] is False and pin['productionActivation'] is False and len(pin['files'])==4
    dist=q.root/'qualified-kernel'
    dist.mkdir()
    for f in pin['files']:
        src=target/'protected'/'dist'/f['path']
        assert src.is_file() and not src.is_symlink() and hashlib.sha256(src.read_bytes()).hexdigest()==f['sha256']
        dst=dist/f['path'];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
        assert dst.read_bytes()==src.read_bytes()
    status('EXACT_PROTECTED_KERNEL_WINDOWS','PASS')
    if not do('T3_CORE_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=core):return False
    if not do('T3_CORE_TYPECHECK',['node',npm_cli,'run','typecheck'],cwd=core):return False
    if not do('PERSONAL_SIGNED_ROUTE_DOM',['node',npm_cli,'run','test:product:workspace','--','tests/t3-d1-signed-selected-workspace.dom.test.tsx','tests/workspace-method-route-selection.dom.test.tsx','tests/workspace-method-authoring.dom.test.tsx'],cwd=core):return False
    if not do('T3_CORE_BUILD',['node',npm_cli,'run','build'],cwd=core):return False

    one=q.root/'one-dist';receipt=q.root/'one-dist-receipt.json'
    if not do('ACTUAL_ONE_DIST_ASSEMBLY',['node',core/'scripts/build-original-agent-one-dist.mjs',
        '--qualified-kernel-dist',dist,'--agent-profile',q.src/'config/original-t2-agent-product.json',
        '--t3-build',core/'dist','--output',one,'--receipt',receipt,
        '--desktop-agent-control','--qualification-kernel-candidate',artifact]):return False
    code,output=q.run('ACTUAL_WINDOWS_CORE_HTTP',[py,'-B',
        q.src/'tests/probe_combined_windows_agent_core.py',core,native,one,receipt,
        q.root/'core-owner-fixture'],cwd=q.src,timeout=600,report=False)
    required={'NATIVE_STAGED_EXACT_PAYLOAD','CORE_PINNED_PRODUCT_NODE','CORE_INSTALLED_ORIGIN_ADMISSION',
        'CORE_EXPLICIT_WORKSPACE_OPEN','NATIVE_ISOLATED_UI_HTTP','CORE_FIRST_OPEN',
        'CORE_COLD_OPEN','CORE_NATIVE_OWNER_QUALIFICATION'}
    phases={'INPUT','ASSEMBLY','CORE_BOOT','INSTALLED_ORIGIN','CORE_COMMAND','CORE_STATUS','NATIVE_UI_HTTP','NATIVE_CLOSE'}
    reasons={
        'T3_ORIGINAL_OWNER_NOT_INSTALLED','T3_ORIGINAL_OWNER_NOT_AVAILABLE',
        'T3_ORIGINAL_OWNER_CONTRACT_UNAVAILABLE','T3_ORIGINAL_OWNER_REJECTED',
        'T3_ORIGINAL_OWNER_READ_UNAVAILABLE','T3_ORIGINAL_BRIDGE_MISSING',
        'T3_OUTCOME_UNKNOWN_RECONCILE_FIRST','T3_OWNER_UNAVAILABLE',
        'T3_PERSONAL_WORKSPACE_PROFILE_INVALID','T3_PERSONAL_WORKSPACE_WINDOWS_REQUIRED',
        'T3_AGENT_PERSONAL_WORKSPACE_CONTRACT_REQUIRED',
        'T3_AGENT_ORIGINAL_INSTALLED_ONE_CORE_REQUIRED',
        'T3_AGENT_ORIGINAL_INSTALLED_HOST_UNAVAILABLE',
        'T3_AGENT_ORIGINAL_SIGNED_COMPANY_HOST_CONTRACT_MISSING',
        'T3_AGENT_ORIGINAL_T2_PINNED_ORIGIN_REQUIRED','T3_AGENT_ORIGINAL_INSTALLED_PARENT_REQUIRED',
        'T3_PROTECTED_HISTORY_INSTALLED_RECEIPT_REQUIRED','T3_PROTECTED_PERSONAL_DURABLE_EDITOR_REQUIRED',
        'T3_PERSONAL_OWNER_EXPLICIT_CONFIRMATION_REQUIRED','T3_PERSONAL_OWNER_EXISTING_KEY_REQUIRED',
        'T3_AGENT_ORIGINAL_HOST_EADDRINUSE','T3_AGENT_ORIGINAL_HOST_EACCES',
        'T3_AGENT_ORIGINAL_HOST_ERR_MODULE_NOT_FOUND','NOT_INSTALLED','NOT_CONNECTED','OUTCOME_UNKNOWN',
        'PAYLOAD_INVALID','PAYLOAD_CHANGED','PROFILE_UNCONFIRMED','HOST_STATE_UNCONFIRMED',
        'SIGNED_UI_ORIGIN_UNCONFIRMED','NATIVE_STATUS_CHANGED','NATIVE_UI_HTTP_UNCONFIRMED',
        'NATIVE_CLOSE_UNCONFIRMED','WINDOWS_INPUT_REQUIRED','FRESH_TEMP_ROOT_REQUIRED',
        'KERNEL_ORIGIN_UNCONFIRMED','PARENT_ORIGIN_COLLISION','NATIVE_COLD_IDENTITY_CHANGED','OTHER',
        'FIXTURE_IDENTITY_INVALID','PINNED_NODE_UNAVAILABLE','T3_ORIGINAL_NODE_UNAVAILABLE',
        'INSTALLED_ORIGIN_REFUSED','CORE_LOCAL_MODE_UNCONFIRMED',
        'CORE_PERSONAL_SELECTION_UNCONFIRMED','CORE_HTTP_RESPONSE_INVALID',
        'CORE_COMMAND_REFUSED','CORE_COMMAND_REVISION_INVALID','CORE_OWNER_ACK_INVALID',
        'CORE_STATUS_CHANGED','STALE_ETAG_OR_REVISION','T3_PERSONAL_WORKSPACE_SELECTION_REQUIRED',
        'T3_PERSONAL_WORKSPACE_ROOT_REQUIRED','t3_original_owner_refused',
        'snapshot_revision_changed','snapshot_revision_required'}
    seen=set()
    for line in output.splitlines():
        key,sep,value=line.partition('=')
        if sep and ((key in required and value=='PASS') or
            (key=='CORE_NATIVE_FAILURE_PHASE' and value in phases) or
            (key=='CORE_NATIVE_FAILURE_REASON' and value in reasons)):
            status(key,value);seen.add(key)
    good=code==0 and required.issubset(seen)
    status('ACTUAL_WINDOWS_CORE_HTTP','PASS' if good else 'FAIL')
    status('INSTALLED_WINDOWS_GUI','NOT_RUN')
    status('BROWSER_KERNEL_ATTACHMENT','NOT_RUN')
    return good

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-next-core-http-',dir=os.environ['RUNNER_TEMP']))
        good=run(Qualification(root),token)
    except Exception as error:
        if type(error).__name__ in ('AssertionError','ValueError','KeyError','OSError','JSONDecodeError','TypeError'):
            status('PROTECTED_AGENT_INTERNAL_REASON',type(error).__name__)
        status('PROTECTED_AGENT_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root)
            status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('PRODUCTION_WRITE_ACTIVATED','false')
    status('PRODUCT_ACCEPTED','false')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
