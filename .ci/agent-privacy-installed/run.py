"""Qualify exact ordinary Agent installer and retain only owner-encrypted ciphertext."""
import hashlib,json,os,re,sys,tempfile
from pathlib import Path
from admit import admit,PIN,TREE,EXPECTED
from gui_gate import make_cert,read_small,verify_flow,isolation_result,diagnostic,observation
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status,git_blob
from release_gate import SETUP_PIN,checkout_setup_owner,verify_receipt_preflight,verify_setup_build,read_json
from protected_inputs import checkout_inputs,prepare_inputs
from protected_gate import verify_assembly,verify_manifest
from native_open_gate import read_native_open_failure
from owner_delivery import preflight,qualify_personal,qualify_rollback,seal,discard

LOCK='desktop/modeling-native/package-lock.json'
LOCK_BLOB='9da7e581c3bd6041b45499a11deb1571e73d77d0'
FEATURE='default'
EXES=('IWXA Personal Agent.exe','desktop/bin/IWXA Personal.exe')
BUILD_LABEL='AGENT068_PRIVACY_CANDIDATE_BUILT_UNQUALIFIED'

def require(ok):
    if not ok:raise ValueError('qualification_failed')

def check(label,ok):
    status(label,'PASS' if ok else 'FAIL')
    require(ok)

def sha256_file(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):digest.update(data)
    return digest.hexdigest()

def verify_native_manifest(manifest,digest,assembly):
    if (type(manifest) is not dict or manifest.get('source_commit')!=PIN or manifest.get('source_tree')!=TREE
            or manifest.get('desktop_native_included') is not True
            or manifest.get('browser_mcp_included') is not True
            or manifest.get('t3_original_one_dist_included') is not True
            or manifest.get('t3_original_signer_included') is not True
            or not verify_manifest(manifest,assembly)
            or manifest.get('personal_credentials_embedded') is not False):
        return False
    rows=manifest.get('files')
    if type(rows) is not list:return False
    for name in EXES:
        entries=[row for row in rows if type(row) is dict and row.get('path')==name]
        if len(entries)!=1 or entries[0].get('sha256')!=digest:return False
    return True

def node_source(q,label,files,expected):
    code,data=q.run(label,['node','--test','--test-reporter=tap',*files],cwd=q.src/'desktop',timeout=180,report=False)
    counts={}
    for line in data.splitlines():
        match=re.fullmatch(r'# (tests|pass|fail|cancelled|skipped|todo) ([0-9]+)',line.strip())
        if match:
            require(match[1] not in counts)
            counts[match[1]]=int(match[2])
    check(label,code==0 and counts=={'tests':expected,'pass':expected,'fail':0,'cancelled':0,'skipped':0,'todo':0})
    status(label+'_TESTS',expected)

def python_source(q,label,name,expected):
    code,data=q.run(label,[sys.executable,'-B','-m','unittest','discover','-s','tests','-p',name],
                    timeout=120,report=False)
    check(label,code==0 and re.search(r'(?m)^Ran '+str(expected)+r' tests in [0-9.]+s\s*$',data)
          and re.search(r'(?m)^OK\s*$',data) and 'skipped=' not in data)
    status(label+'_TESTS',expected)

def source_checks(q):
    node_source(q,'SETUP_PRIVACY_SOURCE',[
        'tests/native-setup-privacy-qualification.test.mjs','tests/native-setup-optional-args.test.mjs',
        'tests/native-setup-personal-release-scope.test.mjs','tests/native-setup-proxy-gui.test.mjs'],13)
    node_source(q,'BROWSER_OPEN_NODE_SOURCE',['tests/browser-policy.test.mjs','tests/browser-pane-model.test.mjs'],53)
    node_source(q,'BROWSER_PRIVACY_TRANSITION_SOURCE',['tests/browser-privacy-transition.test.mjs'],11)
    python_source(q,'INSTALLED_PROXY_EVIDENCE_SOURCE','test_installed_proxy_gui_evidence.py',11)
    python_source(q,'WINDOWS_HELPER_SOURCE','test_browser_helper_lifetime.py',8)
    python_source(q,'BROWSER_NATIVE_REJECTION_SOURCE','test_browser_partition_transport.py',9)
    python_source(q,'PERSONAL_WORKSPACE_UNIT','test_agent067_installed_personal_workspace.py',3)
    code,data=q.run('NATIVE_PRODUCT_VERSION',[sys.executable,'-B','-c',"from pathlib import Path; from tools.build_setup_core_release import read_native_product_version; print(read_native_product_version(Path('.')))"],timeout=60,report=False)
    check('NATIVE_PRODUCT_VERSION',code==0 and data.strip()=='0.6.8')
    for label,path in (('OUTER','tools/build_setup_core_windows_candidate.ps1'),('INNER','qualification/phase1/build_native_windows_setup_candidate.ps1'),('GUI','tools/qualify_setup_core_browser_gui.ps1')):
        # PowerShell parses source but never executes the script in this gate.
        env=dict(q.env);env['IWXA_PS_PARSE_PATH']=str(q.src/path)
        code,_=q.run('PS_PARSE_'+label,
            ['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-Command',
             "$t=$null;$e=$null;$null=[System.Management.Automation.Language.Parser]::ParseFile($env:IWXA_PS_PARSE_PATH,[ref]$t,[ref]$e);if($e.Count -ne 0){exit 1}"],
            env=env,timeout=60,report=False)
        check('SETUP_PS_PARSE_'+label,code==0)

def build_install(q,python,core,t2,native_owner):
    check('NATIVE_LOCK',git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    owner=checkout_setup_owner(q)
    require(owner is not None)
    inputs=prepare_inputs(q,core,t2,native_owner)
    require(inputs)
    dist,activation=inputs
    out=q.root/'setup-output'
    env=dict(q.env)
    env['PATH']=str(Path(python).parent)+os.pathsep+env.get('PATH','')
    env['IWXA_AGENT065_MODELING_PYTHON']=str(python)
    env['IWXA_AGENT06_QUALIFICATION_SCOPE']='PERSONAL_RELEASE'
    env['QUALIFICATION_GROUP']='privacy-installed'
    env.pop('CARGO_TARGET_DIR',None)
    env.pop('PSModulePath',None)
    env.pop('IWXA_AGENT066_DIAGNOSTIC_CONTINUE',None)
    cmd=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
         '-File',q.src/'tools/build_setup_core_windows_candidate.ps1','-CenterRoot',owner,
         '-CenterCommit',SETUP_PIN,'-ReleaseCacheRoot',q.root/'release-cache','-OutputRoot',out,
         '-PublicT3CoreRoot',core,'-OriginalQualifiedKernelDist',dist,'-CompiledT3Ui',core/'dist',
         '-OriginalT3OwnerRoot',native_owner,'-ProtectedProjectProcessActivationReceipt',activation,
         '-RequireOriginalT3','-QualificationBuildOnly','-QualificationPrivacyBrowser']
    code,data=q.run('PRIVACY_SETUP_BUILD',cmd,env=env,report=False,timeout=9000)
    good=(code==0 and data.strip()==BUILD_LABEL and verify_receipt_preflight(out)
          and verify_setup_build(out,PIN,TREE,'0.6.8'))
    if not good:
        for marker in ('private_setup_privacy_build_scope_denied','native_candidate_privacy_scope_denied',
           'native_candidate_privacy_protected_t3_unverified','native_candidate_privacy_protected_t3_payload_unverified',
           'private_setup_privacy_native_build_unverified','private_setup_native_product_package_build_failed',
           'native_candidate_tauri_build_failed','native_candidate_desktop_dependencies_failed',
           'original_t3_g4_candidate_not_installed','private_setup_core_package_build_failed'):
            if marker in data:status('SETUP_BUILD_REASON',marker)
    check('PRIVACY_SETUP_BUILD',good)
    # Original application target, already compiled by the same candidate
    # pipeline. Execute its actual browser unit tests before the installed
    # UIA route. Do not expose individual private Rust test output.
    native=out/'build/native-desktop/src-tauri'
    for label,module,count in (
            ('BROWSER_OPEN_RUST','browser_pane::tests',11),
            ('BROWSER_AUTH_RUST','browser_proxy_native_auth::tests',2),
            ('BROWSER_ARGUMENTS_RUST','browser_environment_args::tests',3)):
        code,data=q.run(label,['cargo','test','--locked','--quiet','--bin','iwxa-personal',module],
            cwd=native,env=env,timeout=1800,report=False)
        check(label,code==0 and re.search(r'test result: ok\. '+str(count)+r' passed; 0 failed; 0 ignored;',data))
        status(label+'_TESTS',count)
    assembly=read_json(out/'build/original-agent-one-dist-receipt.json')
    check('EXACT_BOUND_ONE_DIST',verify_assembly(assembly,EXPECTED['activationReceiptSha256'],EXPECTED['activationGateSha256']))
    proof=read_json(out/'logs/privacy-native-build.json')
    binary=out/'build/native-desktop/src-tauri/target/release/iwxa-personal.exe'
    digest=sha256_file(binary)
    check('PRIVACY_FEATURE_BYTES',proof=={'schema':'IWXA_PRIVACY_NATIVE_BUILD/1','source_commit':PIN,
            'source_tree':TREE,'feature':FEATURE,'native_sha256':digest,
            'activation_receipt_sha256':EXPECTED['activationReceiptSha256']})
    manifest=read_json(out/'build/package/bootstrap/package-manifest.json')
    check('ORIGINAL_PACKAGE_READBACK',verify_native_manifest(manifest,digest,assembly))
    env.update({'IWXA_PRIVACY_BUILD_SHA256':digest,'IWXA_PRIVACY_BUILD_PIN':PIN,'IWXA_PRIVACY_BUILD_TREE':TREE,
        'IWXA_PRIVACY_ACTIVATION_RECEIPT_SHA256':EXPECTED['activationReceiptSha256'],
        'IWXA_PRIVACY_ACTIVATION_GATE_SHA256':EXPECTED['activationGateSha256'],
        'IWXA_PRIVACY_ACTIVATION_FILE_SHA256':assembly['original_protected_activation_file_sha256']})
    certdir=q.root/'gui-certificate';certdir.mkdir()
    pem,key,der,thumb=make_cert(certdir)
    env.update({'IWXA_PRIVACY_FIXTURE_SOURCE':str(q.src),'IWXA_PRIVACY_FIXTURE_PYTHON':sys.executable,
        'IWXA_PRIVACY_FIXTURE_PEM':str(pem),'IWXA_PRIVACY_FIXTURE_KEY':str(key),
        'IWXA_PRIVACY_FIXTURE_DER':str(der),'IWXA_PRIVACY_FIXTURE_THUMB':thumb})
    setup=out/'IWXA-Private-SetupCore-Candidate.exe'
    witness=Path(__file__).with_name('installed-readback.ps1').resolve()
    installer_sha=sha256_file(setup)
    outcomes=[]
    proxy_receipts={}
    # SOCKS5 first, then HTTP on the identical built candidate. Never count
    # the old PASS as a new installed proof. No automatic retry.
    status('PRIOR_HTTP_RUN',EXPECTED['prior_http_run'])
    status('PRIOR_SOCKS5_RUN',EXPECTED['prior_socks5_run'])
    for scheme,label in (('socks5','SOCKS5'),('http','HTTP_CONNECT')):
        if outcomes and not all(outcomes):
            status('INSTALLED_PROXY_'+label,'BLOCKED_BY_FIRST_INSTALL')
            break
        sandbox=out/('installed-fixture-'+scheme)
        case_env=dict(env,IWXA_PRIVACY_FIXTURE_SCHEME=scheme)
        code,data=q.run('PRIVACY_CLEAN_INSTALL_'+label,['powershell.exe','-NoLogo','-NoProfile','-NonInteractive',
            '-ExecutionPolicy','Bypass','-File',owner/'installer/windows/qualify-local-bundle.ps1',
            '-Setup',setup,'-ProductId','iwxa.personal-agent','-SandboxRoot',sandbox,
            '-SourceCommit',PIN,'-WitnessScript',witness,'-WitnessTimeoutSeconds','2400'],
            env=case_env,timeout=3000,report=False)
        bytes_ok=read_small(sandbox/'installed-bytes.json')=={'schema':'IWXA_PRIVACY_INSTALLED_BYTES/1',
            'status':'PASS','source_commit':PIN,'source_tree':TREE,'native_sha256':digest,
            'both_launchers_verified':True,'browser_mcp_included':True,'original_one_dist_included':True,
            'original_protected_activation_verified':True,'activation_receipt_sha256':EXPECTED['activationReceiptSha256'],
            'native_gui':'NOT_RUN','proxy_gui':'NOT_RUN'}
        status('INSTALLED_FEATURE_BYTES_'+label,'PASS' if bytes_ok else 'FAIL')
        prep,cleanup=isolation_result(sandbox/('proxy-isolation-'+scheme+'-status.txt'))
        status('WINDOWS_PREP_'+label+'_RESULT',prep)
        status('WINDOWS_PREP_'+label+'_CLEANUP',cleanup)
        for key,value in observation(read_small(sandbox/'webview-observation.json')).items():
            status('WEBVIEW_'+key.upper(),value)
        gui=read_small(sandbox/('proxy-gui-'+scheme+'-result.json'))
        stage,detail=diagnostic(gui)
        status('INSTALLED_PROXY_'+label+'_STAGE',stage)
        status('INSTALLED_PROXY_'+label+'_DETAIL',detail)
        native=read_native_open_failure(sandbox/'native-open-observation.json',stage,detail)
        for key,value in native.items():
            status('WEBVIEW_OPEN_FAILURE_'+key.upper(),value)
        ok=bytes_ok and prep=='READY' and cleanup=='PASS' and verify_flow(gui,scheme)
        status('INSTALLED_PROXY_'+label,'PASS' if ok else 'FAIL')
        install_ok=code==0 and all(marker in data for marker in (
            'IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS','IWXA_SETUP_LOCAL_REPAIR_AND_CONFIRM_PASS',
            'IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS'))
        status('PRIVACY_CLEAN_INSTALL_'+label,'PASS' if install_ok else 'FAIL')
        result=read_small(sandbox/'installed-witness.json')
        receipt_ok=result=={'schema':'IWXA_PRIVACY_INSTALLED_BYTES/1',
            'status':'PASS','source_commit':PIN,'source_tree':TREE,'native_sha256':digest,
            'both_launchers_verified':True,'browser_mcp_included':True,'original_one_dist_included':True,
            'original_protected_activation_verified':True,'activation_receipt_sha256':EXPECTED['activationReceiptSha256'],
            'native_gui':'PASS','proxy_gui':'PASS','scheme':scheme}
        status('INSTALLED_GUI_RECEIPT_'+label,'PASS' if receipt_ok else 'FAIL')
        removed=not (sandbox/'application').exists() and (sandbox/'data/uninstall-preservation.fixture').is_file()
        status('CLEAN_UNINSTALL_'+label,'PASS' if removed else 'FAIL')
        outcomes.append(ok and install_ok and receipt_ok and removed)
        if outcomes[-1]:proxy_receipts[scheme]=result
    status('INSTALLED_PROXY_GUI_BOTH','PASS' if len(outcomes)==2 and all(outcomes) else 'FAIL')
    require(len(outcomes)==2 and all(outcomes))
    check('COMMITTED_LOCK_AFTER',git_blob((q.src/LOCK).read_bytes())==LOCK_BLOB)
    check('SETUP_BYTES_AFTER_PROXY',sha256_file(setup)==installer_sha)
    # Rollback is independent of the personal GUI and must be verified first.
    rollback=qualify_rollback(q,out,env)
    personal,personal_good=qualify_personal(q,owner,out,env,python)
    check('SETUP_BYTES_AFTER_PERSONAL',sha256_file(setup)==installer_sha)
    delivered=seal(out,assembly,proxy_receipts,personal,personal_good,rollback,installer_sha)
    return delivered,personal_good

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=None;good=False;personal_good=False
    try:
        admit()
        preflight()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-privacy-installed-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        sources=checkout_inputs(q,token);token=''
        require(sources)
        source_checks(q)
        python=q.venv('privacyqa',['requirements-ci.txt','qualification/modeling-preparation/requirements.txt'])
        require(python is not None)
        code,_=q.run('NATIVE_MODELING_DEPS',[python,'-m','pip','install','--disable-pip-version-check',
                   '--no-cache-dir','ortools==9.14.6206'],timeout=600,report=False)
        check('NATIVE_MODELING_DEPS',code==0)
        code,_=q.run('ORIGINAL_UPGRADE_ADMISSION_REGRESSION',[python,'-m','pytest','-q','tests/test_agent065_modeling_installed_witness.py::test_upgrade_build_only_is_an_unqualified_disposable_center_path'],timeout=120,report=False)
        check('ORIGINAL_UPGRADE_ADMISSION_REGRESSION',code==0)
        good,personal_good=build_install(q,python,*sources)
    except Exception:
        status('PRIVACY_INSTALLED_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('NATIVE_GUI_BOTH_PROXY_PROTOCOLS','PASS' if good else 'NOT_ACCEPTED')
    status('PROXY_GUI','PASS' if good else 'NOT_ACCEPTED')
    if not good:
        try:discard()
        except OSError:status('OWNER_DELIVERY_CLEANUP','FAIL')
    status('OTHER_AGENT068_INSTALLED_REGRESSION','PASS' if good and personal_good else 'NOT_ACCEPTED')
    status('FULL_NETWORK_COVERAGE','NOT_RUN');status('PRODUCT_ACCEPTED','false')
    status('OWNER_CIPHERTEXT_READY','PASS' if good else 'FAIL')
    status('PLAINTEXT_ARTIFACT_UPLOAD','DISABLED')
    status('PRIVACY_INSTALLED_BUILD_QUALIFICATION','PASS' if good else 'FAIL')
    status('RELEASE_QUALIFICATION','PASS' if good and personal_good else 'NOT_ACCEPTED')
    if good:
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as output:
            output.write('owner_ciphertext_ready=true\n')
            output.write('release_qualified='+('true' if personal_good else 'false')+'\n')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
