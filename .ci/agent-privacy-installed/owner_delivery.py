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

def qualify_personal(q,owner,out,env,python):
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    sandbox=out/'temporary-installed-fixture'
    witness=q.src/'tools/qualify_setup_core_runtime.ps1'
    env=dict(env,IWXA_AGENT06_QUALIFICATION_SCOPE='PERSONAL_RELEASE',
             IWXA_AGENT067_PERSONAL_WORKSPACE_WITNESS='1',
             IWXA_AGENT067_PERSONAL_METHOD_PREVIEW_WITNESS='0',
             IWXA_AGENT067_PERSONAL_METHOD_SAVED_WITNESS='1',
             IWXA_AGENT065_MODELING_PYTHON=str(python))
    # The same original product-neutral installer and private runtime witness
    # used by the earlier release. No source rewrite or substitute GUI.
    code,data=q.run('PERSONAL_RELEASE_INSTALLED',['powershell.exe','-NoLogo','-NoProfile','-NonInteractive',
         '-ExecutionPolicy','Bypass','-File',owner/'installer/windows/qualify-local-bundle.ps1',
         '-Setup',setup,'-ProductId','iwxa.personal-agent','-SandboxRoot',sandbox,
         '-SourceCommit',PIN,'-WitnessScript',witness,'-WitnessTimeoutSeconds','3600'],
         env=env,timeout=4200,report=False)
    try:proof=read_json(sandbox/'installed-witness.json')
    except (OSError,ValueError):proof={}
    fields=PERSONAL_FIELDS+MODELING_FIELDS
    for field in fields:status(field.upper(),'PASS' if proof.get(field) is True else 'NOT_CONFIRMED')
    good=(code==0 and proof.get('status')=='PASS' and proof.get('qualification_scope')=='PERSONAL_RELEASE'
          and proof.get('extended_k03_qualification_executed') is False
          and proof.get('installed_k03_real_source_task_result_restart_verified') is False
          and proof.get('installed_original_personal_read_only_method_preview_verified') is False
          and all(proof.get(field) is True for field in fields)
          and all(marker in data for marker in ('IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS',
              'IWXA_SETUP_LOCAL_REPAIR_AND_CONFIRM_PASS','IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS'))
          and not (sandbox/'application').exists() and (sandbox/'data/uninstall-preservation.fixture').is_file())
    status('PERSONAL_RELEASE_INSTALLED','PASS' if good else 'FAIL')
    if not good:
        for name,value in witness_diagnostics(out).items():status(name,value)
    require(good)
    rollback=out/'temporary-rollback-fixture'
    code,_=q.run('PERSONAL_RELEASE_ROLLBACK',[sys.executable,'-B',q.src/'tools/qualify_setup_core_rollback.py',
        '--setup',setup,'--sandbox-root',rollback,'--source-commit',PIN],env=env,timeout=1800,report=False)
    try:row=read_json(rollback/'rollback-witness.json')
    except (OSError,ValueError):row={}
    good=(code==0 and row.get('status')=='PASS' and row.get('source_commit')==PIN
          and all(row.get(field) is True for field in ROLLBACK_FIELDS))
    status('PERSONAL_RELEASE_ROLLBACK','PASS' if good else 'FAIL')
    require(good)
    return proof,row

def seal(out,assembly,proxy_receipts,personal,rollback,installer_sha):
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
    require(personal.get('status')=='PASS' and all(personal.get(k) is True for k in PERSONAL_FIELDS+MODELING_FIELDS))
    require(rollback.get('status')=='PASS' and rollback.get('source_commit')==PIN
            and all(rollback.get(k) is True for k in ROLLBACK_FIELDS))
    target=folder()
    target.mkdir(exist_ok=False)
    plain,sealed,size=envelope(setup,target/NAME,recipient())
    require(plain==installer_sha)
    (target/(NAME+'.sha256')).write_text(sealed+'\n',encoding='ascii')
    meta={'schema':'IWXA_AGENT068_OWNER_ENCRYPTED_INSTALLER_V1','version':'0.6.8',
          'status':'INSTALLED_QUALIFIED_CANDIDATE_PENDING_INDEPENDENT_ACCEPTANCE',
          'source_commit':PIN,'source_tree':TREE,'bound_core_commit':EXPECTED['workspace_knowledge'],
          'setup_core_commit':SETUP_PIN,'installer_sha256':plain,'encrypted_sha256':sealed,
          'installer_bytes':size,'activation_receipt_sha256':EXPECTED['activationReceiptSha256'],
          'activation_gate_sha256':EXPECTED['activationGateSha256'],
          'socks5':'PASS','http_connect':'PASS','personal_runtime':'PASS','native_modeling':'PASS',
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
