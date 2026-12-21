import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def fetch(pin, path):
    with urllib.request.urlopen(pin["url"], timeout=55) as src, path.open("xb") as dst:
        if not src.geturl().startswith("https://"):
            raise ValueError("download origin is not HTTPS")
        size = 0
        while chunk := src.read(1024 * 1024):
            size += len(chunk)
            if size > pin["bytes"]:
                raise ValueError("download larger than published file")
            dst.write(chunk)
    if size != pin["bytes"] or digest(path) != pin["sha256"]:
        raise ValueError("model or executable identity mismatch")

def unpack(archive, folder):
    with zipfile.ZipFile(archive) as z:
        for x in z.infolist():
            p = PurePosixPath(x.filename)
            if p.is_absolute() or ".." in p.parts or any(":" in n or "\\" in n for n in p.parts):
                raise ValueError("invalid archive path")
        if z.testzip() is not None:
            raise ValueError("archive CRC mismatch")
        z.extractall(folder)
    exes = list(folder.rglob("llama-server.exe"))
    if len(exes) != 1:
        raise ValueError("expected one executable")
    return exes[0]

def url_json(opener, url, payload=None, timeout=2):
    if payload is None:
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read(2 * 1024 * 1024))

def output(row):
    print("WINDOWS_CPU_RESULT " + json.dumps(row, ensure_ascii=True), flush=True)

def run(exe, weights, dir_, engine, model, phase):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    log = dir_ / f"{engine}-{model}-{phase}.log"
    env = dict(os.environ)
    env["PATH"] = str(exe.parent) + os.pathsep + env.get("PATH", "")
    row = dict(engine=engine, model=model, phase=phase)
    with log.open("wb") as f:
        proc = subprocess.Popen([str(exe), "-m", str(weights), "-ngl", "0", "-t", "4",
                                 "-c", "2048", "-np", "1", "--host", "127.0.0.1",
                                 "--port", str(port), "--alias", model],
                                cwd=exe.parent, env=env, stdout=f, stderr=subprocess.STDOUT)
        try:
            ready = False
            start = time.monotonic()
            while time.monotonic() - start < 110 and proc.poll() is None:
                try:
                    ready = url_json(opener, url + "/health").get("status") == "ok"
                    if ready:
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(0.3)
            row["started"] = ready
            if ready:
                mods = url_json(opener, url + "/v1/models")
                row["model_identity"] = any(m.get("id") == model for m in mods.get("data", []))
                prompts = {"literal": "В заявке Z-184 указано 17 коробок. В старой заявке Z-148 было 71. Сколько коробок в Z-184? Ответь только числом.",
                           "object": "Верни только объект JSON с ключами date и count. Дата неизвестна (null), количество явно равно 0."}
                for case, prompt in prompts.items():
                    args = {"model": model, "messages": [{"role": "user", "content": prompt}],
                            "temperature": 0, "max_tokens": 64, "seed": 1729}
                    if case == "object":
                        args["response_format"] = {"type": "json_object"}
                    try:
                        ans = url_json(opener, url + "/v1/chat/completions", args, 120)
                        out = ans["choices"][0]["message"]["content"].strip()
                        if case == "literal":
                            correct = out == "17"
                        else:
                            try:
                                obj = json.loads(out)
                                correct = (isinstance(obj, dict) and set(obj) == {"date", "count"} and
                                           obj["date"] is None and type(obj["count"]) is int and obj["count"] == 0)
                            except ValueError:
                                correct = False
                        row[case] = "pass" if correct else "content_mismatch"
                    except urllib.error.HTTPError as e:
                        row[case] = f"http_{e.code}"
                    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
                        row[case] = type(e).__name__
            else:
                row["exit_code"] = proc.poll()
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    if not row["started"]:
        row["unknown_lfm_architecture"] = bool(re.search(r"unknown model architecture.{0,35}lfm3",log.read_text(encoding="utf-8", errors="replace"), re.I))
    output(row)
    return row

def main():
    if platform.system() != "Windows" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise ValueError("Windows x64 required")
    lock = json.loads((Path(__file__).parent / "windows-runtime-cpu.lock.json").read_text())
    with tempfile.TemporaryDirectory(prefix="win-model-cpu-") as temp:
        root = Path(temp).resolve()
        exes, paths = {}, {}
        for key, pin in lock["engines"].items():
            f = root / (key + ".zip")
            fetch(pin, f)
            exes[key] = unpack(f, root / key)
        for key, pin in lock["models"].items():
            paths[key] = root / (key + ".gguf")
            fetch(pin, paths[key])
        target = [
            ("b11827", "qwen", "initial"), ("b11827", "lfm", "negative"),
            ("b13559", "qwen", "migration_control"), ("b13559", "lfm", "initial"),
            ("b13559", "lfm", "restart")]
        rows = [run(exes[e], paths[m], root, e, m, phase) for e,m,phase in target]
        immutable = all(digest(v) == lock["models"][k]["sha256"] for k,v in paths.items())
        output({"weights_unchanged": immutable,"windows_x64": True, "cpu_only": True})
        return 0 if (immutable and all((r.get("unknown_lfm_architecture")==True if r["phase"]=="negative"
             else r["started"] and r.get("model_identity") and all(r.get(k) in ("pass","content_mismatch")
             for k in ("literal","object"))) for r in rows)) else 1

if __name__ == "__main__":
    raise SystemExit(main())
