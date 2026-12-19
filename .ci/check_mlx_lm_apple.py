"""Public upstream witness only: no private checkout, credentials or artifacts."""
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

REQ = ".github/ci-requests/agent0616-mlx-lm.json"
REV = "12fd25f77366fa6b3b4b768ec3050bf629380bac"
EXPECTED = {"schema": "IWXA_PUBLIC_VENDOR_QUALIFICATION/1", "platform": "darwin-arm64",
            "package": "mlx-lm==0.32.2", "model_revision": REV, "mode": "loopback-only", "artifacts": False}
WHEEL = "mlx_lm-0.32.2-py3-none-any.whl"
WHEEL_URL = ("https://files.pythonhosted.org/packages/d1/4f/"
             "000eefdeb41388782b47e7f39904cf2d9e7e49a60df5e172097c358dba8e/" + WHEEL)
WHEEL_SHA = "5c0991248cfff5872503d74f466d2532dd8cb7fb3670cb9be7a06d7305dadc04"
MODEL_SHA = "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c"


def admit():
    ev = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    parent = subprocess.check_output(["git", "rev-parse", "HEAD^"], text=True).strip()
    assert ev["ref"] == "refs/heads/ci/once/agent0616-mlx-lm/" + parent
    assert ev["before"] == parent and ev["after"] == os.environ["GITHUB_SHA"]
    assert ev["repository"]["full_name"] == "Faust-S/Center" and ev["repository"]["private"] is False
    changes = subprocess.check_output(["git", "diff", "--name-status", "--no-renames", parent, "HEAD"], text=True).splitlines()
    assert changes == ["A\t" + REQ]
    assert json.loads(Path(REQ).read_bytes()) == EXPECTED
    assert (platform.system(), platform.machine()) == ("Darwin", "arm64")
    print("PUBLIC_SINGLE_REQUEST=PASS", flush=True)


def download(url, target, digest=None):
    with urllib.request.urlopen(url, timeout=45) as stream, target.open("xb") as out:
        import shutil
        shutil.copyfileobj(stream, out)
    if digest:
        with target.open("rb") as fd:
            assert hashlib.file_digest(fd, "sha256").hexdigest() == digest


def probe(raw_root):
    root=Path(raw_root)
    model=root/"model"
    model.mkdir()
    wheel=root/WHEEL
    download(WHEEL_URL,wheel,WHEEL_SHA)
    base="https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/resolve/"+REV+"/"
    for name in ("config.json","generation_config.json","tokenizer.json","tokenizer_config.json",
                 "special_tokens_map.json","model.safetensors"):
        download(base+name,model/name,MODEL_SHA if name=="model.safetensors" else None)
    subprocess.run([sys.executable,"-m","venv",str(root/"venv")],check=True)
    python=root/"venv/bin/python"
    subprocess.run([python,"-m","pip","install","--disable-pip-version-check","--no-cache-dir",
                    wheel,"mlx==0.32.2"],check=True)
    env={"PATH":os.environ["PATH"],"HOME":str(root),"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1",
         "HF_HUB_DISABLE_TELEMETRY":"1","HF_HUB_CACHE":str(root/"hub"),"DO_NOT_TRACK":"1"}
    (root/"hub").mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    with (root/"service.log").open("w") as log:
        proc=subprocess.Popen([python,"-m","mlx_lm.server","--model",model,"--host","127.0.0.1","--port",str(port)],
                              env=env,cwd=root,stdout=log,stderr=subprocess.STDOUT)
        def query(path, body=None):
            req=urllib.request.Request(f"http://127.0.0.1:{port}"+path,
                 headers={"Content-Type":"application/json"},data=json.dumps(body).encode() if body is not None else None)
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=40) as response:
                return json.load(response)
        try:
            deadline=time.monotonic()+100
            while proc.poll() is None and time.monotonic()<deadline:
                try:
                    listing=query("/v1/models")
                    break
                except (urllib.error.URLError, ValueError, OSError):
                    time.sleep(.5)
            else: raise RuntimeError("MLX-LM did not start")
            identifier=str(model.resolve())
            assert identifier in [x["id"] for x in listing["data"]]
            reply=query("/v1/chat/completions",{"model":identifier,
               "messages":[{"role":"user","content":"One short word: hello."}],"max_tokens":16})
            assert reply["choices"][0]["message"]["content"].strip()
            print("APPLE_ARM64_MLX_LM_LOOPBACK_REPLY=OBSERVED",flush=True)
        except Exception:
            print((root/"service.log").read_text(errors="replace")[-3500:],flush=True)
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


if __name__=="__main__":
    admit()
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temp:
        probe(temp)
