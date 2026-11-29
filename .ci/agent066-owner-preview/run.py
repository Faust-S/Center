"""One owner-preview build. No native Upload or full upgrade qualification."""
import json,os,shutil,sys,tempfile
from pathlib import Path
from admit import admit,CANDIDATE_PIN as PIN,CANDIDATE_TREE as TREE
from delivery_crypto import encrypt_file
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status,git_blob
from release_gate import SETUP_PIN,checkout_setup_owner,verify_receipt_preflight,verify_setup_build,read_json
LOCK='desktop/modeling-native/package-lock.json'
LOCK_BLOB='9da7e581c3bd6041b45499a11deb1571e73d77d0'
def build(q):
    if git_blob((q.src/LOCK).read_bytes())!=LOCK_BLOB:
        status('NATIVE_LOCK','FAIL');return False
    status('NATIVE_LOCK','PASS')
    focused=q.root/'focused'
    (focused/'src').mkdir(parents=True);(focused/'tests').mkdir()
    for path in ('package.json','package-lock.json','src/task-actions-panel.tsx','src/document-readback.ts','src/task-review-readback.ts','tests/single-action-decision.test.mjs','tests/document-readback.test.mjs','tests/task-review-readback.test.mjs'):
        shutil.copy2(q.src/'desktop'/path,focused/path)
    node=shutil.which('node');npm=shutil.which('npm.cmd')
    if not node or not npm:return False
    npmcli=Path(npm).parent/'node_modules/npm/bin/npm-cli.js'
    if q.run('FOCUSED_NPM_CI',[node,npmcli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=focused,timeout=600)[0]:return False
    if q.run('SINGLE_DECISION_TESTS',[node,'--test','tests/single-action-decision.test.mjs','tests/document-readback.test.mjs','tests/task-review-readback.test.mjs'],cwd=focused,timeout=120)[0]:return False
    owner=checkout_setup_owner(q)
    if owner is None:return False
    python=q.venv('installedmodelqa',['qualification/modeling-preparation/requirements.txt'])
    if python is None:return False
    out=q.root/'setup-output'
    env=dict(q.env)
    env['PATH']=str(Path(python).parent)+os.pathsep+env.get('PATH','')
    env['IWXA_AGENT065_MODELING_PYTHON']=str(python)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env.pop('CARGO_TARGET_DIR',None)
    env.pop('IWXA_AGENT066_DIAGNOSTIC_CONTINUE',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
         '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
         '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,'-QualificationBuildOnly']
    code,data=q.run('OWNER_SETUP_BUILD',cmd,env=env,report=False,timeout=7200)
    good=(code==0 and data.strip()=='AGENT065_UPGRADE_CANDIDATE_BUILT_UNQUALIFIED'
          and verify_receipt_preflight(out) and verify_setup_build(out,PIN,TREE,'0.6.6')
          and git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    status('OWNER_SETUP_BUILD','PASS' if good else 'FAIL')
    if not good:
        q.diagnostics('OWNER_SETUP_BUILD',data);return False
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    receipt=read_json(out/'logs/private-setup-core-build.json')
    if receipt.get('setup_bytes')!=setup.stat().st_size:return False
    delivery=Path(os.environ['RUNNER_TEMP'])/'iwxa-agent066-owner-delivery'
    delivery.mkdir(exist_ok=False)
    envelope=delivery/'IWXA-Personal-Agent-0.6.6-owner-4200fff7.iwxae'
    sha,sealed=encrypt_file(setup,envelope,Path(__file__).with_name('delivery-recipient.pem').read_bytes())
    meta={'version':'0.6.6','source_commit':PIN,'source_tree':TREE,'setup_core_commit':SETUP_PIN,
          'status':'BUILT_UNQUALIFIED_OWNER_PREVIEW','product_accepted':False,'installer_sha256':sha,
          'encrypted_sha256':sealed,'manual_upload':'NOT_QUALIFIED',
          'native_upgrade':'NOT_RUN','native_browser_qualification':'NOT_RUN','focused_source_tests':'PASS'}
    (delivery/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    status('OWNER_SETUP_SHA256',sha);status('OWNER_ENVELOPE_SHA256',sealed)
    return True
def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-owner-preview-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        checked=q.checkout(token,PIN,TREE)
        token=''
        if checked:good=build(q)
    except Exception:
        status('OWNER_PREVIEW_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('PRODUCT_ACCEPTED','false');status('MANUAL_UPLOAD','NOT_QUALIFIED')
    status('OWNER_PREVIEW_DELIVERY','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
