"""Owner-only encrypted delivery of the exact installer qualified in this run."""
import hashlib,json,os,shutil,sys,tempfile
from pathlib import Path
from admit import PIN,TREE,EXPECTED
from release_gate import SETUP_PIN,verify_setup_build,read_json,witness_diagnostics
from qualify import status,git_blob

PARENT=Path(__file__).resolve().parents[1]
CRYPTO=PARENT/'agent067-unified'/'delivery_crypto.py'
RECIPIENT=PARENT/'agent066-browser-source'/'delivery-recipient.pem'
RECIPIENT_SHA='b9f6f34b406311981ccf68184c1eb7ca958d2893357879f201739195f0e22b60'
CRYPTO_BLOB='a729e4587a8659af09fc4af67430cae2437f56c8'
FOLDER='iwxa-agent068-owner-delivery'
NAME='IWXA-Personal-Agent-0.6.8-'+PIN[:8]+'.iwxae'

def require(ok):
    if not ok:raise ValueError('OWNER_DELIVERY_GATE_FAILED')

def folder():
    return Path(os.environ['RUNNER_TEMP']).resolve()/FOLDER

def recipient():
    pem=RECIPIENT.read_bytes().replace(b'\r\n',b'\n')
    require(git_blob(pem)=='bfa7c11398b322563a5211366645193bcd3e31ca' and hashlib.sha256(pem).hexdigest()==RECIPIENT_SHA)
    return pem

def crypto():
    require(git_blob(CRYPTO.read_bytes().replace(b'\r\n',b'\n'))==CRYPTO_BLOB)
    sys.path.insert(0,str(CRYPTO.parent))
    try:
        import delivery_crypto as module
    finally:
        sys.path.pop(0)
    require(Path(module.__file__).resolve()==CRYPTO.resolve() and module.PIN==PIN and module.TREE==TREE)
    return module

def envelope(source,target,pem):
    c=crypto()
    plain,sealed=c.encrypt_file(source,target,pem)
    with target.open('rb') as f:
        magic,pin,tree,size,sha,nonce,wrapped=c.HEADER.unpack(f.read(c.HEADER.size))
        require(magic==c.MAGIC and pin==PIN.encode() and tree==TREE.encode()
                and size==source.stat().st_size and 1<=size<=c.MAX_SIZE
                and sha.hex()==plain and target.stat().st_size==c.HEADER.size+size+16)
        f.seek(0)
        require(c.digest_stream(f)==sealed)
    return plain,sealed,size

def preflight():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    pem=recipient()
    key=serialization.load_pem_public_key(pem)
    require(isinstance(key,rsa.RSAPublicKey) and key.key_size==3072)
    require(not folder().exists() and not folder().is_symlink())
    with tempfile.TemporaryDirectory(prefix='iwxa-delivery-preflight-') as tmp:
        source=Path(tmp)/'synthetic'
        source.write_bytes(b'IWXA 0.6.8 owner delivery preflight')
        plain,sealed,size=envelope(source,Path(tmp)/'synthetic.iwxae',pem)
        require(plain==hashlib.sha256(source.read_bytes()).hexdigest() and size==source.stat().st_size)
    status('OWNER_DELIVERY_PREFLIGHT','PASS')

PERSONAL_FIELDS=(
    'core_ready_first','installed_native_cold_launch_verified',
    'installed_start_menu_shortcut_verified','native_window_opened',
    'core_ready_after_restart','clean_stop','isolated_runtime_profile',
    'installed_task_draft_restart_verified','installed_native_gui_task_draft_saved',
    'installed_native_gui_task_draft_reopened','installed_core_readbacks_after_restart_verified',
    'installed_real_qwen_task_review_verified','installed_real_qwen_result_restart_verified',
    'installed_real_qwen_independent_import_verified','installed_real_qwen_native_gui_result_verified',
    'installed_real_qwen_native_gui_submit_review_verified','installed_real_qwen_native_gui_cold_import_verified',
    'installed_original_personal_workspace_catalog_verified',
    'installed_original_personal_workspace_cold_catalog_verified',
    'installed_original_personal_saved_method_verified',
    'installed_original_personal_revised_method_cold_verified',
    'installed_original_personal_method_history_verified')
MODELING_FIELDS=('installed_native_modeling_verified','installed_native_modeling_cold_readback_verified',
                 'installed_native_modeling_gui_verified','installed_native_modeling_live_verified')
ROLLBACK_FIELDS=('native_install_verified','same_version_repair_verified','rollback_restored_previous',
                 'installed_file_identity_after_rollback','uninstall_preserved_user_data')


PERSONAL_PHASES=frozenset((
    'PERSONAL_LOCAL_MODE','PERSONAL_GUI_OPEN','PERSONAL_ORIGINAL_READBACK',
    'PERSONAL_COMPLETE_STOP','PERSONAL_COLD_START','PERSONAL_COLD_GUI','PERSONAL_COLD_READBACK'))
PERSONAL_STAGES=frozenset((
    'LOCAL_MODE','WORKSPACE_NAVIGATION','OPEN_ORIGINAL_HOST','ORIGINAL_CATALOG','CATALOG_READBACK',
    'METHOD_EDITOR_OPEN','METHOD_FIRST_STAGE','METHOD_PROJECT_NAME','METHOD_PROJECT_OBJECTIVE',
    'METHOD_FIRST_NAME','METHOD_FIRST_INSTRUCTION','METHOD_SECOND_STAGE','METHOD_SECOND_NAME',
    'METHOD_SECOND_INSTRUCTION','METHOD_DEPENDENCY','METHOD_STRUCTURE','METHOD_SAVED_READBACK',
    'METHOD_SAVED_OPEN','METHOD_SAVE_CREATE','METHOD_SAVE_REVISION','METHOD_HISTORY_COLD',
    'METHOD_SAVE_ACK_WAIT','METHOD_SAVED_REVISION','METHOD_SAVED_PREVIEW'))
PERSONAL_REASONS=frozenset((
    'AGENT_NATIVE_GUI_PROCESS_EXITED','AGENT_NATIVE_GUI_BUTTON_NOT_CLICKABLE',
    'AGENT_NATIVE_GUI_ACTION_BUTTON_UNAVAILABLE','AGENT_NATIVE_GUI_HARNESS_COMBO_UNAVAILABLE',
    'AGENT_NATIVE_PERSONAL_METHOD_FIELD_MISSING','AGENT_NATIVE_PERSONAL_METHOD_FOCUS_UNCONFIRMED',
    'AGENT_NATIVE_PERSONAL_METHOD_FIELD_READBACK_MISMATCH','AGENT_NATIVE_PERSONAL_METHOD_SECOND_STAGE_MISSING',
    'AGENT_NATIVE_PERSONAL_METHOD_PREVIEW_NOT_CONFIRMED','AGENT_NATIVE_PERSONAL_METHOD_DEPENDENCY_NOT_CONFIRMED',
    'AGENT_NATIVE_PERSONAL_METHOD_UNEXPECTED_WRITE','AGENT_NATIVE_PERSONAL_METHOD_CATALOG_UNAVAILABLE',
    'AGENT_NATIVE_PERSONAL_METHOD_CATALOG_READBACK_MISSING','AGENT_NATIVE_PERSONAL_LOCAL_MODE_UNAVAILABLE',
    'AGENT_NATIVE_PERSONAL_COLD_CREATE_OFFERED','AGENT_NATIVE_PERSONAL_FIXTURE_INVALID',
    'AGENT_NATIVE_PERSONAL_METHOD_SAVED_READBACK_MISSING','AGENT_NATIVE_PERSONAL_METHOD_REVISION_MISSING',
    'AGENT_NATIVE_PERSONAL_METHOD_IDENTITY_CHANGED','AGENT_NATIVE_PERSONAL_METHOD_WRITE_PHASE_INVALID',
    'AGENT_NATIVE_PERSONAL_METHOD_HISTORY_STALE','AGENT_NATIVE_PERSONAL_METHOD_HISTORY_READBACK_MISSING',
    'AGENT_NATIVE_PERSONAL_METHOD_ORIGINAL_OPERATION_REFUSED',
    'AGENT_NATIVE_PERSONAL_METHOD_REVISION_WITHOUT_CONFIRMATION',
    'AGENT_NATIVE_PERSONAL_METHOD_PENDING_TIMEOUT','AGENT_NATIVE_PERSONAL_METHOD_BUSY_TIMEOUT',
    'AGENT_NATIVE_GUI_HARNESS_OPTION_INVALID','AGENT_NATIVE_GUI_HARNESS_FOCUS_UNCONFIRMED',
    'AGENT_NATIVE_GUI_HARNESS_OPTION_NOT_SELECTED','OTHER'))
SETUP_REASONS=(
    'SETUP_LOCAL_OPERATION_TIMEOUT','SETUP_LOCAL_WITNESS_TIMEOUT','SETUP_LOCAL_WITNESS_EXIT_FAILED',
    'SETUP_LOCAL_WITNESS_RECEIPT_MISSING','SETUP_LOCAL_WITNESS_READBACK_INVALID',
    'SETUP_LOCAL_EXISTING_PRODUCT_MUST_NOT_BE_REPLACED','SETUP_LOCAL_SANDBOX_MUST_NOT_EXIST',
    'SETUP_LOCAL_PRODUCT_IDENTITY_INVALID','SETUP_LOCAL_SOURCE_IDENTITY_INVALID',
    'SETUP_LOCAL_ACTIVATION_INVALID','SETUP_LOCAL_ON_DISK_IDENTITY_INVALID',
    'SETUP_LOCAL_LOCATION_READBACK_INVALID','SETUP_LOCAL_WITNESS_FILE_MISSING',
    'SETUP_LOCAL_REPAIR_NOT_ACTIVATED','SETUP_LOCAL_REPAIR_READBACK_INVALID',
    'SETUP_LOCAL_REPAIR_CONFIRM_OR_USER_DATA_LOST','SETUP_LOCAL_UNINSTALL_OR_DATA_LOSS',
    'SETUP_LOCAL_OWNED_INSTALLATION_REQUIRES_INSPECTION',
    'agent_setup_runtime_sandbox_scope_invalid','agent_setup_runtime_install_receipt_missing',
    'agent_setup_runtime_install_receipt_invalid','agent_setup_runtime_managed_python_missing',
    'agent_setup_runtime_control_missing','agent_setup_runtime_qualification_scope_invalid',
    'agent_setup_start_menu_location_unavailable','agent_setup_runtime_qualification_port_unavailable',
    'agent_setup_runtime_touched_real_current_install','agent_setup_runtime_touched_real_storage_authority',
    'agent_setup_runtime_touched_real_legacy_current_install','agent_setup_runtime_touched_real_legacy_storage_authority')

def personal_diagnostics(proof,data,code):
    # Only enumerated tokens, never raw output, paths or user records.
    out={'PERSONAL_SETUP_EXIT':code,'PERSONAL_PROOF_PRESENT':'YES' if proof else 'NO'}
    for reason in SETUP_REASONS:
        if reason in data:out['PERSONAL_SETUP_REASON_'+str(SETUP_REASONS.index(reason))]=reason
    if not isinstance(proof,dict):return out
    phase=proof.get('phase')
    if isinstance(phase,str) and phase in PERSONAL_PHASES:
        out['PERSONAL_WITNESS_PHASE']=phase
    for key,allowed,label in (
        ('personal_stage',PERSONAL_STAGES,'PERSONAL_WITNESS_STAGE'),
        ('personal_reason',PERSONAL_REASONS,'PERSONAL_WITNESS_REASON'),
        ('personal_input_phase',frozenset(('NOT_STARTED','FIND','FOCUS','TYPE','READBACK','BLUR','COMMITTED_READBACK','COMPLETE')),'PERSONAL_WITNESS_INPUT_PHASE')):
        value=proof.get(key)
        if isinstance(value,str) and value in allowed:out[label]=value
    return out

def personal_pass(proof,data,code,removed,preserved):
    return (isinstance(proof,dict) and code==0 and proof.get('status')=='PASS'
          and proof.get('qualification_scope')=='PERSONAL_RELEASE'
          and proof.get('extended_k03_qualification_executed') is False
          and proof.get('installed_k03_real_source_task_result_restart_verified') is False
          and proof.get('installed_original_personal_read_only_method_preview_verified') is False
          and all(proof.get(field) is True for field in PERSONAL_FIELDS+MODELING_FIELDS)
          and all(marker in data for marker in ('IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS',
              'IWXA_SETUP_LOCAL_REPAIR_AND_CONFIRM_PASS','IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS'))
          and removed is True and preserved is True)

def qualify_rollback(q,out,env):
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    rollback=out/'temporary-rollback-fixture'
    code,data=q.run('PERSONAL_RELEASE_ROLLBACK',[sys.executable,'-B',q.src/'tools/qualify_setup_core_rollback.py',
        '--setup',setup,'--sandbox-root',rollback,'--source-commit',PIN],env=env,timeout=1800,report=False)
    try:row=read_json(rollback/'rollback-witness.json')
    except (OSError,ValueError):row={}
    good=(code==0 and row.get('status')=='PASS' and row.get('source_commit')==PIN
          and all(row.get(field) is True for field in ROLLBACK_FIELDS))
    status('PERSONAL_RELEASE_ROLLBACK','PASS' if good else 'FAIL')
    require(good)
    return row

def qualify_personal(q,owner,out,env,python):
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    sandbox=out/'temporary-installed-fixture'
    witness=q.src/'tools/qualify_setup_core_runtime.ps1'
    env={k:v for k,v in env.items() if not k.startswith('IWXA_PRIVACY_')}
    env.update(IWXA_AGENT06_QUALIFICATION_SCOPE='PERSONAL_RELEASE',
             IWXA_AGENT067_PERSONAL_WORKSPACE_WITNESS='1',
             IWXA_AGENT067_PERSONAL_METHOD_PREVIEW_WITNESS='0',
             IWXA_AGENT067_PERSONAL_METHOD_SAVED_WITNESS='1',
             IWXA_AGENT065_MODELING_PYTHON=str(python))
    code,data=q.run('PERSONAL_RELEASE_INSTALLED',['powershell.exe','-NoLogo','-NoProfile','-NonInteractive',
         '-ExecutionPolicy','Bypass','-File',owner/'installer/windows/qualify-local-bundle.ps1',
         '-Setup',setup,'-ProductId','iwxa.personal-agent','-SandboxRoot',sandbox,
         '-SourceCommit',PIN,'-WitnessScript',witness,'-WitnessTimeoutSeconds','3600'],
         env=env,timeout=4200,report=False)
    try:proof=read_json(sandbox/'installed-witness.json')
    except (OSError,ValueError):proof={}
    if not isinstance(proof,dict):proof={}
    for field in PERSONAL_FIELDS+MODELING_FIELDS:
        status(field.upper(),'PASS' if proof.get(field) is True else 'NOT_CONFIRMED')
    good=personal_pass(proof,data,code,not (sandbox/'application').exists(),
                      (sandbox/'data/uninstall-preservation.fixture').is_file())
    status('PERSONAL_RELEASE_INSTALLED','PASS' if good else 'FAIL')
    if not good:
        for name,value in personal_diagnostics(proof,data,code).items():status(name,value)
        for name,value in witness_diagnostics(out).items():status(name,value)
    return proof,good

def seal(out,assembly,proxy_receipts,personal,personal_good,rollback,installer_sha):
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    require(verify_setup_build(out,PIN,TREE,'0.6.8') and setup.is_file() and not setup.is_symlink())
    receipt=read_json(out/'logs/private-setup-core-build.json')
    require(receipt['setup_sha256']==installer_sha and receipt['version']=='0.6.8')
    require(assembly.get('original_protected_history_write_activated') is True
            and assembly.get('original_protected_activation_receipt_sha256')==EXPECTED['activationReceiptSha256']
            and assembly.get('original_protected_activation_gate_sha256')==EXPECTED['activationGateSha256'])
    require(type(proxy_receipts) is dict and set(proxy_receipts)=={'socks5','http'})
    for scheme,row in proxy_receipts.items():
        require(row.get('status')=='PASS' and row.get('source_commit')==PIN
                and row.get('source_tree')==TREE and row.get('scheme')==scheme
                and row.get('native_gui')=='PASS' and row.get('proxy_gui')=='PASS')
    require(type(personal_good) is bool and isinstance(personal,dict))
    if personal_good:
        require(personal.get('status')=='PASS' and all(personal.get(k) is True for k in PERSONAL_FIELDS+MODELING_FIELDS))
    require(rollback.get('status')=='PASS' and rollback.get('source_commit')==PIN
            and all(rollback.get(k) is True for k in ROLLBACK_FIELDS))
    target=folder()
    target.mkdir(exist_ok=False)
    plain,sealed,size=envelope(setup,target/NAME,recipient())
    require(plain==installer_sha)
    (target/(NAME+'.sha256')).write_text(sealed+'\n',encoding='ascii')
    meta={'schema':'IWXA_AGENT068_OWNER_ENCRYPTED_INSTALLER_V1','version':'0.6.8',
          'status':('INSTALLED_QUALIFIED_CANDIDATE_PENDING_INDEPENDENT_ACCEPTANCE' if personal_good else 'PROXY_QUALIFIED_OWNER_PREVIEW_PERSONAL_RUNTIME_NOT_ACCEPTED'),
          'source_commit':PIN,'source_tree':TREE,'bound_core_commit':EXPECTED['workspace_knowledge'],
          'setup_core_commit':SETUP_PIN,'installer_sha256':plain,'encrypted_sha256':sealed,
          'installer_bytes':size,'activation_receipt_sha256':EXPECTED['activationReceiptSha256'],
          'activation_gate_sha256':EXPECTED['activationGateSha256'],
          'socks5':'PASS','http_connect':'PASS','personal_runtime':'PASS' if personal_good else 'NOT_ACCEPTED',
          'native_modeling':'PASS' if personal_good else 'NOT_CONFIRMED',
          'same_version_rollback':'PASS','full_network_coverage':'NOT_RUN',
          'full_source_regression':'NOT_RUN_THIS_JOB','independent_final_acceptance':'NOT_RUN',
          'product_accepted':False,'publication_authorized':False,'plaintext_uploaded':False}
    (target/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    require({p.name for p in target.iterdir()}=={NAME,NAME+'.sha256','metadata.json'})
    status('OWNER_DELIVERY_SETUP_SHA256',plain)
    status('OWNER_DELIVERY_ENVELOPE_SHA256',sealed)
    status('OWNER_ENCRYPTED_INSTALLER','PASS')
    return True

def discard():
    target=folder()
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
