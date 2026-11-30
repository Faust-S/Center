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
    pem=(existing/'delivery-recipient.pem').read_text(encoding='ascii').encode('ascii')
    if hashlib.sha256(pem).hexdigest()!=RECIPIENT:
        raise ValueError('OWNER_DELIVERY_RECIPIENT_CHANGED')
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
