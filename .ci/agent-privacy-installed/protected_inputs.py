"""Reuse exact original 0.6.7 bound T3 input reconstruction, without delivery."""
import base64,hashlib,json,shutil,sys,zipfile
from pathlib import Path
from admit import EXPECTED,PIN,TREE,KNOWLEDGE,PLATFORM
from qualify import status
from release_gate import read_json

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


def checkout_inputs(q,token):
    if not token:return None
    for label,args in (
        ('CHECKOUT_NEWLINES',['git','config','--global','core.autocrlf','false']),
        ('CHECKOUT_LONG_PATHS',['git','config','--global','core.longpaths','true'])):
        if q.run(label,args,cwd=q.root,report=False)[0]:return None
    if not q.checkout(token,PIN,TREE):return None
    core=q.root/'knowledge';t2=q.root/'t2';native=q.root/'native'
    if not checkout(q,core,'knowledge',KNOWLEDGE,EXPECTED['coreTree']):return None
    auth=dict(q.env)
    auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
                 'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
    try:
        if not checkout(q,t2,'T2',EXPECTED['t2'],EXPECTED['t2Tree'],auth):return None
        if not checkout(q,native,'T3',EXPECTED['t3'],EXPECTED['t3Tree'],auth):return None
    finally:
        del auth,token
    lock=read_json(q.src/'config/public-module-sources.json')
    modules=[row for row in lock['modules'] if row['id']=='t3']
    if (len(modules)!=1 or modules[0]['revision']!=KNOWLEDGE
            or modules[0]['platformRelease']['version']!='0.4.0'
            or modules[0]['platformRelease']['sourceCommit']!=PLATFORM):return None
    status('WORKSPACE_HOST_PIN','PASS')
    core=core/'packages/t3-core'
    # Check the real original archive admission before any rebuild. Missing
    # input files deliberately stop the original builder after its own lane
    # check. This probe never changes environment identity or creates output.
    absent=q.root/'archive-admission-absent'
    output=q.root/'archive-admission-output'
    if absent.exists() or output.exists():return None
    code,data=q.run('ORIGINAL_ARCHIVE_ADMISSION',[sys.executable,
        core/'scripts/prepare-protected-k036-candidate.py','--rebuild',absent,absent,output],
        cwd=q.root,report=False,timeout=60)
    good=(code==1 and data.strip()=='PROTECTED_K036_ARCHIVE_BASE_FILE' and not output.exists())
    status('ORIGINAL_ARCHIVE_ADMISSION','PASS' if good else 'FAIL')
    if not good:
        if data.strip()=='PROTECTED_K036_ARCHIVE_DISPOSABLE_RUNNER':
            status('ORIGINAL_ARCHIVE_ADMISSION_REASON','PROTECTED_K036_ARCHIVE_DISPOSABLE_RUNNER')
        return None
    return core,t2,native

def prepare_inputs(q,core,t2,native):
    source=t2/'t2'/'current'/'final-successor'
    cs=source/'canonical-source'/'scripts'
    target=q.root/'kernel';target.mkdir()
    def do(label,args,cwd=q.root,timeout=600):
        code,data=q.run(label,args,cwd=cwd,timeout=timeout,report=False)
        status(label,'PASS' if code==0 else 'FAIL')
        if code:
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
    if not do('ORIGINAL_KERNEL_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=target/'protected'):return False
    if not do('ORIGINAL_KERNEL_BUILD',['node','scripts/build.mjs'],cwd=target/'protected'):return False
    staged=q.root/'candidate-archive'
    # Preserve the real GitHub lane; the unchanged original archive script
    # owns and checks its own admission. Do not rewrite GITHUB_REF.
    if not do('ORIGINAL_KERNEL_ARCHIVE',[sys.executable,core/'scripts/prepare-protected-k036-candidate.py','--rebuild',
        core/'qualified-runtime/iwxa-kernel-k036-same-store-history-20261019-qualified.1.zip',
        target/'protected/dist',staged]):return False
    artifact='iwxa-kernel-k036-protected-history-20261129-candidate.1'
    archive=staged/(artifact+'.zip')
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=='97e59135e6cc692107ef3082c89ef23c79b48b454f3885f7a3d7014f81ac38e3'
    dist=q.root/'qualified-kernel'
    dist.mkdir()
    with zipfile.ZipFile(archive) as z:z.extractall(dist)
    status('EXACT_PROTECTED_KERNEL_WINDOWS','PASS')
    if not do('T3_CORE_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=core):return False
    record=read_json(core/'docs/C3_T3_040_K036_OWNER_APPROVED_D4_2026_11_30.json')
    plan=record['activationBindingPlan']
    receipt=plan['receipt']
    assert record['productAccepted'] is False and record['publicationAuthorized'] is False
    assert receipt['receiptSha256']==EXPECTED['activationReceiptSha256'] and plan['activationGateSha256']==EXPECTED['activationGateSha256']
    assert receipt['publicationAuthorized'] is False
    activation=q.root/'protected-project-process-activation.json'
    activation.write_text(json.dumps(receipt,ensure_ascii=True,indent=2)+'\n',encoding='utf-8')
    # The exact bound Core passed its gate, post-binding and DOM checks in
    # Center 46465432084. Reuse that fixed evidence; build the actual payload.
    status('PRIOR_BOUND_COMPONENT_QUALIFICATION',EXPECTED['prior_bound_run'])
    if not do('T3_CORE_BUILD',['node',npm_cli,'run','build'],cwd=core):return False
    # The previous failed run already compiled the native desktop. Admit
    # the exact bound payload through the real package consumer BEFORE
    # spending time on native compilation, not after it.
    one=q.root/'admitted-one-dist'
    one_receipt=q.root/'admitted-one-dist-receipt.json'
    if not do('BOUND_ONE_DIST_PACKAGE_PREFLIGHT',['node',core/'scripts/build-original-agent-one-dist.mjs',
        '--qualified-kernel-dist',dist,'--agent-profile',q.src/'config/original-t2-agent-product.json',
        '--t3-build',core/'dist','--output',one,'--receipt',one_receipt,
        '--protected-project-process-activation-receipt',activation,'--desktop-agent-control'],cwd=core):return False
    code,pre=q.run('ORIGINAL_PACKAGE_CONSUMER',[sys.executable,'-B','-c',
        "import sys; from pathlib import Path; from tools.t3_one_core_payload import prepared_original_one_core_payload,prepared_original_native_employee_owner_payload; from runtime.t3_candidate_identity import PROTECTED_ACTIVATION_PATH; a,b,c,d=map(Path,sys.argv[1:]); files=prepared_original_one_core_payload(a,b,Path('config/public-module-sources.json'),c); assert any(n=='t3-one-dist/'+PROTECTED_ACTIVATION_PATH for n,_ in files); owner=prepared_original_native_employee_owner_payload(d,protected_activation=True); assert len(files)>0 and len(owner)>0; print('ORIGINAL_PACKAGE_CONSUMER=PASS')",
        core,one,one_receipt,native],cwd=q.src,report=False,timeout=120)
    if code or pre.strip()!='ORIGINAL_PACKAGE_CONSUMER=PASS':
        status('ORIGINAL_PACKAGE_CONSUMER','FAIL')
        return False
    status('ORIGINAL_PACKAGE_CONSUMER','PASS')
    return dist,activation
