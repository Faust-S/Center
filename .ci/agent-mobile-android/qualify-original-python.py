"""One admitted private checkout; only fixed observations leave the runner."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

def status(name,value):
    print(name+"="+str(value),flush=True)

class StageFailure(Exception):
    pass

def main():
    pin,tree=os.environ["PRIVATE_PIN"],os.environ["PRIVATE_TREE"]
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    if not token:
        status("PRIVATE_READ","TOKEN_UNAVAILABLE")
        return 1
    with tempfile.TemporaryDirectory(prefix="iwxa-python-qa-",dir=os.environ["RUNNER_TEMP"]) as tmp:
        root=Path(tmp)
        source=root/"source"
        source.mkdir()
        env=dict(os.environ)
        env.update({"GIT_TERMINAL_PROMPT":"0","GIT_LFS_SKIP_SMUDGE":"1",
                    "GRADLE_USER_HOME":str(root/"gradle"),"npm_config_cache":str(root/"npm"),
                    "ANDROID_AVD_HOME":str(root/"avd"),"ANDROID_EMULATOR_HOME":str(root/"emulator-home")})
        sdkroot=Path(env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT") or "/usr/local/lib/android/sdk")
        env["ANDROID_HOME"]=env["ANDROID_SDK_ROOT"]=str(sdkroot)
        emulator=None
        def run(args,cwd=source,timeout=600,custom=None,stdin=None):
            return subprocess.run(args,cwd=cwd,env=custom if custom is not None else env,
                                  input=stdin,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        def diagnose(label,output):
            # Do not reveal private compiler text, test names, payloads or paths.
            text=output.decode("utf-8","replace")
            for key,pattern in (
                ("GRADLE_CONFIGURATION",r"Could not compile|Could not find method|Could not get unknown property|A problem occurred evaluating"),
                ("DEPENDENCY_RESOLUTION",r"No matching distribution found|Could not find com\.chaquo|Could not resolve|ResolutionImpossible"),
                ("NATIVE_LINK",r"UnsatisfiedLinkError|dlopen failed|undefined reference"),
                ("COMPILE",r"cannot find symbol|Unresolved reference|incompatible types|error:"),
                ("ANDROID_INSTALL",r"INSTALL_FAILED_|InstallException"),
                ("ASSERTION",r"AssertionError|AssertionFailedError"),
                ("PYTHON_EXCEPTION",r"PyException|Traceback"),
            ):
                if re.search(pattern,text,re.IGNORECASE):status(label+"_CLASS",key)
            for code in sorted(set(re.findall(r"\bPYTHON_(?:QA|SOURCE|DEPENDENCIES|SCHEMA)_[A-Z0-9_]{2,80}\b",text))):
                # Fixed public QA codes, not arbitrary private exception contents.
                if code in {"PYTHON_QA_WHEELHOUSE_INCOMPLETE","PYTHON_QA_WHEEL_RECEIPT","PYTHON_QA_GRADLE_TEMPLATE",
                            "PYTHON_QA_PROJECT_NOT_CLEAN","PYTHON_QA_GENERATED_ANDROID_REQUIRED","PYTHON_QA_WHEEL_VERSION",
                            "PYTHON_SOURCE_INCOMPLETE","PYTHON_SOURCE_PIN_INVALID","PYTHON_SOURCE_TREE_MISMATCH",
                            "PYTHON_SOURCE_REVISION_MISMATCH","PYTHON_DEPENDENCIES_CHANGED","PYTHON_SCHEMA_INVALID"}:
                    status(label+"_CODE",code)
            for line in text.splitlines():
                m=re.search(r"(OriginalMemoryProductInstalledTest\.java|OriginalTaskProductInstalledTest\.java|OriginalMemoryPlugin\.java|OriginalPythonCoreRuntime\.java|OriginalTaskModel\.kt|OriginalWorkPlugin\.java|OriginalWorkWake\.java|OriginalWorkJobService\.java|OriginalWorkBackgroundInstalledTest\.java|NativeModelAdmission\.kt|ModelFileIntegrity\.kt|LocalModelPlugin\.kt)(?::|\s*:)\(?(\d{1,4})(?:[:,]\s*(\d{1,3}))?",line)
                if m and ("error:" in line or line.startswith("e:")):
                    status(label+"_LOCATION",m[1]+":"+m[2]+":"+(m[3] or "0"))
                    if "keySet" in line:status(label+"_CODE","ANDROID_JSON_KEYSET")
        def stage(label,args,cwd=source,timeout=600,stdin=None):
            status("STAGE_STARTED",label)
            try:
                p=run(args,cwd,timeout,stdin=stdin)
            except subprocess.TimeoutExpired:
                status(label,"TIMEOUT");raise StageFailure(label)
            if p.returncode:
                diagnose(label,p.stdout);status(label,"FAIL");raise StageFailure(label)
            status(label,"PASS")
            return p.stdout
        def check(condition,label):
            if not condition:
                status(label,"FAIL");raise StageFailure(label)
        def tool(name):
            found=shutil.which(name,path=env["PATH"])
            if found:return found
            for path in (sdkroot/"cmdline-tools/latest/bin"/name,*sorted(sdkroot.glob("cmdline-tools/*/bin/"+name),reverse=True)):
                if path.is_file():return str(path)
            raise StageFailure("SDK_TOOL_MISSING")
        try:
            stage("GIT_INIT",["git","init","-q"])
            auth=dict(env)
            auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
                         "GIT_CONFIG_VALUE_0":"AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
            fetched=run(["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/iwxa-personal-agent.git",pin],custom=auth,timeout=180)
            del auth,token
            check(fetched.returncode==0,"PRIVATE_READ")
            stage("PRIVATE_CHECKOUT",["git","checkout","--detach","-q",pin])
            check(run(["git","rev-parse","HEAD"]).stdout.decode().strip()==pin and
                  run(["git","rev-parse","HEAD^{tree}"]).stdout.decode().strip()==tree,"PRIVATE_PIN")
            status("PRIVATE_READ","PASS");status("SOURCE_PIN",pin)
            mobile=source/"mobile"
            # Run exact original host tests before spending time on Android.
            # Checkout credentials are already discarded. All child output
            # remains captured; only fixed numeric results leave the runner.
            stage("HOST_DEPENDENCIES",[sys.executable,"-m","pip","install","--disable-pip-version-check",
                  "-r","requirements.txt","pytest==9.0.2"],timeout=300)
            host=run([sys.executable,"mobile/qualification/qualify-original-work-graph.py",
                      "--source",str(source),"--revision",pin,"--tree",tree],timeout=900)
            # Resolve failure names against the committed catalog inside the
            # temporary checkout. Only numeric ordinals and counts leave it.
            import runpy
            gate=runpy.run_path(str(mobile/"qualification/qualify-original-work-graph.py"))
            catalog=list(gate["expected_cases"]([mobile/"qualification/python-core-product"/name
                                                  for name in gate["SUITES"]]))
            observations={}
            indices=[]
            for line in host.stdout.decode("utf-8","replace").splitlines():
                match=re.fullmatch(r"M26_HOST_(TESTS|FAILURES|SKIPS)=([0-9]{1,5})",line)
                if match:
                    observations[match[1]]=int(match[2])
                match=re.fullmatch(r"M26_HOST_(SOURCE_IDENTITY|DEPENDENCIES|ARCHIVE|IMPORTS|CATALOG|INTEGRATION)=(PASS|FAIL)",line)
                if match:
                    observations[match[1]]=match[2]
                if line.startswith("M26_HOST_FAIL_TEST="):
                    name=line.split("=",1)[1]
                    if name in catalog:indices.append(catalog.index(name)+1)
            for key,value in sorted(observations.items()):
                status("M30_HOST_"+key,value)
            status("M30_HOST_CATALOG_SIZE",len(catalog))
            for index in sorted(set(indices)):
                status("M30_HOST_FAILED_CASE_INDEX",index)
            status("M30_HOST_FAILURE_INDEX_COUNT",len(set(indices)))
            status("ANDROID_BUILD","NOT_RUN")
            check(host.returncode==0 and observations.get("INTEGRATION")=="PASS" and
                  observations.get("TESTS")==len(catalog) and observations.get("FAILURES")==0 and
                  observations.get("SKIPS")==0,"M30_HOST_INTEGRATION")
            return 0
        except StageFailure as e:
            status("QUALIFICATION_FAILED_STAGE",str(e))
            return 1
        finally:
            if emulator is not None:
                emulator.terminate()
                try:emulator.wait(timeout=20)
                except subprocess.TimeoutExpired:emulator.kill();emulator.wait()

if __name__=="__main__":
    try:
        code=main()
    except (OSError,ValueError,KeyError,subprocess.TimeoutExpired,ET.ParseError):
        status("QUALIFICATION_HOST_FAILURE","UNCLASSIFIED")
        code=1
    status("RUNNER_CLEANUP","CHECKOUT_SCOPE_EXITED")
    sys.exit(code)
