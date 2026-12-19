"""Pinned macOS ARM64 MLX-LM and actual Agent-provider verification."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import urllib.request

from check_vllm_public import fetch, hashes, MODEL_HASH, MODEL_REV

REQ = ".github/ci-requests/agent0616-mlx-apple-agent.json"
BRANCH = "refs/heads/ci/once/agent0616-mlx-apple-agent/"
COMMIT = "a4c2b93c5fd74b3c3ca04ee9cfbf346d3976f5c6"
TREE = "1f55d7ccc31415d545cac3c0e3ce30fc2ed70c2b"
WHEEL = "mlx_lm-0.32.2-py3-none-any.whl"
URL = "https://files.pythonhosted.org/packages/d1/4f/000eefdeb41388782b47e7f39904cf2d9e7e49a60df5e172097c358dba8e/" + WHEEL
WHEEL_SHA = "5c0991248cfff5872503d74f466d2532dd8cb7fb3670cb9be7a06d7305dadc04"
EXPECTED = {"schema": "IWXA_MLX_APPLE_AGENT_REQUEST/1", "commit": COMMIT, "tree": TREE,
            "wheel_sha256": WHEEL_SHA, "model_revision": MODEL_REV, "model_sha256": MODEL_HASH,
            "purpose": "apple_arm_agent_reply_and_wheelhouse_reinstall", "publish": False}


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()


def admit():
    parent, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    assert (platform.system(), platform.machine()) == ("Darwin", "arm64") and sys.version_info[:2] == (3, 12)
    assert event["repository"]["full_name"] == "Faust-S/Center" and event["repository"]["private"] is False
    assert os.environ["RUNNER_ENVIRONMENT"] == "github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"] == "1"
    assert all(event[k] is False for k in ("created", "deleted", "forced"))
    assert event["ref"] == BRANCH + parent and event["before"] == parent
    assert event["after"] == head == os.environ["GITHUB_SHA"]
    assert git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
    assert git("diff", "--name-status", "--no-renames", parent, head) == "A\t" + REQ
    assert json.loads(Path(REQ).read_bytes()) == {**EXPECTED, "prepared_sha": parent}
    print("MLX_APPLE_AGENT_PUBLIC_ADMISSION=PASS", flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise OSError("pypi_wheel_redirect_denied")


def assets(root):
    wheel, model = root / WHEEL, root / "model"
    model.mkdir()
    with urllib.request.build_opener(NoRedirect).open(URL, timeout=30) as resp:
        data = resp.read(546041)
    assert len(data) == 546040 and hashlib.sha256(data).hexdigest() == WHEEL_SHA
    wheel.write_bytes(data)
    base = f"https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/resolve/{MODEL_REV}/"
    for name in ("config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.json"):
        fetch(base + name, model / name, 12_000_000)
        assert not json.loads((model / name).read_bytes()).get("auto_map")
    fetch(base + "merges.txt", model / "merges.txt", 2_000_000)
    fetch(base + "model.safetensors", model / "model.safetensors", 269060552, MODEL_HASH)
    print("MLX_APPLE_AGENT_PINNED_VENDOR_AND_MODEL=PASS", flush=True)
    return wheel, model


def qualify():
    admit()
    src = Path("private-mlx").resolve(strict=True)
    assert git("rev-parse", "HEAD", cwd=src) == COMMIT and git("rev-parse", "HEAD^{tree}", cwd=src) == TREE
    assert not git("status", "--porcelain", "--untracked-files=no", cwd=src)
    root = Path(os.environ["RUNNER_TEMP"]) / ("iwxa-mlx-" + os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    try:
        wheel, model = assets(root)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("MLX_APPLE_AGENT_VENDOR_INPUTS=FAIL") from None
    model_before = hashes(model)
    wheelhouse, program = root / "wheelhouse", root / "program"
    wheelhouse.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("IWXA_", "MLX_", "HF_", "PIP_", "HUGGINGFACE_"))}
    env.update(PYTHONPATH=str(src), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PIP_CONFIG_FILE=os.devnull)
    with (root / "download.log").open("wb") as log:
        cp = subprocess.run([sys.executable, "-m", "pip", "--isolated", "download", "--only-binary=:all:", "--disable-pip-version-check",
                             "--index-url", "https://pypi.org/simple", "--dest", wheelhouse, wheel, "mlx==0.32.2"],
                            cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=330)
    if cp.returncode:
        raise SystemExit("MLX_APPLE_AGENT_WHEELHOUSE_PREPARE=FAIL")
    cache_before = hashes(wheelhouse)
    assert cache_before.get(WHEEL) == WHEEL_SHA and all(k.endswith(".whl") for k in cache_before)
    print("MLX_APPLE_AGENT_WHEELHOUSE_PREPARE=PASS", flush=True)

    python = program / "bin" / "python"
    for turn in (1, 2):
        with (root / f"install-{turn}.log").open("wb") as log:
            subprocess.run([sys.executable, "-m", "venv", program], cwd=root, env=env, stdout=log,
                           stderr=subprocess.STDOUT, timeout=55, check=True)
            cp = subprocess.run([python,"-m","pip","--isolated","install","--no-index","--find-links",wheelhouse,
                                 "--only-binary=:all:","--disable-pip-version-check",wheel,"mlx==0.32.2"],
                                cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=160)
        if cp.returncode:
            raise SystemExit(f"MLX_APPLE_AGENT_OFFLINE_INSTALL_{turn}=FAIL")
        print(f"MLX_APPLE_AGENT_OFFLINE_INSTALL_{turn}=PASS", flush=True)
        if turn == 1:
            shutil.rmtree(program)
            assert not python.exists() and hashes(model) == model_before
    logpath = root / "agent-proof.log"
    with logpath.open("wb") as log:
        p = subprocess.run([python, str(src / "qualification/agent0616/check_mlx_lm_apple_agent.py"), str(python), str(model)],
                           cwd=src, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=270)
    text = logpath.read_text(encoding="utf-8", errors="replace")
    required = {"MLX_APPLE_AGENT_REPLY_1=PASS", "MLX_APPLE_AGENT_REPLY_2=PASS", "MLX_APPLE_MODEL_WEIGHTS_UNCHANGED=PASS"}
    observed = required.intersection(text.splitlines())
    for line in sorted(observed):
        print(line, flush=True)
    for line in text.splitlines():
        if re.fullmatch(r"MLX_APPLE_AGENT_START_CAUSE=[A-Z_]{1,30}", line):
            print(line, flush=True)
        step = re.search(r'check_mlx_lm_apple_agent\.py", line ([0-9]{1,3}),', line)
        if step:
            print("MLX_APPLE_AGENT_LAB_LINE=" + step[1], flush=True)
    if p.returncode or observed != required:
        raise SystemExit("MLX_APPLE_AGENT_REAL_REPLY=FAIL")
    assert hashes(model) == model_before and hashes(wheelhouse) == cache_before
    print("MLX_APPLE_AGENT_QUALIFICATION=PASS", flush=True)


if __name__ == "__main__":
    {"admit": admit, "qualify": qualify}[sys.argv[1]]()
