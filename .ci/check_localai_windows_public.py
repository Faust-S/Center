"""One exact Windows LocalAI workflow; keep source copies and logs private."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from urllib.parse import urlsplit
import urllib.request

REQ = ".github/ci-requests/agent0616-localai-signed.json"
BRANCH = "refs/heads/ci/once/agent0616-localai-signed/"
COMMIT = "2bd2d2df260abd8aa091537528cd08908afe8d78"
TREE = "abdae9c84f22836faa147f62a7805579e9b984f9"
SERVER_SHA = "3492d92b997dca60fd05d41a2064dca376997622be3820fb9515af862efed8e4"
MODEL_SHA = "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"
BACKEND_REF = "quay.io/go-skynet/local-ai-backends@sha256:82fb0d5a780b54288445784b68731f541430b5e9994faf11013fe7ea7924ee24"
ISSUER = "https://token.actions.githubusercontent.com"
SIGNER = "https://github.com/mudler/LocalAI/.github/workflows/backend_build_windows.yml@refs/tags/v5.2.0"
EXPECTED = {"schema": "IWXA_LOCALAI_SIGNED_WINDOWS_REQUEST/1", "commit": COMMIT, "tree": TREE,
            "server_sha256": SERVER_SHA, "model_sha256": MODEL_SHA, "backend_ref": BACKEND_REF,
            "purpose": "strict_official_gallery_signed_cpu_inference_and_server_reinstall", "publish": False}
MARKERS = {"LOCALAI_AGENT_ACTUAL_CPU_REPLY_FIRST=PASS", "LOCALAI_WRONG_EXPLICIT_MODEL_REFUSED=PASS",
           "LOCALAI_AGENT_ACTUAL_CPU_REPLY_COLD=PASS", "LOCALAI_MODEL_AND_CONFIG_RETAINED=PASS"}


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()


def admit():
    parent, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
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
    print("LOCALAI_WINDOWS_PUBLIC_ADMISSION=PASS", flush=True)


def permitted(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.netloc in {
        "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        "huggingface.co", "cdn-lfs.hf.co", "cdn-lfs-us-1.hf.co", "cas-bridge.xethub.hf.co",
        "transfer.xethub.hf.co", "cdn-lfs.huggingface.co", "us.aws.cdn.hf.co",
    } and not p.username and not p.password and not p.fragment


class VendorRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, message, headers, newurl):
        if not permitted(newurl):
            raise OSError("vendor_redirect_denied")
        return super().redirect_request(req, fp, code, message, headers, newurl)


def fetch(url, dest, length, expected):
    assert permitted(url)
    h, count, deadline = hashlib.sha256(), 0, monotonic() + 480
    req = urllib.request.Request(url, headers={"User-Agent": "IWXA LocalAI qualification", "Accept-Encoding": "identity"})
    with urllib.request.build_opener(VendorRedirect).open(req, timeout=50) as resp, dest.open("xb") as stream:
        assert permitted(resp.geturl())
        while chunk := resp.read(1024 * 1024):
            count += len(chunk)
            assert count <= length and monotonic() <= deadline
            h.update(chunk)
            stream.write(chunk)
    assert count == length and h.hexdigest() == expected


def backend_category(trace):
    message = trace.casefold()
    for needle, code in (
        ("outside of trusted root", "GALLERY_PATH_ROOT"),
        ("could not read any gallery", "GALLERY_READ"),
        ("strict integrity", "VERIFICATION_POLICY"),
        ("no matching signatures", "NO_MATCHING_SIGNATURE"),
        ("signature verification", "SIGNATURE_VALIDATION"),
        ("certificate", "SIGNER_OR_CERTIFICATE"),
        ("access is denied", "FILESYSTEM_ACCESS"),
        ("unknown flag", "UNSUPPORTED_OPTION"),
        ("not found", "VENDOR_OR_BACKEND_NOT_FOUND"),
    ):
        if needle in message:
            return code
    return "UNCLASSIFIED"


def qualify():
    admit()
    src = Path("private-localai").resolve(strict=True)
    assert git("rev-parse", "HEAD", cwd=src) == COMMIT and git("rev-parse", "HEAD^{tree}", cwd=src) == TREE
    assert not git("status", "--porcelain", "--untracked-files=no", cwd=src)
    root = Path(os.environ["RUNNER_TEMP"]) / ("iwxa-localai-" + os.environ["GITHUB_RUN_ID"])
    root.mkdir()
    exe = root / "local-ai-v5.3.0-windows-amd64.exe"
    model = root / "Qwen3-0.6B-Q8_0.gguf"
    try:
        fetch("https://github.com/mudler/LocalAI/releases/download/v5.3.0/" + exe.name, exe, 233060864, SERVER_SHA)
        fetch("https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/23749fefcc72300e3a2ad315e1317431b06b590a/" + model.name,
              model, 639446688, MODEL_SHA)
    except (OSError, ValueError, AssertionError, TimeoutError):
        raise SystemExit("LOCALAI_WINDOWS_VENDOR_INPUTS=FAIL") from None
    print("LOCALAI_WINDOWS_VENDOR_INPUTS=PASS", flush=True)
    backends, system, home = root / "backends", root / "system-backends", root / "home"
    for folder in (backends, system, home):
        folder.mkdir()
    gallery_url = "https://raw.githubusercontent.com/mudler/LocalAI/bfb4ca2fdfa29b021ba4c68add3e470ab1cdc2bb/backend/index.yaml"
    policy = [{"name": "official-pinned-localai", "url": gallery_url,
               "verification": {"issuer": ISSUER, "identity": SIGNER, "source_repository": "https://github.com/mudler/LocalAI"}}]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("IWXA_", "LOCALAI_", "HF_", "HUGGINGFACE_"))}
    env.update(PYTHONPATH=str(src), HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home), APPDATA=str(home),
               TEMP=str(root), TMP=str(root), DO_NOT_TRACK="1", PYTHONDONTWRITEBYTECODE="1")
    empty_log = root / "server-auth.log"
    with empty_log.open("w", encoding="utf-8") as out:
        empty = subprocess.run([sys.executable, str(src / "qualification/agent0616/check_localai_no_backend.py"), str(exe)],
                               cwd=src, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=55)
    empty_lines = set(empty_log.read_text(encoding="utf-8", errors="replace").splitlines())
    for expected in ("LOCALAI_NATIVE_AUTHENTICATED_EMPTY_LIST=PASS", "LOCALAI_AGENT_MODEL_ABSENT_REFUSED=PASS"):
        if expected in empty_lines:
            print(expected, flush=True)
    if empty.returncode:
        raise SystemExit("LOCALAI_WINDOWS_AUTH_BASELINE=FAIL")
    backend_log = root / "backend.log"
    with backend_log.open("w", encoding="utf-8") as out:
        result = subprocess.run([str(exe), "backends", "install", "--require-backend-integrity", "--backends-path", str(backends),
                                 "--backends-system-path", str(system), "--backend-galleries", json.dumps(policy), "windows-llama-cpp"],
                                cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=320)
    trace = backend_log.read_text(encoding="utf-8", errors="replace")
    if result.returncode or not any("Image signature verified" in line and BACKEND_REF in line for line in trace.splitlines()):
        category = backend_category(trace) if result.returncode else "SIGNATURE_MARKER_ABSENT"
        print("LOCALAI_WINDOWS_BACKEND_CATEGORY=" + category, flush=True)
        raise SystemExit("LOCALAI_WINDOWS_BACKEND_SIGNATURE_INSTALL=FAIL")
    meta = json.loads((backends / "windows-llama-cpp" / "metadata.json").read_bytes())
    if meta.get("digest") != BACKEND_REF.split("@", 1)[1] or meta.get("gallery_url") != gallery_url:
        raise SystemExit("LOCALAI_WINDOWS_BACKEND_DIGEST=FAIL")
    print("LOCALAI_WINDOWS_BACKEND_SIGNATURE_INSTALL=PASS", flush=True)
    env["IWXA_LOCALAI_QUAL_PRIVATE_ROOT"] = str(root)
    log_path = root / "fixed-proof.log"
    with log_path.open("w", encoding="utf-8") as log:
        cp = subprocess.run([sys.executable, str(src / "qualification/agent0616/check_localai_signed_model.py"),
                             str(exe), str(backends), str(model), str(src / "config/fc3-local-inference-providers.json")],
                            cwd=src, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=400)
    observed = set()
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line in MARKERS and line not in observed:
            observed.add(line)
            print(line, flush=True)
        location = re.search(r'check_localai_signed_model\.py", line ([0-9]{1,3}),', line)
        if location:
            print("LOCALAI_WINDOWS_LAB_LINE=" + location[1], flush=True)
    if cp.returncode or observed != MARKERS:
        raise SystemExit("LOCALAI_WINDOWS_QUALIFICATION=FAIL")
    print("LOCALAI_WINDOWS_QUALIFICATION=PASS", flush=True)


if __name__ == "__main__":
    {"admit": admit, "qualify": qualify}[sys.argv[1]]()
