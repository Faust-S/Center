"""One exact unified Agent 0.6.7 source qualification and original Setup build.
No production activation, plaintext upload, private Actions or acceptance claim."""
import json,os,shutil,sys,tempfile
from pathlib import Path
from admit import admit,CANDIDATE_PIN as PIN,CANDIDATE_TREE as TREE
from delivery_crypto import encrypt_file
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status,git_blob
from release_gate import SETUP_PIN,checkout_setup_owner,verify_receipt_preflight,verify_setup_build,read_json
from activity_gate import ACTIVITY,ACTIVITY_TREE,activity_source_checks,genuine_local_model
KNOWLEDGE='b1a87b7be4c9a9fa70ae37bb82b61ab339085be8'
LOCK='desktop/modeling-native/package-lock.json'
LOCK_BLOB='9da7e581c3bd6041b45499a11deb1571e73d77d0'
VERSION='0.6.7'

def original_source_checks(q,py):
    files=[
        'tests/test_owner_approval_mode.py',
        'tests/test_agent067_professional_install.py',
        'tests/test_agent067_workflow_program_dependency.py',
        'tests/test_original_personal_workflow_task_owner.py',
        'tests/test_agent06_t3_setup_payload.py',
        'tests/test_t3_local_model_share.py',
        'tests/test_public_program_composition.py',
        'tests/test_meta_harness_original_core.py',
        'tests/test_meta_harness_product_composition.py',
        'tests/test_meta_harness_task_bridge.py',
        'tests/test_browser_native_bridge.py',
        'tests/test_browser_native_observation.py',
        'tests/test_browser_structured_output.py',
        'tests/test_browser_model_proposals.py',
        'tests/test_local_document_text_v3.py',
        'tests/test_agent06_office_read.py']
    if not all(name in q.files for name in files):
        status('UNIFIED_SOURCE_CATALOGUE','FAIL');return False
    q.run('UNIFIED_PYTHON_SYNTAX',[py,'-m','py_compile','runtime/programs_install.py',
        'runtime/daily_driver_engine.py','runtime/daily_driver_server.py',
        'surfaces/public_programs.py','runtime/t3_local_model_share.py'],timeout=120)
    q.pytest('UNIFIED_ORIGINAL_CORE',py,files,timeout=1800)
    # Reuse the existing all-Node regression and original native modeling
    # gate. The real Setup pipeline compiles the desktop exactly once.
    q.desktop(build=False)
    management='tests/t3_original_management_decision_intake.test.mjs'
    if management not in q.files:
        status('UNIFIED_MANAGEMENT_SOURCE_MISSING','FAIL');return False
    code,data=q.run('UNIFIED_MANAGEMENT_DECISION',['node','--test',management],timeout=180,report=False)
    # Only the test count and verdict leave the isolated runner.
    import re
    count=re.search(r'(?m)^# pass (\d+)\s*
    status('UNIFIED_SOURCE','PASS' if good else 'FAIL')
    return good

def checkout_knowledge(q):
    owner=q.root/'knowledge';owner.mkdir()
    for label,args in (
        ('WORKSPACE_HOST_INIT',['git','init','-q']),
        ('WORKSPACE_HOST_FETCH',['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/knowledge.git',KNOWLEDGE]),
        ('WORKSPACE_HOST_CHECKOUT',['git','checkout','--detach','-q',KNOWLEDGE])):
        if q.run(label,args,cwd=owner,timeout=480)[0]:return None
    code,head=q.run('WORKSPACE_HOST_HEAD',['git','rev-parse','HEAD'],cwd=owner,report=False)
    lock=json.loads((q.src/'config/public-module-sources.json').read_text(encoding='utf-8'))
    t3=[entry for entry in lock['modules'] if entry['id']=='t3']
    good=code==0 and head.strip()==KNOWLEDGE and len(t3)==1 and t3[0]['revision']==KNOWLEDGE and t3[0]['platformRelease']['version']=='0.4.0'
    status('WORKSPACE_HOST_PIN','PASS' if good else 'FAIL')
    return owner/'packages/t3-core' if good else None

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


def build(q,python):
    if git_blob((q.src/LOCK).read_bytes())!=LOCK_BLOB:
        status('NATIVE_LOCK','FAIL');return False
    owner=checkout_setup_owner(q)
    core=checkout_knowledge(q)
    if owner is None or core is None:return False
    out=q.root/'setup-output'
    env=dict(q.env)
    env['PATH']=str(Path(python).parent)+os.pathsep+env.get('PATH','')
    env['IWXA_AGENT065_MODELING_PYTHON']=str(python)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='unified-owner-preview'
    env.pop('CARGO_TARGET_DIR',None)
    env.pop('IWXA_AGENT066_DIAGNOSTIC_CONTINUE',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
         '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
         '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
         '-PublicT3CoreRoot',core,'-RequireOriginalT3','-QualificationBuildOnly']
    code,data=q.run('UNIFIED_SETUP_BUILD',cmd,env=env,report=False,timeout=9000)
    good=(code==0 and data.strip()=='AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED'
          and verify_receipt_preflight(out) and verify_setup_build(out,PIN,TREE,VERSION)
          and git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    status('UNIFIED_SETUP_BUILD','PASS' if good else 'FAIL')
    if not good:
        status('UNIFIED_SETUP_EXIT',code)
        for marker in ('private_setup_upgrade_build_scope_denied',
            'original_t3_04_platform_archive_hash_changed','original_t3_g4_one_core_dependencies_failed',
            'original_t3_g4_compiled_signed_ui_failed','original_t3_qualified_product_one_dist_build_failed',
            'original_t3_g4_candidate_not_installed','private_setup_core_expected_agent06_consistent_version',
            'private_setup_native_product_package_build_failed','private_setup_core_package_build_failed'):
            if marker in data:status('UNIFIED_SETUP_REASON',marker)
        report_native_failure(out,data);q.diagnostics('UNIFIED_SETUP_BUILD',data);return False
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    receipt=read_json(out/'logs/private-setup-core-build.json')
    manifest=read_json(out/'build/package/bootstrap/package-manifest.json')
    if receipt.get('setup_bytes')!=setup.stat().st_size or manifest.get('t3_original_one_dist_included') is not True:
        status('UNIFIED_ONE_DIST','FAIL');return False
    status('UNIFIED_ONE_DIST','PASS')
    delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
    delivery.mkdir(exist_ok=False)
    envelope=delivery/'IWXA-Personal-Agent-0.6.7-unified-abd12630.iwxae'
    sha,sealed=encrypt_file(setup,envelope,Path(__file__).with_name('delivery-recipient.pem').read_bytes())
    meta={'version':VERSION,'source_commit':PIN,'source_tree':TREE,'setup_core_commit':SETUP_PIN,
          'workspace_knowledge':KNOWLEDGE,'platform_version':'0.4.0',
          'activity_owner':ACTIVITY,'activity_owner_tree':ACTIVITY_TREE,
          'activity_source_cycle':'PASS','activity_real_local_model':'PASS','activity_installed_gui':'NOT_RUN',
          'management_decision_source':'PASS','management_installed_route':'NOT_RUN',
          'status':'BUILT_UNQUALIFIED_OWNER_PREVIEW','product_accepted':False,'installer_sha256':sha,
          'encrypted_sha256':sealed,'native_upgrade':'NOT_RUN','native_gui':'NOT_RUN',
          'protected_history_production_activated':False,'original_one_dist_included':True,'source_tests':'PASS'}
    (delivery/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    status('UNIFIED_SETUP_SHA256',sha);status('UNIFIED_ENVELOPE_SHA256',sealed)
    return True

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-agent067-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        checked=q.checkout(token,PIN,TREE);token=''
        if checked:
            py=q.venv('unifiedqa',['requirements-ci.txt','qualification/modeling-preparation/requirements.txt'])
            native_ok=py is not None and q.run('UNIFIED_ORTOOLS_QA',[py,'-m','pip','install','--disable-pip-version-check','--no-cache-dir','ortools==9.14.6206'],timeout=600)[0]==0
            if native_ok and activity_source_checks(q,py) and original_source_checks(q,py):
                if genuine_local_model(q,py):
                    good=build(q,py)
    except Exception:
        status('UNIFIED_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
        if not good:
            delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
            if delivery.is_dir():shutil.rmtree(delivery,ignore_errors=True)
    status('PRODUCT_ACCEPTED','false');status('UNIFIED_PREVIEW_DELIVERY','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
,data)
    failed=re.search(r'(?m)^# fail (\d+)\s*
    status('UNIFIED_SOURCE','PASS' if good else 'FAIL')
    return good

def checkout_knowledge(q):
    owner=q.root/'knowledge';owner.mkdir()
    for label,args in (
        ('WORKSPACE_HOST_INIT',['git','init','-q']),
        ('WORKSPACE_HOST_FETCH',['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/knowledge.git',KNOWLEDGE]),
        ('WORKSPACE_HOST_CHECKOUT',['git','checkout','--detach','-q',KNOWLEDGE])):
        if q.run(label,args,cwd=owner,timeout=480)[0]:return None
    code,head=q.run('WORKSPACE_HOST_HEAD',['git','rev-parse','HEAD'],cwd=owner,report=False)
    lock=json.loads((q.src/'config/public-module-sources.json').read_text(encoding='utf-8'))
    t3=[entry for entry in lock['modules'] if entry['id']=='t3']
    good=code==0 and head.strip()==KNOWLEDGE and len(t3)==1 and t3[0]['revision']==KNOWLEDGE and t3[0]['platformRelease']['version']=='0.4.0'
    status('WORKSPACE_HOST_PIN','PASS' if good else 'FAIL')
    return owner/'packages/t3-core' if good else None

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


def build(q,python):
    if git_blob((q.src/LOCK).read_bytes())!=LOCK_BLOB:
        status('NATIVE_LOCK','FAIL');return False
    owner=checkout_setup_owner(q)
    core=checkout_knowledge(q)
    if owner is None or core is None:return False
    out=q.root/'setup-output'
    env=dict(q.env)
    env['PATH']=str(Path(python).parent)+os.pathsep+env.get('PATH','')
    env['IWXA_AGENT065_MODELING_PYTHON']=str(python)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='unified-owner-preview'
    env.pop('CARGO_TARGET_DIR',None)
    env.pop('IWXA_AGENT066_DIAGNOSTIC_CONTINUE',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
         '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
         '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
         '-PublicT3CoreRoot',core,'-RequireOriginalT3','-QualificationBuildOnly']
    code,data=q.run('UNIFIED_SETUP_BUILD',cmd,env=env,report=False,timeout=9000)
    good=(code==0 and data.strip()=='AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED'
          and verify_receipt_preflight(out) and verify_setup_build(out,PIN,TREE,VERSION)
          and git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    status('UNIFIED_SETUP_BUILD','PASS' if good else 'FAIL')
    if not good:
        status('UNIFIED_SETUP_EXIT',code)
        for marker in ('private_setup_upgrade_build_scope_denied',
            'original_t3_04_platform_archive_hash_changed','original_t3_g4_one_core_dependencies_failed',
            'original_t3_g4_compiled_signed_ui_failed','original_t3_qualified_product_one_dist_build_failed',
            'original_t3_g4_candidate_not_installed','private_setup_core_expected_agent06_consistent_version',
            'private_setup_native_product_package_build_failed','private_setup_core_package_build_failed'):
            if marker in data:status('UNIFIED_SETUP_REASON',marker)
        report_native_failure(out,data);q.diagnostics('UNIFIED_SETUP_BUILD',data);return False
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    receipt=read_json(out/'logs/private-setup-core-build.json')
    manifest=read_json(out/'build/package/bootstrap/package-manifest.json')
    if receipt.get('setup_bytes')!=setup.stat().st_size or manifest.get('t3_original_one_dist_included') is not True:
        status('UNIFIED_ONE_DIST','FAIL');return False
    status('UNIFIED_ONE_DIST','PASS')
    delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
    delivery.mkdir(exist_ok=False)
    envelope=delivery/'IWXA-Personal-Agent-0.6.7-unified-abd12630.iwxae'
    sha,sealed=encrypt_file(setup,envelope,Path(__file__).with_name('delivery-recipient.pem').read_bytes())
    meta={'version':VERSION,'source_commit':PIN,'source_tree':TREE,'setup_core_commit':SETUP_PIN,
          'workspace_knowledge':KNOWLEDGE,'platform_version':'0.4.0',
          'activity_owner':ACTIVITY,'activity_owner_tree':ACTIVITY_TREE,
          'activity_source_cycle':'PASS','activity_real_local_model':'PASS','activity_installed_gui':'NOT_RUN',
          'status':'BUILT_UNQUALIFIED_OWNER_PREVIEW','product_accepted':False,'installer_sha256':sha,
          'encrypted_sha256':sealed,'native_upgrade':'NOT_RUN','native_gui':'NOT_RUN',
          'protected_history_production_activated':False,'original_one_dist_included':True,'source_tests':'PASS'}
    (delivery/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    status('UNIFIED_SETUP_SHA256',sha);status('UNIFIED_ENVELOPE_SHA256',sealed)
    return True

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-agent067-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        checked=q.checkout(token,PIN,TREE);token=''
        if checked:
            py=q.venv('unifiedqa',['requirements-ci.txt','qualification/modeling-preparation/requirements.txt'])
            native_ok=py is not None and q.run('UNIFIED_ORTOOLS_QA',[py,'-m','pip','install','--disable-pip-version-check','--no-cache-dir','ortools==9.14.6206'],timeout=600)[0]==0
            if native_ok and activity_source_checks(q,py) and original_source_checks(q,py):
                if genuine_local_model(q,py):
                    good=build(q,py)
    except Exception:
        status('UNIFIED_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
        if not good:
            delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
            if delivery.is_dir():shutil.rmtree(delivery,ignore_errors=True)
    status('PRODUCT_ACCEPTED','false');status('UNIFIED_PREVIEW_DELIVERY','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
,data)
    skipped=re.search(r'(?m)^# skipped (\d+)\s*
    status('UNIFIED_SOURCE','PASS' if good else 'FAIL')
    return good

def checkout_knowledge(q):
    owner=q.root/'knowledge';owner.mkdir()
    for label,args in (
        ('WORKSPACE_HOST_INIT',['git','init','-q']),
        ('WORKSPACE_HOST_FETCH',['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/knowledge.git',KNOWLEDGE]),
        ('WORKSPACE_HOST_CHECKOUT',['git','checkout','--detach','-q',KNOWLEDGE])):
        if q.run(label,args,cwd=owner,timeout=480)[0]:return None
    code,head=q.run('WORKSPACE_HOST_HEAD',['git','rev-parse','HEAD'],cwd=owner,report=False)
    lock=json.loads((q.src/'config/public-module-sources.json').read_text(encoding='utf-8'))
    t3=[entry for entry in lock['modules'] if entry['id']=='t3']
    good=code==0 and head.strip()==KNOWLEDGE and len(t3)==1 and t3[0]['revision']==KNOWLEDGE and t3[0]['platformRelease']['version']=='0.4.0'
    status('WORKSPACE_HOST_PIN','PASS' if good else 'FAIL')
    return owner/'packages/t3-core' if good else None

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


def build(q,python):
    if git_blob((q.src/LOCK).read_bytes())!=LOCK_BLOB:
        status('NATIVE_LOCK','FAIL');return False
    owner=checkout_setup_owner(q)
    core=checkout_knowledge(q)
    if owner is None or core is None:return False
    out=q.root/'setup-output'
    env=dict(q.env)
    env['PATH']=str(Path(python).parent)+os.pathsep+env.get('PATH','')
    env['IWXA_AGENT065_MODELING_PYTHON']=str(python)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='unified-owner-preview'
    env.pop('CARGO_TARGET_DIR',None)
    env.pop('IWXA_AGENT066_DIAGNOSTIC_CONTINUE',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
         '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
         '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
         '-PublicT3CoreRoot',core,'-RequireOriginalT3','-QualificationBuildOnly']
    code,data=q.run('UNIFIED_SETUP_BUILD',cmd,env=env,report=False,timeout=9000)
    good=(code==0 and data.strip()=='AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED'
          and verify_receipt_preflight(out) and verify_setup_build(out,PIN,TREE,VERSION)
          and git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    status('UNIFIED_SETUP_BUILD','PASS' if good else 'FAIL')
    if not good:
        status('UNIFIED_SETUP_EXIT',code)
        for marker in ('private_setup_upgrade_build_scope_denied',
            'original_t3_04_platform_archive_hash_changed','original_t3_g4_one_core_dependencies_failed',
            'original_t3_g4_compiled_signed_ui_failed','original_t3_qualified_product_one_dist_build_failed',
            'original_t3_g4_candidate_not_installed','private_setup_core_expected_agent06_consistent_version',
            'private_setup_native_product_package_build_failed','private_setup_core_package_build_failed'):
            if marker in data:status('UNIFIED_SETUP_REASON',marker)
        report_native_failure(out,data);q.diagnostics('UNIFIED_SETUP_BUILD',data);return False
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    receipt=read_json(out/'logs/private-setup-core-build.json')
    manifest=read_json(out/'build/package/bootstrap/package-manifest.json')
    if receipt.get('setup_bytes')!=setup.stat().st_size or manifest.get('t3_original_one_dist_included') is not True:
        status('UNIFIED_ONE_DIST','FAIL');return False
    status('UNIFIED_ONE_DIST','PASS')
    delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
    delivery.mkdir(exist_ok=False)
    envelope=delivery/'IWXA-Personal-Agent-0.6.7-unified-abd12630.iwxae'
    sha,sealed=encrypt_file(setup,envelope,Path(__file__).with_name('delivery-recipient.pem').read_bytes())
    meta={'version':VERSION,'source_commit':PIN,'source_tree':TREE,'setup_core_commit':SETUP_PIN,
          'workspace_knowledge':KNOWLEDGE,'platform_version':'0.4.0',
          'activity_owner':ACTIVITY,'activity_owner_tree':ACTIVITY_TREE,
          'activity_source_cycle':'PASS','activity_real_local_model':'PASS','activity_installed_gui':'NOT_RUN',
          'status':'BUILT_UNQUALIFIED_OWNER_PREVIEW','product_accepted':False,'installer_sha256':sha,
          'encrypted_sha256':sealed,'native_upgrade':'NOT_RUN','native_gui':'NOT_RUN',
          'protected_history_production_activated':False,'original_one_dist_included':True,'source_tests':'PASS'}
    (delivery/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    status('UNIFIED_SETUP_SHA256',sha);status('UNIFIED_ENVELOPE_SHA256',sealed)
    return True

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-agent067-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        checked=q.checkout(token,PIN,TREE);token=''
        if checked:
            py=q.venv('unifiedqa',['requirements-ci.txt','qualification/modeling-preparation/requirements.txt'])
            native_ok=py is not None and q.run('UNIFIED_ORTOOLS_QA',[py,'-m','pip','install','--disable-pip-version-check','--no-cache-dir','ortools==9.14.6206'],timeout=600)[0]==0
            if native_ok and activity_source_checks(q,py) and original_source_checks(q,py):
                if genuine_local_model(q,py):
                    good=build(q,py)
    except Exception:
        status('UNIFIED_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
        if not good:
            delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
            if delivery.is_dir():shutil.rmtree(delivery,ignore_errors=True)
    status('PRODUCT_ACCEPTED','false');status('UNIFIED_PREVIEW_DELIVERY','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
,data)
    ok=code==0 and count is not None and int(count[1])>=4 and failed is not None and int(failed[1])==0 and skipped is not None and int(skipped[1])==0
    status('UNIFIED_MANAGEMENT_DECISION_PASS',int(count[1]) if count else 0)
    status('UNIFIED_MANAGEMENT_DECISION','PASS' if ok else 'FAIL')
    q.results['UNIFIED_MANAGEMENT_DECISION']=ok
    if not ok:q.diagnostics('UNIFIED_MANAGEMENT_DECISION',data)
    good=bool(q.results) and all(q.results.values())
    status('UNIFIED_SOURCE','PASS' if good else 'FAIL')
    return good

def checkout_knowledge(q):
    owner=q.root/'knowledge';owner.mkdir()
    for label,args in (
        ('WORKSPACE_HOST_INIT',['git','init','-q']),
        ('WORKSPACE_HOST_FETCH',['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/knowledge.git',KNOWLEDGE]),
        ('WORKSPACE_HOST_CHECKOUT',['git','checkout','--detach','-q',KNOWLEDGE])):
        if q.run(label,args,cwd=owner,timeout=480)[0]:return None
    code,head=q.run('WORKSPACE_HOST_HEAD',['git','rev-parse','HEAD'],cwd=owner,report=False)
    lock=json.loads((q.src/'config/public-module-sources.json').read_text(encoding='utf-8'))
    t3=[entry for entry in lock['modules'] if entry['id']=='t3']
    good=code==0 and head.strip()==KNOWLEDGE and len(t3)==1 and t3[0]['revision']==KNOWLEDGE and t3[0]['platformRelease']['version']=='0.4.0'
    status('WORKSPACE_HOST_PIN','PASS' if good else 'FAIL')
    return owner/'packages/t3-core' if good else None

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


def build(q,python):
    if git_blob((q.src/LOCK).read_bytes())!=LOCK_BLOB:
        status('NATIVE_LOCK','FAIL');return False
    owner=checkout_setup_owner(q)
    core=checkout_knowledge(q)
    if owner is None or core is None:return False
    out=q.root/'setup-output'
    env=dict(q.env)
    env['PATH']=str(Path(python).parent)+os.pathsep+env.get('PATH','')
    env['IWXA_AGENT065_MODELING_PYTHON']=str(python)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='unified-owner-preview'
    env.pop('CARGO_TARGET_DIR',None)
    env.pop('IWXA_AGENT066_DIAGNOSTIC_CONTINUE',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
         '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
         '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
         '-PublicT3CoreRoot',core,'-RequireOriginalT3','-QualificationBuildOnly']
    code,data=q.run('UNIFIED_SETUP_BUILD',cmd,env=env,report=False,timeout=9000)
    good=(code==0 and data.strip()=='AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED'
          and verify_receipt_preflight(out) and verify_setup_build(out,PIN,TREE,VERSION)
          and git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    status('UNIFIED_SETUP_BUILD','PASS' if good else 'FAIL')
    if not good:
        status('UNIFIED_SETUP_EXIT',code)
        for marker in ('private_setup_upgrade_build_scope_denied',
            'original_t3_04_platform_archive_hash_changed','original_t3_g4_one_core_dependencies_failed',
            'original_t3_g4_compiled_signed_ui_failed','original_t3_qualified_product_one_dist_build_failed',
            'original_t3_g4_candidate_not_installed','private_setup_core_expected_agent06_consistent_version',
            'private_setup_native_product_package_build_failed','private_setup_core_package_build_failed'):
            if marker in data:status('UNIFIED_SETUP_REASON',marker)
        report_native_failure(out,data);q.diagnostics('UNIFIED_SETUP_BUILD',data);return False
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    receipt=read_json(out/'logs/private-setup-core-build.json')
    manifest=read_json(out/'build/package/bootstrap/package-manifest.json')
    if receipt.get('setup_bytes')!=setup.stat().st_size or manifest.get('t3_original_one_dist_included') is not True:
        status('UNIFIED_ONE_DIST','FAIL');return False
    status('UNIFIED_ONE_DIST','PASS')
    delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
    delivery.mkdir(exist_ok=False)
    envelope=delivery/'IWXA-Personal-Agent-0.6.7-unified-abd12630.iwxae'
    sha,sealed=encrypt_file(setup,envelope,Path(__file__).with_name('delivery-recipient.pem').read_bytes())
    meta={'version':VERSION,'source_commit':PIN,'source_tree':TREE,'setup_core_commit':SETUP_PIN,
          'workspace_knowledge':KNOWLEDGE,'platform_version':'0.4.0',
          'activity_owner':ACTIVITY,'activity_owner_tree':ACTIVITY_TREE,
          'activity_source_cycle':'PASS','activity_real_local_model':'PASS','activity_installed_gui':'NOT_RUN',
          'status':'BUILT_UNQUALIFIED_OWNER_PREVIEW','product_accepted':False,'installer_sha256':sha,
          'encrypted_sha256':sealed,'native_upgrade':'NOT_RUN','native_gui':'NOT_RUN',
          'protected_history_production_activated':False,'original_one_dist_included':True,'source_tests':'PASS'}
    (delivery/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    status('UNIFIED_SETUP_SHA256',sha);status('UNIFIED_ENVELOPE_SHA256',sealed)
    return True

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-agent067-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        checked=q.checkout(token,PIN,TREE);token=''
        if checked:
            py=q.venv('unifiedqa',['requirements-ci.txt','qualification/modeling-preparation/requirements.txt'])
            native_ok=py is not None and q.run('UNIFIED_ORTOOLS_QA',[py,'-m','pip','install','--disable-pip-version-check','--no-cache-dir','ortools==9.14.6206'],timeout=600)[0]==0
            if native_ok and activity_source_checks(q,py) and original_source_checks(q,py):
                if genuine_local_model(q,py):
                    good=build(q,py)
    except Exception:
        status('UNIFIED_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
        if not good:
            delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent067-unified-delivery'
            if delivery.is_dir():shutil.rmtree(delivery,ignore_errors=True)
    status('PRODUCT_ACCEPTED','false');status('UNIFIED_PREVIEW_DELIVERY','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
