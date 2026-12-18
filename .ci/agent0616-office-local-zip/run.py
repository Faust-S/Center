"""One-shot Windows original Office companion from local ZIP, native probe only."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "commit": "95315831705eb48411dd99ef691dc9df806998ac",
    "tree": "e040262e095eb35f1999d86bbbc08d6c7373ad11",
    "scope": "AGENT0616_WINDOWS_OFFICE_LOCAL_ZIP_RETAIN_RESTORE_SPARSE_IMPORT_WITNESS",
    "installed_gui": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-office-local-zip.json"
PREFIX = "refs/heads/ci/once/agent0616-office-local-zip/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-office-"
SHA = re.compile(r"[a-f0-9]{40}\Z")


def status(key, value):
    print(f"{key}={value}", flush=True)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, encoding="utf-8").strip()


def admit():
    if (os.environ.get("GITHUB_REPOSITORY") != "Faust-S/Center"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("RUNNER_OS") != "Windows"):
        return False
    ref = os.environ.get("GITHUB_REF", "")
    if not ref.startswith(PREFIX):
        return False
    parent = ref.removeprefix(PREFIX)
    if not SHA.fullmatch(parent):
        return False
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    head = git("rev-parse", "HEAD")
    return (all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ.get("GITHUB_SHA")
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST
            and not git("status", "--porcelain", "--untracked-files=no")
            and json.loads(Path(REQUEST).read_text(encoding="utf-8")) == {**PIN, "prepared_sha": parent}
            and all(git("rev-parse", "HEAD:" + HELPER_DIR + "/" + p) == sha for p, sha in HELPERS.items()))





TEST_FILE = "tests/test_office_local_zip_path.py"
TEST_CASE = "test_native_windows_office_companion_from_pc"
TEST_BLOB = "32c17ed97e88a6f36a1e0cf42c2e65c8186650dc"
REQ_BLOB = "02fb6d155c55fac9433ab00f074a2307dc393b58"
IDS = ("IWXA_EXCEL_MCP_V1", "IWXA_POWERPOINT_MCP_V1")
MUST_SEE = tuple("OFFICE_PC_" + id + "_" + stage for id in IDS
                 for stage in ("FIXTURE_PASS", "WORKER_PROOF_PASS", "COLD_FILES_PASS", "COLD_NATIVE_PROBE_PASS", "INSTALL_AND_COLD_PROBE_PASS", "REMOVE_RETAINED_PASS", "RESTORE_CONFLICT_PASS", "RESTORE_AND_COLD_PROBE_PASS"))


def passed_cases(code, report):
    try:
        cases = list(ET.parse(report).iter("testcase"))
    except (ET.ParseError, OSError):
        return False
    actual = [c.get("name") for c in cases]
    return (code == 0 and len(cases) == 2 and len(set(actual)) == 2
            and all(n is not None and n.startswith(TEST_CASE + "[") for n in actual)
            and not any(c.find(tag) is not None for c in cases for tag in ("failure","error","skipped")))


def regressions(code,report):
    if code==-2:
        return "TIMEOUT"
    try:
        cases=list(ET.parse(report).iter("testcase"))
    except (OSError,ET.ParseError):
        return "REPORT_NOT_OBSERVED"
    if any(node.find("error") is not None for node in cases):
        return "COLLECTION_OR_SETUP_ERROR"
    if any(node.find("failure") is not None for node in cases):
        return "ASSERTION_FAILED"
    if len(cases)!=3 or len({c.get("name") for c in cases})!=3 or any(
            not (c.get("name") or "").startswith("test_") or c.find("skipped") is not None for c in cases):
        return "CASE_COUNT_OR_SKIP"
    return "PASS" if code==0 else "PYTEST_EXIT"


def diagnostics(lines):
    finite = {
       "PHASE": ("RELEASE","FIXTURE","PLAN","APPLY","WAIT","WORKER_RECEIPT","COLD_FILES","COLD_NATIVE_PROBE","COLD","ORIGINAL_UNCHANGED","REMOVE_RETAINED","RESTORE_CONFLICT","RESTORE_COLD"),
       "FAILED_PHASE": ("RELEASE","FIXTURE","PLAN","APPLY","WAIT","WORKER_RECEIPT","COLD_FILES","COLD_NATIVE_PROBE","COLD","ORIGINAL_UNCHANGED","REMOVE_RETAINED","RESTORE_CONFLICT","RESTORE_COLD"),
       "ERROR_TYPE": ("AssertionError","ValueError","ProgramInstallError","LocalProgramArchiveError","HTTPError",
                     "URLError","TimeoutError","OSError","PermissionError","FileNotFoundError","KeyError","TypeError","OTHER"),
       "REASON": ("WRONG_ZIP","FILE_CHANGED","RELEASE_REJECTED","ALREADY_INSTALLED","NETWORK_GATE","BOOTSTRAP",
                  "INSTALL_FAILED","INSTALL_TIMEOUT","EXCEL_NATIVE_PROBE_FAILED","POWERPOINT_NATIVE_PROBE_FAILED",
                  "PATH_TOO_LONG","PLAN_REJECTED","RECEIPT_MISSING","WORKER_NOT_INSTALLED",
                  "SOURCE_MISMATCH","EXE_MISSING","REPORT_MISMATCH","COLD_NOT_INSTALLED","COLD_PROBE_FALSE",
                  "COLD_SOURCE_MISMATCH","REPORT_CHANGED","UNCLASSIFIED"),
    }
    finite["ERROR_TYPE"] += ("NameError","ImportError","ModuleNotFoundError","AttributeError")
    finite["WORKER_ERROR_TYPE"] = finite["ERROR_TYPE"]
    finite["WORKER_PHASE"] = ("APPLY","STAGE_ARCHIVE","EXTRACT_ARCHIVE","PROBE_EXECUTABLE")
    finite["WORKER_FAILED_PHASE"] = finite["WORKER_PHASE"]
    finite["WORKER_STATUS"] = ("INSTALLED_DETECTED","STARTED","RECHECK_REQUIRED","LOCAL_ARCHIVE_REJECTED",
                               "INSTALLER_FAILED_RECHECK_REQUIRED","OTHER")
    finite["REASON"] += ("THREAD_EXCEPTION",)
    for id in IDS:
        for key, values in finite.items():
            marker = "OFFICE_PC_" + id + "_" + key
            for value in values:
                if marker + "=" + value in lines:
                    status(marker,value)


def milestones(output):
    lines = [line[1:] if line.startswith((".OFFICE_PC_","FOFFICE_PC_")) else line
             for line in output.splitlines()]
    diagnostics(lines)
    observed = tuple(line for line in lines if line in MUST_SEE)
    for code in MUST_SEE:
        status(code, "OBSERVED" if code in observed else "NOT_OBSERVED")
    return len(observed) == len(MUST_SEE) and set(observed) == set(MUST_SEE)


def run(q, token, blob_id):
    from private_sparse_tools import checkout
    if not checkout(q, token, PIN["commit"], PIN["tree"], status):
        return False
    del token
    for rel, sha in ((TEST_FILE, TEST_BLOB), ("requirements-ci.txt", REQ_BLOB),
                     ("tools/prepare_agent0610_word_mcp.py", "66f4c07ec8ebdd8b05894751a5535b6ca7dea28a"),
                     ("runtime/programs_install.py", "d82ffa45638da6b8fb783019de2fba485eec534e"),
                     ("runtime/professional_install.py", "451693d96e1a81e79ea9228c7f4b70c2ac13fa16")):
        if rel not in q.files or blob_id((q.src / rel).read_bytes()) != sha:
            return False
    status("PRIVATE_TEST_PIN","PASS")
    py=q.venv("agent0616office",["requirements-ci.txt"])
    if py is None:
        return False
    env={k:v for k,v in q.env.items() if not k.startswith(("IWXA_NATIVE_","IWXA_EXCEL_","IWXA_POWERPOINT_"))}
    env.update({"IWXA_NATIVE_OFFICE_COMPANION_ZIP_FROM_PC":"1","IWXA_NATIVE_OFFICE_COMPANION_RETAIN_RESTORE":"1","PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1",
                "IWXA_EXCEL_MCP_NATIVE_INSTALL":"0","IWXA_POWERPOINT_ATTACH_REAL_COM":"0"})
    import_code,_=q.run("OFFICE_CORE_IMPORT",[
        py,"-c","from runtime.programs_install import ProgramInstallManager"
    ],env=env,timeout=60,report=False)
    status("OFFICE_CORE_IMPORT","PASS" if import_code==0 else "FAIL")
    if import_code:
        return False
    regression_report=q.logs/"OFFICE-REGRESSION.xml"
    code,_=q.run("OFFICE_LOCAL_ZIP_REGRESSIONS", [
        py,"-m","pytest","-q","--tb=no",TEST_FILE+"::OfficeLocalZipTests",
        "--junitxml="+str(regression_report),
    ],env=env,timeout=120,report=False)
    check=regressions(code,regression_report)
    status("OFFICE_LOCAL_ZIP_REGRESSIONS",check)
    if check!="PASS":
        return False
    report=q.logs/"OFFICE.xml"
    code,output=q.run("NATIVE_OFFICE", [
        py,"-m","pytest","-q","-s","--tb=no",TEST_FILE+"::"+TEST_CASE,
        "--basetemp="+str(q.root/"o"),"--junitxml="+str(report)
    ],env=env,timeout=1450,report=False)
    actual=passed_cases(code,report)
    status("NATIVE_OFFICE_PYTEST","PASS" if actual else "FAIL")
    checks=milestones(output)
    return actual and checks


def cleanup_probe(cleanup, runner_temp):
    proof = Path(tempfile.mkdtemp(prefix=CLEANUP_PREFIX, dir=runner_temp))
    (proof / "synthetic-marker.txt").write_text("no private source", encoding="utf-8")
    return bool(cleanup(proof) and not proof.exists())


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    root = cleanup = None
    ok, clean = False, True
    try:
        if os.name != "nt" or sys.version_info[:2] != (3, 12) or not admit():
            status("ADMISSION", "FAIL")
            return 1
        status("ADMISSION", "PASS")
        sys.path.insert(0, str(Path.cwd() / HELPER_DIR))
        from qualify import Qualification, cleanup_private, git_blob
        cleanup = cleanup_private
        if sys.argv[1:] == ["--admit"]:
            from private_sparse_tools import self_test
            self_test()
            clean = cleanup_probe(cleanup, os.environ["RUNNER_TEMP"])
            status("CLEANUP_PRECHECK", "PASS" if clean else "FAIL")
            return 0 if clean else 1
        if sys.argv[1:] or not token:
            status("PRIVATE_READ", "TOKEN_OR_RUN_SCOPE_UNAVAILABLE")
            return 1
        root = Path(tempfile.mkdtemp(prefix=CLEANUP_PREFIX, dir=os.environ["RUNNER_TEMP"]))
        ok = run(Qualification(root), token, git_blob)
    except Exception:
        status("QUALIFICATION_INTERNAL", "FAIL")
    finally:
        del token
        if root is not None:
            try:
                clean = bool(cleanup and cleanup(root))
            except Exception:
                clean = False
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
    status("INSTALLED_GUI", "NOT_RUN")
    status("PRODUCT_ACCEPTED", "false")
    status("WINDOWS_OFFICE_LOCAL_ZIP_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
