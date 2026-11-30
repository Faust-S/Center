"""Final installed qualification of exact owner-approved bound T3.
Use original Setup, native owner, real protected Runtime and actual GUI.
No public upload, user data, deployment or PRODUCT_ACCEPTED in this run.
The interrupted-write and independent final acceptance gates remain separate.
"""
import base64,hashlib,json,os,shutil,sys,tempfile,zipfile
from pathlib import Path
from admit import admit,EXPECTED as P
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status
from release_gate import (SETUP_PIN,checkout_setup_owner,verify_receipt_preflight,
                          verify_setup_build,read_json,witness_diagnostics)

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

def report_native_failure(out, data):
    # Only fixed diagnostic labels and presence of known logs may leave CI.
    codes={
        'native_candidate_stub_compile_failed':'STUB_COMPILE',
        'native_setup_compile_failed':'STUB_COMPILER',
        'native_setup_csc_missing':'STUB_CSC_MISSING',
        'native_setup_reference_missing':'STUB_REFERENCE_MISSING',
        'native_candidate_test_python_failed':'PYTHON_BOOTSTRAP',
        'native_candidate_test_python_missing':'PYTHON_MISSING',
        'windows_runtime_wheel_fetch_failed':'WHEEL_FETCH',
        'windows_runtime_wheel_requirements_mismatch':'WHEEL_MANIFEST',
        'windows_python_release_digest_mismatch':'PYTHON_DIGEST',
        'windows_release_pinned_download_failed':'PINNED_DOWNLOAD',
        'windows_python_release_post_provision_verification_failed':'PYTHON_READBACK',
        'native_candidate_desktop_source_stage_failed':'DESKTOP_STAGE',
        'native_candidate_desktop_source_stage_identity_invalid':'DESKTOP_STAGE_IDENTITY',
        'desktop_source_member_invalid':'DESKTOP_SOURCE_MEMBER',
        'desktop_source_member_duplicate':'DESKTOP_SOURCE_DUPLICATE',
        'desktop_source_incomplete':'DESKTOP_SOURCE_INCOMPLETE',
        'native_candidate_rc_icon_conversion_failed':'ICON',
        'native_candidate_modeling_stage_failed':'MODELING_STAGE',
        'native_candidate_u04_sources_failed':'U04_FETCH',
        'native_candidate_u04_stage_failed':'U04_STAGE',
        'native_candidate_activity_sources_failed':'ACTIVITY_STAGE',
        'native_candidate_frontend_dependencies_failed':'FRONTEND_DEPS',
        'native_candidate_modeling_dependencies_failed':'MODELING_DEPS',
        'native_candidate_tauri_build_failed':'TAURI_BUILD',
        'native_candidate_rust_test_compile_failed':'RUST_TEST_COMPILE',
        'native_candidate_package_build_failed':'PACKAGE_BUILD',
        'native_candidate_setup_build_failed':'SETUP_BUNDLE',
        'CommandNotFoundException':'COMMAND_NOT_FOUND',
        'NativeCommandError':'NATIVE_STDERR',
        'UnauthorizedAccessException':'ACCESS_DENIED',
        'PathTooLongException':'PATH_TOO_LONG',
        'CouldNotAutoloadMatchingModule':'MODULE_AUTOLOAD',
        'Could not find a part of the path':'PATH_COMPONENT_MISSING',
    }
    stages={
        'native-setup-build.json':'STUB',
        'test-python-bootstrap.log':'PYTHON',
        'native-desktop-source-stage.json':'DESKTOP_STAGE',
        'native-desktop-icon.json':'ICON',
        'native-modeling-stage.json':'MODELING_STAGE',
        'u04-source-preparation.json':'U04_FETCH',
        'u04-stage.json':'U04_STAGE',
        'native-desktop-dependencies.log':'FRONTEND_DEPS',
        'native-modeling-dependencies.log':'MODELING_DEPS',
        'native-desktop-build.log':'TAURI',
        'native-rust-test-compile.log':'RUST_TEST',
        'package-build-only.json':'PACKAGE',
        'setup-build.json':'BUNDLE',
    }
    texts=[data]
    for filename,label in stages.items():
        for suffix in ('','.stderr'):
            file=out/'logs'/(filename+suffix)
            if not file.is_file() or file.is_symlink():continue
            try:
                with file.open('rb') as stream:
                    prefix=stream.read(2)
                    size=file.stat().st_size
                    offset=max(0,size-262144)
                    if prefix in (b'\xff\xfe',b'\xfe\xff'):offset-=offset%2
                    stream.seek(offset)
                    raw=stream.read(262144)
                encoding='utf-16-le' if prefix==b'\xff\xfe' else 'utf-16-be' if prefix==b'\xfe\xff' else 'utf-8'
                texts.append(raw.decode(encoding,errors='replace'))
                status('OWNER_NATIVE_LOG_PRESENT',label+('_STDERR' if suffix else ''))
            except OSError:
                status('OWNER_NATIVE_LOG_READ_FAILED',label)
    joined='\n'.join(texts)
    for marker,label in codes.items():
        if marker in joined:status('OWNER_NATIVE_REASON',label)


def run(q,token):
    if not token:return False
    # Disable checkout newline conversion only in this disposable runner.
    # The original deterministic Runtime build must match Linux bytes.
    if q.run('CHECKOUT_NEWLINES',['git','config','--global','core.autocrlf','false'],cwd=q.root,report=False)[0]:return False
    if q.run('CHECKOUT_LONG_PATHS',['git','config','--global','core.longpaths','true'],cwd=q.root,report=False)[0]:return False
    core=q.root/'knowledge';t2=q.root/'t2';native=q.root/'native'
    auth=dict(q.env)
    auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
        'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
    if not q.checkout(token,P['agent'],P['agentTree']):return False
    if not checkout(q,core,'knowledge',P['core'],P['coreTree']):return False
    if not checkout(q,t2,'T2',P['t2'],P['t2Tree'],auth):return False
    if not checkout(q,native,'T3',P['t3'],P['t3Tree'],auth):return False
    del auth,token
    # Fail fast on the exact new read-only witness unit tests, before building.
    code,test_out=q.run('PERSONAL_WORKSPACE_UNIT',[sys.executable,'-B','-m','unittest','discover','-s','tests','-p','test_agent067_installed_personal_workspace.py'],cwd=q.src,timeout=120,report=False)
    import re
    counts=re.findall(r'(?m)^Ran ([0-9]+) tests? in ',test_out)
    test_ok=code==0 and counts==['3']
    status('PERSONAL_WORKSPACE_UNIT','PASS' if test_ok else 'FAIL')
    if test_ok:status('PERSONAL_WORKSPACE_UNIT_TESTS',3)
    else:return False
    core=core/'packages'/'t3-core'
    owner=checkout_setup_owner(q)
    if owner is None:return False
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
    if not do('ORIGINAL_KERNEL_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=target/'protected'):return False
    if not do('ORIGINAL_KERNEL_BUILD',['node','scripts/build.mjs'],cwd=target/'protected'):return False
    staged=q.root/'candidate-archive'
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
    assert receipt['receiptSha256']==P['activationReceiptSha256'] and plan['activationGateSha256']==P['activationGateSha256']
    assert receipt['publicationAuthorized'] is False
    activation=q.root/'protected-project-process-activation.json'
    activation.write_text(json.dumps(receipt,ensure_ascii=True,indent=2)+'\n',encoding='utf-8')
    # The exact bound Core passed its gate, post-binding and DOM checks in
    # Center 46465432084. Reuse that fixed evidence; build the actual payload.
    status('PRIOR_BOUND_COMPONENT_QUALIFICATION','46465432084')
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
        import re
        for marker in set(re.findall(r'agent06_original_t3_[a-z0-9_]{1,120}',pre)):
            status('PACKAGE_PREFLIGHT_REASON',marker)
        return False
    status('ORIGINAL_PACKAGE_CONSUMER','PASS')
    # Check the exact changed PS5.1 scripts before the long native build.
    if not do('SAVED_METHOD_WITNESS_SOURCE_CONTROLS',['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',q.src/'tests/qualify_agent067_saved_method_witness.ps1','-AgentRoot',q.src],cwd=q.src):return False
    out=q.root/'setup-output'
    env=dict(q.env)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='protected-history-final-bound'
    # No migration/upgrade of 0.6.6; test clean installation. Extended
    # modeling is a separate already existing native qualification.
    env.pop('IWXA_AGENT065_MODELING_PYTHON',None)
    env.pop('CARGO_TARGET_DIR',None)
    # The original Setup owner runs Windows PowerShell 5.1. Do not pass
    # module search paths inherited from PowerShell 7's runner shell.
    env.pop('PSModulePath',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
        '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
        '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
        '-PublicT3CoreRoot',core,'-OriginalQualifiedKernelDist',dist,'-CompiledT3Ui',core/'dist',
        '-OriginalT3OwnerRoot',native,'-ProtectedProjectProcessActivationReceipt',activation,'-RequireOriginalT3']
    code,data=q.run('ORIGINAL_SETUP_AND_CLEAN_INSTALL',cmd,env=env,report=False,timeout=10200)
    built=verify_receipt_preflight(out) and verify_setup_build(out,P['agent'],P['agentTree'],'0.6.7')
    status('PROTECTED_AGENT_SETUP_BUILD','PASS' if built else 'FAIL')
    if built:
        receipt=read_json(out/'logs/private-setup-core-build.json')
        assembly=read_json(out/'build/original-agent-one-dist-receipt.json')
        assert assembly['original_qualified_artifact']==artifact
        assert assembly['original_protected_history_write_activated'] is True
        assert assembly['original_protected_activation_receipt_sha256']==P['activationReceiptSha256']
        assert assembly['original_protected_activation_gate_sha256']==P['activationGateSha256']
        assert assembly['original_runtime_sha256']=='3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa'
        status('EXACT_BOUND_ONE_DIST','PASS')
        status('PROTECTED_AGENT_SETUP_BYTES',receipt['setup_bytes'])
        status('PROTECTED_AGENT_SETUP_SHA256',receipt['setup_sha256'])
    witness=None
    try:witness=read_json(out/'temporary-installed-fixture/installed-witness.json')
    except (OSError,ValueError):pass
    personal_fields=('installed_original_personal_workspace_catalog_verified',
        'installed_original_personal_workspace_cold_catalog_verified',
        'installed_original_personal_saved_method_verified',
        'installed_original_personal_revised_method_cold_verified',
        'installed_original_personal_method_history_verified')
    personal_ok=isinstance(witness,dict) and all(witness.get(field) is True for field in personal_fields) and witness.get('installed_original_personal_read_only_method_preview_verified') is False
    if isinstance(witness,dict) and witness.get('status')=='PASS':
        fields=('installed_native_cold_launch_verified','installed_native_gui_task_draft_saved',
            'installed_native_gui_task_draft_reopened','installed_real_qwen_task_review_verified',
            'installed_real_qwen_result_restart_verified','installed_real_qwen_independent_import_verified',
            'installed_real_qwen_native_gui_result_verified','installed_real_qwen_native_gui_submit_review_verified',
            'installed_real_qwen_native_gui_cold_import_verified')+personal_fields
        for field in fields:status(field.upper(),'PASS' if witness.get(field) is True else 'FAIL')
    if code or not built or not isinstance(witness,dict) or witness.get('status')!='PASS' or not personal_ok:
        status('PROTECTED_AGENT_CLEAN_INSTALL','FAIL')
        status('PROTECTED_AGENT_SETUP_EXIT',code)
        observed=witness_diagnostics(out)
        if isinstance(witness,dict) and witness.get('status')=='FAIL' and witness.get('phase') in ('PERSONAL_GUI_OPEN','PERSONAL_COLD_GUI'):
            stage=witness.get('personal_stage')
            reason=witness.get('personal_reason')
            if stage in ('METHOD_SAVED_READBACK','METHOD_SAVED_OPEN','METHOD_SAVE_CREATE','METHOD_SAVE_REVISION','METHOD_HISTORY_COLD','METHOD_SAVE_ACK_WAIT','METHOD_SAVED_REVISION','METHOD_SAVED_PREVIEW'):
                observed['SETUP_WITNESS_PERSONAL_STAGE']=stage
            if reason in ('AGENT_NATIVE_PERSONAL_METHOD_SAVED_READBACK_MISSING','AGENT_NATIVE_PERSONAL_METHOD_REVISION_MISSING',
                'AGENT_NATIVE_PERSONAL_METHOD_IDENTITY_CHANGED','AGENT_NATIVE_PERSONAL_METHOD_WRITE_PHASE_INVALID',
                'AGENT_NATIVE_PERSONAL_METHOD_HISTORY_STALE','AGENT_NATIVE_PERSONAL_METHOD_HISTORY_READBACK_MISSING',
                'AGENT_NATIVE_PERSONAL_METHOD_ORIGINAL_OPERATION_REFUSED','AGENT_NATIVE_PERSONAL_METHOD_REVISION_WITHOUT_CONFIRMATION',
                'AGENT_NATIVE_PERSONAL_METHOD_PENDING_TIMEOUT','AGENT_NATIVE_PERSONAL_METHOD_BUSY_TIMEOUT',
                'AGENT_NATIVE_GUI_HARNESS_OPTION_INVALID','AGENT_NATIVE_GUI_HARNESS_FOCUS_UNCONFIRMED','AGENT_NATIVE_GUI_HARNESS_OPTION_NOT_SELECTED'):
                observed['SETUP_WITNESS_PERSONAL_REASON']=reason
        for diagnostic,value in observed.items():status(diagnostic,value)
        for marker in ('original_t3_qualified_product_one_dist_build_failed','private_setup_core_package_build_failed',
            'private_setup_native_product_package_build_failed','private_setup_core_local_acceptance_failed',
            'private_setup_core_rollback_failed','private_setup_core_installed_runtime_not_verified','private_setup_core_installed_personal_workspace_not_verified','private_setup_core_installed_personal_method_preview_not_verified',
            'private_setup_core_installed_personal_saved_method_not_verified',
            'private_setup_core_installed_modeling_not_verified','native_candidate_tauri_build_failed',
            'private_setup_core_expected_agent06_consistent_version'):
            if marker in data:status('PROTECTED_AGENT_SETUP_REASON',marker)
        report_native_failure(out,data)
        # Collect only fixed machine-readable package errors, never source
        # paths, raw private logs, credentials or user data.
        import re
        for log in out.rglob('package-gate-failure.json'):
            try:
                value=json.loads(log.read_text(encoding='utf-8-sig'))
                stage=value.get('stage','')
                if re.fullmatch(r'[a-z_]{1,60}',stage):status('PACKAGE_GATE_STAGE',stage)
                for marker in set(re.findall(r'agent06_original_t3_[a-z0-9_]{1,120}',str(value.get('error_detail','')))):
                    status('PACKAGE_GATE_REASON',marker)
            except (OSError,ValueError):pass
        q.diagnostics('ORIGINAL_SETUP_AND_CLEAN_INSTALL',data)
        return False
    result=json.loads(data)
    good=(result['status']=='PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS'
        and result['source_commit']==P['agent'] and result['source_tree']==P['agentTree']
        and result['version']=='0.6.7'
        and all(result.get(field) is True for field in personal_fields[2:])
        and result['setup_sha256']==receipt['setup_sha256']
        and result['native_clean_install_and_repair_accepted'] is True
        and result['native_same_version_repair_rollback_accepted'] is True)
    status('PROTECTED_AGENT_CLEAN_INSTALL','PASS' if good else 'FAIL')
    if not good:return False
    # Preserve exactly the EXE qualified above using the existing owner
    # recipient and envelope. The public runner never uploads plaintext.
    from owner_delivery import seal_installed_setup
    return seal_installed_setup(q,out,receipt,witness,result,assembly)

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        from owner_delivery import preflight_delivery
        preflight_delivery()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-protected-',dir=os.environ['RUNNER_TEMP']))
        good=run(Qualification(root),token)
    except Exception as error:
        if type(error).__name__ in ('AssertionError','ValueError','KeyError','OSError','JSONDecodeError','TypeError'):
            status('PROTECTED_AGENT_INTERNAL_REASON',type(error).__name__)
        # Emit only fixed non-sensitive delivery failure labels.
        if isinstance(error,ValueError) and str(error) in (
            'OWNER_DELIVERY_RECIPIENT_CHANGED','OWNER_DELIVERY_RECIPIENT_INVALID',
            'OWNER_DELIVERY_ALREADY_EXISTS','OWNER_DELIVERY_NOT_QUALIFIED',
            'OWNER_DELIVERY_INSTALLER_CHANGED','OWNER_DELIVERY_ENVELOPE_INVALID',
            'OWNER_DELIVERY_DIGEST_CHANGED','OWNER_DELIVERY_UNEXPECTED_FILE'):
            status('OWNER_DELIVERY_REASON',str(error))
        status('PROTECTED_AGENT_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root)
            status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    if not good:
        folder=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-owner-delivery'
        if folder.exists():shutil.rmtree(folder,ignore_errors=True)
    status('OWNER_ENCRYPTED_DELIVERY','PASS' if good else 'FAIL')
    status('BOUND_GATE_SCOPE','FINAL_QUALIFICATION_ONLY')
    status('INSTALLED_INTERRUPTED_PROTECTED_WRITE_RECOVERY','NOT_RUN')
    status('INDEPENDENT_FINAL_PRODUCT_ACCEPTANCE','NOT_RUN')
    status('PRODUCTION_DEPLOYED','false')
    status('PUBLICATION_AUTHORIZED','false')
    status('PRODUCT_ACCEPTED','false')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
