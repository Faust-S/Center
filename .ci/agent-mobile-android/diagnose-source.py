"""Bounded exact-source diagnosis; no Android rebuild or raw private logs."""
import base64
import os
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import shutil
import xml.etree.ElementTree as ET

def status(name,value):
    print(name+"="+str(value),flush=True)

def main():
    pin,tree=os.environ["PRIVATE_PIN"],os.environ["PRIVATE_TREE"]
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    if not token:
        status("PRIVATE_READ","TOKEN_UNAVAILABLE");return 1
    with tempfile.TemporaryDirectory(prefix="iwxa-mobile-source-diagnosis-",dir=os.environ["RUNNER_TEMP"]) as tmp:
        root=Path(tmp);source=root/"source";source.mkdir()
        env=dict(os.environ)
        env.update({"GIT_TERMINAL_PROMPT":"0","GIT_LFS_SKIP_SMUDGE":"1","npm_config_cache":str(root/"npm")})
        def run(args,cwd=source,custom=None,timeout=300):
            return subprocess.run(args,cwd=cwd,env=env if custom is None else custom,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        if run(["git","init","-q"]).returncode:
            status("GIT_INIT","FAIL");return 1
        auth=dict(env)
        auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
                     "GIT_CONFIG_VALUE_0":"AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
        fetched=run(["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/iwxa-personal-agent.git",pin],custom=auth,timeout=180)
        del token,auth
        if fetched.returncode or run(["git","checkout","--detach","-q",pin]).returncode:
            status("PRIVATE_READ","FAIL");return 1
        if run(["git","rev-parse","HEAD"]).stdout.decode().strip()!=pin or run(["git","rev-parse","HEAD^{tree}"]).stdout.decode().strip()!=tree:
            status("SOURCE_IDENTITY","FAIL");return 1
        status("SOURCE_IDENTITY","PASS")
        venv=root/"venv"
        p=run([sys.executable,"-m","venv",str(venv)],timeout=120)
        status("HOST_VENV","PASS" if p.returncode==0 else "FAIL")
        if p.returncode:return 1
        py=str(venv/"bin/python")
        p=run([py,"-m","pip","install","--disable-pip-version-check","--no-cache-dir","-r","requirements.txt","pytest==9.0.2"],timeout=240)
        status("HOST_DEPENDENCIES","PASS" if p.returncode==0 else "FAIL")
        if p.returncode:return 1
        # Use the exact candidate's existing addressed host gate, not a new test implementation.
        p=run([py,"mobile/qualification/qualify-original-work-graph.py","--source",str(source),
               "--revision",pin,"--tree",tree],timeout=900)
        accepted={}
        for line in p.stdout.decode("utf-8","replace").splitlines():
            if re.fullmatch(r"M26_HOST_(?:[A-Z_]{1,50}=(?:PASS|FAIL|NOT_RUN|[0-9]{1,6}|[A-Z0-9_]{1,100})|FAIL_TEST=test_[a-z0-9_]{1,120}|DEPENDENCY_MISMATCH=[a-zA-Z0-9_.-]{1,80})",line):
                key,value=line.split("=",1)
                status(key,value)
                accepted.setdefault(key,[]).append(value)
        required={"SOURCE_IDENTITY":"PASS","DEPENDENCIES":"PASS","ARCHIVE":"PASS","IMPORTS":"PASS",
                  "TESTS":"78","FAILURES":"0","SKIPS":"0","CATALOG":"PASS","INTEGRATION":"PASS",
                  "NATIVE_ANDROID":"NOT_RUN","MODEL_QUALITY":"NOT_RUN"}
        ok=p.returncode==0 and all(accepted.get("M26_HOST_"+k)==[v] for k,v in required.items())
        status("M26_HOST","PASS" if ok else "FAIL")
        return 0 if ok else 1
if __name__=="__main__":
    try:code=main()
    except (OSError,ValueError,KeyError,subprocess.TimeoutExpired,ET.ParseError):
        status("DIAGNOSTIC","UNCLASSIFIED_FAILURE");code=1
    status("RUNNER_CLEANUP","CHECKOUT_SCOPE_EXITED")
    sys.exit(code)
