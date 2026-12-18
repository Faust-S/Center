"""One-shot managed Mesa qualification, installed GUI not included."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "commit": "e975744cf62eb3d2e7cd8a524e466ea90195e4b5",
    "tree": "85bbe97c2025f7bfd7173485cbc7ea654db751a1",
    "scope": "AGENT0616_WINDOWS_MESA_MANAGED_PYPI_AND_REAL_CALCULATION",
    "installed_gui": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-mesa-user-path.json"
PREFIX = "refs/heads/ci/once/agent0616-mesa-user-path/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-mesa-"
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





TEST_FILE = "tests/test_agent0616_mesa_user_path.py"
TEST_CASE = "test_managed_mesa_installs_runs_and_reopens_real_batch"
TEST_PINS = {
    TEST_FILE: "f259d973793f25013a5362dba42a32dd17a54c39",
    "requirements-ci.txt": "02fb6d155c55fac9433ab00f074a2307dc393b58",
    "requirements.txt": "fd09c5c906c6f8bd6813f050c3f4f97469162bf6",
    "tools/qualify_setup_core_modeling.py": "8b7c7203315a81dd0fccf9d213c7241e718aa3d6",
    "config/runtime-bootstrap/windows-python.json": "98ca6dfe040f1efb8177efabe2bffbb0d7744cb6",
    "tools/ensure_windows_python_runtime.ps1": "6eee90bd20bf06347b99aac1ace2e216164266ff",
}
PHASES = ("OWNER","PLAN","INSTALL","TASK","COLD")
WITNESS = ("MESA_PC_PLAN_CONSENT_PASS","MESA_PC_NATIVE_INSTALL_PASS","MESA_PC_REAL_TASK_PASS",
           "MESA_PC_COLD_TASK_AND_INSTALL_PASS")

def milestones(output):
    rows=[line[1:] if line.startswith((".MESA_PC_","FMESA_PC_")) else line
          for line in output.splitlines()]
    for name in PHASES:
        if "MESA_PC_PHASE="+name in rows:
            status("MESA_PC_PHASE",name)
    result=tuple(line for line in rows if line in WITNESS)
    for code in WITNESS:
        status(code,"OBSERVED" if code in result else "NOT_OBSERVED")
    return result==WITNESS

def verified_case(code,report):
    if code==-2:
        return "TIMEOUT"
    try:
        rows=list(ET.parse(report).iter("testcase"))
    except (OSError,ET.ParseError):
        return "REPORT_NOT_OBSERVED"
    if any(row.find("error") is not None for row in rows):
        return "COLLECTION_OR_SETUP_ERROR"
    if any(row.find("failure") is not None for row in rows):
        return "ASSERTION_FAILED"
    if len(rows)!=1 or rows[0].get("name")!=TEST_CASE or rows[0].find("skipped") is not None:
        return "UNEXPECTED_CASE_OR_SKIP"
    return "PASS" if code==0 else "PYTEST_EXIT"

def run(q, token, blob_id):
    from private_sparse_tools import checkout
    if not checkout(q, token, PIN["commit"], PIN["tree"], status):
        return False
    del token
    for name,sha in TEST_PINS.items():
        if name not in q.files or not (q.src/name).is_file() or blob_id((q.src/name).read_bytes())!=sha:
            status("PRIVATE_TEST_PIN","FAIL")
            return False
    status("PRIVATE_TEST_PIN","PASS")
    py=q.venv("agent0616mesa",["requirements-ci.txt","requirements.txt"])
    if py is None:
        return False
    env={k:v for k,v in q.env.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_MESA_"))}
    env.update({"IWXA_AGENT0616_MESA_USER_PATH":"1","PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1"})
    report=q.logs/"MESA.xml"
    code,output=q.run("NATIVE_MESA",[
        py,"-m","pytest","-q","-s","--tb=no",TEST_FILE+"::"+TEST_CASE,
        "--basetemp="+str(q.root/"m"),"--junitxml="+str(report),
    ],env=env,timeout=1800,report=False)
    test=verified_case(code,report)
    status("NATIVE_MESA_PYTEST",test)
    bounded=milestones(output)
    return test=="PASS" and bounded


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
    status("WINDOWS_MESA_USER_PATH_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
