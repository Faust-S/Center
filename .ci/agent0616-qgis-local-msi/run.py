"""One-shot Windows QGIS MSI local source and original point-projection task witness."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "commit": "aa1466de04a12d3058867ff5b33075da16d34cc1",
    "tree": "000915b2ef4048df9ad52c6ad7e26936ad09267a",
    "scope": "AGENT0616_WINDOWS_QGIS_LOCAL_MSI_POINTS_RETAIN_RESTORE",
    "installed_gui": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-qgis-local-msi.json"
PREFIX = "refs/heads/ci/once/agent0616-qgis-local-msi/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-qgis-"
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




TEST_FILE = "tests/test_agent067_professional_install.py"
TEST_CASE = "test_native_windows_qgis_install_and_core"
TEST_BLOB = "d558ee1bccc5181a7aafd4b63c4d392706e05850"
REQ_BLOB = "02fb6d155c55fac9433ab00f074a2307dc393b58"
MUST_SEE = ("QGIS_MSI_FIXTURE_SHA_PASS","QGIS_MSI_LOCAL_PLAN_PASS","QGIS_MSI_NATIVE_INSTALL_PASS",
            "QGIS_MSI_COLD_RECHECK_AND_CONNECTION_PASS","QGIS_MSI_SOURCE_UNCHANGED_PASS",
            "QGIS_MSI_REAL_POINTS_AND_COLD_READBACK_PASS","QGIS_NATIVE_REMOVE_RETAINED_PASS",
            "QGIS_NATIVE_RESTORE_CONFLICT_PASS","QGIS_NATIVE_RESTORE_AND_COLD_PROBE_PASS")


def test_case_passed(code, report):
    try:
        cases = list(ET.parse(report).iter("testcase"))
    except (ET.ParseError, OSError):
        return False
    return (code == 0 and len(cases) == 1 and cases[0].get("name") == TEST_CASE
            and not any(cases[0].find(tag) is not None for tag in ("failure", "error", "skipped")))


def milestones(output):
    lines = output.splitlines()
    observed = tuple(line for line in lines if line in MUST_SEE)
    for code in MUST_SEE:
        status(code, "OBSERVED" if code in observed else "NOT_OBSERVED")
    return observed == MUST_SEE


def run(q, token, blob_id):
    if not q.checkout(token, PIN["commit"], PIN["tree"]):
        return False
    del token
    for rel, sha in ((TEST_FILE, TEST_BLOB), ("requirements-ci.txt", REQ_BLOB),
                     ("runtime/local_program_archive.py", "3d912a8363ea324c2f55d2075698a79c6ec56ce4"),
                     ("qualification/modeling-preparation/requirements.txt", "237bb0c9e5212eeef80fc3972f5f44b1d5616fa6"),
                     ("tests/test_qgis_local_msi_path.py", "e8c4657f3e5a2226ea8f84ed46b9de709fbd94ff")):
        if rel not in q.files or blob_id((q.src / rel).read_bytes()) != sha:
            return False
    status("PRIVATE_TEST_PIN", "PASS")
    py = q.venv("agent0616qgis", ["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
    if py is None:
        return False
    env = {k: v for k, v in q.env.items() if not k.startswith(("IWXA_NATIVE_", "IWXA_PROFESSIONAL_", "IWXA_QGIS_"))}
    env.update({"IWXA_PROFESSIONAL_NATIVE_QGIS":"1","IWXA_PROFESSIONAL_NATIVE_QGIS_FROM_PC":"1",
                "IWXA_PROFESSIONAL_NATIVE_QGIS_RETAIN_RESTORE":"1",
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1"})
    regress = q.run("QGIS_LOCAL_MSI_REGRESSIONS", [
        py, "-m", "pytest", "-q", "--tb=no", "tests/test_qgis_local_msi_path.py", "tests/test_local_program_archive.py"
    ],env=env,timeout=150,report=False)[0]
    status("QGIS_LOCAL_MSI_REGRESSIONS","PASS" if regress==0 else "FAIL")
    if regress != 0:
        return False
    report = q.logs / "QGIS.xml"
    code, output = q.run("NATIVE_QGIS", [
        py, "-m", "pytest", "-q", "-s", "--tb=no", TEST_FILE + "::" + TEST_CASE,
        "--basetemp=" + str(q.root / "q"), "--junitxml=" + str(report),
    ], env=env, timeout=2400, report=False)
    actual = test_case_passed(code, report)
    status("NATIVE_QGIS_PYTEST", "PASS" if actual else "FAIL")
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
    status("WINDOWS_QGIS_LOCAL_MSI_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
