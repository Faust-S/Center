"""Focused exact original library build, not a product or physical Android acceptance."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
import diagnose as d

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    env=dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m345-",dir=env["RUNNER_TEMP"]) as tmp:
        root=Path(tmp); source=root/"source"
        auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        for name in ("main.mjs","local-model-state.mjs","model-catalog-view.mjs"):
            d.command("JS_SYNTAX",["node","--check",str(mobile/"product"/name)],root,env)
        raw=d.command("ADDRESSED_NODE",["node","--test",*[str(mobile/"qualification"/name) for name in ("model-state.test.mjs","model-catalog-view.test.mjs","llama-adapter.test.mjs")]],root,env,120)
        for key in ("tests","pass","fail","skipped"):
            value=re.findall(rb"(?m)^# "+key.encode()+rb" ([0-9]+)\r?$",raw)
            d.require(len(value)==1,"NODE_RECEIPT")
            d.status("NODE_"+key.upper(),int(value[0]))
        raw=d.command("ROLLBACK_FAULT_INJECTION",["node",str(mobile/"qualification/run-llama-load-rollback.mjs")],root,env,120)
        d.require(b"ROLLBACK_FAULT_MATRIX=12/12" in raw,"ROLLBACK_RECEIPT")
        d.status("ROLLBACK_FAULT_MATRIX","12/12")
        d.command("KOTLIN_COMPILE",["kotlinc",str(mobile/"native/android/RecommendedDownloadPolicy.kt"),str(mobile/"qualification/RecommendedDownloadPolicyTest.kt"),"-include-runtime","-d",str(root/"policy.jar")],root,env,180)
        raw=d.command("KOTLIN_POLICY",["java","-jar",str(root/"policy.jar")],root,env,60)
        d.require(b"RECOMMENDED_DOWNLOAD_POLICY=97/97" in raw,"KOTLIN_RECEIPT")
        d.status("KOTLIN_POLICY_COUNT","97/97")
        pin=json.loads((mobile/"native/llama-source.json").read_text())
        d.require(pin["repository"]=="https://github.com/ggml-org/llama.cpp.git" and pin["revision"]==d.LLAMA_PIN and pin["ndk"]=="29.0.13113456" and pin["cmake"]=="3.31.6","LLAMA_PIN")
        sdkroot=Path(env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT") or "/usr/local/lib/android/sdk")
        env.update(ANDROID_HOME=str(sdkroot),ANDROID_SDK_ROOT=str(sdkroot),GRADLE_USER_HOME=str(root/"gradle"))
        sdk=shutil.which("sdkmanager") or str(sdkroot/"cmdline-tools/latest/bin/sdkmanager")
        d.status("STAGE_STARTED","SDK_INPUTS")
        result=subprocess.run([sdk,"--install","platforms;android-36","ndk;"+pin["ndk"],"cmake;"+pin["cmake"]],env=env,cwd=root,input=b"y\n"*100,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1200)
        d.require(result.returncode==0,"SDK_INPUTS_FAIL")
        d.status("SDK_INPUTS","PASS")
        d.command("ORIGINAL_LLAMA_AAR",["node","scripts/prepare-llama.mjs","--fetch"],mobile,env,2700)
        aar=mobile/".native-inputs/iwxa-llama-android.aar"
        receipt=json.loads((mobile/".native-inputs/llama-receipt.json").read_text())
        d.require(aar.is_file() and receipt["revision"]==d.LLAMA_PIN,"AAR_RECEIPT")
        with aar.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        d.require(receipt["sha256"]==digest,"AAR_DIGEST")
        with zipfile.ZipFile(aar) as z:
            names=set(z.namelist())
            d.require("classes.jar" in names and all("jni/"+abi+"/libai-chat.so" in names for abi in ("arm64-v8a","x86_64")),"AAR_ABI")
        d.status("ORIGINAL_AAR_DIGEST","PASS")
        d.status("ORIGINAL_AAR_ABIS","arm64-v8a,x86_64")
        d.status("PRODUCT_APK","NOT_RUN")
        d.status("ANDROID_PHYSICAL","NOT_RUN")
        d.status("PRODUCT_ACCEPTANCE","NOT_RUN")

if __name__=="__main__":
    try: main()
    except d.StageFailure as exc:
        d.status("M345_BLOCKED",str(exc))
        raise SystemExit(1)
    except Exception:
        d.status("M345_BLOCKED","UNCLASSIFIED")
        raise SystemExit(1)
