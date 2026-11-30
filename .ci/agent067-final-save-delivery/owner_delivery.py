"""Retain only an owner-encrypted, successfully installed 0.6.7 candidate."""
import hashlib,json,os,sys
from pathlib import Path
from admit import EXPECTED as P
from release_gate import SETUP_PIN,verify_setup_build
existing=Path(__file__).resolve().parents[1]/'agent067-unified'
sys.path.insert(0,str(existing))
from delivery_crypto import encrypt_file,digest_stream,HEADER,MAGIC,MAX_SIZE
RECIPIENT='b9f6f34b406311981ccf68184c1eb7ca958d2893357879f201739195f0e22b60'
NAME='IWXA-Personal-Agent-0.6.7-'+P['agent'][:8]+'.iwxae'

def read_delivery_recipient():
    # Git for Windows can check out PEM with CRLF before the later native
    # build configures autocrlf. The exact original ASCII PEM is LF.
    pem=(existing.parent/'agent066-browser-source'/'delivery-recipient.pem').read_bytes().replace(b'\r\n',b'\n')
    blob=hashlib.sha1(b'blob '+str(len(pem)).encode('ascii')+b'\0'+pem).hexdigest()
    if blob!='bfa7c11398b322563a5211366645193bcd3e31ca' or hashlib.sha256(pem).hexdigest()!=RECIPIENT:
        raise ValueError('OWNER_DELIVERY_RECIPIENT_CHANGED')
    return pem

def preflight_delivery():
    # Fail before fetching private source or compiling the installer if the
    # original recipient, envelope library or output directory is unusable.
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    pem=read_delivery_recipient()
    key=serialization.load_pem_public_key(pem)
    if not isinstance(key,rsa.RSAPublicKey) or key.key_size!=3072:
        raise ValueError('OWNER_DELIVERY_RECIPIENT_INVALID')
    folder=Path(os.environ['RUNNER_TEMP']).resolve()/'iwxa-agent067-owner-delivery'
    if folder.exists() or folder.is_symlink():
        raise ValueError('OWNER_DELIVERY_ALREADY_EXISTS')
    # Exercise the exact original envelope on a harmless synthetic input,
    # in a temporary directory, never on private source or user data.
    import tempfile
    with tempfile.TemporaryDirectory(prefix='iwxa-envelope-preflight-') as tmp:
        plain=Path(tmp)/'fixture'
        sealed=Path(tmp)/'fixture.iwxae'
        plain.write_bytes(b'IWXA installer delivery preflight')
        digest,cipher_digest=encrypt_file(plain,sealed,pem)
        with sealed.open('rb') as f:
            magic,pin,tree,size,sha,nonce,wrapped=HEADER.unpack(f.read(HEADER.size))
            if not (magic==MAGIC and pin==P['agent'].encode() and tree==P['agentTree'].encode()
                and size==plain.stat().st_size and sha.hex()==digest
                and sealed.stat().st_size==HEADER.size+size+16):
                raise ValueError('OWNER_DELIVERY_ENVELOPE_INVALID')
            f.seek(0)
            if digest_stream(f)!=cipher_digest:
                raise ValueError('OWNER_DELIVERY_DIGEST_CHANGED')
    print('OWNER_DELIVERY_PREFLIGHT=PASS',flush=True)

def seal_installed_setup(q,out,receipt,witness,result,assembly):
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    required=('installed_original_personal_workspace_catalog_verified',
      'installed_original_personal_workspace_cold_catalog_verified',
      'installed_original_personal_saved_method_verified',
      'installed_original_personal_revised_method_cold_verified',
      'installed_original_personal_method_history_verified',
      'installed_real_qwen_task_review_verified','installed_real_qwen_result_restart_verified',
      'installed_real_qwen_independent_import_verified',
      'installed_real_qwen_native_gui_result_verified','installed_real_qwen_native_gui_submit_review_verified',
      'installed_real_qwen_native_gui_cold_import_verified')
    if not (verify_setup_build(out,P['agent'],P['agentTree'],'0.6.7')
        and setup.is_file() and not setup.is_symlink()
        and witness.get('status')=='PASS' and all(witness.get(k) is True for k in required)
        and result.get('native_clean_install_and_repair_accepted') is True
        and result.get('native_same_version_repair_rollback_accepted') is True
        and assembly.get('original_protected_activation_receipt_sha256')==P['activationReceiptSha256']
        and assembly.get('original_protected_activation_gate_sha256')==P['activationGateSha256']):
        raise ValueError('OWNER_DELIVERY_NOT_QUALIFIED')
    pem=read_delivery_recipient()
    folder=Path(os.environ['RUNNER_TEMP']).resolve()/'iwxa-agent067-owner-delivery'
    folder.mkdir()
    envelope=folder/NAME
    plain,sealed=encrypt_file(setup,envelope,pem)
    if plain!=receipt['setup_sha256'] or plain!=result['setup_sha256']:
        raise ValueError('OWNER_DELIVERY_INSTALLER_CHANGED')
    with envelope.open('rb') as f:
        magic,pin,tree,size,sha,nonce,wrapped=HEADER.unpack(f.read(HEADER.size))
        if not (magic==MAGIC and pin==P['agent'].encode() and tree==P['agentTree'].encode()
            and size==setup.stat().st_size and 1<=size<=MAX_SIZE and sha.hex()==plain
            and envelope.stat().st_size==HEADER.size+size+16):
            raise ValueError('OWNER_DELIVERY_ENVELOPE_INVALID')
        f.seek(0)
        if digest_stream(f)!=sealed:raise ValueError('OWNER_DELIVERY_DIGEST_CHANGED')
    (folder/(NAME+'.sha256')).write_text(sealed+'\n',encoding='ascii')
    metadata={'schema':'IWXA_AGENT067_OWNER_ENCRYPTED_INSTALLER_V1','version':'0.6.7',
      'status':'INSTALLED_QUALIFIED_CANDIDATE_PENDING_INDEPENDENT_ACCEPTANCE',
      'source_commit':P['agent'],'source_tree':P['agentTree'],'bound_core_commit':P['core'],
      'setup_core_commit':SETUP_PIN,'installer_sha256':plain,'encrypted_sha256':sealed,
      'installer_bytes':size,'activation_receipt_sha256':P['activationReceiptSha256'],
      'activation_gate_sha256':P['activationGateSha256'],
      'clean_install':'PASS','saved_method':'PASS','cold_revision':'PASS','method_history':'PASS',
      'interrupted_protected_write_recovery':'NOT_RUN','independent_final_acceptance':'NOT_RUN',
      'product_accepted':False,'publication_authorized':False,'plaintext_uploaded':False}
    (folder/'metadata.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    if {p.name for p in folder.iterdir()}!={NAME,NAME+'.sha256','metadata.json'}:
        raise ValueError('OWNER_DELIVERY_UNEXPECTED_FILE')
    print('OWNER_DELIVERY_SETUP_SHA256='+plain,flush=True)
    print('OWNER_DELIVERY_ENVELOPE_SHA256='+sealed,flush=True)
    return True
