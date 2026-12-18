"""One-shot Windows native Goose ZIP witness. No installed Agent GUI or public outputs."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "commit": "77fc6681c29ab75e132a6cc9449bdbad589088f9",
    "tree": "89c25630aa7cae70ad9aff8c0e63f7d00831b087",
    "scope": "AGENT0616_WINDOWS_GOOSE_LOCAL_ZIP_AND_GGUF_TASK_ONLY",
    "installed_gui": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-goose-local-zip.json"
PREFIX = "refs/heads/ci/once/agent0616-goose-local-zip/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-agent0616-goose-"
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



TEST_FILE = "tests/test_goose_local_zip_native.py"
TEST_CASE = "test_official_goose_local_zip_native_launch_and_cold_readback"
TEST_BLOB = "27b9c686325eba6cfbef4263de4c56800031fe42"
REQ_BLOB = "02fb6d155c55fac9433ab00f074a2307dc393b58"
MUST_SEE = ("ZIP_DIGEST_PASS","PLAN_AND_CONSENT_PASS","INSTALLED_WITHOUT_DOWNLOAD_PASS",
            "NATIVE_VERSION_PASS","COLD_READBACK_PASS", "MODEL_FILE_VERIFIED_PASS",
            "MODEL_IMPORTED_AND_SELECTED_PASS", "REAL_SYNTHETIC_TASK_PASS", "COLD_ADOPTION_AND_MODEL_PASS")


def test_case_passed(code, report):
    try:
        cases = list(ET.parse(report).iter("testcase"))
    except (ET.ParseError, OSError):
        return False
    return (code == 0 and len(cases) == 1 and cases[0].get("name") == TEST_CASE
            and not any(cases[0].find(tag) is not None for tag in ("failure", "error", "skipped")))


def milestones(output):
    lines = output.splitlines()
    observed = tuple(line.partition("=")[2] for line in lines
        if line.startswith("GOOSE_PC_STAGE=") and line.partition("=")[2] in MUST_SEE)
    for code in MUST_SEE:
        status("GOOSE_PC_" + code, "OBSERVED" if code in observed else "NOT_OBSERVED")
    return observed == MUST_SEE


def run(q, token, blob_id):
    if not q.checkout(token, PIN["commit"], PIN["tree"]):
        return False
    del token
    for rel, sha in ((TEST_FILE, TEST_BLOB), ("requirements-ci.txt", REQ_BLOB),
                     ("runtime/local_program_archive.py", "da5a639386739a0e43cb26ec7ea812152c096a65"),
                     ("tests/test_meta_harness_qwen_native_product.py", "a099a30fdb18885d2b11cc28ba66f64f6ba920e0")):
        if rel not in q.files or blob_id((q.src / rel).read_bytes()) != sha:
            return False
    status("PRIVATE_TEST_PIN", "PASS")
    py = q.venv("agent0616goose", ["requirements-ci.txt"])
    if py is None:
        return False
    env = {k: v for k, v in q.env.items() if not k.startswith(("IWXA_NATIVE_", "IWXA_QWEN_"))}
    env.update({"IWXA_NATIVE_GOOSE_LOCAL_ZIP":"1", "IWXA_NATIVE_GOOSE_LOCAL_TASK":"1",
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1"})
    report = q.logs / "GOOSE.xml"
    code, output = q.run("NATIVE_GOOSE", [
        py, "-m", "pytest", "-q", "-s", "--tb=no", TEST_FILE + "::" + TEST_CASE,
        "--basetemp=" + str(q.root / "pytest-scratch"), "--junitxml=" + str(report),
    ], env=env, timeout=1700, report=False)
    actual = test_case_passed(code, report)
    status("NATIVE_GOOSE_PYTEST", "PASS" if actual else "FAIL")
    checks = milestones(output)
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
    status("WINDOWS_GOOSE_LOCAL_ZIP_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
