"""Admit exact installed Agent UIA request before any private checkout."""
import json
import os
from pathlib import Path
import re
import subprocess

PIN = {
    "commit": "4001dfc8d8aad38e5142438d417c88090560cf85",
    "tree": "e463037b36d52f3974ca65b7addd9b4bf73f7c23",
    "scope": "AGENT0616_WINDOWS_INSTALLED_QWEN_ZIP_PICKER_WITH_SETUP_DIAGNOSTICS",
    "installed_gui": True,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-installed-zip-ui.json"
PREFIX = "refs/heads/ci/once/agent0616-installed-zip-ui/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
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
    return (event.get("repository",{}).get("full_name") == "Faust-S/Center"
            and event.get("repository",{}).get("private") is False
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ.get("GITHUB_SHA")
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST
            and not git("status", "--porcelain", "--untracked-files=no")
            and json.loads(Path(REQUEST).read_text(encoding="utf-8")) == {**PIN, "prepared_sha": parent}
            and all(git("rev-parse", "HEAD:" + HELPER_DIR + "/" + p) == sha for p, sha in HELPERS.items()))



if __name__ == "__main__":
    ok = False
    try:
        ok = admit()
    except Exception:
        pass
    status("INSTALLED_ZIP_UI_ADMISSION", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)
