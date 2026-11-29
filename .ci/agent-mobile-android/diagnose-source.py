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
        p=run(["node","--check","mobile/product/main.mjs"],timeout=60)
        status("M29_HOST_PRODUCT_SYNTAX","PASS" if p.returncode==0 else "FAIL")
        if p.returncode:return 1
        suites=(
            ("conversation-context",7),("active-conversation-checkpoint",9),
            ("conversation-archive",17),("original-memory",9),("memory-actions",9),
            ("knowledge-sources",26),("provider-probe",10),("provider-conversation",10),
            ("model-independent-conversation",10),("shared-context-selection",8),
            ("shared-conversation-ma09",3),
            ("remote-meta-harness",24),("work-selected-sources",9),
            ("original-work-history",11),("original-plan",18),("original-plan-proposals",15),
            ("daily-work-review",10),
        )
        totals=dict(tests=0,pass_=0,fail=0,skipped=0,cancelled=0,todo=0)
        failures=0
        for suite,expected in suites:
            p=run(["node","--test","--test-reporter=tap","mobile/qualification/"+suite+".test.mjs"],timeout=180)
            out=p.stdout.decode("utf-8","replace")
            counts={}
            for key in ("tests","pass","fail","skipped","cancelled","todo"):
                values=re.findall(r"(?m)^# "+key+r" ([0-9]+)\s*$",out)
                if len(values)==1:counts[key]=int(values[0])
            ok=(p.returncode==0 and counts==dict(tests=expected,**{"pass":expected,"fail":0,"skipped":0,"cancelled":0,"todo":0}))
            label="M29_HOST_"+suite.upper().replace("-","_")
            status(label,"PASS" if ok else "FAIL")
            if "tests" in counts:status(label+"_TESTS",counts["tests"])
            if not ok:
                failures+=1
                # Never print raw TAP (assertions may contain private text).
                for n in re.findall(r"(?m)^not ok ([0-9]+)\b",out):
                    status(label+"_FAIL_INDEX",int(n))
            for key,value in counts.items():
                totals["pass_" if key=="pass" else key]+=value
        for key,value in totals.items():status("M29_HOST_TOTAL_"+key.rstrip("_").upper(),value)
        ok=failures==0 and totals==dict(tests=205,pass_=205,fail=0,skipped=0,cancelled=0,todo=0)
        # Re-run the identical date-boundary suite in two actual IANA zones.
        for label,zone in (("EUROPE_LONDON","Europe/London"),("ASIA_KOLKATA","Asia/Kolkata")):
            tz_env={**env,"TZ":zone}
            p=run(["node","--test","--test-reporter=tap","mobile/qualification/daily-work-review.test.mjs"],custom=tz_env,timeout=180)
            out=p.stdout.decode("utf-8","replace")
            counts={}
            for key in ("tests","pass","fail","skipped","cancelled","todo"):
                values=re.findall(r"(?m)^# "+key+r" ([0-9]+)\s*$",out)
                if len(values)==1:counts[key]=int(values[0])
            zone_ok=p.returncode==0 and counts==dict(tests=10,**{"pass":10,"fail":0,"skipped":0,"cancelled":0,"todo":0})
            status("M29_DAY_TZ_"+label,"PASS" if zone_ok else "FAIL")
            if "tests" in counts:status("M29_DAY_TZ_"+label+"_TESTS",counts["tests"])
            ok=ok and zone_ok
        status("M29_HOST","PASS" if ok else "FAIL")
        status("M29_NATIVE_ANDROID","NOT_RUN")
        status("M29_LIVE_CLOUD_GENERATION","NOT_RUN")
        return 0 if ok else 1
if __name__=="__main__":
    try:code=main()
    except (OSError,ValueError,KeyError,subprocess.TimeoutExpired,ET.ParseError):
        status("DIAGNOSTIC","UNCLASSIFIED_FAILURE");code=1
    status("RUNNER_CLEANUP","CHECKOUT_SCOPE_EXITED")
    sys.exit(code)
