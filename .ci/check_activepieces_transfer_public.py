"""Pinned fixture-only Activepieces report qualification."""
import json
from hashlib import sha256
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys


REQ = ".github/ci-requests/agent0616-activepieces-transfer.json"
BRANCH = "refs/heads/ci/once/agent0616-activepieces-transfer/"
COMMIT = "6319271ec3975456a990d4752d24e6632b125470"
TREE = "4fd998181f7c15ff48167997af06407fe7b0ab2f"
IMAGE = "activepieces/activepieces@sha256:bbc48fa5a77b3b642258bb9e91a5afd2743b85e309a353f4a734ef176a0012f9"
CONFIG = "sha256:0194b74dd50791af1ef82ff202d143fd00faf861121dcf1f30a112111c962a9f"
EXPECTED = {"schema": "IWXA_ACTIVEPIECES_TRANSFER_REQUEST/1", "commit": COMMIT, "tree": TREE, "image": IMAGE, "publish": False}
RESULT={"ACTIVEPIECES_FIXED_SYNTHETIC_FLOW_PUBLISHED=PASS","ACTIVEPIECES_NATIVE_FLOW_REPORT_READ_1=PASS","ACTIVEPIECES_NATIVE_FLOW_REPORT_READ_2=PASS","ACTIVEPIECES_NATIVE_HEALTH_1=PASS","ACTIVEPIECES_NATIVE_HEALTH_2=PASS","ACTIVEPIECES_NATIVE_PGLITE_VOLUME_REOPEN=PASS"}


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()


def admit():
    parent, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert sys.platform == "linux" and event["repository"]["full_name"] == "Faust-S/Center"
    assert event["repository"]["private"] is False and os.environ["RUNNER_ENVIRONMENT"] == "github-hosted"
    assert os.environ["GITHUB_RUN_ATTEMPT"] == "1"
    assert all(event[k] is False for k in ("created", "deleted", "forced"))
    assert event["ref"] == BRANCH + parent and event["before"] == parent
    assert event["after"] == head == os.environ["GITHUB_SHA"]
    assert git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
    assert git("diff", "--name-status", "--no-renames", parent, head) == "A\t" + REQ
    assert json.loads(Path(REQ).read_bytes()) == {**EXPECTED, "prepared_sha": parent}
    print("ACTIVEPIECES_PUBLIC_ADMISSION=PASS", flush=True)


def preflight():
    if platform.machine() != "x86_64":
        raise SystemExit("ACTIVEPIECES_HOST_ARCHITECTURE=FAIL")
    if shutil.disk_usage(os.environ["RUNNER_TEMP"]).free < 4_000_000_000:
        raise SystemExit("ACTIVEPIECES_HOST_DISK=FAIL")
    try:
        subprocess.run(["docker", "info", "--format", "{{.OSType}}"], check=True, timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("ACTIVEPIECES_HOST_DOCKER=FAIL") from None
    print("ACTIVEPIECES_HOST_PREFLIGHT=PASS", flush=True)


def qualify():
    admit()
    preflight()
    src = Path("private-activepieces").resolve(strict=True)
    assert git("rev-parse", "HEAD", cwd=src) == COMMIT and git("rev-parse", "HEAD^{tree}", cwd=src) == TREE
    assert not git("status", "--porcelain", "--untracked-files=no", cwd=src)
    run_id = os.environ["GITHUB_RUN_ID"]
    assert re.fullmatch(r"[0-9]+", run_id)
    root = Path(os.environ["RUNNER_TEMP"]) / ("iwxa-activepieces-" + run_id)
    root.mkdir()
    with (root / "docker-pull.log").open("wb") as log:
        result = subprocess.run(["docker", "pull", "--platform", "linux/amd64", IMAGE], stdout=log, stderr=log, timeout=330)
    if result.returncode:
        raise SystemExit("ACTIVEPIECES_VENDOR_PULL=FAIL")
    match, = json.loads(subprocess.check_output(["docker", "image", "inspect", IMAGE]))
    assert match["Architecture"] == "amd64" and match["Os"] == "linux" and match["Id"] == CONFIG
    print("ACTIVEPIECES_VENDOR_IMAGE=PASS",flush=True)
    script = src / "qualification/agent0616/check_activepieces_native_report.py"
    path = root / "proof.log"
    with path.open("wb") as log:
        result = subprocess.run([sys.executable,str(script),str(root)],cwd=src,env={**os.environ, "PYTHONPATH": str(src)},stdout=log,stderr=log,timeout=650)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    found = RESULT.intersection(lines)
    for mark in sorted(found):
        print(mark,flush=True)
    for line in lines:
        if re.fullmatch(r"ACTIVEPIECES_NATIVE_(CONTAINER_[12]=PASS|CONTAINER_STATE=[A-Z]{1,15}|START_CATEGORY=[A-Z_]{1,32})",line):
            print(line,flush=True)
        if re.fullmatch(r"ACTIVEPIECES_WEBHOOK_TESTED_VERSION=(0_2_1|0_3_0|0_3_1)", line):
            print(line, flush=True)
        unreviewed = re.fullmatch(r"RuntimeError: official_webhook_unreviewed_version_([0-9]{1,3}_[0-9]{1,3}_[0-9]{1,3})", line)
        if unreviewed:
            print("ACTIVEPIECES_WEBHOOK_UNREVIEWED_VERSION=" + unreviewed[1], flush=True)
        failure = re.fullmatch(r"RuntimeError: (signup|signin|piece_exact|piece_latest|create|import|publish|readflow|webhook)_http_([1-5][0-9]{2})", line)
        if failure:
            print("ACTIVEPIECES_REPORT_API_FAILURE=" + failure[1].upper() + "_" + failure[2], flush=True)
        elif line == "RuntimeError: official_webhook_exact_metadata_not_ready":
            print("ACTIVEPIECES_REPORT_CATALOG=WEBHOOK_NOT_VISIBLE", flush=True)
        elif line == "RuntimeError: required_official_webhook_version_not_visible":
            print("ACTIVEPIECES_REPORT_CATALOG=PINNED_VERSION_NOT_VISIBLE", flush=True)
        elif line in {"RuntimeError: unexpected_webhook_piece_identity", "RuntimeError: published_flow_not_enabled",
                      "ValueError: invalid_lab_object_id", "ValueError: unexpected_lab_session",
                      "ValueError: wrong_schema_or_stale_report", "json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)"}:
            print("ACTIVEPIECES_REPORT_CONTRACT_FAILURE=YES", flush=True)
        location = re.search(r'check_activepieces_pglite_container\.py", line ([0-9]{1,3}),',line)
        if location:
            print("ACTIVEPIECES_PROOF_LINE=" + location[1],flush=True)
    if result.returncode or found != RESULT:
        raise SystemExit("ACTIVEPIECES_NATIVE_REPORT_TEST=FAIL")
    # Transport only the small, schema-checked synthetic report. No real data or archive.
    path = root / "report-only" / "fixture-transfer.json"
    assert not path.is_symlink()
    with path.open("rb") as handle:
        wire = handle.read(257)
    assert 0 < len(wire) <= 256
    report = json.loads(wire)
    run_id = report.pop("run")
    assert isinstance(run_id, str) and re.fullmatch("[0-9a-f]{32}", run_id)
    assert report == {"schema": "iwxa.activepieces.lab-summary/1", "total": 3, "overdue": 1}
    report["run"] = run_id
    assert wire == json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"wire={wire.hex()}\nsha={sha256(wire).hexdigest()}\nrun={run_id}\n")
    print("ACTIVEPIECES_NATIVE_REPORT_TEST=PASS",flush=True)
    print("ACTIVEPIECES_LAB_TRANSFER_BYTES_PREPARED=PASS",flush=True)


if __name__ == "__main__":
    {"admit": admit, "preflight": preflight, "qualify": qualify}[sys.argv[1]]()
