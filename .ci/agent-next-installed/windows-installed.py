"""Original protected candidate Windows qualification only.
No altered canonical gate, private uploads, upgrades from stable, or acceptance.
Reuse the existing Setup and actual native Qwen/GUI witness without a fake Host.
"""
import base64,hashlib,json,os,shutil,sys,tempfile,zipfile
from pathlib import Path
from admit import admit,EXPECTED as P
from direct_setup_diagnostics import safe_report
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status
from release_gate import (SETUP_PIN,SETUP_TREE,checkout_setup_owner,verify_receipt_preflight,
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
        'atlas_planning_original_file_unavailable':'ATLAS_FILE_MISSING',
        'atlas_planning_original_revision_changed':'ATLAS_SOURCE_MISMATCH',
        'atlas_planning_original_root_link':'ATLAS_ROOT_LINK',
        'atlas_planning_original_file_limit':'ATLAS_FILE_LIMIT',
        'atlas_planning_pinned_node_required':'ATLAS_NODE_REQUIRED',
        'native_browser_mcp_pins_failed':'BROWSER_MCP_PINS',
        'Stable core package A build failed':'CORE_PACKAGE_BUILD',
        'phase1_package_runtime_wheel_cache_missing':'WHEEL_CACHE_MISSING',
        'phase1_package_runtime_wheel_cache_oversize':'WHEEL_CACHE_OVERSIZE',
        'phase1_package_runtime_wheel_cache_digest_mismatch':'WHEEL_CACHE_DIGEST',
        'original_stable_041_personal_owner_required':'ORIGINAL_PERSONAL_OWNER_REQUIRED',
        'agent06_original_t3_candidate_native_owner_required':'ORIGINAL_CANDIDATE_OWNER_REQUIRED',
        'agent06_original_t3_original_agent_atlas_material_declaration_invalid':'ORIGINAL_ATLAS_DECLARATION',
        'release_worktree_not_clean':'SOURCE_NOT_CLEAN',
        'desktop_native_modeling_build_required':'NATIVE_MODELING_REQUIRED',
        'desktop_u04_owner_modules_incomplete':'U04_MODULES_INCOMPLETE',
        'desktop_frontend_assets_missing_or_excessive':'FRONTEND_ASSETS',
        'managed_runtime_capsule_invalid':'RUNTIME_CAPSULE',
        'public_disposable_runner_required':'CANDIDATE_RUNNER_SCOPE',
        'native_candidate_setup_build_failed':'SETUP_BUNDLE',
        'private_setup_core_stage_materialize_product':'MATERIALIZE_PRODUCT',
        'private_setup_core_stage_verify_materialization':'VERIFY_MATERIALIZATION',
        'private_setup_core_stage_compile_setup_stub':'COMPILE_SETUP_STUB',
        'private_setup_core_stage_assemble_setup_bundle':'ASSEMBLE_SETUP_BUNDLE',
        'private_setup_core_stage_inspect_setup_bundle':'INSPECT_SETUP_BUNDLE',
        'private_package_missing':'PACKAGE_MISSING',
        'private_package_schema_invalid':'PACKAGE_SCHEMA',
        'private_package_source_revision_mismatch':'PACKAGE_REVISION',
        'private_product_managed_runtime_required':'MANAGED_RUNTIME_REQUIRED',
        'private_native_desktop_missing':'NATIVE_DESKTOP_MISSING',
        'private_external_program_payloads_forbidden':'EXTERNAL_PAYLOAD',
        'private_install_receipt_invalid':'INSTALL_RECEIPT',
        'private_install_receipt_revision_mismatch':'INSTALL_RECEIPT_REVISION',
        'private_install_receipt_package_mismatch':'INSTALL_RECEIPT_PACKAGE',
        'private_installed_file_verification_missing':'INSTALLED_FILE_VERIFICATION',
        'private_runtime_not_materialized':'RUNTIME_NOT_MATERIALIZED',
        'private_runtime_core_import_not_verified':'RUNTIME_IMPORT',
        'private_runtime_path_invalid':'RUNTIME_PATH',
        'private_install_tree_incomplete':'INSTALL_TREE',
        'original_t2_one_dist_installed_hash_mismatch':'T3_DIST_INSTALLED_HASH',
        'original_t2_candidate_installed_hash_mismatch':'CANDIDATE_INSTALLED_HASH',
        'original_t3_employee_owner_installed_hash_mismatch':'OWNER_INSTALLED_HASH',
        'private_generated_python_bytecode_forbidden':'GENERATED_BYTECODE',
        'private_payload_symlink_forbidden':'PAYLOAD_SYMLINK',
        'private_payload_secret_name_forbidden':'PAYLOAD_SECRET_NAME',
        'private_user_state_embedded':'USER_STATE_EMBEDDED',
        'product_checkout_not_clean':'PRODUCT_CHECKOUT_DIRTY',
        'setup_core_checkout_not_clean':'SETUP_CHECKOUT_DIRTY',
        'setup_core_final_native_readback_invalid':'SETUP_FINAL_READBACK',
        'agent06_original_t3_candidate_receipt_identity_invalid':'CANDIDATE_RECEIPT_IDENTITY',
        'agent06_original_t3_candidate_manifest_identity_invalid':'CANDIDATE_MANIFEST_IDENTITY',
        'agent06_original_t3_candidate_public_disposable_runner_required':'CANDIDATE_RUNNER',
        'agent06_original_t3_candidate_receipt_scope_invalid':'CANDIDATE_RECEIPT_SCOPE',
        'agent06_original_t3_candidate_receipt_hash_mismatch':'CANDIDATE_RECEIPT_HASH',
        'UnicodeDecodeError':'DECODE_FAILURE',
        'PermissionError':'PERMISSION',
        'FileNotFoundError':'FILE_MISSING',
        'ValueError':'INVALID_VALUE',
        'PRIVATE_SETUP_CORE_BUILD_FAIL':'FINAL_BUILDER_FAILURE',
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
        'package/package-gate-failure.json':'PACKAGE_GATE',
        'package/package-a.log':'PACKAGE_A',
        'package/browser-mcp-pins.json':'BROWSER_PINS',
        'package/k03-owner-source-preparation.json':'K03',
        'package/u01-owner-source-preparation.json':'U01',
        'package/managed-runtime-dependencies.json':'PACKAGE_DEPENDENCIES',
        'package/capsule.json':'PYTHON_CAPSULE',
        'setup-build.json':'BUNDLE',
        'private-setup-core-build.json':'FINAL_SETUP_BUILD',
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
    # The original packaging gate records its stage in a private receipt.
    # Publish only its fixed stage identifier and never the raw message.
    gate=out/'logs/package/package-gate-failure.json'
    if gate.is_file() and not gate.is_symlink():
        try:
            receipt=read_json(gate)
            stage=receipt.get('stage')
            if (receipt.get('schema')=='IWXA_WINDOWS_PHASE1_PACKAGE_GATE_FAILURE/1.0.0'
                and receipt.get('status')=='FAIL' and stage in (
                'bootstrap','release_manifest','source_identity','python_bootstrap',
                'runtime_dependencies','k03_public_owner','u01_public_owner',
                'package_build','package_extract','clean_install')):
                status('OWNER_PACKAGE_FAILURE_STAGE',stage)
        except (OSError,ValueError,TypeError,AttributeError):
            status('OWNER_PACKAGE_FAILURE_STAGE','UNREADABLE')
    joined='\n'.join(texts)
    for marker,label in codes.items():
        if marker in joined:status('OWNER_NATIVE_REASON',label)



# Run the original bootstrap before the expensive native build. The exact
# verified wheel cache is reused by Setup; never substitute runner Python.
def preflight_managed_python(q):
    import re
    env=dict(q.env)
    env.pop('PSModulePath',None)
    ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    runtime=q.root/'python-preflight'
    cache=q.root/'release-cache'
    manifests=q.src/'config/runtime-bootstrap'
    args=[ps,'-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
          '-File',Path(__file__).parent/'managed-python-diagnostics.ps1',
          '-Bootstrap',q.src/'tools/ensure_windows_python_runtime.ps1',
          '-RuntimeRoot',runtime,'-ManifestPath',manifests/'windows-python.json',
          '-CacheRoot',cache,'-RuntimeWheelManifest',manifests/'windows-runtime-wheels.json']
    code,out=q.run('MANAGED_PYTHON_BOOTSTRAP_PREFLIGHT',args,env=env,cwd=q.src,timeout=900,report=False)
    status('MANAGED_PYTHON_BOOTSTRAP_PREFLIGHT','PASS' if code==0 else 'FAIL')
    # Only finite error identifiers and approved package identities can leave
    # this disposable qualification checkout. Do not print private paths or logs.
    known=('windows_python_release_manifest_missing','windows_python_release_manifest_invalid',
           'windows_python_release_manifest_schema_invalid','windows_python_release_manifest_authority_invalid',
           'windows_runtime_wheel_manifest_missing','windows_runtime_wheel_manifest_invalid',
           'windows_runtime_wheel_platform_or_python_mismatch','windows_runtime_requirements_missing',
           'windows_runtime_requirement_not_pinned','windows_runtime_requirement_duplicate',
           'windows_runtime_wheel_requirements_mismatch','windows_runtime_wheel_identity_invalid',
           'windows_runtime_wheel_url_identity_invalid','windows_runtime_wheel_byte_limit_invalid',
           'windows_runtime_wheel_fetch_failed','windows_release_pinned_download_failed',
           'windows_release_pinned_file_oversize','windows_python_release_digest_mismatch',
           'windows_python_release_post_provision_verification_failed',
           'CommandNotFoundException','CouldNotAutoloadMatchingModule','NativeCommandError',
           'ParameterBindingException','ParameterBindingArgumentTransformationException',
           'InvalidOperationException','UnauthorizedAccessException','PathTooLongException',
           'WebException','ZipArchive','Expand-Archive','Invoke-WebRequest')
    if code:
        # Nested Windows shells may write UTF-16 without a BOM. Retain only
        # bounded diagnostic labels, never emit their raw output.
        raw=(q.logs/'MANAGED_PYTHON_BOOTSTRAP_PREFLIGHT.log').read_bytes()
        if b'\x00' in raw:
            out += '\n'+raw.decode('utf-16-le',errors='replace')+'\n'+raw.decode('utf-8',errors='replace').replace('\x00','')
        for label,pattern in (
            ('MANAGED_PYTHON_NATIVE_LINE',r'(?m)^MANAGED_PYTHON_NATIVE_LINE=([0-9]{1,5})\r?$'),
            ('MANAGED_PYTHON_NATIVE_CATEGORY',r'(?m)^MANAGED_PYTHON_NATIVE_CATEGORY=([A-Za-z]{1,40})\r?$'),
            ('MANAGED_PYTHON_NATIVE_TYPE',r'(?m)^MANAGED_PYTHON_NATIVE_TYPE=([A-Za-z]{1,100})\r?$'),
            ('MANAGED_PYTHON_NATIVE_SCOPE',r'(?m)^MANAGED_PYTHON_NATIVE_SCOPE=(BOOTSTRAP|WRAPPER|OTHER)\r?$'),
            ('MANAGED_PYTHON_NATIVE_PHASE',r'(?m)^MANAGED_PYTHON_NATIVE_PHASE=(START|RETURNED|CAUGHT)\r?$'),
            ('MANAGED_PYTHON_NATIVE_PARSE_ERRORS',r'(?m)^MANAGED_PYTHON_NATIVE_PARSE_ERRORS=([0-9]{1,4})\r?$'),
            ('MANAGED_PYTHON_NATIVE_PARSE_LINE',r'(?m)^MANAGED_PYTHON_NATIVE_PARSE_LINE=([0-9]{1,5})\r?$'),
            ('MANAGED_PYTHON_NATIVE_PARSE_KIND',r'(?m)^MANAGED_PYTHON_NATIVE_PARSE_KIND=([A-Za-z]{1,70})\r?$')):
            for value in sorted(set(re.findall(pattern,out))):status(label,value)
        for stage in ('STAGING','PYTHON_DOWNLOAD','PIP_DOWNLOAD','PYTHON_EXTRACT','PIP_EXTRACT','PATH_CONFIGURATION','PUBLISH','IDENTITY_READBACK','POINTER_WRITE'):
            if 'IWXA_MANAGED_PYTHON_FAILURE_STAGE='+stage in out:status('MANAGED_PYTHON_FAILURE_STAGE',stage)
        for name in ('DirectoryNotFoundException','PathTooLongException','IOException','InvalidDataException','FileNotFoundException','UnauthorizedAccessException','MethodInvocationException','NotSupportedException','SecurityException','WebException','ArgumentException','ArgumentNullException','RuntimeException'):
            if 'MANAGED_PYTHON_INNER_TYPE='+name in out:status('MANAGED_PYTHON_INNER_TYPE',name)
        for reason in known:
            if reason in out:status('MANAGED_PYTHON_FAILURE_REASON',reason)
        for name in ('attrs','jsonschema','jsonschema-specifications','pillow','pypdf','pypdfium2','referencing','rpds-py'):
            if any(prefix+':'+name in out for prefix in ('windows_runtime_wheel_fetch_failed','windows_runtime_wheel_identity_invalid','windows_runtime_wheel_url_identity_invalid')):
                status('MANAGED_PYTHON_FAILURE_WHEEL',name)
        status('MANAGED_PYTHON_EXIT',code)
        return False
    try:
        manifest=read_json(manifests/'windows-runtime-wheels.json')
        release=read_json(manifests/'windows-python.json')
        pointer=runtime/'current-python.txt'
        exe=Path(pointer.read_text(encoding='utf-8-sig').strip())
        expected=runtime/('python-'+release['python']['version']+'-embed')/'python.exe'
        assert exe.resolve()==expected.resolve() and exe.is_file()
        for wheel in manifest['wheels']:
            path=cache/(wheel['sha256']+'-'+wheel['artifact'])
            assert path.is_file() and not path.is_symlink()
            assert path.stat().st_size<=wheel.get('max_bytes',5242880)
            assert hashlib.sha256(path.read_bytes()).hexdigest()==wheel['sha256']
        status('MANAGED_PYTHON_VERIFIED_WHEELS',len(manifest['wheels']))
        status('MANAGED_PYTHON_POINTER_AND_CACHE','PASS')
        # Test the existing idempotent cache-hit path without a different
        # Python installer, and require the same verified runtime pointer.
        code,out=q.run('MANAGED_PYTHON_REOPEN',args,env=env,cwd=q.src,timeout=120,report=False)
        good=code==0 and pointer.read_text(encoding='utf-8-sig').strip()==str(exe)
        status('MANAGED_PYTHON_REOPEN','PASS' if good else 'FAIL')
        return good
    except (OSError,ValueError,KeyError,AssertionError,TypeError):
        status('MANAGED_PYTHON_POINTER_AND_CACHE','FAIL')
        return False

def direct_setup_probe(q,owner,out,artifact,env,mode):
    package=out/'build/package/IWXA-Personal-Agent-Windows-Explorer-Prototype.zip'
    pointer=(q.root/'python-preflight/current-python.txt' if mode=='preflight'
             else out/'build/test-python/current-python.txt')
    label='SETUP_DIRECT_PREFLIGHT' if mode=='preflight' else 'SETUP_DIRECT_REPLAY'
    report=q.root/(label.lower()+'.json')
    try:
        python=Path(pointer.read_text(encoding='utf-8-sig').strip()).resolve(strict=True)
        assert python.is_file() and python.name.lower()=='python.exe' and python.is_relative_to(q.root.resolve())
        if mode=='replay':assert package.is_file() and not package.is_symlink()
    except (OSError,ValueError,AssertionError):
        status(label,'BLOCKED_INPUT')
        return False
    # Reuse the actual final builder and exact package; never compile Tauri
    # a second time, alter the candidate, or treat a replay as acceptance.
    output=q.root/'direct-setup-observation'/'IWXA-Private-SetupCore-Candidate.exe'
    code,_=q.run(label,[python,'-B',Path(__file__).parent/'direct_setup_diagnostics.py',mode,
        '--repo',q.src,'--owner',owner,'--package',package,'--output',output,
        '--report',report,'--commit',P['agent'],'--tree',P['agentTree'],
        '--owner-pin',SETUP_PIN,'--candidate',artifact,'--version',P['version']],cwd=q.src,env=env,timeout=1800,report=False)
    try:obs=safe_report(read_json(report))
    except (OSError,ValueError,TypeError,KeyError):obs=None
    if obs is None:
        status(label,'REPORT_MISSING_OR_INVALID')
        status(label+'_EXIT',code)
        return False
    good=code==0 and obs['status']=='PASS'
    status(label,'PASS' if good else 'FAIL')
    status(label+'_STAGE',obs['stage'])
    for reason in obs['codes']:status(label+'_REASON',reason)
    for kind in obs['types']:status(label+'_TYPE',kind)
    for member,line in obs['coordinates']:status(label+'_LOCATION',member+':'+str(line))
    for name,value in obs['numbers']:status(label+'_SYSTEM_ERROR',name+':'+str(value))
    return good


def run(q,token):
    if not token:return False
    # Disable checkout newline conversion only in this disposable runner.
    # The original deterministic Runtime build must match Linux bytes.
    if q.run('CHECKOUT_NEWLINES',['git','config','--global','core.autocrlf','false'],cwd=q.root,report=False)[0]:return False
    if q.run('CHECKOUT_LONG_PATHS',['git','config','--global','core.longpaths','true'],cwd=q.root,report=False)[0]:return False
    core=q.root/'knowledge';t2=q.root/'t2';native=q.root/'native';overlay=q.root/'overlay';atlas=q.root/'atlas'
    auth=dict(q.env)
    auth.update({'GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader',
        'GIT_CONFIG_VALUE_0':'AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()})
    if not q.checkout(token,P['agent'],P['agentTree']):return False
    bootstrap_env=dict(q.env)
    bootstrap_env.pop('PSModulePath',None)
    code,test_out=q.run('MANAGED_PYTHON_ORIGINAL_FAILURE_CLEANUP',['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',q.src/'tests/qualify_managed_python_bootstrap_failure.ps1','-AgentRoot',q.src,'-ScratchRoot',q.root/'bootstrap-failure-fixture'],env=bootstrap_env,cwd=q.src,timeout=120,report=False)
    test_ok=code==0 and 'MANAGED_PYTHON_ORIGINAL_FAILURE_CLEANUP=PASS' in test_out.replace('\x00','')
    status('MANAGED_PYTHON_ORIGINAL_FAILURE_CLEANUP','PASS' if test_ok else 'FAIL')
    if not test_ok:
        for reason in ('PYTHON_BOOTSTRAP_PARSE_FAILED','PYTHON_BOOTSTRAP_SCRATCH_NOT_EMPTY','PYTHON_BOOTSTRAP_FAILURE_NOT_PROPAGATED','PYTHON_BOOTSTRAP_ORIGINAL_ERROR_MASKED','PYTHON_BOOTSTRAP_STAGE_NOT_OBSERVED','PYTHON_BOOTSTRAP_STAGING_NOT_REMOVED','PYTHON_BOOTSTRAP_INVALID_POINTER_PUBLISHED'):
            if reason in test_out.replace('\x00',''):status('MANAGED_PYTHON_FAILURE_TEST_REASON',reason)
        return False
    if not preflight_managed_python(q):return False
    if not checkout(q,core,'knowledge',P['core'],P['coreTree']):return False
    if not checkout(q,t2,'T2',P['t2'],P['t2Tree'],auth):return False
    if not checkout(q,native,'T3',P['t3'],P['t3Tree'],auth):return False
    del auth,token
    if not checkout(q,overlay,'knowledge',P['overlay'],P['overlayTree']):return False
    if not checkout(q,atlas,'Atlas',P['atlas'],P['atlasTree']):return False
    # Use the actual package admission route on the exact Atlas source
    # before the expensive native build. A public Git pin alone is not
    # sufficient: it must match the Agent's complete calculator inventory.
    atlas_preflight = (
        "import sys;from pathlib import Path;"
        "from runtime.atlas_planning_tool import original_files, ATLAS_REVISION, BLOBS;"
        "assert ATLAS_REVISION==sys.argv[2];"
        "rows=original_files(Path(sys.argv[1]));"
        "assert len(rows)==len(BLOBS)==28;"
        "print('ATLAS_ORIGINAL_PAYLOAD_FILES='+str(len(rows)))"
    )
    code,atlas_out=q.run('ATLAS_ORIGINAL_PACKAGE_PREFLIGHT',
        [sys.executable,'-B','-c',atlas_preflight,atlas,P['atlas']],cwd=q.src,timeout=120,report=False)
    atlas_ok=code==0 and atlas_out.splitlines()==['ATLAS_ORIGINAL_PAYLOAD_FILES=28']
    status('ATLAS_ORIGINAL_PACKAGE_PREFLIGHT','PASS' if atlas_ok else 'FAIL')
    if not atlas_ok:
        for reason in ('atlas_planning_original_file_unavailable','atlas_planning_original_revision_changed',
                       'atlas_planning_original_root_link','atlas_planning_original_file_limit','AssertionError'):
            if reason in atlas_out:status('ATLAS_ORIGINAL_PACKAGE_REASON',reason)
        return False
    status('ATLAS_ORIGINAL_PAYLOAD_FILES',28)
    # Fail fast on the exact new read-only witness unit tests, before building.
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
    # Parse actual scripts with Windows PowerShell 5.1 before compiling.
    ps_env=dict(q.env);ps_env.pop('PSModulePath',None)
    code,_=q.run('SAVED_METHOD_WITNESS_SOURCE_CONTROLS',['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',q.src/'tests/qualify_agent067_saved_method_witness.ps1','-AgentRoot',q.src],env=ps_env,cwd=q.src,timeout=120,report=False)
    status('WINDOWS_POWERSHELL_SOURCE_CONTROLS','PASS' if code==0 else 'FAIL')
    if code:return False
    core=core/'packages'/'t3-core'
    if SETUP_PIN!=P['setup'] or SETUP_TREE!=P['setupTree']:
        status('SETUP_OWNER_REQUEST_IDENTITY','FAIL')
        return False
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
    # Qualify the exact React opening route before the costly Setup build.
    desktop=q.src/'desktop'
    if not do('WORKSPACE_UI_DEPENDENCIES',['node',npm_cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=desktop):return False
    code,ui_out=q.run('WORKSPACE_UI_OPEN_ROUTE',['node','--test','--test-reporter=tap',
        'tests/work-area-flow.test.mjs','tests/workspace-navigation-integration.test.mjs',
        'tests/task-draft-startup.test.mjs','tests/workbench-navigation-isolation.test.mjs'],
        cwd=desktop,timeout=300,report=False)
    counts={}
    for key in ('tests','pass','fail','skipped','cancelled','todo'):
        rows=re.findall(r'(?m)^# '+key+r' (\d+)\s*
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
    out=q.root/'setup-output'
    env=dict(q.env)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='protected-history-owner-preview'
    # No migration/upgrade of 0.6.6; test clean installation. Extended
    # modeling is a separate already existing native qualification.
    env.pop('IWXA_AGENT065_MODELING_PYTHON',None)
    env.pop('CARGO_TARGET_DIR',None)
    # The original Setup owner runs Windows PowerShell 5.1. Do not pass
    # module search paths inherited from PowerShell 7's runner shell.
    env.pop('PSModulePath',None)
    if not direct_setup_probe(q,owner,out,artifact,env,'preflight'):return False
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
        '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
        '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
        '-PublicT3CoreRoot',core,'-OriginalQualifiedKernelDist',dist,'-CompiledT3Ui',core/'dist',
        '-OriginalT3OwnerRoot',native,'-PublicAtlasRoot',atlas,'-QualificationKernelCandidate',artifact,'-RequireOriginalT3']
    code,data=q.run('ORIGINAL_SETUP_AND_CLEAN_INSTALL',cmd,env=env,report=False,timeout=10200)
    built=verify_receipt_preflight(out) and verify_setup_build(out,P['agent'],P['agentTree'],P['version'])
    status('PROTECTED_AGENT_SETUP_BUILD','PASS' if built else 'FAIL')
    if built:
        receipt=read_json(out/'logs/private-setup-core-build.json')
        assert receipt['t3_original_kernel_candidate_artifact']==artifact
        assert receipt['t3_original_kernel_release_accepted'] is False
        assembly=read_json(out/'build/original-agent-one-dist-receipt.json')
        assert assembly['original_protected_history_write_activated'] is False
        assert assembly['original_protected_history_read_registered'] is True
        assert assembly['original_runtime_sha256']=='0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e'
        status('ORIGINAL_COMBINED_ONE_DIST','PASS')
        status('PROTECTED_AGENT_SETUP_BYTES',receipt['setup_bytes'])
        status('PROTECTED_AGENT_SETUP_SHA256',receipt['setup_sha256'])
    witness=None
    try:witness=read_json(out/'temporary-installed-fixture/installed-witness.json')
    except (OSError,ValueError):pass
    personal_fields=('installed_original_personal_workspace_catalog_verified',
        'installed_original_personal_workspace_cold_catalog_verified',
        'installed_original_personal_read_only_method_preview_verified')
    personal_ok=(isinstance(witness,dict) and all(witness.get(field) is True for field in personal_fields) and
        all(witness.get(field) is False for field in ('installed_original_personal_saved_method_verified','installed_original_personal_revised_method_cold_verified','installed_original_personal_method_history_verified')))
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
        for key,value in witness_diagnostics(out).items():status(key,value)
        for marker in ('original_t3_qualified_product_one_dist_build_failed','private_setup_core_package_build_failed',
            'private_setup_native_product_package_build_failed','private_setup_core_local_acceptance_failed',
            'private_setup_core_rollback_failed','private_setup_core_installed_runtime_not_verified','private_setup_core_installed_personal_workspace_not_verified','private_setup_core_installed_personal_method_preview_not_verified',
            'private_setup_core_installed_modeling_not_verified','native_candidate_tauri_build_failed',
            'private_setup_core_expected_agent06_consistent_version'):
            if marker in data:status('PROTECTED_AGENT_SETUP_REASON',marker)
        report_native_failure(out,data)
        q.diagnostics('ORIGINAL_SETUP_AND_CLEAN_INSTALL',data)
        if not built and 'private_setup_core_package_build_failed' in data:
            direct_setup_probe(q,owner,out,artifact,env,'replay')
        return False
    result=json.loads(data)
    good=(result['status']=='PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS'
        and result['source_commit']==P['agent'] and result['source_tree']==P['agentTree']
        and result['version']==P['version'] and result['t3_original_kernel_release_accepted'] is False
        and result['setup_sha256']==receipt['setup_sha256']
        and result['native_clean_install_and_repair_accepted'] is True
        and result['native_same_version_repair_rollback_accepted'] is True)
    status('PROTECTED_AGENT_CLEAN_INSTALL','PASS' if good else 'FAIL')
    return good

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-protected-',dir=os.environ['RUNNER_TEMP']))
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
,ui_out)
        if len(rows)==1:counts[key]=int(rows[0]);status('WORKSPACE_UI_'+key.upper(),counts[key])
    ui_ok=code==0 and len(counts)==6 and counts['tests']>0 and counts['pass']==counts['tests'] and not any(counts[k] for k in ('fail','skipped','cancelled','todo'))
    status('WORKSPACE_UI_OPEN_ROUTE','PASS' if ui_ok else 'FAIL')
    if not ui_ok:
        q.node_locations(ui_out)
        return False
    if not do('WORKSPACE_UI_TYPECHECK',['node',desktop/'node_modules/typescript/bin/tsc','--noEmit','--pretty','false'],cwd=desktop):return False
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
    out=q.root/'setup-output'
    env=dict(q.env)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='protected-history-owner-preview'
    # No migration/upgrade of 0.6.6; test clean installation. Extended
    # modeling is a separate already existing native qualification.
    env.pop('IWXA_AGENT065_MODELING_PYTHON',None)
    env.pop('CARGO_TARGET_DIR',None)
    # The original Setup owner runs Windows PowerShell 5.1. Do not pass
    # module search paths inherited from PowerShell 7's runner shell.
    env.pop('PSModulePath',None)
    if not direct_setup_probe(q,owner,out,artifact,env,'preflight'):return False
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
        '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
        '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
        '-PublicT3CoreRoot',core,'-OriginalQualifiedKernelDist',dist,'-CompiledT3Ui',core/'dist',
        '-OriginalT3OwnerRoot',native,'-PublicAtlasRoot',atlas,'-QualificationKernelCandidate',artifact,'-RequireOriginalT3']
    code,data=q.run('ORIGINAL_SETUP_AND_CLEAN_INSTALL',cmd,env=env,report=False,timeout=10200)
    built=verify_receipt_preflight(out) and verify_setup_build(out,P['agent'],P['agentTree'],P['version'])
    status('PROTECTED_AGENT_SETUP_BUILD','PASS' if built else 'FAIL')
    if built:
        receipt=read_json(out/'logs/private-setup-core-build.json')
        assert receipt['t3_original_kernel_candidate_artifact']==artifact
        assert receipt['t3_original_kernel_release_accepted'] is False
        assembly=read_json(out/'build/original-agent-one-dist-receipt.json')
        assert assembly['original_protected_history_write_activated'] is False
        assert assembly['original_protected_history_read_registered'] is True
        assert assembly['original_runtime_sha256']=='0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e'
        status('ORIGINAL_COMBINED_ONE_DIST','PASS')
        status('PROTECTED_AGENT_SETUP_BYTES',receipt['setup_bytes'])
        status('PROTECTED_AGENT_SETUP_SHA256',receipt['setup_sha256'])
    witness=None
    try:witness=read_json(out/'temporary-installed-fixture/installed-witness.json')
    except (OSError,ValueError):pass
    personal_fields=('installed_original_personal_workspace_catalog_verified',
        'installed_original_personal_workspace_cold_catalog_verified',
        'installed_original_personal_read_only_method_preview_verified')
    personal_ok=(isinstance(witness,dict) and all(witness.get(field) is True for field in personal_fields) and
        all(witness.get(field) is False for field in ('installed_original_personal_saved_method_verified','installed_original_personal_revised_method_cold_verified','installed_original_personal_method_history_verified')))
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
        for key,value in witness_diagnostics(out).items():status(key,value)
        for marker in ('original_t3_qualified_product_one_dist_build_failed','private_setup_core_package_build_failed',
            'private_setup_native_product_package_build_failed','private_setup_core_local_acceptance_failed',
            'private_setup_core_rollback_failed','private_setup_core_installed_runtime_not_verified','private_setup_core_installed_personal_workspace_not_verified','private_setup_core_installed_personal_method_preview_not_verified',
            'private_setup_core_installed_modeling_not_verified','native_candidate_tauri_build_failed',
            'private_setup_core_expected_agent06_consistent_version'):
            if marker in data:status('PROTECTED_AGENT_SETUP_REASON',marker)
        report_native_failure(out,data)
        q.diagnostics('ORIGINAL_SETUP_AND_CLEAN_INSTALL',data)
        if not built and 'private_setup_core_package_build_failed' in data:
            direct_setup_probe(q,owner,out,artifact,env,'replay')
        return False
    result=json.loads(data)
    good=(result['status']=='PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS'
        and result['source_commit']==P['agent'] and result['source_tree']==P['agentTree']
        and result['version']==P['version'] and result['t3_original_kernel_release_accepted'] is False
        and result['setup_sha256']==receipt['setup_sha256']
        and result['native_clean_install_and_repair_accepted'] is True
        and result['native_same_version_repair_rollback_accepted'] is True)
    status('PROTECTED_AGENT_CLEAN_INSTALL','PASS' if good else 'FAIL')
    return good

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-protected-',dir=os.environ['RUNNER_TEMP']))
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
