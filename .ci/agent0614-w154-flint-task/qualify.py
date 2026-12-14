"""Exact W16 graphics file diagnostic; no private output publication."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "agent": "0ea75f23571f72a293b860c646a7420e6c138285",
    "agentTree": "acf278d2567eea1f24fb02a47ffb67bcb0c10727",
    "scope": "AGENT0614_W16_I2_GRAPHICS_STABILITY_DIAGNOSTIC_ONLY",
    "publish": False,
    "productAccepted": False,
    "independentAccepted": False
}

REQUEST = ".github/ci-requests/agent0614-w154-flint-task.json"
PREFIX = "refs/heads/ci/once/agent0614-w154-flint-task/"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9",
}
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


ORIGINAL = "tests/test_w153_graphics_model_resources.py"
DIAGNOSTIC = "qualification/agent0614/test_graphics_weight_stability_diagnostic.py"
BLOBS = {
    ORIGINAL: "6481a525cf39ac1cbbdd9de5292f16e8f0c39441",
    DIAGNOSTIC: "b54df4e5f2a2ceeceebe5b4c7b0a89646a0cac5c",
    "runtime/graphics_weight_readback.py": "63fb51e833506c8416ed89e27589212d9f71ddee",
}
BOUNDS = {
    "profile": (1, 4), "sample": (0, 63), "state": (0, 3),
    "reason": (0, 99), "line": (0, 180), "winerror": (0, 4390),
    "role": (0, 8), "identity_mask": (0, 31),
}
REASONS = set(range(14)) | {99}
WINERRORS = {0, 2, 3, 5, 32, 33, 80, 87, 122, 123, 206, 267, 999, 4390}


def exact_original(report):
    cases = list(ET.parse(report).iter("testcase"))
    return len(cases) == 40 and all(
        c.find(tag) is None for c in cases for tag in ("failure", "error", "skipped"))


def diagnostic_evidence(report):
    cases = list(ET.parse(report).iter("testcase"))
    if len(cases) != 256:
        return False
    seen = set()
    failed = []
    histogram = {}
    for case in cases:
        values = {}
        for prop in case.findall("./properties/property"):
            name = prop.get("name", "")
            if not name.startswith("gfx_diag_"):
                continue
            key = name[len("gfx_diag_"):]
            raw = prop.get("value", "")
            if key not in BOUNDS or key in values or not re.fullmatch(r"[0-9]{1,4}", raw):
                return False
            n = int(raw)
            low, high = BOUNDS[key]
            if not low <= n <= high:
                return False
            values[key] = n
        if set(values) != set(BOUNDS) or values["reason"] not in REASONS or values["winerror"] not in WINERRORS:
            return False
        pair = (values["profile"], values["sample"])
        if pair in seen or case.find("skipped") is not None:
            return False
        seen.add(pair)
        bad = case.find("failure") is not None or case.find("error") is not None
        if not bad and (values["state"] != 1 or any(values[k] for k in (
                "reason", "line", "winerror", "role", "identity_mask"))):
            return False
        if bad:
            failed.append(values)
            key = (values["state"], values["reason"], values["line"], values["winerror"],
                   values["role"], values["identity_mask"])
            histogram[key] = histogram.get(key, 0) + 1
    if seen != {(p, s) for p in range(1, 5) for s in range(64)}:
        return False
    status("GRAPHICS_DIAGNOSTIC_SAMPLES", len(seen))
    status("GRAPHICS_DIAGNOSTIC_FAILURES", len(failed))
    for profile in range(1, 5):
        status("GRAPHICS_DIAGNOSTIC_PROFILE_" + str(profile) + "_FAIL", sum(
            v["profile"] == profile for v in failed))
    for key, n in sorted(histogram.items()):
        status("GRAPHICS_DIAGNOSTIC_CLASS", ":".join(map(str, (*key, n))))
    # Bounded individual examples; every outcome contributes to counts/classes.
    for values in failed[:32]:
        status("GRAPHICS_DIAGNOSTIC_SAMPLE", ":".join(str(values[k]) for k in BOUNDS))
    return True


def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    del token
    for path, blob in BLOBS.items():
        if path not in q.files or git("-C", str(q.src), "rev-parse", "HEAD:" + path) != blob:
            status("GRAPHICS_DIAGNOSTIC_SOURCE_IDENTITY", "FAIL")
            return False
    status("GRAPHICS_DIAGNOSTIC_SOURCE_IDENTITY", "PASS")
    py = q.venv("graphicsqa", ["requirements-ci.txt"])
    if py is None:
        return False
    q.env["PYTEST_ADDOPTS"] = '--basetemp="' + str(q.root / "p0") + '"'
    original = q.pytest("GRAPHICS_ORIGINAL", py, [ORIGINAL], timeout=600)
    try:
        exact = exact_original(q.logs / "GRAPHICS_ORIGINAL.xml")
    except (OSError, ET.ParseError, ValueError):
        exact = False
    status("GRAPHICS_ORIGINAL_EXACT", "PASS" if exact else "FAIL")
    q.env["PYTEST_ADDOPTS"] = '--basetemp="' + str(q.root / "p1") + '"'
    repeated = q.pytest("GRAPHICS_STABILITY_DIAGNOSTIC", py, [DIAGNOSTIC], timeout=1200)
    try:
        evidence = diagnostic_evidence(q.logs / "GRAPHICS_STABILITY_DIAGNOSTIC.xml")
    except (OSError, ET.ParseError, ValueError, TypeError):
        evidence = False
    status("GRAPHICS_DIAGNOSTIC_EVIDENCE", "PASS" if evidence else "FAIL")
    status("INTEGRATED_2700", "NOT_RUN_THIS_DIAGNOSTIC")
    return original and exact and repeated and evidence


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
        root = Path(tempfile.mkdtemp(prefix="iwxa-agent0614-gfx-", dir=os.environ["RUNNER_TEMP"]))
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
        status("NATIVE_EXCHANGE", "NOT_RUN")
        status("REAL_INFERENCE", "NOT_RUN")
        status("INSTALLED", "NOT_RUN")
        status("PRODUCT_ACCEPTED", "false")
    status("W16_GRAPHICS_STABILITY_DIAGNOSTIC", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
