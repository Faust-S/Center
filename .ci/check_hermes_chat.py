"""Public Hermes-only test. No private checkout, user credentials, tools, or artifacts."""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.request

SOURCE = "364f6582025d4c9c85690e1030924699f175b02d"
DIGEST = "053a6ce70c7dee34d94c9f44aeeccaa792cd9b1fd3205613706b7de7ee0ee60c"
REQ = ".github/ci-requests/agent0616-hermes-chat.json"
EXPECTED = {"schema":"IWXA_PUBLIC_VENDOR_QUALIFICATION/1","source_sha":SOURCE,
            "mode":"chat-only-loopback-fixture-no-tools","artifacts":False}


def admit():
    ev=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    p=subprocess.check_output(["git","rev-parse","HEAD^"],text=True).strip()
    assert ev["ref"] == "refs/heads/ci/once/agent0616-hermes-chat/" + p
    assert ev["before"] == p and ev["after"] == os.environ["GITHUB_SHA"]
    assert ev["repository"]["full_name"] == "Faust-S/Center" and not ev["repository"]["private"]
    assert subprocess.check_output(["git","diff","--name-status","--no-renames",p,"HEAD"],text=True).splitlines() == ["A\t"+REQ]
    assert json.loads(Path(REQ).read_bytes()) == EXPECTED
    assert platform.system() == "Linux" and sys.version_info[:3] == (3,14,11)
    print("PUBLIC_SINGLE_REQUEST=PASS",flush=True)


class Fixture(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        pass

    def output(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/v1/models":
            self.output(200, {"object":"list","data":[{"id":"fixture","object":"model"}]})
        else:
            self.output(404,{})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.output(404,{})
            return
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.calls.append((payload.get("model"), bool(payload.get("tools"))))
        if self.calls[-1] != ("fixture",False):
            self.output(400,{"error":{"message":"Fixture accepts one text-only model without tools"}})
            return
        if payload.get("stream") is True:
            base={"id":"fixture-result","object":"chat.completion.chunk","created":1,"model":"fixture"}
            chunks=[
                {**base,"choices":[{"index":0,"delta":{"role":"assistant","content":"HERMES_FIXTURE_HELLO"},"finish_reason":None}]},
                {**base,"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]},
            ]
            wire=("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(wire)))
            self.end_headers()
            self.wfile.write(wire)
        else:
            self.output(200,{"id":"fixture-result","object":"chat.completion","created":1,"model":"fixture",
                 "choices":[{"index":0,"message":{"role":"assistant","content":"HERMES_FIXTURE_HELLO"},"finish_reason":"stop"}],
                 "usage":{"prompt_tokens":2,"completion_tokens":3,"total_tokens":5}})


def run(root):
    import shutil
    path = root/"source.tar.gz"
    with urllib.request.urlopen("https://codeload.github.com/NousResearch/hermes-agent/tar.gz/refs/tags/v1.0.7",timeout=45) as source, path.open("xb") as out:
        shutil.copyfileobj(source,out)
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream,"sha256").hexdigest() == DIGEST
    with tarfile.open(path) as tar:
        tar.extractall(root,filter="data")
    source=root/"hermes-agent-1.0.7"
    subprocess.run([sys.executable,"-m","venv",root/"bootstrap"],check=True)
    bootstrap=root/"bootstrap/bin/python"
    subprocess.run([bootstrap,"-m","pip","install","--disable-pip-version-check","uv==0.13.15"],check=True)
    env={"HOME":str(root),"PATH":os.environ["PATH"],"UV_PROJECT_ENVIRONMENT":str(root/"runtime"),
         "UV_CACHE_DIR":str(root/"cache"),"UV_PYTHON_DOWNLOADS":"never"}
    subprocess.run([root/"bootstrap/bin/uv","--system-certs","sync","--locked","--no-dev",
                    "--python",sys.executable],cwd=source,env=env,check=True)
    data=root/"hermes-home"
    data.mkdir()
    env={"HOME":str(root),"PATH":str(root/"runtime/bin")+":"+os.environ["PATH"],"HERMES_HOME":str(data),
         "NO_PROXY":"127.0.0.1,localhost","HTTP_PROXY":"http://127.0.0.1:9","HTTPS_PROXY":"http://127.0.0.1:9",
         "ALL_PROXY":"http://127.0.0.1:9","DO_NOT_TRACK":"1","HERMES_DISABLE_TELEMETRY":"1"}
    with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        (data/"config.yaml").write_text(json.dumps({"model":{"provider":"custom","default":"fixture",
            "base_url":f"http://127.0.0.1:{server.server_port}/v1","api_key":"fixture-only"},
            "platform_toolsets":{"cli":[],"api-server":[],"gateway":[],"tui":[]},
            "agent":{"max_turns":1},"mcp_servers":{},"fallback_providers":[]}),encoding="utf-8")
        try:
            r=subprocess.run([root/"runtime/bin/hermes","-z","Say hello."],
             cwd=root,env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=80)
            if r.returncode or "HERMES_FIXTURE_HELLO" not in r.stdout:
                print((r.stdout+r.stderr)[-5000:],flush=True)
            assert r.returncode==0 and "HERMES_FIXTURE_HELLO" in r.stdout
            assert Fixture.calls and all(call==("fixture",False) for call in Fixture.calls)
            print("HERMES_CHAT_LOOPBACK_NO_TOOLS=OBSERVED",flush=True)
        finally:
            # This fresh runner has only the temporary, explicitly selected profile.
            stopped=subprocess.run([root/"runtime/bin/hermes","gateway","stop"],cwd=root,env=env,
                 stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=15)
            print("FIXTURE_GATEWAY_STOP_EXIT="+str(stopped.returncode),flush=True)
            server.shutdown()
            worker.join(5)


if __name__ == "__main__":
    admit()
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as path:
        run(Path(path))
