"""Fixed, best-effort Setup diagnostics; never emit private file contents."""
from pathlib import Path
import codecs
import json
import re
import sys
import tempfile

LIMIT = 512 * 1024
CLEAN = (
    "LOCAL_ACCEPTANCE", "LOCAL_ACCEPTANCE_READBACK", "NATIVE_RUNTIME_READBACK",
    "ROLLBACK", "ROLLBACK_READBACK", "FINAL_RECEIPT",
)
RUNTIME = ("MESA_OFFLINE_BATCH", "MESA_OFFLINE_BATCH_COLD",
    "SHORTCUT_READBACK", "OFFICE_EDIT_BUNDLE", "COLD_GUI_BOOT", "FIRST_CORE",
    "CORE_QUERIES", "INSTALLED_PROGRAM_ZIP_UI", "DRAFT_CREATE", "GUI_DRAFT_EDIT",
    "GUI_DRAFT_READBACK", "QWEN_EXECUTE", "COLD_RESTART", "COLD_CORE_QUERIES",
    "GUI_DRAFT_REOPEN", "QWEN_COLD_IMPORT", "GUI_RESULT", "GUI_TASK_SUBMIT",
    "GUI_TASK_RESULT", "GUI_TASK_REVIEW", "GUI_TASK_REVIEW_READBACK",
    "GUI_COLD_RESTART", "GUI_COLD_IMPORT", "MODELING_EXECUTE", "MODELING_COLD_RESTART",
    "MODELING_COLD_READBACK", "MODELING_GUI", "MODELING_AFTER_GUI_READBACK",
    "MODELING_LIVE_EXECUTE", "MODELING_LIVE_RESTART", "MODELING_LIVE_READBACK",
    "K03_TASK_EXECUTE", "K03_TASK_COLD_RESTART", "K03_TASK_COLD_READBACK",
    "CLEAN_STOP", "WITNESS_RECEIPT",
)
BUILD_ERRORS = {
    "private_setup_core_expected_agent06_consistent_version": "SOURCE_VERSION",
    "private_setup_witness_powershell_parse_failed": "WITNESS_SCRIPT_PARSE",
    "private_setup_witness_modeling_receipt_preflight_failed": "WITNESS_PREFLIGHT",
    "original_t3_qualified_product_one_dist_build_failed": "PRODUCT_DIST_BUILD",
    "original_t3_qualified_product_build_identity_invalid": "PRODUCT_DIST_IDENTITY",
    "private_setup_native_product_package_build_failed": "NATIVE_PRODUCT_PACKAGE_BUILD",
    "private_setup_core_package_build_failed": "SETUP_PACKAGE_BUILD",
    "private_setup_core_native_package_identity_invalid": "SETUP_PACKAGE_IDENTITY",
    "private_setup_core_local_acceptance_failed": "INSTALLER_ACCEPTANCE",
    "private_setup_core_local_acceptance_not_confirmed": "ACCEPTANCE_READBACK",
    "private_setup_core_rollback_failed": "ROLLBACK",
}
NESTED_BUILD_ERRORS = {
    "native_candidate_stub_compile_failed": "SETUP_STUB_COMPILE",
    "native_candidate_test_python_failed": "TEST_PYTHON_BOOTSTRAP",
    "native_candidate_desktop_source_stage_failed": "DESKTOP_SOURCE_STAGE",
    "native_candidate_modeling_stage_failed": "MODELING_SOURCE_STAGE",
    "native_candidate_u04_sources_failed": "U04_SOURCES",
    "native_candidate_u04_stage_failed": "U04_STAGE",
    "native_candidate_activity_sources_failed": "ACTIVITY_SOURCES",
    "native_candidate_frontend_dependencies_failed": "FRONTEND_DEPENDENCIES",
    "native_candidate_modeling_dependencies_failed": "MODELING_DEPENDENCIES",
    "native_candidate_frontend_build_failed": "FRONTEND_BUILD",
    "native_candidate_tauri_build_failed": "TAURI_BUILD",
    "native_candidate_rust_test_compile_failed": "RUST_TEST_COMPILE",
    "native_candidate_package_build_failed": "INNER_PACKAGE_BUILD",
    "native_candidate_package_identity_mismatch": "INNER_PACKAGE_IDENTITY",
    "native_candidate_setup_build_failed": "SETUP_BUNDLE_BUILD",
}
BUILD_BOUNDARIES = (
    ("native-setup-build.json", "SETUP_STUB_ATTEMPTED"),
    ("test-python-bootstrap.log", "TEST_PYTHON_ATTEMPTED"),
    ("native-desktop-source-stage.json", "DESKTOP_SOURCE_ATTEMPTED"),
    ("native-desktop-icon.json", "DESKTOP_ICON_ATTEMPTED"),
    ("native-modeling-stage.json", "MODELING_SOURCE_ATTEMPTED"),
    ("u04-source-preparation.json", "U04_SOURCE_ATTEMPTED"),
    ("u04-stage.json", "U04_STAGE_ATTEMPTED"),
    ("activity-source-preparation.json", "ACTIVITY_SOURCE_ATTEMPTED"),
    ("native-desktop-dependencies.log", "FRONTEND_DEPS_ATTEMPTED"),
    ("native-modeling-dependencies.log", "MODELING_DEPS_ATTEMPTED"),
    ("native-desktop-frontend-build.log", "FRONTEND_BUILD_ATTEMPTED"),
    ("native-desktop-build.log", "TAURI_ATTEMPTED"),
    ("native-rust-test-compile.log", "RUST_TEST_ATTEMPTED"),
    ("package-build-only.json", "INNER_PACKAGE_ATTEMPTED"),
    ("setup-build.json", "SETUP_BUNDLE_ATTEMPTED"),
)
ACCEPT_ERRORS = {
    "SETUP_LOCAL_PACKAGE_MISSING": "SETUP_PACKAGE_MISSING",
    "SETUP_LOCAL_ACTIVATION_INVALID": "FIRST_INSTALL",
    "SETUP_LOCAL_ON_DISK_IDENTITY_INVALID": "FIRST_INSTALL_FILES",
    "SETUP_LOCAL_LOCATION_READBACK_INVALID": "FIRST_INSTALL_LOCATIONS",
    "SETUP_LOCAL_WITNESS_FILE_MISSING": "WITNESS_SCRIPT_MISSING",
    "SETUP_LOCAL_WITNESS_TIMEOUT": "WITNESS_TIMEOUT",
    "SETUP_LOCAL_WITNESS_EXIT_FAILED": "WITNESS_EXIT",
    "SETUP_LOCAL_WITNESS_RECEIPT_MISSING": "WITNESS_RECEIPT_MISSING",
    "SETUP_LOCAL_WITNESS_READBACK_INVALID": "WITNESS_RECEIPT_REJECTED",
    "SETUP_LOCAL_REPAIR_NOT_ACTIVATED": "REPAIR",
    "SETUP_LOCAL_REPAIR_CONFIRM_OR_USER_DATA_LOST": "REPAIR_READBACK",
    "SETUP_LOCAL_UNINSTALL_OR_DATA_LOSS": "UNINSTALL_READBACK",
}

def read(path):
    try:
        with path.open("rb") as stream:
            raw=stream.read(LIMIT+1)
    except OSError:
        return ""
    if len(raw)>LIMIT:
        return ""
    enc="utf-16" if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig"
    return raw.decode(enc, errors="replace")

def fixed_error(path, table):
    message=read(path)
    return next((label for code,label in table.items()
                 if re.search(r"(?m)^"+re.escape(code)+r"[ \t]*\r?$",message)), "NOT_OBSERVED")

def nested_build_reason(logs, build_err):
    for path in (build_err, logs / "private-build-result.json"):
        value = fixed_error(path, NESTED_BUILD_ERRORS)
        if value != "NOT_OBSERVED":
            return value
    return "NOT_OBSERVED"

def last_build_boundary(logs):
    for filename, boundary in reversed(BUILD_BOUNDARIES):
        item = logs / filename
        if not item.is_symlink() and item.is_file():
            return boundary
    return "NOT_OBSERVED"

def compile_failure_kind(logs):
    frontend = read(logs / "native-desktop-frontend-build.log")
    if re.search(r"(?m)^.*\berror TS[0-9]{4}: ", frontend):
        return "TYPESCRIPT"
    if "MODELING_DESKTOP_BUILD_FAILED:../node_modules/vite/bin/vite.js" in frontend:
        return "VITE"
    if "MODELING_DESKTOP_BUILD_FAILED:../node_modules/typescript/bin/tsc" in frontend:
        return "TYPESCRIPT"
    native = read(logs / "native-desktop-build.log")
    if re.search(r"(?m)^error\[E[0-9]{4}\]: ", native):
        return "RUST_COMPILER"
    if re.search(r"(?m)^error: linking with ", native):
        return "WINDOWS_LINKER"
    return "NOT_OBSERVED"

DRAFT_STAGES = ("NOT_STARTED", "INITIAL_READBACK", "FIND_EDITOR", "FOCUS_EDITOR",
                "TYPE_FIXTURE", "FINAL_READBACK", "RECEIPT")
DRAFT_REASONS = ("AGENT_NATIVE_GUI_PROCESS_EXITED", "AGENT_NATIVE_GUI_TASK_EDITOR_UNAVAILABLE",
                 "AGENT_NATIVE_GUI_EDITOR_NOT_CLICKABLE", "AGENT_NATIVE_GUI_EDITOR_READBACK_MISMATCH",
                 "OTHER")


def diagnostics(out, build_err):
    logs=out/"logs"
    phase=read(logs/"clean-setup-phase.status").strip()
    try:
        report=json.loads(read(out/"temporary-installed-fixture"/"installed-witness.json"))
    except (ValueError, RecursionError):
        report={}
    if not isinstance(report,dict):
        report={}
    runtime=report.get("phase")
    status=report.get("status")
    return {
        "SETUP_CLEAN_PHASE": phase if phase in CLEAN else "NOT_OBSERVED",
        "SETUP_BUILD_REASON": fixed_error(build_err, BUILD_ERRORS),
        "SETUP_NESTED_BUILD_REASON": nested_build_reason(logs, build_err),
        "SETUP_LAST_BUILD_BOUNDARY": last_build_boundary(logs),
        "SETUP_COMPILE_FAILURE_KIND": compile_failure_kind(logs),
        "SETUP_ACCEPTANCE_REASON": fixed_error(logs/"public-test-local-stderr.txt", ACCEPT_ERRORS),
        "SETUP_RUNTIME_RECEIPT": status if status in ("PASS","FAIL") else "NOT_OBSERVED",
        "SETUP_RUNTIME_FAILED_PHASE": runtime if status=="FAIL" and runtime in RUNTIME else "NOT_OBSERVED",
        "SETUP_DRAFT_EDIT_CHECKPOINT": report.get("last_checkpoint") if status=="FAIL" and runtime=="GUI_DRAFT_EDIT" and report.get("last_checkpoint") in DRAFT_STAGES else "NOT_OBSERVED",
        "SETUP_DRAFT_EDIT_REASON": report.get("failure_code") if status=="FAIL" and runtime=="GUI_DRAFT_EDIT" and report.get("failure_code") in DRAFT_REASONS else "NOT_OBSERVED",
    }

def self_test():
    with tempfile.TemporaryDirectory() as scratch:
        out=Path(scratch)
        logs=out/"logs"; logs.mkdir()
        witness=out/"temporary-installed-fixture"; witness.mkdir()
        native=out/"native-error.log"
        assert set(diagnostics(out,native).values())=={"NOT_OBSERVED"}
        packet=witness/"installed-witness.json"
        draft={"status":"FAIL","phase":"GUI_DRAFT_EDIT","last_checkpoint":"FOCUS_EDITOR","failure_code":"AGENT_NATIVE_GUI_EDITOR_NOT_CLICKABLE"}
        packet.write_text(json.dumps(draft),encoding="utf-8")
        values=diagnostics(out,native)
        assert values["SETUP_DRAFT_EDIT_CHECKPOINT"]=="FOCUS_EDITOR"
        assert values["SETUP_DRAFT_EDIT_REASON"]=="AGENT_NATIVE_GUI_EDITOR_NOT_CLICKABLE"
        for edit in ({"last_checkpoint":"private path","failure_code":"private error"}, {"phase":"GUI_TASK_SUBMIT"}, {"status":"PASS"}):
            packet.write_text(json.dumps({**draft,**edit}),encoding="utf-8")
            values=diagnostics(out,native)
            assert values["SETUP_DRAFT_EDIT_CHECKPOINT"]==values["SETUP_DRAFT_EDIT_REASON"]=="NOT_OBSERVED"
            assert "private" not in json.dumps(values)
        packet.unlink()

        (logs/"clean-setup-phase.status").write_bytes("LOCAL_ACCEPTANCE".encode("utf-16"))
        (logs/"public-test-local-stderr.txt").write_text("SETUP_LOCAL_WITNESS_EXIT_FAILED\n")
        (witness/"installed-witness.json").write_text('{"status":"FAIL","phase":"CORE_QUERIES","secret":"PRIVATE_LOG"}')
        native.write_text("private_setup_core_local_acceptance_failed\n")
        assert tuple(diagnostics(out,native).values())==(
            "LOCAL_ACCEPTANCE","INSTALLER_ACCEPTANCE","NOT_OBSERVED","NOT_OBSERVED","NOT_OBSERVED","WITNESS_EXIT","FAIL","CORE_QUERIES","NOT_OBSERVED","NOT_OBSERVED")
        native.write_text(" + throw 'private_setup_core_local_acceptance_failed'\n")
        (witness/"installed-witness.json").write_text('{"status":"FAIL","phase":"PRIVATE_TEST_DATA"}')
        result=diagnostics(out,native)
        assert result["SETUP_BUILD_REASON"]==result["SETUP_RUNTIME_FAILED_PHASE"]=="NOT_OBSERVED"
        assert "PRIVATE" not in repr(result)
        (logs/"native-desktop-dependencies.log").write_text("count=10 token=PRIVATE_TEST_DATA")
        (logs/"native-desktop-build.log").write_text("path=PRIVATE_TEST_DATA")
        (logs/"private-build-result.json").write_text("native_candidate_tauri_build_failed\n")
        result=diagnostics(out,native)
        assert result["SETUP_NESTED_BUILD_REASON"]=="TAURI_BUILD"
        assert result["SETUP_LAST_BUILD_BOUNDARY"]=="TAURI_ATTEMPTED"
        assert "PRIVATE" not in repr(result)
        (logs/"private-build-result.json").write_text(" + throw 'native_candidate_tauri_build_failed'\n")
        assert diagnostics(out,native)["SETUP_NESTED_BUILD_REASON"]=="NOT_OBSERVED"
        (logs/"native-desktop-frontend-build.log").write_text("private.ts(1,2): error TS2322: PRIVATE_TEST_DATA\n")
        assert diagnostics(out,native)["SETUP_COMPILE_FAILURE_KIND"]=="TYPESCRIPT"
        (logs/"native-desktop-frontend-build.log").write_text("unrelated private string\n")
        (logs/"native-desktop-build.log").write_text("error[E0308]: PRIVATE_TEST_DATA\n")
        assert diagnostics(out,native)["SETUP_COMPILE_FAILURE_KIND"]=="RUST_COMPILER"
        assert "PRIVATE" not in repr(diagnostics(out,native))
        native.write_bytes(b"x"*(LIMIT+1))
        assert diagnostics(out,native)["SETUP_BUILD_REASON"]=="NOT_OBSERVED"
        (witness/"installed-witness.json").write_text("not JSON")
        assert diagnostics(out,native)["SETUP_RUNTIME_RECEIPT"]=="NOT_OBSERVED"
    print("SETUP_DIAGNOSTICS_SELFTEST=PASS")

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        self_test()
    elif len(sys.argv)==3:
        for key,value in diagnostics(Path(sys.argv[1]),Path(sys.argv[2])).items():
            print(f"{key}={value}")
    else:
        raise SystemExit(2)
