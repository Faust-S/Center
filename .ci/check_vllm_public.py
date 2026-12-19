"""One pinned vLLM CPU qualification; public logs contain only fixed markers."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
from time import monotonic
from urllib.parse import urlsplit
import urllib.request

REQ = ".github/ci-requests/agent0616-vllm-cpu.json"
BRANCH = "refs/heads/ci/once/agent0616-vllm-cpu/"
COMMIT = "64b76f1de77f08174aa67f9b2daaade6d83a9c14"
TREE = "38bb746904dd5e252456388e561b3b679509daad"
WHEEL = "vllm-0.35.0+cpu-cp38-abi3-manylinux_2_39_x86_64.whl"
WHEEL_HASH = "e4f71bdf01b433772c7b10f7bc4134e47ffba5f0ebe6a5eb6e9b39a3f5e0cc56"
MODEL_REV = "12fd25f77366fa6b3b4b768ec3050bf629380bac"
MODEL_HASH = "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c"
UV_ARCHIVE = "uv-x86_64-unknown-linux-gnu.tar.gz"
UV_HASH = "0bfe1e1319fcf977189b2cae1e39de6525f9412714a580b5c6d209d03e7dceab"
EXPECTED = {"schema": "IWXA_VLLM_CPU_WITNESS_REQUEST/1", "commit": COMMIT, "tree": TREE,
            "wheel_sha256": WHEEL_HASH, "model_revision": MODEL_REV, "model_sha256": MODEL_HASH,
            "uv_sha256": UV_HASH, "purpose": "cpu_offline_reinstall_and_two_agent_replies", "publish": False}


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
    print("VLLM_CPU_PUBLIC_ADMISSION=PASS", flush=True)


def preflight():
    if platform.machine() != "x86_64" or sys.version_info[:2] != (3, 12):
        raise SystemExit("VLLM_CPU_ARCH_OR_PYTHON=FAIL")
    version = os.confstr("CS_GNU_LIBC_VERSION")
    match = re.fullmatch(r"glibc (\d+)\.(\d+)", version or "")
    if not match or tuple(map(int, match.groups())) < (2, 39):
        raise SystemExit("VLLM_CPU_GLIBC=FAIL")
    flags = next(x for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("flags"))
    if not {"avx2", "avx512f"}.intersection(flags.split()):
        raise SystemExit("VLLM_CPU_INSTRUCTION_SET=FAIL")
    try:
        topology = json.loads(subprocess.check_output(["lscpu", "--json", "--extended=CPU,CORE,NODE", "--online"],
                                                      stderr=subprocess.DEVNULL, timeout=5))
        assert topology.get("cpus") and all(row.get("node") is not None for row in topology["cpus"])
    except (OSError, ValueError, subprocess.SubprocessError, AssertionError):
        raise SystemExit("VLLM_CPU_TOPOLOGY=FAIL") from None
    try:
        with tempfile.TemporaryDirectory(prefix="iwxa-vllm-ipc-") as where, socket.socket(socket.AF_UNIX) as ipc:
            ipc.bind(str(Path(where) / "local.sock"))
    except OSError:
        raise SystemExit("VLLM_CPU_LOCAL_IPC=FAIL") from None
    data = re.search(r"^MemAvailable:\s+(\d+) kB$", Path("/proc/meminfo").read_text(), re.MULTILINE)
    if not data or int(data.group(1)) < 6_000_000:
        raise SystemExit("VLLM_CPU_MEMORY=FAIL")
    print("VLLM_CPU_HOST_PREFLIGHT=PASS", flush=True)


def allowed(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.netloc in {
        "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        "huggingface.co", "cdn-lfs.hf.co", "cdn-lfs-us-1.hf.co", "cas-bridge.xethub.hf.co",
        "transfer.xethub.hf.co", "cdn-lfs.huggingface.co", "us.aws.cdn.hf.co",
    } and not p.username and not p.password and not p.fragment


class VendorRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, message, headers, newurl):
        if not allowed(newurl):
            raise OSError("outside_vendor_origins")
        return super().redirect_request(req, fp, code, message, headers, newurl)


def fetch(url, path, limit, expected=None):
    assert allowed(url)
    h, count, deadline = hashlib.sha256(), 0, monotonic() + 600
    req = urllib.request.Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "IWXA vLLM qualification"})
    with urllib.request.build_opener(VendorRedirect).open(req, timeout=50) as resp, path.open("xb") as out:
        assert allowed(resp.geturl())
        while chunk := resp.read(1024 * 1024):
            count += len(chunk)
            assert count <= limit and monotonic() < deadline
            h.update(chunk)
            out.write(chunk)
    assert count > 0
    if expected:
        assert h.hexdigest() == expected and count == limit
    return h.hexdigest()


def assets(root):
    wheel, archive, model = root / WHEEL, root / UV_ARCHIVE, root / "model"
    model.mkdir()
    fetch("https://github.com/vllm-project/vllm/releases/download/v0.35.0/" + WHEEL.replace("+", "%2B"), wheel, 167391909, WHEEL_HASH)
    fetch("https://github.com/astral-sh/uv/releases/download/0.13.15/" + UV_ARCHIVE, archive, 17665243, UV_HASH)
    uv = root / "uv"
    with tarfile.open(archive) as packaged:
        member = packaged.getmember("uv-x86_64-unknown-linux-gnu/uv")
        assert member.isfile() and 0 < member.size < 100_000_000
        with packaged.extractfile(member) as inp, uv.open("xb") as out:
            shutil.copyfileobj(inp, out)
    uv.chmod(0o700)
    base = f"https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/resolve/{MODEL_REV}/"
    files = ("config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.json")
    for name in files:
        fetch(base + name, model / name, 12_000_000)
        parsed = json.loads((model / name).read_bytes())
        assert isinstance(parsed, dict)
        if name in ("config.json", "tokenizer_config.json"):
            assert not parsed.get("auto_map")
    assert json.loads((model / "config.json").read_bytes())["model_type"] == "llama"
    fetch(base + "merges.txt", model / "merges.txt", 2_000_000)
    fetch(base + "model.safetensors", model / "model.safetensors", 269060552, MODEL_HASH)
    print("VLLM_CPU_PINNED_VENDOR_AND_LOCAL_MODEL=PASS", flush=True)
    return uv, wheel, model


def hashes(directory):
    out = {}
    for p in sorted(directory.iterdir()):
        assert p.is_file() and not p.is_symlink()
        with p.open("rb") as f:
            out[p.name] = hashlib.file_digest(f, "sha256").hexdigest()
    return out


def qualify():
    admit()
    preflight()
    src = Path("private-vllm").resolve(strict=True)
    assert git("rev-parse", "HEAD", cwd=src) == COMMIT and git("rev-parse", "HEAD^{tree}", cwd=src) == TREE
    assert not git("status", "--porcelain", "--untracked-files=no", cwd=src)
    root = Path(os.environ["RUNNER_TEMP"]) / ("iwxa-vllm-" + os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    try:
        uv, wheel, model = assets(root)
    except (OSError, ValueError, KeyError, tarfile.TarError, AssertionError, TimeoutError):
        raise SystemExit("VLLM_CPU_VENDOR_INPUTS=FAIL") from None
    baseline = hashes(model)
    python = Path(sys.executable).resolve()
    install = root / "program"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("IWXA_", "VLLM_", "HF_", "UV_", "PIP_", "HUGGINGFACE_"))}
    env.update(UV_CACHE_DIR=str(root / "cache"), UV_NO_CONFIG="1", UV_NO_PROGRESS="1", UV_PYTHON_DOWNLOADS="never",
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    program_python = install / "bin" / "python"
    def build(offline):
        with (root / "install.log").open("ab") as log:
            first = subprocess.run([uv, "venv", "--no-project", "--python", python, install], env=env, cwd=root,
                                   stdout=log, stderr=subprocess.STDOUT, timeout=35)
            if first.returncode:
                return False
            argv = [uv, "pip", "install", "--python", program_python, "--torch-backend", "cpu", "--only-binary", ":all:", wheel]
            if offline:
                argv.append("--offline")
            return subprocess.run(argv, env=env, cwd=root, stdout=log, stderr=subprocess.STDOUT, timeout=480).returncode == 0
    if not build(False):
        raise SystemExit("VLLM_CPU_ONLINE_INSTALL=FAIL")
    print("VLLM_CPU_ONLINE_INSTALL=PASS", flush=True)
    assert (install / "bin" / "vllm").is_file()
    shutil.rmtree(install)
    assert hashes(model) == baseline
    if not build(True):
        raise SystemExit("VLLM_CPU_OFFLINE_REINSTALL=FAIL")
    print("VLLM_CPU_OFFLINE_REINSTALL=PASS", flush=True)
    env.update(PYTHONPATH=str(src), IWXA_VLLM_CLI=str(install / "bin" / "vllm"), IWXA_VLLM_TEST_MODEL=str(model))
    env.update(VLLM_NO_USAGE_STATS="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", DO_NOT_TRACK="1")
    logpath = root / "proof.log"
    with logpath.open("w", encoding="utf-8") as log:
        proof = subprocess.run([program_python,"-m","unittest","discover","-s","qualification/agent0616",
                                "-p","check_vllm_cpu.py","-k","test_native_reply_and_restart_through_agent_adapter"],
                               env=env, stdout=log, stderr=subprocess.STDOUT, timeout=430, cwd=src)
    trace = logpath.read_text(encoding="utf-8", errors="replace")
    if proof.returncode or not re.search(r"Ran 1 test", trace) or not re.search(r"(?m)^OK\s*$", trace):
        reasons = (("operation not permitted", "OS_PERMISSION"), ("libgomp", "OPENMP"), ("no module named", "IMPORT"),
                   ("out of memory", "MEMORY"), ("address already in use", "PORT"), ("lscpu", "TOPOLOGY"),
                   ("http_", "HTTP"), ("tokenizer", "TOKENIZER"), ("timed out", "TIMEOUT"))
        reason = next((code for needle, code in reasons if needle in trace.lower()), "UNCLASSIFIED")
        print("VLLM_CPU_NATIVE_REASON=" + reason, flush=True)
        raise SystemExit("VLLM_CPU_ACTUAL_REPLY_AND_RESTART=FAIL")
    print("VLLM_CPU_ACTUAL_REPLY_AND_RESTART=PASS", flush=True)
    assert hashes(model) == baseline
    print("VLLM_CPU_LOCAL_MODEL_UNCHANGED=PASS", flush=True)


if __name__ == "__main__":
    {"admit": admit, "preflight": preflight, "qualify": qualify}[sys.argv[1]]()
