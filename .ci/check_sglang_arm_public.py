"""Exact official SGLang ARM CPU image and disposable offline model fixture."""
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from check_vllm_public import fetch, hashes, MODEL_HASH, MODEL_REV

REQ = ".github/ci-requests/agent0616-sglang-arm.json"
BRANCH = "refs/heads/ci/once/agent0616-sglang-arm/"
COMMIT = "7b8589365319557d81c693ad2596df7406763dcf"
TREE = "7e4a74408e7835ad4e2e1dba3711678efcbbf26d"
IMAGE = "lmsysorg/sglang@sha256:4d0478e729788fd9b8299d53e26b81dcf526e0bea08c2ee2fa2c55034da032a8"
CONFIG = "sha256:e8f406914be8de14791c5ae8621f341c5ef38e1724729589fa0c5bdb70b0325a"
EXPECTED = {"schema": "IWXA_SGLANG_ARM_CPU_REQUEST/1", "commit": COMMIT, "tree": TREE, "image": IMAGE,
            "model_revision": MODEL_REV, "model_sha256": MODEL_HASH, "publish": False}
RESULT = {"SGLANG_ARM_NATIVE_CPU_OPERATIONS=PASS", "SGLANG_ARM_REAL_AGENT_REPLY=PASS", "SGLANG_ARM_SERVER_STOPPED=PASS"}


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
    print("SGLANG_ARM_PUBLIC_ADMISSION=PASS", flush=True)


def preflight():
    if platform.machine() not in {"aarch64", "arm64"}:
        raise SystemExit("SGLANG_ARM_HOST_ARCHITECTURE=FAIL")
    if shutil.disk_usage(os.environ["RUNNER_TEMP"]).free < 8_000_000_000:
        raise SystemExit("SGLANG_ARM_HOST_DISK=FAIL")
    try:
        subprocess.run(["docker", "info", "--format", "{{.OSType}}"], check=True, timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("SGLANG_ARM_HOST_DOCKER=FAIL") from None
    print("SGLANG_ARM_HOST_PREFLIGHT=PASS", flush=True)


def qualify():
    admit()
    preflight()
    src = Path("private-sglang").resolve(strict=True)
    assert git("rev-parse", "HEAD", cwd=src) == COMMIT and git("rev-parse", "HEAD^{tree}", cwd=src) == TREE
    assert not git("status", "--porcelain", "--untracked-files=no", cwd=src)
    run_id = os.environ["GITHUB_RUN_ID"]
    assert re.fullmatch(r"[0-9]+", run_id)
    root = Path(os.environ["RUNNER_TEMP"]) / ("iwxa-sglang-arm-" + run_id)
    root.mkdir()
    with (root / "docker-pull.log").open("w", encoding="utf-8") as log:
        p = subprocess.run(["docker", "pull", "--platform", "linux/arm64", IMAGE], timeout=520,
                           stdout=log, stderr=subprocess.STDOUT)
    if p.returncode:
        raise SystemExit("SGLANG_ARM_IMAGE_PULL=FAIL")
    inspected, = json.loads(subprocess.check_output(["docker", "image", "inspect", IMAGE]))
    assert inspected["Os"] == "linux" and inspected["Architecture"] == "arm64" and inspected["Id"] == CONFIG
    assert "SGLANG_USE_CPU_ENGINE=1" in inspected["Config"]["Env"]
    print("SGLANG_ARM_VENDOR_IMAGE=PASS", flush=True)
    model = root / "model"
    model.mkdir()
    base = f"https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/resolve/{MODEL_REV}/"
    try:
        for name in ("config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.json"):
            fetch(base + name, model / name, 12_000_000)
            raw = json.loads((model / name).read_bytes())
            assert isinstance(raw, dict) and not raw.get("auto_map")
        assert json.loads((model / "config.json").read_bytes())["model_type"] == "llama"
        fetch(base + "merges.txt", model / "merges.txt", 2_000_000)
        fetch(base + "model.safetensors", model / "model.safetensors", 269060552, MODEL_HASH)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("SGLANG_ARM_PINNED_MODEL=FAIL") from None
    baseline = hashes(model)
    print("SGLANG_ARM_PINNED_MODEL=PASS", flush=True)
    for ordinal in (1, 2):
        name = f"iwxa-sglang-arm-{run_id}-{ordinal}"
        path = root / f"case-{ordinal}.log"
        try:
            with path.open("w", encoding="utf-8") as log:
                cp = subprocess.run(["docker", "run", "--rm", "--pull", "never", "--platform", "linux/arm64",
                    "--name", name, "--network", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                    "--read-only", "--shm-size", "1g", "--tmpfs", "/tmp:rw,nosuid,nodev,size=3g",
                    "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONPATH=/agent", "--env", "HOME=/tmp",
                    "--env", "HF_HOME=/tmp/hub", "--env", "HF_HUB_OFFLINE=1", "--env", "TRANSFORMERS_OFFLINE=1",
                    "--env", "SGLANG_USE_CPU_ENGINE=1", "--env", "DO_NOT_TRACK=1",
                    "--mount", f"type=bind,source={src},target=/agent,readonly",
                    "--mount", f"type=bind,source={model},target=/model,readonly", "--entrypoint", "/opt/.venv/bin/python3",
                    IMAGE, "/agent/qualification/agent0616/check_sglang_arm_cpu_native.py", "/model"],
                    stdout=log, stderr=subprocess.STDOUT, timeout=230)
        finally:
            subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        trace = path.read_text(encoding="utf-8", errors="replace").splitlines()
        markers = RESULT.intersection(trace)
        for marker in sorted(markers):
            print(marker, flush=True)
        for line in trace:
            if re.fullmatch(r"SGLANG_ARM_START_REASON=[A-Z_]{1,32}", line):
                print(line, flush=True)
        if cp.returncode or markers != RESULT:
            raise SystemExit(f"SGLANG_ARM_CASE_{ordinal}=FAIL")
        print(f"SGLANG_ARM_CASE_{ordinal}=PASS", flush=True)
    assert hashes(model) == baseline
    print("SGLANG_ARM_OFFLINE_RECREATE_AND_MODEL_RETENTION=PASS", flush=True)


if __name__ == "__main__":
    {"admit": admit, "preflight": preflight, "qualify": qualify}[sys.argv[1]]()
