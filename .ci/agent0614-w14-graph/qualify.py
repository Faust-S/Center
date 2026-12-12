"""Bounded original Graph qualification. No private output publication."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "agent": "766a93fd4282a86917dffb5b48a876f0c5c4abc3",
    "agentTree": "42abbb1835b9f0e2fbb76d635a1ce42d529cd858",
    "scope": "AGENT0614_W14_GRAPH_SOURCE_ONLY",
    "publish": False,
    "productAccepted": False,
    "independentAccepted": False,
}
REQUEST = ".github/ci-requests/agent0614-w14-graph.json"
PREFIX = "refs/heads/ci/once/agent0614-w14-graph/"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9",
}
CATALOGUE = re.compile(r"tests/test_(?:graph_[A-Za-z0-9_]+|fc6_graph_[A-Za-z0-9_]+|fc6_daily_driver_graph_binding_m10)\.py\Z")


def status(key, value):
    print(key + "=" + str(value), flush=True)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, encoding="utf-8").strip()


def admit():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref = os.environ["GITHUB_REF"]
    if (os.environ.get("GITHUB_REPOSITORY") != "Faust-S/Center"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or not ref.startswith(PREFIX)):
        return False
    parent = ref[len(PREFIX):]
    head = git("rev-parse", "HEAD")
    return (bool(re.fullmatch("[0-9a-f]{40}", parent))
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ["GITHUB_SHA"]
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST
            and not git("status", "--porcelain", "--untracked-files=no")
            and json.loads(Path(REQUEST).read_text(encoding="utf-8")) == {**PIN, "prepared_sha": parent}
            and all(git("rev-parse", "HEAD:.ci/agent065-modeling/" + path) == sha
                    for path, sha in HELPERS.items()))


def groups(files):
    catalogue = sorted(p for p in files if CATALOGUE.fullmatch(p))
    history = [p for p in catalogue if p.endswith("/test_graph_history_persistent_cycle.py")]
    continuation = [p for p in catalogue if p.endswith("/test_graph_saved_result_real_cycle.py")]
    rest = [p for p in catalogue if p not in history and p not in continuation]
    if (len(catalogue), len(set(catalogue)), len(history), len(continuation), len(rest)) != (47, 47, 1, 1, 45):
        raise ValueError("CATALOGUE_SCOPE")
    return [("HISTORY_PERSISTENT", history, 1), ("CONTINUATION_CYCLE", continuation, 2),
            ("GRAPH_REGRESSION", rest, None)]


def strict_count(report, expected):
    cases = list(ET.parse(report).iter("testcase"))
    return len(cases) == expected and all(c.find(k) is None for c in cases for k in ("failure", "error", "skipped"))


def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    del token
    stages = groups(q.files)
    status("CATALOGUE_MODULES", sum(len(files) for _, files, _ in stages))
    manifest = "\n".join(p for _, files, _ in stages for p in files)
    status("CATALOGUE_SHA256", hashlib.sha256(manifest.encode()).hexdigest())
    py = q.venv("graphqa", ["requirements-ci.txt"])
    if py is None:
        return False
    ok = True
    for i, (label, files, expected) in enumerate(stages):
        base = q.root / ("p" + str(i))
        q.env["PYTEST_ADDOPTS"] = '--basetemp="' + str(base) + '"'
        passed = q.pytest(label, py, files, timeout=1500)
        if expected is not None:
            try:
                exact = strict_count(q.logs / (label + ".xml"), expected)
            except (OSError, ET.ParseError):
                exact = False
            status(label + "_EXACT_WITNESS", "PASS" if exact else "FAIL")
            passed = passed and exact
        ok = ok and passed
    return ok


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    root = None
    cleanup = None
    ok = False
    clean = True
    try:
        if not admit() or os.name != "nt" or sys.version_info[:2] != (3, 12):
            status("ADMISSION", "FAIL")
            return 1
        status("ADMISSION", "PASS")
        if sys.argv[1:] == ["--admit"]:
            return 0
        if sys.argv[1:] or not token:
            status("RUN_SCOPE", "FAIL")
            return 1
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent065-modeling"))
        from qualify import Qualification, cleanup_private
        cleanup = cleanup_private
        root = Path(tempfile.mkdtemp(prefix="iwxa-agent065-w14-", dir=os.environ["RUNNER_TEMP"]))
        ok = run(Qualification(root), token)
    except Exception:
        status("QUALIFICATION_INTERNAL", "FAIL")
    finally:
        del token
        if root is not None:
            try:
                clean = cleanup(root) if cleanup is not None else False
            except Exception:
                clean = False
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
        status("REAL_INFERENCE", "NOT_RUN")
        status("INSTALLED", "NOT_RUN")
        status("PRODUCT_ACCEPTED", "false")
    status("W14_GRAPH_SOURCE_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
