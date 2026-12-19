"""One exact Windows Node-RED report-handoff job; fixed markers only."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import urllib.request
import zipfile

REQ = ".github/ci-requests/agent0616-node-red-report.json"
BRANCH = "refs/heads/ci/once/agent0616-node-red-report/"
COMMIT = "9aa34ab793ccf0318b6ed262dd0e7c93d56d55b0"
TREE = "633b4b165ee136b3398203a92a7718544d5c5759"
NODE_NAME = "node-v24.24.0-win-x64"
NODE_SHA = "97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc"
EXPECTED = {"schema": "IWXA_NODE_RED_WINDOWS_REPORT_REQUEST/1", "commit": COMMIT, "tree": TREE,
            "node_sha256": NODE_SHA, "purpose": "node_red_portable_archive_exact_payload_and_report", "publish": False}
MARKERS = {
    "NODE_RED_RESULT_READ_BY_AGENT_FILE_ADAPTER=PASS",
    "NODE_RED_STOPPED_REPORT_RETAINED_READ_ONLY=PASS",
    "NODE_RED_KIT_EXACT_CACHE_CONTENTS=PASS",
    "NODE_RED_KIT_ARCHIVE_BYTES_MATCH=PASS",
    "NODE_RED_KIT_FIRST_INSTALL_OFFLINE=PASS",
    "NODE_RED_KIT_SAFE_START_LOCAL_EDITOR=PASS",
    "NODE_RED_KIT_REINSTALL_AND_REPORT=PASS",
}


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()


def admit():
    parent = git("rev-parse", "HEAD^")
    head = git("rev-parse", "HEAD")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert os.name == "nt" and event["repository"]["full_name"] == "Faust-S/Center"
    assert event["repository"]["private"] is False and os.environ["RUNNER_ENVIRONMENT"] == "github-hosted"
    assert os.environ["GITHUB_RUN_ATTEMPT"] == "1"
    assert all(event[k] is False for k in ("created", "deleted", "forced"))
    assert event["ref"] == BRANCH + parent and event["before"] == parent
    assert event["after"] == head == os.environ["GITHUB_SHA"]
    assert git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
    assert git("diff", "--name-status", "--no-renames", parent, head) == "A\t" + REQ
    assert json.loads(Path(REQ).read_bytes()) == {**EXPECTED, "prepared_sha": parent}
    print("NODE_RED_WINDOWS_PUBLIC_ADMISSION=PASS", flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise OSError("node_archive_redirect_denied")


def prepare_node(root):
    archive = root / (NODE_NAME + ".zip")
    url = "https://nodejs.org/dist/v24.24.0/" + archive.name
    h = hashlib.sha256()
    count = 0
    with urllib.request.build_opener(NoRedirect).open(url, timeout=40) as response, archive.open("xb") as f:
        while data := response.read(1024 * 1024):
            count += len(data)
            assert count <= 75_000_000
            h.update(data)
            f.write(data)
    assert h.hexdigest() == NODE_SHA
    with zipfile.ZipFile(archive) as packed:
        rows = packed.infolist()
        assert 0 < len(rows) < 15000 and sum(r.file_size for r in rows) < 350_000_000
        for r in rows:
            p = PurePosixPath(r.filename)
            assert p.parts and p.parts[0] == NODE_NAME and not p.is_absolute() and ".." not in p.parts
            assert ":" not in r.filename and "\\" not in r.filename and not stat.S_ISLNK(r.external_attr >> 16)
        packed.extractall(root)
    folder = root / NODE_NAME
    node, npm = folder / "node.exe", folder / "node_modules/npm/bin/npm-cli.js"
    assert node.is_file() and npm.is_file()
    print("NODE_RED_WINDOWS_NODE_VENDOR_INPUT=PASS", flush=True)
    return node, npm


def qualify():
    admit()
    src = Path("private-node-red").resolve(strict=True)
    assert git("rev-parse", "HEAD", cwd=src) == COMMIT and git("rev-parse", "HEAD^{tree}", cwd=src) == TREE
    assert not git("status", "--porcelain", "--untracked-files=no", cwd=src)
    root = Path(os.environ["RUNNER_TEMP"]) / ("iwxa-node-red-" + os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    node, npm = prepare_node(root)
    test = src / "qualification/agent0616/node-red"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("IWXA_", "NODE_AUTH", "NPM_"))}
    env.update(PYTHONPATH=str(src), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", TEMP=str(root), TMP=str(root))
    log_path = root / "fixed-proof.log"
    with log_path.open("w", encoding="utf-8") as log:
        cp = subprocess.run([sys.executable, str(test / "qualify_node_red_portable_kit.py"), str(node.parent), str(test), str(test / "portable")],
                            cwd=src, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=540)
    observed = set()
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line in MARKERS and line not in observed:
            observed.add(line)
            print(line, flush=True)
    if cp.returncode or observed != MARKERS:
        raise SystemExit("NODE_RED_WINDOWS_QUALIFICATION=FAIL")
    print("NODE_RED_WINDOWS_QUALIFICATION=PASS", flush=True)


if __name__ == "__main__":
    {"admit": admit, "qualify": qualify}[sys.argv[1]]()
