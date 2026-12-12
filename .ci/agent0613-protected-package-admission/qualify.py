"""Bounded source-only Agent checks; private checkout/logs are never uploaded."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent065-modeling"))
from qualify import Qualification, cleanup_private, status

PIN = json.loads(r'''{"agent":"eaea1fe70b13fb229a76cfe20d5500e20e3cf073","agentTree":"83d7e8dd92fd44f2265c1eb76f3806a458972609","payloadBlob":"5bf4d6e00e5335adf24bd2aa085b5ea908bd3ba5","testBlob":"e1c5b9a618b1599f01b9d80c004032b3374c1eb7","scope":"AGENT0613_EXACT_PACKAGE_ADMISSION_SOURCE_ONLY","publish":false,"productAccepted":false}''')
REQUEST = ".github/ci-requests/agent0613-protected-package-admission.json"
PREFIX = "refs/heads/ci/once/agent0613-protected-package-admission/"
BASE = "6c3ce44437386041c84a1966b42203af691bb524"

def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, encoding="utf-8").strip()

def admit():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref = os.environ["GITHUB_REF"]
    head = git("rev-parse", "HEAD")
    parent = ref[len(PREFIX):]
    return (os.name == "nt" and sys.version_info[:2] == (3, 12)
        and os.environ.get("GITHUB_REPOSITORY") == "Faust-S/Center"
        and os.environ.get("GITHUB_EVENT_NAME") == "push"
        and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
        and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and ref.startswith(PREFIX) and bool(re.fullmatch("[0-9a-f]{40}", parent))
        and all(event.get(k) is False for k in ("created", "deleted", "forced"))
        and event.get("ref") == ref and event.get("before") == parent
        and event.get("after") == head == os.environ["GITHUB_SHA"]
        and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
        and git("rev-parse", parent+"^") == BASE
        and set(git("diff-tree", "--no-commit-id", "--name-status", "-r", BASE, parent).splitlines())
             == {"A\t.github/workflows/agent0613-protected-package-admission.yml", "A\t.ci/agent0613-protected-package-admission/qualify.py"}
        and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8")) == {**PIN, "prepared_sha": parent})

def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    for path, key in (("tools/t3_one_core_payload.py","payloadBlob"),("tests/test_agent06_t3_setup_payload.py","testBlob")):
        if git("-C", str(q.src), "rev-parse", "HEAD:"+path) != PIN[key]:
            status("EXACT_AFFECTED_SOURCE", "FAIL")
            return False
    status("EXACT_AFFECTED_SOURCE", "PASS")
    # Use the original test modules, standard-library unittest; no private
    # source, test text or output copied into the public runner script/log.
    totals = [0, 0]
    ok = True
    for label, pattern in (("PACKAGE_ADMISSION","test_agent06_t3_setup_payload.py"),
                           ("KERNEL_IDENTITY","test_t3_kernel_candidate.py")):
        code, raw = q.run(label, [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", pattern, "-q"], timeout=240, report=False)
        match = re.search(r"^Ran (\d+) tests? in ", raw, re.M)
        count = int(match.group(1)) if match else 0
        good = code == 0 and count > 0 and re.search(r"^OK\s*$", raw, re.M) is not None
        status(label+"_TESTS", count)
        status(label, "PASS" if good else "FAIL")
        if not good:
            for reason in ("AssertionError","ModuleNotFoundError","ImportError","SyntaxError","PermissionError","FileNotFoundError"):
                if reason in raw:
                    status(label+"_ERROR_CLASS", reason)
            ok = False
        totals[0] += count
        if good:
            totals[1] += count
    status("TARGETED_TOTAL", totals[0])
    status("TARGETED_PASS", totals[1])
    return ok

def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    root = None
    ok = False
    clean = True
    try:
        if not admit():
            status("ADMISSION","FAIL")
            return 1
        status("ADMISSION","PASS")
        if sys.argv[1:] == ["--admit-only"]:
            return 0
        if sys.argv[1:]:
            return 1
        root = Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-package-", dir=os.environ["RUNNER_TEMP"]))
        q = Qualification(root)
        ok = run(q, token)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        status("SOURCE_CHECK_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean = cleanup_private(root)
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
        status("PRIVATE_T3_OWNER_CHECKOUT","NOT_PERFORMED")
        status("PROTECTED_ACTIVATION","NOT_PERFORMED")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("GROUP_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__ == "__main__":
    sys.exit(main())
