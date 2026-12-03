"""Exact Agent 0.6.9 Windows engineering qualification on a disposable runner.
Reuse the original installer, native UI witness and rollback owner.
No product bytes, private logs, or raw diagnostics leave the runner.
"""
import hashlib,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status,git_blob
from release_gate import verify_receipt_preflight,read_json,witness_diagnostics

P=json.loads("{\"agent\":\"6ada904bf8879b57fa85d6797ea77bdf06b65880\",\"agentTree\":\"6078f7ee30535afe92462bb4b860d885fe747950\",\"atlas\":\"6a8526b407416539646b32f9e253c7f0afee0d29\",\"atlasTree\":\"66f9eee3b21c5dac4801409321126212c509025d\",\"knowledge\":\"d6f96faed5d52241b2b525561118e1849c15d74e\",\"knowledgeTree\":\"b7fba2715726ee6ffc02087b2b9f92eeb7eac586\",\"setup\":\"029c43c203cb2198e5ede8d482a3ffcdd9256c33\",\"setupTree\":\"b41aa615f660acf319efe764197b9fa9197a266d\",\"modelingLock\":\"9da7e581c3bd6041b45499a11deb1571e73d77d0\",\"agentVersion\":\"0.6.9\",\"sourceRun\":47133955926,\"sourceRequest\":\"14886a885c80bc356b2d414ca92bc94c523c4a74\",\"scope\":\"ENGINEERING_NATIVE_CURRENT_SETUP_OWNER\",\"productionAccepted\":false,\"kernelCandidateActivated\":false,\"sourceQualifiedAgent\":\"bf0cb35862dcc763783fcd814bf224a780352ff1\",\"sourceQualifiedTree\":\"5a52579fa7654bfc6b2cda9c17eff93abb0ad0e2\",\"stagerBlob\":\"0e5cc3f129e0ae6caf4261b7abaa05102f5fa0be\",\"stagerParent\":\"534d04a346f9ddeaed557e9a23243642ad6297ed\",\"stagerTestBlob\":\"17091eb1808c57c10ca61cf748a92791653aacfc\",\"setupOwnerRun\":46910422615}")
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
    status("BASE_SOURCE_QUALIFICATION","PASS")
    result=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["setupOwnerRun"])],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    run=json.loads(result.stdout)
    require(run.get("id")==P["setupOwnerRun"] and run.get("head_sha")==P["setup"]
        and run.get("path")==".github/workflows/setup-core-agent-storage-defaults.yml"
        and run.get("status")=="completed" and run.get("conclusion")=="success","SETUP_OWNER_QUALIFICATION")
    status("EXACT_SETUP_OWNER_QUALIFICATION","PASS")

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


def verify_clean_checkout(q,root,label,env):
    code,data=q.run(label,["git","status","--porcelain","--untracked-files=all"],cwd=root,env=env,report=False,timeout=90)
    good=code==0 and not data.strip()
    status(label,"PASS" if good else "FAIL")
    return good

def run(q,token):
    # Follow the existing native delivery owner: preserve exact repository
    # bytes and long-path support on this disposable Windows runner only.
    for key,value in (("core.autocrlf","false"),("core.longpaths","true")):
        require(q.run("NATIVE_GIT_CONFIG",["git","config","--global",key,value],
            cwd=q.root,report=False,timeout=30)[0]==0,"GIT_CONFIG")
    status("NATIVE_GIT_CONFIG","PASS")
    require(q.checkout(token,P["agent"],P["agentTree"]),"PRIVATE_SOURCE")
    token=""
    # The qualified base differs only by the stager and its tests; the
    # immediate parent is the qualified base plus the pinned stager fix.
    # Confirm the exact parent and locally verified staging input on this runner.
    rc,commit_text=q.run("STAGER_PARENT_PIN",["git","cat-file","-p","HEAD"],report=False,timeout=30)
    parents=re.findall(r"(?m)^parent ([0-9a-f]{40})$",commit_text.split("\n\n",1)[0])
    require(rc==0 and parents==[P["stagerParent"]],"STAGER_PARENT_PIN")
    require(git_blob((q.src/"tools/stage_native_desktop_inputs.py").read_bytes())==P["stagerBlob"],"STAGER_BLOB")
    require(git_blob((q.src/"tests/test_agent06_setup_core_script_integrity.py").read_bytes())==P["stagerTestBlob"],"STAGER_TEST_BLOB")
    status("EXACT_STAGER_REVISION","PASS")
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
    # The previous successful full source regression attests the parent.
    # Execute the complete original staging/Setup script contract suite
    # against the exact corrected candidate before the native build.
    require(q.pytest("NATIVE_STAGE_REGRESSION",py,
        ["tests/test_agent06_setup_core_script_integrity.py"],timeout=300),"STAGER_REGRESSION")
    require(q.pytest("NATIVE_VERSION_REGRESSION",py,[
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_current_setup_core_owner_pinned_to_native_storage_defaults",
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_native_product_identity_uses_all_five_manifests",
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_native_product_rejects_drift_in_each_manifest_and_lock_root",
        "tests/test_setup_core_release.py::PrivateReleasePackagingTests::test_native_product_rejects_foreign_identity_and_invalid_version"
    ],timeout=120),"VERSION_REGRESSION")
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
        q.diagnostics("ORIGINAL_SETUP_AND_INSTALLED",data)
    status("NATIVE_CLEAN_INSTALL_QWEN_GUI_REPAIR_ROLLBACK","PASS" if accepted else "NOT_CONFIRMED")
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
        api_token=""
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-w69-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception as error:
        known={"ADMISSION","SOURCE_QUALIFICATION","PRIVATE_SOURCE","PUBLIC_SOURCE","ORIGINAL_T3_PIN",
               "MODELING_LOCK","QA_DEPENDENCIES","CHECKOUT_CLEAN","WITNESS_SOURCE","WITNESS_PARSE","GIT_CONFIG","STAGER_PARENT_PIN","STAGER_BLOB","STAGER_TEST_BLOB","STAGER_REGRESSION","VERSION_REGRESSION","SETUP_OWNER_QUALIFICATION","RELEASE_OWNER_PREFLIGHT"}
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
    status("UPGRADE_FROM_068","NOT_RUN")
    status("INDEPENDENT_FINAL_ACCEPTANCE","NOT_RUN")
    status("PROTECTED_KERNEL_CANDIDATE_ACTIVATED","false")
    status("PRODUCT_ACCEPTED","false")
    status("AGENT069_WINDOWS_ENGINEERING","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":raise SystemExit(main())
