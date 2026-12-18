"""One-shot Windows source checks. Never publish source, logs or artifacts."""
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
    "commit": "9fd95bef6828f32db3e16f95605c8e9d2dc7300e",
    "tree": "6bcac44948566a492930d99a6c35d96e465dca11",
    "subject": "ff5e8a1217bdc4e15babc4d16660fec43e071c79",
    "subjectTree": "94a2abf41a2b5cebf06d81cfc618d917c9263e91",
    "catalogueBlob": "ddccc0bab56e3bde8c2230f7d992d15cfd4a6cd5",
    "scope": "AGENT0616_WINDOWS_SOURCE_PROGRAMS_AND_MODELS_ONLY",
    "installed": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-user-paths.json"
PREFIX = "refs/heads/ci/once/agent0616-user-paths/"
CATALOGUE = "qualification/agent0616/windows-source-catalog.json"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-agent0616-"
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


def require(condition):
    if not condition:
        raise ValueError("PIN_CHECK_FAILED")


def catalogue(q, blob_id):
    # The checkout adds exactly the separately verified catalogue to the tested subject.
    def repo(*args):
        return git("-C", str(q.src), *args)
    require(repo("rev-parse", "HEAD:" + CATALOGUE) == PIN["catalogueBlob"])
    raw = (q.src / CATALOGUE).read_bytes()
    require(blob_id(raw) == PIN["catalogueBlob"])
    cat = json.loads(raw)
    require(set(cat) == {"schema", "subject", "subjectTree", "groups", "inputs", "output", "installed"}
            and cat["schema"] == "IWXA_AGENT0616_WINDOWS_SOURCE_CATALOG/1"
            and cat["subject"] == PIN["subject"] and cat["subjectTree"] == PIN["subjectTree"]
            and cat["output"] == "COUNTS_AND_FIXED_CODES_ONLY" and cat["installed"] is False)
    require(set(cat["groups"]) == {"python", "desktop"}
            and set(cat["inputs"]) == {"requirements-ci.txt", "desktop/package.json", "desktop/package-lock.json"})
    patterns = {"python": r"tests/test_[A-Za-z0-9_]+\.py",
                "desktop": r"desktop/tests/[a-z0-9-]+\.test\.mjs"}
    for name, count in (("python", 14), ("desktop", 10)):
        files = cat["groups"][name]
        require(len(files) == count and all(re.fullmatch(patterns[name], p) for p in files))
        for p, sha in files.items():
            require(p in q.files and SHA.fullmatch(sha) and blob_id((q.src / p).read_bytes()) == sha)
    for p, sha in cat["inputs"].items():
        require(p in q.files and SHA.fullmatch(sha) and blob_id((q.src / p).read_bytes()) == sha)
    return cat


def run(q, token, blob_id, node_counts):
    if not q.checkout(token, PIN["commit"], PIN["tree"]):
        return False
    del token
    cat = catalogue(q, blob_id)
    status("CATALOGUE", "PASS")
    py = q.venv("agent0616", ["requirements-ci.txt"])
    py_ok = False
    if py is not None:
        files = sorted(cat["groups"]["python"])
        report = q.logs / "PYTHON_SOURCE.xml"
        code, _ = q.run("PYTHON_SOURCE", [py, "-m", "pytest", "-q", "--tb=no", *files,
            "-o", "junit_family=xunit1", "--junitxml=" + str(report)], timeout=900, report=False)
        try:
            cases = list(ET.parse(report).iter("testcase"))
            failed = sum(c.find("failure") is not None or c.find("error") is not None for c in cases)
            skipped = sum(c.find("skipped") is not None for c in cases)
            status("PYTHON_PASS", len(cases)-failed-skipped)
            status("PYTHON_FAIL", failed)
            status("PYTHON_SKIP", skipped)
            py_ok = code == 0 and len(cases)-failed-skipped > 0 and failed == 0
        except (OSError, ET.ParseError):
            pass
    status("PYTHON_SOURCE", "PASS" if py_ok else "FAIL")
    desk = q.src / "desktop"
    node = shutil.which("node")
    npm = shutil.which("npm.cmd")
    types = node_ok = False
    if node and npm:
        cli = Path(npm).parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
        if cli.is_file():
            lock = json.loads((desk / "package-lock.json").read_bytes())
            require(all(not name or (
                isinstance(row.get("resolved"), str)
                and row["resolved"].startswith("https://registry.npmjs.org/")
                and isinstance(row.get("integrity"), str) and row["integrity"]
            ) for name, row in lock["packages"].items()))
            npm_code, _ = q.run("DESKTOP_NPM", [node, cli, "ci", "--ignore-scripts", "--no-audit",
                "--no-fund", "--registry=https://registry.npmjs.org"], cwd=desk, timeout=450, report=False)
            status("DESKTOP_NPM", "PASS" if npm_code == 0 else "FAIL")
            if npm_code == 0:
                for p, sha in cat["inputs"].items():
                    require(blob_id((q.src / p).read_bytes()) == sha)
                tsc = desk / "node_modules" / "typescript" / "bin" / "tsc"
                types = q.run("DESKTOP_TYPES", [node, tsc, "--project", "tsconfig.json", "--noEmit"],
                              cwd=desk, timeout=420, report=False)[0] == 0
                tests = [p.removeprefix("desktop/") for p in sorted(cat["groups"]["desktop"])]
                code, output = q.run("DESKTOP_NODE", [node, "--test", "--test-reporter=tap", *tests],
                                     cwd=desk, timeout=420, report=False)
                counts = node_counts(output)
                if counts is not None:
                    for key in ("tests", "pass", "fail", "skipped", "cancelled", "todo"):
                        if key in counts:
                            status("NODE_" + key.upper(), int(counts[key]))
                node_ok = bool(counts and code == 0 and counts.get("pass", 0) > 0
                               and not counts.get("fail") and not counts.get("cancelled"))
    status("DESKTOP_TYPES", "PASS" if types else "FAIL")
    status("DESKTOP_NODE", "PASS" if node_ok else "FAIL")
    return py_ok and types and node_ok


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
        from report_evidence import node_counts
        cleanup = cleanup_private
        if sys.argv[1:] == ["--admit"]:
            clean = cleanup_probe(cleanup, os.environ["RUNNER_TEMP"])
            status("CLEANUP_PRECHECK", "PASS" if clean else "FAIL")
            return 0 if clean else 1
        if sys.argv[1:] or not token:
            status("PRIVATE_READ", "TOKEN_OR_RUN_SCOPE_UNAVAILABLE")
            return 1
        root = Path(tempfile.mkdtemp(prefix=CLEANUP_PREFIX, dir=os.environ["RUNNER_TEMP"]))
        ok = run(Qualification(root), token, git_blob, node_counts)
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
    status("WINDOWS_SOURCE_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
