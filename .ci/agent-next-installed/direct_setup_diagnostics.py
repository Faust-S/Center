"""Direct observation of the original private Setup builder on its actual package.

Run only in the existing disposable Windows qualification. No private paths,
messages, package bytes, source, credentials or logs are published.
"""
import argparse,json,sys,traceback
from pathlib import Path

STAGES=frozenset(("IMPORT","OWNER_REVISION","SOURCE_IDENTITY","PRODUCT_VERSION",
                 "OWNER_FILES","PACKAGE_ADMISSION","ORIGINAL_BUILD","RESULT_IDENTITY"))
TYPES=frozenset(("SetupCoreReleaseError","ValueError","KeyError","OSError","FileNotFoundError",
    "PermissionError","UnicodeDecodeError","JSONDecodeError","BadZipFile","CalledProcessError",
    "SubprocessError","TimeoutExpired","TypeError","AttributeError","AssertionError",
    "ImportError","ModuleNotFoundError","RuntimeError","OverflowError","MemoryError"))
FILES={"tools/build_setup_core_release.py":"BUILDER",
       "tools/t3_kernel_candidate.py":"CANDIDATE",
       "runtime/t3_candidate_identity.py":"IDENTITY"}
CODES=frozenset((
    "setup_core_revision_invalid","setup_core_owner_revision_required",
    "native_product_identity_invalid","native_product_manifest_unreadable",
    "product_version_invalid","native_product_version_mismatch","command_failed",
    "private_setup_core_stage_invalid","private_setup_core_stage_materialize_product",
    "private_setup_core_stage_verify_materialization","private_setup_core_stage_compile_setup_stub",
    "private_setup_core_stage_assemble_setup_bundle","private_setup_core_stage_inspect_setup_bundle",
    "private_package_missing","private_package_schema_invalid","private_package_source_revision_mismatch",
    "private_product_managed_runtime_required","private_native_desktop_missing",
    "private_external_program_payloads_forbidden","private_install_receipt_invalid",
    "private_install_receipt_revision_mismatch","private_install_receipt_package_mismatch",
    "private_installed_file_verification_missing","private_runtime_not_materialized",
    "private_runtime_core_import_not_verified","private_runtime_path_invalid","private_install_tree_incomplete",
    "original_t3_employee_owner_flag_invalid","original_t3_employee_owner_requires_one_dist",
    "original_t2_installed_manifest_missing","original_t3_installed_manifest_duplicate",
    "original_t2_one_dist_installed_hash_mismatch","original_protected_activation_profile_invalid",
    "original_protected_activation_installed_identity_mismatch",
    "original_protected_activation_installed_hash_mismatch","original_t2_candidate_installed_hash_mismatch",
    "original_t3_employee_owner_installed_hash_mismatch","original_t3_unrequested_owner_payload_forbidden",
    "private_user_state_embedded","private_payload_symlink_forbidden","private_payload_secret_name_forbidden",
    "private_generated_python_bytecode_forbidden","windows_native_builder_required",
    "private_product_artifacts_forbidden_in_public_owner","setup_core_revision_mismatch",
    "setup_core_checkout_not_clean","product_checkout_not_clean","setup_core_builder_missing",
    "product_icon_missing","setup_core_output_must_be_outside_source","setup_core_final_native_readback_invalid",
    "agent06_original_t3_candidate_id_invalid","agent06_original_t3_candidate_receipt_identity_invalid",
    "agent06_original_t3_candidate_protected_history_receipt_invalid",
    "agent06_original_t3_candidate_receipt_kernel_hash_invalid","agent06_original_t3_candidate_dist_root_invalid",
    "agent06_original_t3_candidate_dist_kernel_hash_invalid","agent06_original_t3_candidate_manifest_identity_invalid",
    "agent06_original_t3_candidate_manifest_inventory_invalid","agent06_original_t3_candidate_manifest_kernel_hash_invalid",
    "agent06_original_t3_candidate_manifest_receipt_missing","agent06_original_t3_candidate_public_disposable_runner_required",
    "agent06_original_t3_candidate_explicit_request_required","agent06_original_t3_candidate_explicit_manifest_request_required",
    "archive_manifest_invalid","archive_manifest_mismatch","archive_member_missing",
    "archive_member_size_mismatch","payload_digest_mismatch","payload_path_invalid",
    "manifest_file_invalid","manifest_files_not_sorted","manifest_files_required",
    "source_digest_mismatch","package_unreadable","managed_runtime_capsule_invalid",
    "managed_runtime_capsule_mismatch","managed_runtime_core_import_not_verified",
    "managed_runtime_dependency_check_failed","managed_runtime_dependency_check_invalid",
    "managed_runtime_dependency_check_not_ready","managed_runtime_dependency_manifest_missing",
    "managed_runtime_not_staged","managed_runtime_python_missing","managed_runtime_expanded_size_mismatch",
    "managed_runtime_dependency_descriptor_invalid","managed_runtime_undeclared_dependency_cleanup_failed",
    "installed_product_payload_identity_mismatch","installed_product_payload_missing",
    "installed_product_payload_unreadable","install_writer_busy_or_stale","install_unclassified_content",
    "install_destination_not_file","install_destination_parent_not_directory","install_destination_symlink_forbidden",
    "fresh_install_root_not_empty","install_disk_probe_failed","install_artifact_size_metadata_invalid",
    "existing_receipt_invalid","install_receipt_unreadable","managed_runtime_path_escape",
    "managed_runtime_path_link_forbidden","managed_runtime_capsule_archive_invalid",
    "managed_runtime_capsule_payload_mismatch","managed_runtime_capsule_digest_mismatch",
    "managed_runtime_descriptor_mismatch","managed_runtime_dependencies_invalid",
    "installed_root_qualification_failed","DIRECT_SOURCE_IDENTITY","DIRECT_OWNER_FILES",
    "DIRECT_RESULT_IDENTITY","DIRECT_PYTHON_IDENTITY"))
def report_error(exc,repo,stage):
    codes=set()
    types=set()
    coords=set()
    numbers=set()
    current=exc
    visited=set()
    while current is not None and id(current) not in visited and len(visited)<10:
        visited.add(id(current))
        kind=type(current).__name__
        types.add(kind if kind in TYPES else "OTHER")
        message=str(current)
        codes.update(code for code in CODES if code in message)
        for name in ("errno","winerror"):
            value=getattr(current,name,None)
            if type(value) is int and 0<=value<=65535:
                numbers.add((name,value))
        for frame in traceback.extract_tb(current.__traceback__):
            try: rel=Path(frame.filename).resolve().relative_to(repo).as_posix()
            except (OSError,ValueError):continue
            if rel in FILES and 0<frame.lineno<=10000:
                coords.add((FILES[rel],frame.lineno))
        current=current.__cause__ or current.__context__
    return {"status":"FAIL","stage":stage,"codes":sorted(codes),"types":sorted(types),
            "coordinates":[list(x) for x in sorted(coords)],
            "numbers":[list(x) for x in sorted(numbers)]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("preflight","replay"))
    for arg in ("repo","owner","package","output","report"):
        p.add_argument("--"+arg,type=Path,required=True)
    for arg in ("commit","tree","owner-pin","candidate","version"):
        p.add_argument("--"+arg,required=True)
    args=p.parse_args()
    repo=args.repo.resolve();owner=args.owner.resolve()
    stage="IMPORT"
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(repo))
    try:
        from tools import build_setup_core_release as release
        stage="OWNER_REVISION"
        release.require_setup_owner_revision(args.owner_pin)
        if release._git(owner,"rev-parse","HEAD")!=args.owner_pin:
            raise release.SetupCoreReleaseError("setup_core_revision_mismatch")
        if release._git(owner,"status","--porcelain"):
            raise release.SetupCoreReleaseError("setup_core_checkout_not_clean")
        stage="SOURCE_IDENTITY"
        if (release._git(repo,"rev-parse","HEAD")!=args.commit or
                release._git(repo,"rev-parse","HEAD^{tree}")!=args.tree):
            raise release.SetupCoreReleaseError("DIRECT_SOURCE_IDENTITY")
        if release._git(repo,"status","--porcelain"):
            raise release.SetupCoreReleaseError("product_checkout_not_clean")
        stage="PRODUCT_VERSION"
        if release.read_native_product_version(repo)!=args.version:
            raise release.SetupCoreReleaseError("native_product_version_mismatch")
        stage="OWNER_FILES"
        if not all(x.is_file() for x in (owner/"installer/build_bundle.py",
                       owner/"installer/windows/build-stub.ps1",repo/"webui/iwxa-personal.ico")):
            raise release.SetupCoreReleaseError("DIRECT_OWNER_FILES")
        if args.mode=="replay":
            stage="PACKAGE_ADMISSION"
            manifest=release._inspect_product_package(args.package,args.commit,args.tree,args.candidate)
            if (manifest.get("t3_original_kernel_candidate_artifact")!=args.candidate or
                    manifest.get("t3_original_kernel_release_accepted") is not False):
                raise release.SetupCoreReleaseError("DIRECT_RESULT_IDENTITY")
            stage="ORIGINAL_BUILD"
            result=release.build(args.package,owner,args.owner_pin,args.output,sys.executable,args.candidate)
            stage="RESULT_IDENTITY"
            if (result.get("status")!="BUILT_UNQUALIFIED" or
                    result.get("private_source_commit")!=args.commit or
                    result.get("private_source_tree")!=args.tree or
                    result.get("version")!=args.version or
                    result.get("t3_original_kernel_candidate_artifact")!=args.candidate or
                    result.get("t3_original_kernel_release_accepted") is not False or
                    result.get("setup_sha256")!=release._sha(args.output)):
                raise release.SetupCoreReleaseError("DIRECT_RESULT_IDENTITY")
        result={"status":"PASS","stage":stage,"codes":[],"types":[],"coordinates":[],"numbers":[]}
    except Exception as exc:
        result=report_error(exc,repo,stage)
    args.report.write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    return 0 if result["status"]=="PASS" else 1

def safe_report(data):
    # Validate every exported value; never relay arbitrary exception text.
    if not isinstance(data,dict) or set(data)!={"status","stage","codes","types","coordinates","numbers"}:
        return None
    if data["status"] not in ("PASS","FAIL") or data["stage"] not in STAGES:return None
    if not isinstance(data["codes"],list) or len(data["codes"])>len(CODES) or not all(x in CODES for x in data["codes"]):return None
    if not isinstance(data["types"],list) or not all(x in TYPES|{"OTHER"} for x in data["types"]):return None
    coords=data["coordinates"]
    nums=data["numbers"]
    if not isinstance(coords,list) or len(coords)>50 or not all(isinstance(x,list) and len(x)==2 and x[0] in FILES.values() and type(x[1]) is int and 0<x[1]<=10000 for x in coords):return None
    if not isinstance(nums,list) or len(nums)>20 or not all(isinstance(x,list) and len(x)==2 and x[0] in ("errno","winerror") and type(x[1]) is int and 0<=x[1]<=65535 for x in nums):return None
    return data
if __name__=="__main__":raise SystemExit(main())
