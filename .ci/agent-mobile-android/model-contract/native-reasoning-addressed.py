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
    with tempfile.TemporaryDirectory(prefix="iwxa-m348-",dir=env["RUNNER_TEMP"]) as tmp:
        root=Path(tmp); source=root/"source"
        auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        for name in ("main.mjs","local-model-state.mjs","model-catalog-view.mjs","local-dialogue.mjs"):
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
        d.command("CHAT_RECEIPT_COMPILE",["kotlinc",str(mobile/"native/android/NativeReasoningReceipt.kt"),str(mobile/"qualification/NativeReasoningReceiptTest.kt"),"-include-runtime","-d",str(root/"chat.jar")],root,env,180)
        raw=d.command("CHAT_RECEIPT_UNIT",["java","-jar",str(root/"chat.jar")],root,env,60)
        d.require(b"CHAT_REASONING_PROJECTION=20/20" in raw,"CHAT_RECEIPT")
        d.status("CHAT_REASONING_COUNT","20/20")
        for name,receipt in (("reasoning-witness.test.cpp","REASONING_WITNESS=16/16"),("thinking-suffix.test.cpp","THINKING_SUFFIX_MATRIX=16/16")):
            exe=root/(name+".out")
            d.command("CPP_REASONING_COMPILE",["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined",str(mobile/"qualification"/name),"-o",str(exe)],root,env,90)
            raw=d.command("CPP_REASONING_UNIT",[str(exe)],root,env,60)
            d.require(receipt.encode() in raw,"CPP_REASONING_RECEIPT")
            d.status(*receipt.split("="))
        raw=d.command("PROJECTION_UNIT",["python3",str(mobile/"qualification/test_native_reasoning_projection.py")],root,env,60)
        d.require(b"Ran 12 tests" in raw and b"OK" in raw,"PYTHON_REASONING_RECEIPT")
        d.status("PYTHON_REASONING_COUNT","12/12")
        ui=(mobile/"product/main.mjs").read_text()
        native=(mobile/"native/android/LocalModelPlugin.kt").read_text()
        dialogue=(mobile/"product/local-dialogue.mjs").read_text()
        d.require("!before.reasoningCapable&&state.localRunning" in ui and
                  "observed.reasoningCapable!==before.reasoningCapable" in ui and
                  "state.sharedConversation=sharedBefore??historyBefore??fromNativeDialogue(localDialogue)" in ui and
                  "Неотправленное сообщение" in ui and
                  "requireChatReasoningReceipt(snapshot,result);" in dialogue and
                  "if (!bufferedReasoning)" in native and
                  '.put("text", projected.answer)' in native and
                  "'NativeReasoningReceipt.kt'" in (mobile/"scripts/prepare-android.mjs").read_text(),"CHAT_WIRING")
        d.status("CHAT_SOURCE_WIRING","PASS")
        rows=json.loads((mobile/"native/recommended-models.json").read_text())["profiles"]
        expected={"granite":5,"qweninstruct":6,"qwenfour":6,"qwenseven":8,"qweneight":10,"mistral":14,"qwenfourteen":15}
        d.require(len(rows)==10 and {p["key"]:p["guide"]["workingGiB"] for p in rows if p["key"] in expected}==expected,"CATALOG_THRESHOLDS")
        d.require("9/9" in next(p for p in rows if p["key"]=="qwenfourteen")["guide"]["evidence"],"CATALOG_EVIDENCE")
        d.status("CATALOG_MEMORY_ADVISORY","PASS")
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
            jar=root/"classes.jar";jar.write_bytes(z.read("classes.jar"))
            raw=d.command("AAR_API",["javap","-classpath",str(jar),"-p","com.arm.aichat.InferenceEngine"],root,env,60)
            for method in (b"iwxaReasoningCapable",b"iwxaReasoningUsage",b"iwxaThinkingModes",b"iwxaTextPrompt"):
                d.require(method in raw,"AAR_API_MISSING")
            for abi in ("arm64-v8a","x86_64"):
                lib=root/(abi+".so");lib.write_bytes(z.read("jni/"+abi+"/libai-chat.so"))
                raw=d.command("AAR_JNI",["readelf","--dyn-syms","-W",str(lib)],root,env,60)
                for method in (b"readIwxaReasoningCapable",b"readIwxaReasoningUsage",b"readIwxaThinkingModes",b"processUserPrompt"):
                    d.require(b"Java_com_arm_aichat_internal_InferenceEngineImpl_"+method in raw,"AAR_JNI_MISSING")
            d.status("AAR_REASONING_API_AND_JNI","PASS")
        d.status("ORIGINAL_AAR_DIGEST","PASS")
        d.status("ORIGINAL_AAR_ABIS","arm64-v8a,x86_64")
        d.status("PRODUCT_APK","NOT_RUN")
        d.status("ANDROID_PHYSICAL","NOT_RUN")
        d.status("PRODUCT_ACCEPTANCE","NOT_RUN")

if __name__=="__main__":
    try: main()
    except d.StageFailure as exc:
        d.status("M348_BLOCKED",str(exc))
        raise SystemExit(1)
    except Exception:
        d.status("M348_BLOCKED","UNCLASSIFIED")
        raise SystemExit(1)
