"""Exact Agent 0.6.9 Windows engineering qualification on a disposable runner.
Reuse the original installer, native UI witness and rollback owner.
No product bytes, private logs, or raw diagnostics leave the runner.
"""
import hashlib,json,os,re,shutil,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status,git_blob
from release_gate import verify_receipt_preflight,read_json,witness_diagnostics
from delivery_crypto import encrypt_file,HEADER,MAGIC,MAX_SIZE

P=json.loads("{\"agent\":\"b50530ecafbe425ab3b53af0670ea007a6761c62\",\"agentTree\":\"3dc09b1a47b867016a7dbfab0e0a991f29938be0\",\"atlas\":\"6a8526b407416539646b32f9e253c7f0afee0d29\",\"atlasTree\":\"66f9eee3b21c5dac4801409321126212c509025d\",\"knowledge\":\"d6f96faed5d52241b2b525561118e1849c15d74e\",\"knowledgeTree\":\"b7fba2715726ee6ffc02087b2b9f92eeb7eac586\",\"setup\":\"029c43c203cb2198e5ede8d482a3ffcdd9256c33\",\"setupTree\":\"b41aa615f660acf319efe764197b9fa9197a266d\",\"modelingLock\":\"9da7e581c3bd6041b45499a11deb1571e73d77d0\",\"agentVersion\":\"0.6.9\",\"sourceRun\":47168621885,\"sourceRequest\":\"ac8e06b478fd17af183bb38af22205a9cd159693\",\"scope\":\"STABLE_069_OWNER_RELEASE_EXISTING_DECRYPTOR\",\"productionAccepted\":false,\"kernelCandidateActivated\":false,\"sourceQualifiedAgent\":\"edbab864bc6dd8ad3076bfea2fe1d938fd25abfa\",\"sourceQualifiedTree\":\"c76d43d9a7d37907471ecf1348fd679c9b93bd36\",\"stagerBlob\":\"0e5cc3f129e0ae6caf4261b7abaa05102f5fa0be\",\"stagerParent\":\"edbab864bc6dd8ad3076bfea2fe1d938fd25abfa\",\"stagerTestBlob\":\"17091eb1808c57c10ca61cf748a92791653aacfc\",\"setupOwnerRun\":46910422615,\"witnessBlobs\":{\"tools/qualify_setup_core_modeling_gui.ps1\":\"2b3bb777c81823caa7727943c926e0a6abebe9d4\",\"tools/qualify_setup_core_runtime.ps1\":\"9897f1bd404d47cb4a323bfa7ba6ce3db53b5168\",\"tests/test_agent065_modeling_installed_witness.py\":\"92c652a31e4e0edd79241f2324ef2c0acf7379f1\"},\"ownerStableDecision\":true,\"nativeAcceptedRun\":47179908506,\"nativeAcceptedRequest\":\"9ad98cad8c773955b70e6f9d48cb68078737a807\",\"upgradeRequired\":false,\"recipientKeyBlob\":\"bfa7c11398b322563a5211366645193bcd3e31ca\",\"recipientKeySha256\":\"b9f6f34b406311981ccf68184c1eb7ca958d2893357879f201739195f0e22b60\",\"priorOwnerDeliveryRun\":46504717474}")
REQUEST=".github/ci-requests/agent069-windows.json"
PREFIX="refs/heads/ci/once/agent069-windows/"
def require(ok,code):
    if not ok:raise ValueError(code)
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"];head=git("rev-parse","HEAD")
    require(os.name=="nt" and os.environ["GITHUB_REPOSITORY"]=="Faust-S/Center"
        and os.environ["GITHUB_EVENT_NAME"]=="push" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
        and ref.startswith(PREFIX),"ADMISSION")
    parent=ref[len(PREFIX):]
    require(bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent},"ADMISSION")
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def public_checkout(q,repo,pin,tree,name):
    root=q.root/name;root.mkdir()
    commands=(["git","init","-q"],["git","config","core.autocrlf","false"],["git","config","core.longpaths","true"],
        ["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/"+repo+".git",pin],
        ["git","checkout","--detach","-q",pin])
    for args in commands:
        require(q.run(name.upper()+"_CHECKOUT",args,cwd=root,timeout=480,report=False)[0]==0,"PUBLIC_SOURCE")
    for revision,expected in (("HEAD",pin),("HEAD^{tree}",tree)):
        code,data=q.run(name.upper()+"_PIN",["git","rev-parse",revision],cwd=root,report=False)
        require(code==0 and data.strip()==expected,"PUBLIC_SOURCE")
    return root
def require_source_qualification(token):
    require(bool(token),"SOURCE_QUALIFICATION")
    env={**os.environ,"GH_TOKEN":token}
    result=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["sourceRun"])],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    run=json.loads(result.stdout)
    require(run.get("id")==P["sourceRun"] and run.get("head_sha")==P["sourceRequest"]
        and run.get("path")==".github/workflows/agent069-engineering.yml"
        and run.get("status")=="completed" and run.get("conclusion")=="success","SOURCE_QUALIFICATION")
    # The qualified production tree is unchanged. The immediate successor
    # changes only the three pinned native witness/test blobs.
    require(P["sourceQualifiedAgent"]==P["stagerParent"],"SOURCE_QUALIFICATION")
    status("QUALIFIED_PRODUCT_BASE","PASS")
    result=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["setupOwnerRun"])],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    run=json.loads(result.stdout)
    require(run.get("id")==P["setupOwnerRun"] and run.get("head_sha")==P["setup"]
        and run.get("path")==".github/workflows/setup-core-agent-storage-defaults.yml"
        and run.get("status")=="completed" and run.get("conclusion")=="success","SETUP_OWNER_QUALIFICATION")
    status("EXACT_SETUP_OWNER_QUALIFICATION","PASS")
    result=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["nativeAcceptedRun"])],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    run=json.loads(result.stdout)
    require(run.get("id")==P["nativeAcceptedRun"] and run.get("head_sha")==P["nativeAcceptedRequest"]
        and run.get("path")==".github/workflows/agent069-windows.yml"
        and run.get("status")=="completed" and run.get("conclusion")=="success","STABLE_NATIVE_EVIDENCE")
    status("STABLE_NATIVE_EVIDENCE","PASS")

def verify_exact_setup_build(out):
    try:
        setup=out/"IWXA-Private-SetupCore-Candidate.exe"
        receipt=read_json(out/"logs"/"private-setup-core-build.json")
        return (setup.is_file() and receipt.get("status")=="BUILT_UNQUALIFIED"
            and receipt.get("private_source_commit")==P["agent"]
            and receipt.get("private_source_tree")==P["agentTree"]
            and receipt.get("public_setup_core_commit")==P["setup"]
            and receipt.get("version")==P["agentVersion"]
            and receipt.get("setup_sha256")==sha(setup))
    except (OSError,ValueError,TypeError,AttributeError):
        return False


# Publish only fixed diagnostic labels and file-presence booleans.
SETUP_FAILURE_MARKERS=(
    "original_t3_04_stable_platform_identity_changed",
    "original_t3_04_platform_archive_hash_changed",
    "original_t3_04_platform_input_missing",
    "original_t3_g4_exact_qualified_t2_archive_required",
    "original_t3_04_platform_manifest_identity_changed",
    "private_setup_windows_required",
    "private_setup_output_inside_source_repository_forbidden",
    "private_setup_core_revision_invalid",
    "private_setup_output_must_be_empty",
    "original_t3_platform_archive_requires_pinned_auto_build",
    "original_t3_setup_requires_one_complete_original_input_mode",
    "private_setup_privacy_build_scope_denied",
    "private_setup_upgrade_build_scope_denied",
    "original_t3_g4_candidate_requires_one_core_dist_and_witness",
    "original_t3_g4_native_owner_checkout_required",
    "original_protected_activation_requires_explicit_original_kernel_and_native_owner",
    "original_t3_candidate_disposable_public_qualification_required",
    "private_setup_windows_powershell_missing",
    "private_setup_witness_source_missing",
    "private_setup_witness_powershell_parse_failed",
    "private_setup_git_identity_failed",
    "private_setup_invalid_checkout_identity",
    "private_setup_checkout_not_clean",
    "private_setup_core_checkout_not_pinned_and_clean",
    "private_setup_core_expected_agent06_consistent_version",
    "private_setup_witness_modeling_receipt_preflight_failed",
    "original_t3_qualified_product_builder_unavailable",
    "original_t3_g4_pinned_one_core_source_required",
    "original_t3_g4_one_core_dependencies_failed",
    "original_t3_g4_compiled_signed_ui_failed",
    "original_t3_g4_compiled_workspace_missing",
    "original_t3_owning_agent_product_profile_missing",
    "original_t3_qualified_product_one_dist_build_failed",
    "original_t3_qualified_product_build_identity_invalid",
    "private_setup_native_product_package_build_failed",
    "private_setup_native_product_package_result_invalid",
    "private_setup_product_package_missing",
    "original_t3_g4_package_manifest_missing",
    "original_t3_g4_candidate_not_installed",
    "private_setup_managed_python_missing",
    "private_setup_core_package_build_failed",
    "private_setup_core_native_package_identity_invalid",
    "private_setup_privacy_native_build_unverified",
    "private_setup_core_local_acceptance_missing",
    "private_setup_core_runtime_witness_missing",
    "private_setup_clean_phase_invalid",
    "private_setup_core_local_acceptance_failed",
    "private_setup_core_local_acceptance_not_confirmed",
    "private_setup_core_uninstall_left_program_root",
    "private_setup_core_qualification_scope_invalid",
    "private_setup_core_qualification_scope_readback_invalid",
    "private_setup_core_installed_runtime_not_verified",
    "private_setup_core_installed_personal_workspace_not_verified",
    "private_setup_core_installed_personal_method_preview_not_verified",
    "private_setup_core_installed_personal_saved_method_not_verified",
    "private_setup_core_installed_modeling_not_verified",
    "private_setup_core_rollback_script_missing",
    "private_setup_core_rollback_failed",
    "private_setup_core_rollback_receipt_missing",
    "private_setup_core_rollback_proof_invalid",
    "private_setup_core_package_version_changed",
)
def report_setup_failure(out,data,code):
    status("NATIVE_SETUP_EXIT",code if type(code) is int else -1)
    for key,present in (
        ("OUTPUT_DIRECTORY_CREATED",out.is_dir()),
        ("BUILD_DIRECTORY_CREATED",(out/"build").is_dir()),
        ("LOG_DIRECTORY_CREATED",(out/"logs").is_dir()),
        ("RECEIPT_PREFLIGHT_LOG_PRESENT",(out/"logs/modeling-receipt-preflight.status").is_file()),
        ("T3_DEPENDENCIES_LOG_PRESENT",(out/"logs/original-t3-dependencies.log").is_file()),
        ("T3_BUILD_LOG_PRESENT",(out/"logs/original-t3-compiled-host.log").is_file()),
        ("PACKAGE_BUILD_LOG_PRESENT",(out/"logs/private-build-result.json").is_file()),
        ("SETUP_BUILD_RECEIPT_PRESENT",(out/"logs/private-setup-core-build.json").is_file())):
        status(key,"YES" if present else "NO")
    matched=False
    for marker in SETUP_FAILURE_MARKERS:
        if marker in data:
            status("NATIVE_FAILURE_CODE",marker.upper())
            matched=True
    for marker in ("ParserError","NativeCommandError","CommandNotFoundException",
        "PathTooLongException","UnauthorizedAccessException","ParameterBindingException",
        "NamedParameterNotFound","DirectoryNotFoundException","FileNotFoundException",
        "CouldNotAutoloadMatchingModule","UnexpectedToken","InvalidOperation",
        "MethodInvocationException","PropertyNotFoundStrict","ApplicationFailedException"):
        if marker in data:status("POWERSHELL_FAILURE_CLASS",marker)
    if not matched:status("SETUP_FIXED_FAILURE_CODE","NOT_IDENTIFIED")
    preflight=out/"logs/modeling-receipt-preflight.status"
    if preflight.is_file():
        try:
            raw=preflight.read_bytes()
            if len(raw)<=65536:
                value=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
                status("PREFLIGHT_PASS_MARKER_PRESENT","YES" if "MODELING_RECEIPT_PREFLIGHT=PASS" in value.splitlines() else "NO")
        except (OSError,UnicodeError):
            status("PREFLIGHT_RECEIPT_DECODE","FAIL")

def report_native_failure(out, data):
    # Only fixed diagnostic labels and presence of known logs may leave CI.
    codes={
        'setup_core_owner_revision_required':'SETUP_OWNER_REVISION_REQUIRED',
        'setup_core_revision_mismatch':'SETUP_OWNER_REVISION_MISMATCH',
        'setup_core_checkout_not_clean':'SETUP_OWNER_CHECKOUT_DIRTY',
        'product_checkout_not_clean':'AGENT_CHECKOUT_DIRTY',
        'private_setup_core_stage_materialize_product':'SETUP_MATERIALIZE_PRODUCT',
        'private_setup_core_stage_verify_materialization':'SETUP_VERIFY_MATERIALIZATION',
        'private_setup_core_stage_compile_setup_stub':'SETUP_COMPILE_STUB',
        'private_setup_core_stage_assemble_setup_bundle':'SETUP_ASSEMBLE_BUNDLE',
        'private_setup_core_stage_inspect_setup_bundle':'SETUP_INSPECT_BUNDLE',
        'setup_core_final_native_readback_invalid':'SETUP_NATIVE_READBACK',
        'private_package_source_revision_mismatch':'PACKAGE_SOURCE_REVISION',
        'native_product_version_mismatch':'RELEASE_VERSION_MISMATCH',
        'native_product_identity_invalid':'RELEASE_PRODUCT_IDENTITY',
        'private_runtime_core_import_not_verified':'SETUP_RUNTIME_IMPORT',
        'private_install_tree_incomplete':'SETUP_INSTALL_TREE',
        'private_generated_python_bytecode_forbidden':'SETUP_UNEXPECTED_BYTECODE',
        'native_candidate_stub_compile_failed':'STUB_COMPILE',
        'native_candidate_powershell_missing':'POWERSHELL_MISSING',
        'native_candidate_npm_missing':'NPM_MISSING',
        'native_candidate_rust_toolchain_missing':'RUST_MISSING',
        'native_candidate_node_required_for_u04':'NODE_MISSING',
        'native_candidate_modeling_stage_identity_invalid':'MODELING_STAGE_IDENTITY',
        'native_candidate_modeling_inputs_changed':'MODELING_INPUTS_CHANGED',
        'native_candidate_modeling_dist_missing':'MODELING_DIST_MISSING',
        'native_candidate_modeling_dist_identity_invalid':'MODELING_DIST_IDENTITY',
        'native_candidate_tauri_artifacts_missing':'TAURI_ARTIFACTS_MISSING',
        'native_candidate_package_identity_mismatch':'PACKAGE_IDENTITY',
        'native_candidate_package_outputs_missing':'PACKAGE_OUTPUTS_MISSING',
        'native_candidate_atlas_original_not_bundled':'ATLAS_NOT_BUNDLED',
        'native_candidate_desktop_not_bundled':'DESKTOP_NOT_BUNDLED',
        'native_candidate_browser_mcp_not_bundled':'BROWSER_MCP_NOT_BUNDLED',
        'native_candidate_browser_mcp_manifest_entry_missing':'BROWSER_MCP_MEMBER_MISSING',
        'native_candidate_payload_missing:':'PACKAGE_MEMBER_MISSING',
        'native_browser_mcp_pins_failed':'BROWSER_MCP_PINS',
        'phase1_package_runtime_wheel_cache_digest_mismatch':'WHEEL_DIGEST',
        'phase1_package_runtime_wheel_cache_missing':'WHEEL_MISSING',
        'phase1_package_runtime_wheel_cache_oversize':'WHEEL_SIZE',
        'Managed runtime dependency provisioning failed':'RUNTIME_DEPS',
        'Managed CPython capsule build failed':'PYTHON_CAPSULE',
        'K03 pinned owner source preparation failed':'K03_OWNER',
        'U01 pinned owner source preparation failed':'U01_OWNER',
        'Stable core package A build failed':'CORE_PACKAGE_A',
        'Required package member missing:':'CORE_PACKAGE_MEMBER',
        'No space left on device':'DISK_SPACE',
        'There is not enough space on the disk':'DISK_SPACE_WINDOWS',
        'ENOSPC':'DISK_SPACE_NODE',
        'failed to download':'DEPENDENCY_DOWNLOAD',
        'could not compile':'RUST_COMPILE',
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
        'private-build-result.json':'NATIVE_PACKAGE_RESULT',
        'private-setup-core-build.json':'SETUP_CORE_BUILD',
        'activity-source-preparation.json':'ACTIVITY_STAGE',
        'native-modeling-stage-verified.json':'MODELING_STAGE_VERIFY',
        'package/runtime-wheelhouse.json':'WHEELHOUSE',
        'package/managed-runtime-dependencies.json':'RUNTIME_DEPS',
        'package/capsule.json':'CAPSULE',
        'package/k03-owner-source-preparation.json':'K03_OWNER',
        'package/u01-owner-source-preparation.json':'U01_OWNER',
        'package/browser-mcp-pins.json':'BROWSER_MCP_PINS',
        'package/package-a.log':'CORE_PACKAGE_A',
        'package/package-gate-failure.json':'PACKAGE_GATE_FAILURE',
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

    # Reuse the existing package owner's private structured failure receipt.
    # Accept only its exact schema, failed state, and enumerated stage.
    gate=out/'logs'/'package'/'package-gate-failure.json'
    allowed_stages={'bootstrap','release_manifest','source_identity','python_bootstrap',
        'runtime_dependencies','k03_public_owner','u01_public_owner','package_build','package_extract'}
    try:
        if gate.is_file() and not gate.is_symlink() and gate.stat().st_size<=262144:
            receipt=json.loads(gate.read_text(encoding='utf-8-sig'))
            stage=receipt.get('stage')
            if (receipt.get('schema')=='IWXA_WINDOWS_PHASE1_PACKAGE_GATE_FAILURE/1.0.0'
                    and receipt.get('status')=='FAIL' and type(stage) is str and stage in allowed_stages):
                status('OWNER_PACKAGE_GATE_STAGE',stage.upper())
    except (OSError,ValueError,TypeError,AttributeError):
        status('OWNER_PACKAGE_GATE_RECEIPT','INVALID')


def test_nested_diagnostics():
    from contextlib import redirect_stdout
    from io import StringIO
    with tempfile.TemporaryDirectory(prefix='iwxa-w69-diagnostic-') as tmp:
        root=Path(tmp);logs=root/'logs';package=logs/'package'
        package.mkdir(parents=True)
        secret='PRIVATE_TEST_SENTINEL_NOT_FOR_PUBLIC_OUTPUT'
        (logs/'native-desktop-build.log.stderr').write_text(
            secret+'\nnative_candidate_tauri_build_failed',encoding='utf-16')
        (logs/'private-build-result.json').write_text(
            secret+'\nnative_candidate_package_build_failed',encoding='utf-8')
        (package/'package-gate-failure.json').write_text(json.dumps({
            'schema':'IWXA_WINDOWS_PHASE1_PACKAGE_GATE_FAILURE/1.0.0',
            'status':'FAIL','stage':'package_build','error_code':secret,
        }),encoding='utf-8-sig')
        result=StringIO()
        with redirect_stdout(result):report_native_failure(root,secret)
        output=result.getvalue()
        assert secret not in output
        assert 'OWNER_NATIVE_LOG_PRESENT=TAURI_STDERR' in output
        assert 'OWNER_NATIVE_REASON=TAURI_BUILD' in output
        assert 'OWNER_NATIVE_REASON=PACKAGE_BUILD' in output
        assert 'OWNER_PACKAGE_GATE_STAGE=PACKAGE_BUILD' in output
        (package/'package-gate-failure.json').write_text(json.dumps({
            'schema':'IWXA_WINDOWS_PHASE1_PACKAGE_GATE_FAILURE/1.0.0',
            'status':'FAIL','stage':secret}),encoding='utf-8-sig')
        result=StringIO()
        with redirect_stdout(result):report_native_failure(root,secret)
        assert secret not in result.getvalue() and 'OWNER_PACKAGE_GATE_STAGE=' not in result.getvalue()
    status('NESTED_DIAGNOSTICS_SELFTEST','PASS')


# The local acceptance owner has separate private logs and native receipts.
# Return only fixed labels from the pinned public contract, not raw values.
LOCAL_CODES=(
    "IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS",
    "IWXA_SETUP_LOCAL_REPAIR_AND_CONFIRM_PASS",
    "IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS",
    "SETUP_LOCAL_ACTIVATION_INVALID",
    "SETUP_LOCAL_EXISTING_PRODUCT_MUST_NOT_BE_REPLACED",
    "SETUP_LOCAL_LOCATION_READBACK_INVALID",
    "SETUP_LOCAL_ON_DISK_IDENTITY_INVALID",
    "SETUP_LOCAL_OPERATION_TIMEOUT",
    "SETUP_LOCAL_OWNED_INSTALLATION_REQUIRES_INSPECTION",
    "SETUP_LOCAL_PACKAGE_MISSING",
    "SETUP_LOCAL_PRODUCT_IDENTITY_INVALID",
    "SETUP_LOCAL_PRODUCT_ID_INVALID",
    "SETUP_LOCAL_REPAIR_CONFIRM_OR_USER_DATA_LOST",
    "SETUP_LOCAL_REPAIR_NOT_ACTIVATED",
    "SETUP_LOCAL_REPAIR_READBACK_INVALID",
    "SETUP_LOCAL_SANDBOX_CANNOT_BE_IN_SOURCE_TREE",
    "SETUP_LOCAL_SANDBOX_CANNOT_BE_VOLUME_ROOT",
    "SETUP_LOCAL_SANDBOX_MUST_NOT_EXIST",
    "SETUP_LOCAL_SOURCE_IDENTITY_INVALID",
    "SETUP_LOCAL_SOURCE_SHA_INVALID",
    "SETUP_LOCAL_UNINSTALL_OR_DATA_LOSS",
    "SETUP_LOCAL_WINDOWS_REQUIRED",
    "SETUP_LOCAL_WITNESS_EXIT_FAILED",
    "SETUP_LOCAL_WITNESS_FILE_MISSING",
    "SETUP_LOCAL_WITNESS_READBACK_INVALID",
    "SETUP_LOCAL_WITNESS_RECEIPT_MISSING",
    "SETUP_LOCAL_WITNESS_TIMEOUT",
)
WITNESS_PHASE_CODES={
    "CLEAN_STOP",
    "COLD_CORE_QUERIES",
    "COLD_GUI_BOOT",
    "COLD_RESTART",
    "CORE_QUERIES",
    "DRAFT_CREATE",
    "FIRST_CORE",
    "GUI_COLD_IMPORT",
    "GUI_COLD_RESTART",
    "GUI_DRAFT_EDIT",
    "GUI_DRAFT_READBACK",
    "GUI_DRAFT_REOPEN",
    "GUI_HARNESS_MODES",
    "GUI_RESULT",
    "GUI_TASK_RESULT",
    "GUI_TASK_REVIEW",
    "GUI_TASK_REVIEW_READBACK",
    "GUI_TASK_SUBMIT",
    "HARNESS_CLEAN_STOP",
    "HARNESS_COLD_CORE_READBACK",
    "HARNESS_COLD_GUI",
    "HARNESS_COLD_RESTART",
    "HARNESS_MODE_RECEIPT",
    "K03_TASK_COLD_READBACK",
    "K03_TASK_COLD_RESTART",
    "K03_TASK_EXECUTE",
    "MODELING_AFTER_GUI_READBACK",
    "MODELING_COLD_READBACK",
    "MODELING_COLD_RESTART",
    "MODELING_EXECUTE",
    "MODELING_GUI",
    "MODELING_LIVE_EXECUTE",
    "MODELING_LIVE_READBACK",
    "MODELING_LIVE_RESTART",
    "PERSONAL_COLD_GUI",
    "PERSONAL_COLD_READBACK",
    "PERSONAL_COLD_START",
    "PERSONAL_COMPLETE_STOP",
    "PERSONAL_GUI_OPEN",
    "PERSONAL_LOCAL_MODE",
    "PERSONAL_ORIGINAL_READBACK",
    "QWEN_COLD_IMPORT",
    "QWEN_EXECUTE",
    "SHORTCUT_READBACK",
    "WITNESS_RECEIPT",
}
WITNESS_ERROR_MARKERS=(
    "agent_installed_modeling_after_gui_readback_failed",
    "agent_installed_modeling_cold_readback_failed",
    "agent_installed_modeling_dependency_missing",
    "agent_installed_modeling_execute_failed",
    "agent_installed_modeling_gui_completion_marker_missing",
    "agent_installed_modeling_gui_failed",
    "agent_installed_modeling_gui_receipt_invalid",
    "agent_installed_modeling_gui_receipt_missing",
    "agent_installed_modeling_gui_start_failed",
    "agent_installed_modeling_gui_stop_failed",
    "agent_installed_modeling_gui_timeout",
    "agent_installed_modeling_gui_witness_missing",
    "agent_installed_modeling_live_failed",
    "agent_installed_modeling_live_readback_failed",
    "agent_installed_modeling_live_restart_invalid",
    "agent_installed_modeling_live_restart_unavailable",
    "agent_installed_modeling_restart_invalid",
    "agent_installed_modeling_restart_unavailable",
    "agent_installed_real_qwen_independent_import_unverified",
    "agent_installed_real_qwen_result_cold_readback_failed",
    "agent_installed_real_qwen_task_review_not_accepted",
    "agent_native_gui_cold_independent_import_unverified",
    "agent_native_gui_core_cold_restart_invalid",
    "agent_native_gui_core_second_restart_unavailable",
    "agent_native_gui_draft_core_readback_failed",
    "agent_native_gui_draft_receipt_invalid",
    "agent_native_gui_draft_receipt_missing",
    "agent_native_gui_qwen_task_result_unverified",
    "agent_native_gui_real_qwen_result_not_confirmed",
    "agent_native_gui_real_qwen_result_receipt_invalid",
    "agent_native_gui_review_core_readback_failed",
    "agent_native_gui_review_not_confirmed",
    "agent_native_gui_task_result_identity_invalid",
    "agent_native_gui_task_submit_receipt_invalid",
    "agent_native_gui_task_submit_unverified",
    "agent_native_installed_gui_witness_missing",
    "agent_native_k03_core_restart_invalid",
    "agent_native_k03_core_second_restart_unavailable",
    "agent_native_k03_real_task_review_failed",
    "agent_native_k03_task_cold_result_unverified",
    "agent_native_k03_task_witness_missing",
    "agent_setup_cold_gui_core_already_initialized",
    "agent_setup_cold_gui_core_not_started",
    "agent_setup_cold_gui_core_not_stopped",
    "agent_setup_core_readback_failed",
    "agent_setup_core_readback_incomplete",
    "agent_setup_core_readback_script_missing",
    "agent_setup_core_restart_readback_failed",
    "agent_setup_core_restart_readback_incomplete",
    "agent_setup_core_restart_readback_scope_changed",
    "agent_setup_harness_modes_explicit_opt_in_required",
    "agent_setup_installed_draft_create_failed",
    "agent_setup_installed_draft_probe_missing",
    "agent_setup_installed_draft_restart_readback_failed",
    "agent_setup_native_desktop_executable_missing",
    "agent_setup_native_window_exited_before_ready",
    "agent_setup_native_window_not_observed",
    "agent_setup_native_window_still_running",
    "agent_setup_runtime_authority_not_materialized",
    "agent_setup_runtime_control_missing",
    "agent_setup_runtime_core_not_started",
    "agent_setup_runtime_first_ready_invalid",
    "agent_setup_runtime_install_receipt_invalid",
    "agent_setup_runtime_install_receipt_missing",
    "agent_setup_runtime_managed_python_missing",
    "agent_setup_runtime_managed_python_path_invalid",
    "agent_setup_runtime_qualification_port_unavailable",
    "agent_setup_runtime_qualification_scope_invalid",
    "agent_setup_runtime_restart_invalid",
    "agent_setup_runtime_sandbox_scope_invalid",
    "agent_setup_runtime_second_ready_invalid",
    "agent_setup_runtime_stop_not_confirmed",
    "agent_setup_runtime_touched_real_current_install",
    "agent_setup_runtime_touched_real_legacy_current_install",
    "agent_setup_runtime_touched_real_legacy_storage_authority",
    "agent_setup_runtime_touched_real_storage_authority",
    "agent_setup_runtime_windows_required",
    "agent_setup_start_menu_location_unavailable",
    "agent_setup_start_menu_shortcut_missing",
    "agent_setup_start_menu_shortcut_reparse_forbidden",
    "agent_setup_start_menu_shortcut_wrong_target",
)
LOCAL_OPERATIONS=(
    ("identity.json","INSPECT"),
    ("preflight.json","PREFLIGHT"),
    ("installed.json","INSTALL"),
    ("verified.json","VERIFY_INSTALLED"),
    ("locations-readback.json","LOCATIONS"),
    ("installed-witness.json","RUNTIME_WITNESS"),
    ("repair.json","REPAIR"),
    ("verified-after-repair.json","VERIFY_REPAIR"),
    ("confirmed.json","CONFIRM_REPAIR"),
    ("removed.json","UNINSTALL"),
)
LOCAL_STATUSES={
    "VERIFIED","ERROR","READY_FOR_FIRST_INSTALL","ARCHITECTURE_UNSUPPORTED",
    "UPGRADE_RECOVERY_REQUIRED","EXISTING_INSTALLATION","INSTALL_ROOT_NOT_EMPTY",
    "LEGACY_INSTALLATION","START_MENU_SHORTCUT_CONFLICT","WEBVIEW2_MISSING",
    "INSTALLED_NOT_LAUNCHED","OWNED_FILES_VERIFIED","LOCATIONS_VERIFIED",
    "PASS","FAIL","REPAIRED_BACKUP_RETAINED","REPAIR_PENDING_CONFIRMATION_NO_ROLLBACK",
    "UPGRADE_CONFIRMED_OLD_RELEASE_REMOVED","UNINSTALLED_USER_DATA_PRESERVED",
}
LOCAL_EXCEPTION_CLASSES={"PATH_TOO_LONG","ACCESS_DENIED","COM","REFLECTION","SECURITY",
    "INVALID_DATA","IO","INVALID_OPERATION","ARGUMENT","NOT_SUPPORTED","OTHER"}
LOCAL_INSTALL_PHASES={"STAGE_EXTRACTION","STORAGE_VALIDATION","ACTIVATION","REGISTRATION",
    "SHORTCUT","SHORTCUT_FOLDER","SHORTCUT_STAGE_CREATE","SHORTCUT_CREATE_COM","SHORTCUT_TARGET",
    "SHORTCUT_WORKING_DIR","SHORTCUT_DESCRIPTION","SHORTCUT_SAVE","SHORTCUT_READBACK",
    "SHORTCUT_CLAIM","REQUEST_OR_PREFLIGHT"}
LOCAL_UNOWNED_CATEGORIES={"WEBVIEW2_PROFILE","PYTHON_BYTECODE","DESKTOP_RUNTIME",
    "PYTHON_OR_MODEL_RUNTIME","APPLICATION_STATE","OTHER"}
LOCAL_NATIVE_REASONS={
    "SETUP_INSTALL_ROOT_INVALID","SETUP_INSTALL_ROOT_VOLUME_ROOT","SETUP_INSTALL_ROOT_SYSTEM_FOLDER",
    "SETUP_INSTALL_ROOT_PARENT_FILE","SETUP_INSTALL_ROOT_LINK","SETUP_LOCATIONS_NOT_SPECIFIED",
    "SETUP_LOCATIONS_SCHEMA_INVALID","SETUP_LOCATIONS_STARTUP_MODE_INVALID",
    "SETUP_BLOCKED_WEBVIEW2_MISSING","SETUP_BLOCKED_EXISTING_INSTALLATION",
    "SETUP_BLOCKED_LEGACY_INSTALLATION","SETUP_BLOCKED_START_MENU_SHORTCUT_CONFLICT",
    "SETUP_BLOCKED_INSTALL_ROOT_NOT_EMPTY","SETUP_INSTALL_ALREADY_RUNNING","SETUP_INSTALL_ALREADY_EXISTS",
    "SETUP_UPGRADE_PENDING_RESOLUTION","SETUP_OWNERSHIP_MISMATCH","SETUP_INSTALL_AUTHORITY_MISSING",
    "SETUP_RECEIPT_FILES_INVALID","SETUP_RECEIPT_FILE_INVALID","SETUP_RECEIPT_DUPLICATE_FILE",
    "SETUP_RECEIPT_ROOT_ESCAPE","SETUP_APP_STILL_RUNNING","SETUP_AGENT_BACKGROUND_PROCESS_STILL_RUNNING",
    "SETUP_PACKAGE_CHANGED_DURING_STAGE","SETUP_ENTRYPOINT_NOT_STAGED","SETUP_RESERVED_FILE_COLLISION",
    "SETUP_PERSONAL_STORAGE_USER_UNAVAILABLE","SETUP_UNINSTALL_DATA_CLEANUP_INCOMPLETE",
    "SETUP_UNINSTALL_SHARED_STORAGE_PROTECTED","SETUP_UNINSTALL_OTHER_PRODUCT_STORAGE",
}
def _local_text(path, *, tail=False):
    if not path.is_file() or path.is_symlink():
        return None
    try:
        with path.open("rb") as stream:
            prefix=stream.read(2)
            size=path.stat().st_size
            if not tail and size>262144:return None
            offset=max(0,size-262144)
            if prefix in (b'\xff\xfe',b'\xfe\xff'):offset-=offset%2
            stream.seek(offset)
            raw=stream.read(262144)
        encoding="utf-16-le" if prefix==b'\xff\xfe' else "utf-16-be" if prefix==b'\xfe\xff' else "utf-8-sig"
        return raw.decode(encoding,errors="replace").lstrip("\ufeff")
    except OSError:
        return None

def report_local_acceptance(out):
    sandbox=out/"temporary-installed-fixture"
    logs=out/"logs"
    for filename,label in (("public-test-local-result.txt","STDOUT"),
                           ("public-test-local-stderr.txt","STDERR")):
        content=_local_text(logs/filename,tail=True)
        status("LOCAL_ACCEPTANCE_"+label+"_PRESENT","YES" if content is not None else "NO")
        if content is None:continue
        for marker in LOCAL_CODES:
            if marker in content:status("LOCAL_ACCEPTANCE_CODE",marker)
        for mode,label in (("--inspect-file","INSPECT"),("--preflight-file","PREFLIGHT"),
                           ("--install-locations-file","INSTALL"),("--verify-installed-file","VERIFY_INSTALLED"),
                           ("--locations-file","LOCATIONS"),("--repair-file","REPAIR"),
                           ("--confirm-upgrade-file","CONFIRM_REPAIR"),("--uninstall-file","UNINSTALL")):
            for marker in ("SETUP_LOCAL_NATIVE_FAILED_","SETUP_LOCAL_NATIVE_RECEIPT_MISSING_"):
                if marker+mode in content:
                    status("LOCAL_ACCEPTANCE_NATIVE_OPERATION",label)
                    status("LOCAL_ACCEPTANCE_NATIVE_FAILURE",marker.rstrip("_"))
        for marker in WITNESS_ERROR_MARKERS:
            if marker in content:status("LOCAL_WITNESS_ERROR",marker.upper())
        for marker in ("SETUP_LOCAL_WITNESS_EXIT_FAILED","SETUP_LOCAL_WITNESS_TIMEOUT",
                       "SETUP_LOCAL_WITNESS_RECEIPT_MISSING","SETUP_LOCAL_WITNESS_READBACK_INVALID"):
            if marker in content:status("LOCAL_ACCEPTANCE_WITNESS",marker)
    for filename,label in LOCAL_OPERATIONS:
        text=_local_text(sandbox/filename)
        if text is None:
            status("LOCAL_"+label,"NO_RECEIPT")
            continue
        try:
            receipt=json.loads(text)
            if type(receipt) is not dict:raise ValueError()
        except (ValueError,TypeError):
            status("LOCAL_"+label,"INVALID_RECEIPT")
            continue
        observed=receipt.get("status")
        status("LOCAL_"+label,observed if type(observed) is str and observed in LOCAL_STATUSES else "UNCLASSIFIED")
        for key,allowed,suffix in (
            ("exceptionClass",LOCAL_EXCEPTION_CLASSES,"EXCEPTION"),
            ("installPhase",LOCAL_INSTALL_PHASES,"PHASE"),
            ("unownedCategory",LOCAL_UNOWNED_CATEGORIES,"UNOWNED_CATEGORY"),
            ("phase",WITNESS_PHASE_CODES,"WITNESS_PHASE"),
            ("reason",LOCAL_NATIVE_REASONS,"REASON")):
            value=receipt.get(key)
            if type(value) is str and value in allowed:
                status("LOCAL_"+label+"_"+suffix,value)
        if observed=="ERROR":
            reason=receipt.get("reason")
            if type(reason) is str and reason not in LOCAL_NATIVE_REASONS:
                kind="UNCLASSIFIED"
                if re.search(r"path too long|too long|MAX_PATH|PathTooLong",reason,re.I):
                    kind="PATH_TOO_LONG"
                elif re.search(r"access is denied|UnauthorizedAccess",reason,re.I):
                    kind="ACCESS_DENIED"
                elif re.search(r"not enough space|disk full|no space",reason,re.I):
                    kind="DISK_SPACE"
                status("LOCAL_"+label+"_REASON_CLASS",kind)

def test_local_acceptance_diagnostics():
    from contextlib import redirect_stdout
    from io import StringIO
    with tempfile.TemporaryDirectory(prefix="iwxa-w69-local-diag-") as tmp:
        root=Path(tmp);logs=root/"logs";sandbox=root/"temporary-installed-fixture"
        logs.mkdir();sandbox.mkdir()
        secret="PRIVATE_LOCAL_RECEIPT_SENTINEL"
        (logs/"public-test-local-stderr.txt").write_text(
            "SETUP_LOCAL_NATIVE_FAILED_--install-locations-file_"+secret,encoding="utf-16")
        (sandbox/"identity.json").write_text(json.dumps({
            "status":"VERIFIED","sourceCommit":secret}),encoding="utf-8-sig")
        (sandbox/"preflight.json").write_text(json.dumps({
            "status":"READY_FOR_FIRST_INSTALL"}),encoding="utf-8")
        (sandbox/"installed.json").write_text(json.dumps({
            "status":"ERROR","exceptionClass":"ACCESS_DENIED","installPhase":"SHORTCUT_SAVE",
            "reason":secret,"programRoot":secret}),encoding="utf-8")
        (sandbox/"locations-readback.json").write_text(json.dumps({
            "status":secret}),encoding="utf-8")
        result=StringIO()
        with redirect_stdout(result):report_local_acceptance(root)
        output=result.getvalue()
        for expected in ("LOCAL_INSPECT=VERIFIED","LOCAL_PREFLIGHT=READY_FOR_FIRST_INSTALL",
            "LOCAL_INSTALL=ERROR","LOCAL_INSTALL_EXCEPTION=ACCESS_DENIED","LOCAL_INSTALL_PHASE=SHORTCUT_SAVE",
            "LOCAL_INSTALL_REASON_CLASS=UNCLASSIFIED","LOCAL_LOCATIONS=UNCLASSIFIED",
            "LOCAL_RUNTIME_WITNESS=NO_RECEIPT","LOCAL_ACCEPTANCE_NATIVE_OPERATION=INSTALL"):
            assert expected in output
        assert secret not in output
    status("LOCAL_ACCEPTANCE_DIAGNOSTICS_SELFTEST","PASS")

# Preserve only finite diagnostics emitted by the exact installed probe.
QWEN_FAILURE_CODES={
    "CORE_NOT_READY",
    "DOWNLOAD_MODE",
    "EXCHANGE_EXPORT",
    "HTTP_400",
    "HTTP_401",
    "HTTP_403",
    "HTTP_404",
    "HTTP_409",
    "HTTP_422",
    "HTTP_429",
    "HTTP_500",
    "HTTP_502",
    "HTTP_503",
    "HTTP_504",
    "INFERENCE",
    "MODEL_ALREADY_BUSY",
    "MODEL_BINARY_CHANGED",
    "MODEL_CLI_ARGUMENT_INVALID",
    "MODEL_CLI_EXIT_1",
    "MODEL_CLI_EXIT_2",
    "MODEL_CLI_INPUT_UNAVAILABLE",
    "MODEL_DOWNLOAD",
    "MODEL_EFFORT_INVALID",
    "MODEL_FINAL_OUTPUT_EMPTY",
    "MODEL_FINAL_OUTPUT_UNAVAILABLE",
    "MODEL_LOAD_FAILED",
    "MODEL_NATIVE_CRASH",
    "MODEL_NATIVE_DEPENDENCY_UNAVAILABLE",
    "MODEL_NATIVE_INSTRUCTION_UNSUPPORTED",
    "MODEL_NATIVE_MEMORY_UNAVAILABLE",
    "MODEL_NOT_READY",
    "MODEL_PLAN",
    "MODEL_PROCESS_FAILED",
    "MODEL_PROMPT_INVALID",
    "MODEL_REASONING_MARKERS_INVALID",
    "MODEL_REASONING_UNFINISHED",
    "MODEL_START_FAILED",
    "MODEL_TIMED_OUT",
    "MODEL_TOKEN_LIMIT_INVALID",
    "MODEL_TRANSCRIPT_FRAME_CHANGED",
    "OTHER",
    "OTHER_HTTP",
    "OTHER_KEY",
    "OTHER_NETWORK",
    "OTHER_OS",
    "OTHER_RUNTIME",
    "OTHER_TIMEOUT",
    "OTHER_TYPE",
    "OTHER_VALUE",
    "PREFS_NOT_CONFIRMED",
    "PREFS_READBACK",
    "PROOF_EXISTS",
    "RESULT_READBACK",
    "REVIEW_READBACK",
    "RUNTIME_PLAN",
    "TASK_STOPPED",
    "TASK_SUBMIT",
    "TASK_TIMEOUT",
}
QWEN_OPERATION_CODES={
    "UI_PREFS_READ",
    "UI_PREFS_SAVE",
    "RUNTIME_PLAN",
    "RUNTIME_INSTALL",
    "MODEL_PLAN",
    "MODEL_DOWNLOAD",
    "MODEL_SELECT",
    "MODEL_CONTROL",
    "PROVIDER_SWITCH",
    "PROVIDER_LIMITS",
    "MODEL_STATUS",
    "MODEL_TRY",
    "WORK_AREAS",
    "TASK_SUBMIT",
    "TASK_POLL",
    "TASK_READ",
    "TASKS_READ",
    "HUMAN_REVIEW",
    "EXCHANGE_PREVIEW",
    "EXCHANGE_EXPORT",
    "EXCHANGE_INSPECT",
    "SNAPSHOT",
}
QWEN_CHECKPOINTS={
    "AGENT_REAL_QWEN_CORE_SESSION_READY",
    "AGENT_REAL_QWEN_DOWNLOAD_MODE_READY",
    "AGENT_REAL_QWEN_INFERENCE_PASS",
    "AGENT_REAL_QWEN_IWXA_EXPORT_INSPECT_PASS",
    "AGENT_REAL_QWEN_MODEL_ACTIVE_READY",
    "AGENT_REAL_QWEN_MODEL_PLAN_READY",
    "AGENT_REAL_QWEN_RESULT_IMPORTED",
    "AGENT_REAL_QWEN_TASK_ACCEPTED",
    "AGENT_REAL_QWEN_TASK_HUMAN_REVIEW_PASS",
    "AGENT_REAL_QWEN_USER_SELECTED_NONTHINKING_PASS",
    "AGENT_REAL_QWEN_VERIFIED_RUNTIME_READY",
    "AGENT_REAL_QWEN_VERIFIED_WEIGHTS_READY",
    "NONE_OBSERVED",
}

def report_qwen_failure(out):
    root=out/"temporary-installed-fixture"
    raw=_local_text(root/"installed-witness.json")
    if raw is None:return
    try:
        receipt=json.loads(raw)
    except (TypeError,ValueError):return
    if type(receipt) is not dict or receipt.get("status")!="FAIL" or receipt.get("phase")!="QWEN_EXECUTE":
        return
    def finite_value(field,filename,allowed,label):
        from_receipt=receipt.get(field)
        sidecar=_local_text(root/filename)
        observed=sidecar.strip() if sidecar is not None else None
        if type(from_receipt) is not str or from_receipt not in allowed:
            from_receipt=None
        if observed not in allowed:observed=None
        if from_receipt and observed and from_receipt!=observed:
            status(label,"INCONSISTENT")
        else:
            status(label,observed or from_receipt or "NOT_OBSERVED")
        return observed or from_receipt
    finite_value("failure_code","installed-real-qwen.failure-code",QWEN_FAILURE_CODES,"QWEN_FAILURE_CODE")
    finite_value("last_operation","installed-real-qwen.last-operation",QWEN_OPERATION_CODES,"QWEN_LAST_OPERATION")
    checkpoint=receipt.get("last_checkpoint")
    if type(checkpoint) is not str or checkpoint not in QWEN_CHECKPOINTS:checkpoint="NONE_OBSERVED"
    content=_local_text(root/"installed-real-qwen.status",tail=True)
    if content is not None:
        for item in content.splitlines():
            marker=item.strip()
            if marker in QWEN_CHECKPOINTS:checkpoint=marker
    status("QWEN_LAST_CHECKPOINT",checkpoint)
    status("QWEN_PROBE_LOG_PRESENT","YES" if content is not None else "NO")
    # A missing sidecar can indicate a failure before the probe's guarded
    # main() ran. Report only known exception class labels, never traceback.
    if content is not None:
        for value in ("ModuleNotFoundError","ImportError","SyntaxError","IndentationError",
                      "FileNotFoundError","PermissionError","UnicodeDecodeError","NativeCommandError"):
            if value+":" in content:status("QWEN_PROBE_ERROR_CLASS",value)

def test_qwen_failure_diagnostics():
    from contextlib import redirect_stdout
    from io import StringIO
    with tempfile.TemporaryDirectory(prefix="iwxa-w69-qwen-diag-") as tmp:
        root=Path(tmp);sandbox=root/"temporary-installed-fixture";sandbox.mkdir()
        secret="PRIVATE_QWEN_RESPONSE_SENTINEL"
        receipt=sandbox/"installed-witness.json"
        receipt.write_text(json.dumps({"status":"FAIL","phase":"QWEN_EXECUTE",
            "last_checkpoint":"AGENT_REAL_QWEN_MODEL_ACTIVE_READY","failure_code":secret}),encoding="utf-8")
        (sandbox/"installed-real-qwen.failure-code").write_text("MODEL_REASONING_UNFINISHED\n",encoding="ascii")
        (sandbox/"installed-real-qwen.last-operation").write_text("MODEL_TRY\n",encoding="ascii")
        (sandbox/"installed-real-qwen.status").write_text(
            secret+"\nAGENT_REAL_QWEN_MODEL_ACTIVE_READY\n",encoding="utf-16")
        output=StringIO()
        with redirect_stdout(output):report_qwen_failure(root)
        observed=output.getvalue()
        assert secret not in observed
        assert "QWEN_FAILURE_CODE=MODEL_REASONING_UNFINISHED" in observed
        assert "QWEN_LAST_OPERATION=MODEL_TRY" in observed
        assert "QWEN_LAST_CHECKPOINT=AGENT_REAL_QWEN_MODEL_ACTIVE_READY" in observed
        (sandbox/"installed-real-qwen.failure-code").write_text(secret,encoding="ascii")
        (sandbox/"installed-real-qwen.last-operation").write_text(secret,encoding="ascii")
        output=StringIO()
        with redirect_stdout(output):report_qwen_failure(root)
        observed=output.getvalue()
        assert secret not in observed
        assert "QWEN_FAILURE_CODE=NOT_OBSERVED" in observed and "QWEN_LAST_OPERATION=NOT_OBSERVED" in observed
    status("QWEN_DIAGNOSTICS_SELFTEST","PASS")

def verify_clean_checkout(q,root,label,env):
    code,data=q.run(label,["git","status","--porcelain","--untracked-files=all"],cwd=root,env=env,report=False,timeout=90)
    good=code==0 and not data.strip()
    status(label,"PASS" if good else "FAIL")
    return good

def delivery_root():
    return Path(os.environ["RUNNER_TEMP"])/"iwxa-agent069-stable-delivery"

def read_delivery_recipient():
    # The final W08.67 delivery for the existing owner decryptor succeeded
    # with this exact original LF PEM; the earlier unified preview used a
    # different key. Checkout on Windows may have converted LF to CRLF.
    pem=Path(__file__).resolve().parents[1]/"agent066-browser-source"/"delivery-recipient.pem"
    key=pem.read_bytes().replace(b"\r\n",b"\n")
    require(git_blob(key)==P["recipientKeyBlob"]
        and hashlib.sha256(key).hexdigest()==P["recipientKeySha256"],"DELIVERY_KEY_PIN")
    return key

def verify_delivery_envelope(envelope,setup,installer_sha,cipher_sha):
    with envelope.open("rb") as f:
        magic,pin,tree,size,digest,nonce,wrapped=HEADER.unpack(f.read(HEADER.size))
    require(magic==MAGIC and pin==P["agent"].encode() and tree==P["agentTree"].encode()
        and size==setup.stat().st_size and 1<=size<=MAX_SIZE
        and digest.hex()==installer_sha==sha(setup)
        and envelope.stat().st_size==HEADER.size+size+16
        and cipher_sha==sha(envelope),"DELIVERY_ENVELOPE")

def preflight_owner_delivery():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    key=read_delivery_recipient()
    recipient=serialization.load_pem_public_key(key)
    require(isinstance(recipient,rsa.RSAPublicKey) and recipient.key_size==3072,"DELIVERY_KEY_PIN")
    root=delivery_root()
    require(not root.exists() and not root.is_symlink(),"DELIVERY_CONTENTS")
    with tempfile.TemporaryDirectory(prefix="iwxa-w69-envelope-preflight-") as tmp:
        fixture=Path(tmp)/"fixture"
        encrypted=Path(tmp)/"fixture.iwxae"
        fixture.write_bytes(b"IWXA 0.6.9 delivery preflight")
        plain,sealed=encrypt_file(fixture,encrypted,key)
        verify_delivery_envelope(encrypted,fixture,plain,sealed)
    status("OWNER_DELIVERY_PREFLIGHT","PASS")

def deliver_qualified_setup(out):
    # Never include plaintext installers, receipts or private diagnostics.
    key=read_delivery_recipient()
    setup=out/"IWXA-Private-SetupCore-Candidate.exe"
    receipt=read_json(out/"logs"/"private-setup-core-build.json")
    require(receipt.get("setup_bytes")==setup.stat().st_size,"DELIVERY_SETUP_SIZE")
    delivery=delivery_root()
    delivery.mkdir(exist_ok=False)
    envelope=delivery/"IWXA-Personal-Agent-0.6.9-b50530ec.iwxae"
    installer_sha,cipher_sha=encrypt_file(setup,envelope,key)
    require(installer_sha==receipt["setup_sha256"]==sha(setup)
        and cipher_sha==sha(envelope),"DELIVERY_DIGEST")
    verify_delivery_envelope(envelope,setup,installer_sha,cipher_sha)
    (delivery/(envelope.name+".sha256")).write_text(cipher_sha+"\n",encoding="ascii")
    metadata={
        "schema":"IWXA_AGENT069_OWNER_ENCRYPTED_INSTALLER_V1",
        "version":"0.6.9","status":"STABLE_OWNER_RELEASE",
        "source_commit":P["agent"],"source_tree":P["agentTree"],
        "stable_ref":"stable/0.6.9","setup_core_commit":P["setup"],
        "workspace_knowledge":P["knowledge"],"atlas_commit":P["atlas"],
        "platform_version":"0.4.0","native_qualification_run":P["nativeAcceptedRun"],
        "delivery_qualification_run":int(os.environ["GITHUB_RUN_ID"]),
        "installer_sha256":installer_sha,"installer_bytes":setup.stat().st_size,
        "encrypted_sha256":cipher_sha,"encrypted_bytes":envelope.stat().st_size,
        "source_regression":"PASS","native_clean_install_qwen_gui_repair_rollback":"PASS",
        "native_upgrade":"NOT_REQUIRED_OWNER_DECISION","independent_final_acceptance":"NOT_RUN",
        "protected_kernel_candidate_activated":False,
        "recipient_sha256":P["recipientKeySha256"],"prior_owner_delivery_run":P["priorOwnerDeliveryRun"],
        "plaintext_uploaded":False,"production_accepted":False,"owner_stable_release":True,
    }
    (delivery/"metadata.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
    require({p.name for p in delivery.iterdir()}=={envelope.name,envelope.name+".sha256","metadata.json"},"DELIVERY_CONTENTS")
    status("STABLE_INSTALLER_SHA256",installer_sha)
    status("STABLE_ENVELOPE_SHA256",cipher_sha)
    status("STABLE_ENCRYPTED_DELIVERY","PASS")

def run(q,token):
    # Follow the existing native delivery owner: preserve exact repository
    # bytes and long-path support on this disposable Windows runner only.
    for key,value in (("core.autocrlf","false"),("core.longpaths","true")):
        require(q.run("NATIVE_GIT_CONFIG",["git","config","--global",key,value],
            cwd=q.root,report=False,timeout=30)[0]==0,"GIT_CONFIG")
    status("NATIVE_GIT_CONFIG","PASS")
    require(q.checkout(token,P["agent"],P["agentTree"]),"PRIVATE_SOURCE")
    token=""
    # The exact qualified product base is retained; this revision updates
    # only the native witness navigation contract and its regression.
    rc,commit_text=q.run("STAGER_PARENT_PIN",["git","cat-file","-p","HEAD"],report=False,timeout=30)
    parents=re.findall(r"(?m)^parent ([0-9a-f]{40})$",commit_text.split("\n\n",1)[0])
    require(rc==0 and parents==[P["stagerParent"]],"STAGER_PARENT_PIN")
    require(git_blob((q.src/"tools/stage_native_desktop_inputs.py").read_bytes())==P["stagerBlob"],"STAGER_BLOB")
    require(git_blob((q.src/"tests/test_agent06_setup_core_script_integrity.py").read_bytes())==P["stagerTestBlob"],"STAGER_TEST_BLOB")
    for rel,expected in P["witnessBlobs"].items():
        require(git_blob((q.src/rel).read_bytes())==expected,"MODELING_WITNESS_BLOB")
    status("EXACT_STAGER_REVISION","PASS")
    status("EXACT_MODELING_WITNESS_REVISION","PASS")
    # Fail before building if the exact Agent's authoritative release owner
    # rejects the selected public installer revision or release version.
    command=("from tools.build_setup_core_release import require_setup_owner_revision,read_native_product_version,ROOT;"
             "import sys;require_setup_owner_revision(sys.argv[1]);"
             "assert read_native_product_version(ROOT)==sys.argv[2]")
    rc,data=q.run("NATIVE_RELEASE_OWNER_PREFLIGHT",[sys.executable,"-B","-c",command,P["setup"],P["agentVersion"]],
        cwd=q.src,report=False,timeout=60)
    status("NATIVE_RELEASE_OWNER_PREFLIGHT","PASS" if rc==0 else "FAIL")
    if rc:
        for marker in ("setup_core_owner_revision_required","native_product_version_mismatch",
                       "native_product_identity_invalid","product_version_invalid","native_product_manifest_unreadable"):
            if marker in data:status("NATIVE_RELEASE_OWNER_REASON",marker.upper())
    require(rc==0,"RELEASE_OWNER_PREFLIGHT")
    owner=public_checkout(q,"Center",P["setup"],P["setupTree"],"setup-owner")
    core=public_checkout(q,"knowledge",P["knowledge"],P["knowledgeTree"],"knowledge")/"packages/t3-core"
    atlas=public_checkout(q,"Atlas",P["atlas"],P["atlasTree"],"atlas")
    lock=read_json(q.src/"config/public-module-sources.json")
    t3=[x for x in lock["modules"] if x["id"]=="t3"]
    require(len(t3)==1 and t3[0]["revision"]==P["knowledge"]
        and t3[0]["platformRelease"]["version"]=="0.4.0","ORIGINAL_T3_PIN")
    native_lock=q.src/"desktop/modeling-native/package-lock.json"
    require(git_blob(native_lock.read_bytes())==P["modelingLock"],"MODELING_LOCK")
    status("ORIGINAL_PUBLIC_SOURCES","PASS")
    py=q.venv("installedqa",["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
    require(py is not None,"QA_DEPENDENCIES")
    # The successful source regression attests the unchanged product base.
    # Repeat the original native staging and version identity suites on Windows.
    require(q.pytest("NATIVE_STAGE_REGRESSION",py,
        ["tests/test_agent06_setup_core_script_integrity.py"],timeout=300),"STAGER_REGRESSION")
    require(q.pytest("NATIVE_VERSION_REGRESSION",py,[
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_current_setup_core_owner_pinned_to_native_storage_defaults",
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_native_product_identity_uses_all_five_manifests",
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_native_product_rejects_drift_in_each_manifest_and_lock_root",
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_native_product_rejects_foreign_identity_and_invalid_version"
    ],timeout=120),"VERSION_REGRESSION")
    # Exercise the real lifecycle and archive adapter on Windows before the
    # installed Qwen witness. This test uses a synthetic inference response,
    # never replacing the original installed model execution requirement.
    require(q.pytest("WINDOWS_EXCHANGE_REAL_CORE",py,[
        "tests/test_work_areas_interaction.py::test_accepted_qwen_task_roundtrips_via_iwxa_between_core_instances",
        "tests/test_p03_iwxa_exchange.py"
    ],timeout=300),"EXCHANGE_REGRESSION")
    require(q.pytest("NATIVE_MODELING_WITNESS_CONTRACTS",py,[
        "tests/test_agent065_modeling_installed_witness.py::test_installed_modeling_navigation_matches_current_bilingual_controls",
        "tests/test_agent065_modeling_installed_witness.py::test_native_modeling_witness_is_after_qwen_and_is_not_a_browser_probe",
        "tests/test_agent065_modeling_installed_witness.py::test_modeling_gui_failure_is_bounded_and_navigation_is_explicit",
        "tests/test_agent065_modeling_installed_witness.py::test_modeling_gui_receipt_has_fixed_shape_and_real_native_exit_contract"
    ],timeout=180),"MODELING_WITNESS_REGRESSION")
    require(q.run("NATIVE_QA_DEPENDENCIES",[py,"-m","pip","install","--disable-pip-version-check","--no-cache-dir",
        "pywinauto==0.6.9","pillow==11.3.0","ortools==9.14.6206"],timeout=600)[0]==0,"QA_DEPENDENCIES")
    out=q.root/"setup-output"
    env=dict(q.env)
    env["PATH"]=str(Path(py).parent)+os.pathsep+env.get("PATH","")
    env["IWXA_AGENT065_MODELING_PYTHON"]=str(py)
    env["IWXA_AGENT06_QUALIFICATION_SCOPE"]="PERSONAL_RELEASE"
    env["QUALIFICATION_GROUP"]="engineering-installed"
    env.pop("CARGO_TARGET_DIR",None)
    env.pop("PSModulePath",None)
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    require(verify_clean_checkout(q,q.src,"AGENT_CHECKOUT_CLEAN",env),"CHECKOUT_CLEAN")
    require(verify_clean_checkout(q,owner,"SETUP_CHECKOUT_CLEAN",env),"CHECKOUT_CLEAN")
    require(verify_clean_checkout(q,atlas,"ATLAS_CHECKOUT_CLEAN",env),"CHECKOUT_CLEAN")
    require(verify_clean_checkout(q,core,"T3_CHECKOUT_CLEAN",env),"CHECKOUT_CLEAN")
    scripts=("build_setup_core_windows_candidate.ps1","qualify_setup_core_runtime.ps1",
        "qualify_setup_core_native_gui.ps1","qualify_setup_core_modeling_gui.ps1",
        "qualify_setup_core_full_product.ps1","qualify_setup_core_browser_gui.ps1",
        "qualify_setup_core_modeling_receipt_preflight.ps1")
    for i,name in enumerate(scripts,1):
        target=q.src/"tools"/name
        require(target.is_file(),"WITNESS_SOURCE")
        parse_env={**env,"IWXA_QA_PARSE_FILE":str(target)}
        check="$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($env:IWXA_QA_PARSE_FILE,[ref]$t,[ref]$e);if(@($e).Count -ne 0){exit 1}"
        result,_=q.run("POWERSHELL_PARSE_"+str(i),[ps,"-NoLogo","-NoProfile","-NonInteractive",
            "-Command",check],env=parse_env,report=False,timeout=60)
        status("POWERSHELL_PARSE_"+str(i),"PASS" if result==0 else "FAIL")
        require(result==0,"WITNESS_PARSE")
    # Do not select build-only, privacy-only or protected-candidate modes.
    # The original script must run its full native installation, Qwen, GUI,
    # repair/uninstall and rollback checks on this exact build.
    cmd=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
        "-File",q.src/"tools/build_setup_core_windows_candidate.ps1",
        "-CenterRoot",owner,"-CenterCommit",P["setup"],
        "-ReleaseCacheRoot",q.root/"release-cache","-OutputRoot",out,
        "-PublicT3CoreRoot",core,"-PublicAtlasRoot",atlas,"-RequireOriginalT3"]
    code,data=q.run("ORIGINAL_SETUP_AND_INSTALLED",cmd,env=env,report=False,timeout=15000)
    preflight=verify_receipt_preflight(out)
    built=verify_exact_setup_build(out)
    status("MODELING_RECEIPT_PREFLIGHT","PASS" if preflight else "NOT_CONFIRMED")
    status("ORIGINAL_SETUP_BUILD","PASS" if built else "NOT_CONFIRMED")
    payload=False
    try:
        manifest=read_json(out/"build/package/bootstrap/package-manifest.json")
        payload=(manifest.get("atlas_planning_original_included") is True
            and manifest.get("t3_original_one_dist_included") is True)
    except (OSError,ValueError,TypeError,AttributeError):pass
    status("ORIGINAL_ATLAS_T3_PAYLOAD","PASS" if payload else "NOT_CONFIRMED")
    unchanged=git_blob(native_lock.read_bytes())==P["modelingLock"]
    status("MODELING_LOCK_UNCHANGED","PASS" if unchanged else "FAIL")
    accepted=False
    try:
        result=json.loads(data)
        accepted=(code==0 and preflight and built and payload and unchanged
            and result.get("status")=="PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS"
            and result.get("source_commit")==P["agent"] and result.get("source_tree")==P["agentTree"]
            and result.get("setup_core_commit")==P["setup"] and result.get("version")==P["agentVersion"]
            and result.get("setup_sha256")==sha(out/"IWXA-Private-SetupCore-Candidate.exe")
            and result.get("private_artifacts_uploaded_to_public") is False
            and all(result.get(k) is True for k in (
                "installed_runtime_launch_accepted","native_gui_window_accepted",
                "installed_native_modeling_verified","installed_native_modeling_cold_readback_verified",
                "installed_native_modeling_gui_verified","installed_native_modeling_live_verified",
                "native_same_version_repair_rollback_accepted","native_clean_install_and_repair_accepted")))
    except (OSError,ValueError,TypeError,AttributeError):pass
    if not accepted:
        for key,value in witness_diagnostics(out).items():status(key,value)
        # Read the existing private checkpoint only as a finite public label.
        try:
            phase=(out/"logs/clean-setup-phase.status").read_text(encoding="utf-8-sig").strip()
            if phase in ("LOCAL_ACCEPTANCE","LOCAL_ACCEPTANCE_READBACK","NATIVE_RUNTIME_READBACK",
                    "ROLLBACK","ROLLBACK_READBACK","FINAL_RECEIPT"):status("CLEAN_SETUP_PHASE",phase)
        except (OSError,ValueError):pass
        report_setup_failure(out,data,code)
        report_native_failure(out,data)
        report_local_acceptance(out)
        report_qwen_failure(out)
        q.diagnostics("ORIGINAL_SETUP_AND_INSTALLED",data)
    status("NATIVE_CLEAN_INSTALL_QWEN_GUI_REPAIR_ROLLBACK","PASS" if accepted else "NOT_CONFIRMED")
    if accepted:deliver_qualified_setup(out)
    return accepted

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    api_token=os.environ.pop("GH_TOKEN","")
    root=None;good=False
    try:
        admit()
        status("EXACT_ADMISSION","PASS")
        require_source_qualification(api_token)
        test_nested_diagnostics()
        test_local_acceptance_diagnostics()
        test_qwen_failure_diagnostics()
        preflight_owner_delivery()
        api_token=""
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-w69-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception as error:
        known={"ADMISSION","SOURCE_QUALIFICATION","PRIVATE_SOURCE","PUBLIC_SOURCE","ORIGINAL_T3_PIN",
               "MODELING_LOCK","QA_DEPENDENCIES","CHECKOUT_CLEAN","WITNESS_SOURCE","WITNESS_PARSE","GIT_CONFIG","STAGER_PARENT_PIN","STAGER_BLOB","STAGER_TEST_BLOB","STAGER_REGRESSION","VERSION_REGRESSION","SETUP_OWNER_QUALIFICATION","RELEASE_OWNER_PREFLIGHT","EXCHANGE_REGRESSION","MODELING_WITNESS_BLOB","MODELING_WITNESS_REGRESSION","STABLE_NATIVE_EVIDENCE","DELIVERY_KEY_PIN","DELIVERY_SETUP_SIZE","DELIVERY_DIGEST","DELIVERY_CONTENTS","DELIVERY_ENVELOPE"}
        if type(error) is ValueError and str(error) in known:status("NATIVE_GATE_REASON",str(error))
        elif type(error) is RuntimeError and str(error) in known:status("NATIVE_GATE_REASON",str(error))
        elif type(error).__name__ in ("CalledProcessError","TimeoutExpired","FileNotFoundError",
                "KeyError","JSONDecodeError","OSError","ValueError","TypeError"):
            status("NATIVE_ERROR_CLASS",type(error).__name__)
        status("NATIVE_GATE_INTERNAL","FAIL")
    finally:
        token="";api_token=""
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
            good=good and clean
        if not good:
            delivery=delivery_root()
            if delivery.is_dir():shutil.rmtree(delivery,ignore_errors=True)
    status("UPGRADE_FROM_068","NOT_REQUIRED_OWNER_DECISION")
    status("INDEPENDENT_FINAL_ACCEPTANCE","NOT_RUN")
    status("PROTECTED_KERNEL_CANDIDATE_ACTIVATED","false")
    status("OWNER_STABLE_RELEASE","PASS" if good else "DELIVERY_NOT_CONFIRMED")
    status("PRODUCT_ACCEPTED","false")
    status("AGENT069_WINDOWS_ENGINEERING","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":raise SystemExit(main())
