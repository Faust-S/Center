"""One-shot Windows Qwen Code local ZIP witness. No installation of Agent GUI or public outputs."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "commit": "21438c989b5e83b0cadd7b2664f4014659b1a646",
    "tree": "11c40d7349aff623919da9cc2c547d2c8dc0b1db",
    "scope": "AGENT0616_WINDOWS_QWEN_CODE_LOCAL_ZIP_AND_TASK_ONLY",
    "installed_gui": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-qwen-local-zip.json"
PREFIX = "refs/heads/ci/once/agent0616-qwen-local-zip/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-agent0616-qwen-"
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


TEST_FILE = "tests/test_meta_harness_qwen_native_product.py"
TEST_CASE = "test_real_qwen_ollama_original_task_to_review"
TEST_BLOB = "a099a30fdb18885d2b11cc28ba66f64f6ba920e0"
REQ_BLOB = "02fb6d155c55fac9433ab00f074a2307dc393b58"
MUST_SEE = (
    "QWEN_PC_ZIP_DIGEST_PASS",
    "QWEN_PC_PLAN_PASS",
    "QWEN_PC_START_PASS",
    "QWEN_PC_ZIP_INSTALLED_NO_DOWNLOAD_PASS",
    "ORIGINAL_MODEL_SELECTION_PASS",
    "REAL_MODEL_SMOKE_PASS",
    "REAL_QWEN_GRAPH_RESULT_PASS",
    "ORIGINAL_RESULT_RESTART_PASS",
    "PROCESS_CLEANUP_PASS",
)


REASONS = ("ARCHIVE_PATH", "ARCHIVE_UNREADABLE", "ARCHIVE_CHANGED", "ARCHIVE_DIGEST",
           "DESTINATION_PATH", "DESTINATION_REQUIRED", "RELEASE_LAYOUT", "MANIFEST_CHANGED",
           "FILE_SET_CHANGED", "FILE_CHANGED", "ARCHITECTURE", "DESTINATION_CONFLICT",
           "NETWORK_POLICY", "BUSY", "PLAN_CHANGED", "WORKER_EXCEPTION", "READBACK_INCONCLUSIVE",
           "NOT_DETECTED", "UNCLASSIFIED")
FILE_ERRORS = ("FILE_MISSING", "PATH_MISSING", "ACCESS_DENIED", "IN_USE", "PATH_TOO_LONG", "OTHER_OS_ERROR")
DIAGNOSTICS = frozenset(
    ["QWEN_PC_RECHECK_TIMEOUT", "QWEN_PC_FALLBACK_BLOCKED"]
    + ["QWEN_PC_" + phase + "_" + reason for phase in
       ("PLAN_EXCEPTION", "PLAN_BLOCKED", "START_EXCEPTION", "RECHECK_EXCEPTION", "RECHECK_OUTCOME")
       for reason in REASONS]
    + ["QWEN_PC_" + phase + "_" + reason for phase in ("EXTRACT", "FILES") for reason in FILE_ERRORS]
)


def test_case_passed(code, report):
    try:
        cases = list(ET.parse(report).iter("testcase"))
    except (ET.ParseError, OSError):
        return False
    return (code == 0 and len(cases) == 1 and cases[0].get("name") == TEST_CASE
            and not any(cases[0].find(tag) is not None for tag in ("failure", "error", "skipped")))


def check_stage_order(output):
    # Match exact complete markers. Never echo any log text supplied by a test.
    lines = output.splitlines()
    all_once = all(lines.count("QWEN_PRODUCT_STAGE=" + expected) == 1 for expected in MUST_SEE)
    ranked = tuple(line.partition("=")[2] for line in lines
                   if line.startswith("QWEN_PRODUCT_STAGE=") and line.partition("=")[2] in MUST_SEE)
    allowed_diagnostics = sorted(k for k in DIAGNOSTICS if "QWEN_PRODUCT_STAGE=" + k in lines)
    for code in allowed_diagnostics:
        status("QWEN_PC_DIAGNOSTIC", code)
    for expected in MUST_SEE:
        status(expected, "OBSERVED" if "QWEN_PRODUCT_STAGE=" + expected in lines else "NOT_OBSERVED")
    return all_once and ranked == MUST_SEE and not allowed_diagnostics


def run(q, token, blob_id):
    if not q.checkout(token, PIN["commit"], PIN["tree"]):
        return False
    del token
    for rel, sha in ((TEST_FILE, TEST_BLOB), ("requirements-ci.txt", REQ_BLOB),
                     ("runtime/local_program_archive.py", "da5a639386739a0e43cb26ec7ea812152c096a65"),
                     ("tests/test_local_program_archive.py", "69d625e7eeba7053854094a153520fe09c35cf17")):
        if rel not in q.files or blob_id((q.src / rel).read_bytes()) != sha:
            return False
    status("PRIVATE_TEST_PIN", "PASS")
    py = q.venv("agent0616qwen", ["requirements-ci.txt"])
    if py is None:
        return False
    regress, _ = q.run("WINDOWS_LOCAL_ARCHIVE_REGRESSION", [
        py, "-m", "unittest", "discover", "-s", "tests", "-p", "test_local_program_archive.py"
    ], timeout=150, report=False)
    status("WINDOWS_LOCAL_ARCHIVE_REGRESSION", "PASS" if regress == 0 else "FAIL")
    if regress != 0:
        return False
    env = {k: v for k, v in q.env.items() if not k.startswith(("IWXA_NATIVE_QWEN_", "IWXA_QWEN_"))}
    env.update({"IWXA_NATIVE_QWEN_PRODUCT_TEST": "1", "IWXA_NATIVE_QWEN_LOCAL_ZIP": "1",
                "IWXA_QWEN_QUALIFICATION_MODEL": "QWEN3_06B_Q8", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
    report = q.logs / "QWEN.xml"
    code, output = q.run("NATIVE_QWEN_CODE", [
        py, "-m", "pytest", "-q", "-s", "--tb=no", TEST_FILE + "::" + TEST_CASE,
        "--basetemp=" + str(q.root / "pytest-scratch"), "--junitxml=" + str(report),
    ], env=env, timeout=2200, report=False)
    actual = test_case_passed(code, report)
    status("NATIVE_QWEN_PYTEST", "PASS" if actual else "FAIL")
    observed = check_stage_order(output)
    return actual and observed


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
    status("WINDOWS_QWEN_LOCAL_ZIP_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
