"""One admitted private checkout; only fixed observations leave the runner."""
import base64
from datetime import date, datetime, time as wall_time, timedelta, timezone
import shlex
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
from gradle_retry import retry_delay, RETRY_DELAYS
from apk_t3_inventory import InventoryFailure, verify_apk_t3
from catalog_text_witness import run_catalog, self_test as catalog_receipt_self_test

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
        gradle_init=Path(env["GRADLE_USER_HOME"])/"init.d"
        gradle_init.mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name("maven-central-mirror.gradle"),
                        gradle_init/"maven-central-mirror.gradle")
        status("GRADLE_MAVEN_CENTRAL_MIRROR","CONFIGURED")
        sdkroot=Path(env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT") or "/usr/local/lib/android/sdk")
        env["ANDROID_HOME"]=env["ANDROID_SDK_ROOT"]=str(sdkroot)
        emulator=None
        def run(args,cwd=source,timeout=600,custom=None,stdin=None):
            return subprocess.run(args,cwd=cwd,env=custom if custom is not None else env,
                                  input=stdin,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
        def source_summary(output):
            text=output.decode("utf-8","replace")
            for key in ("tests","pass","fail","skipped"):
                values=re.findall(r"(?m)^# "+key+r" ([0-9]{1,5})\s*$",text)
                if values:status("FULL_MOBILE_SOURCE_REGRESSION_"+key.upper(),values[-1])
            for index in sorted({int(v) for v in re.findall(r"(?m)^not ok ([0-9]{1,5})(?: |$)",text)})[:80]:
                status("FULL_MOBILE_SOURCE_REGRESSION_FAILED_INDEX",index)
            # Fixed numeric diagnostics only: no private filenames, test names,
            # assertions, source snippets, paths, or exception text leave the runner.
            inventory=sorted((source/"mobile"/"qualification").glob("*.test.mjs"))
            ordinal={x.name:i+1 for i,x in enumerate(inventory)}
            for match in list(re.finditer(r"(?ms)^not ok ([0-9]{1,5})(?: |$).*?(?=^(?:ok|not ok) [0-9]|^# tests |\\Z)",text))[:80]:
                block=match.group(0)
                locations=re.findall(r'[/]qualification[/]([A-Za-z0-9_.-]+[.]test[.]mjs):([0-9]{1,5}):([0-9]{1,5})',block)
                if locations:
                    name,line,col=locations[0]
                    if name in ordinal:
                        status("SOURCE_FAILURE_LOCATION",match.group(1)+":"+str(ordinal[name])+":"+line+":"+col)
                    same=[(ln,cl) for file,ln,cl in locations[1:] if file==name]
                    if same:status("SOURCE_FAILURE_ASSERTION",match.group(1)+":"+str(ordinal[name])+":"+same[0][0]+":"+same[0][1])
                for code in ("ERR_ASSERTION","ERR_TEST_FAILURE","TypeError","ReferenceError","SyntaxError"):
                    if code in block:status("SOURCE_FAILURE_CLASS",match.group(1)+":"+code)
        def diagnose(label,output):
            # Do not reveal private compiler text, test names, payloads or paths.
            text=output.decode("utf-8","replace")
            if label=="ANDROID_UX_DEBUG_APK":
                tasks=set(re.findall(r"(?m)^> Task :app:(compile(?:Debug|DebugAndroidTest)(?:JavaWithJavac|Kotlin)) FAILED\s*$",text))
                for task in sorted(tasks):status("ANDROID_UX_COMPILE_TASK",task)
                for name,line in sorted(set(re.findall(
                    r"\b(InstalledRouteTest\.java|MainActivity\.java|OriginalNativeVisionInstalledTest\.java|LocalModelPlugin\.kt):(?:\()?(\d{1,5})",
                    text)))[:8]:status("ANDROID_UX_COMPILE_LOCATION",name+":"+line)
            if label=="GRAPHICS_EDIT_SOURCE":
                for filename,line in sorted(set(re.findall(r"\b(ImageEditInput\.kt|OriginalImageProcess\.kt|ImageGeneration\.kt|ImageEditInputTest\.kt|OriginalImageProcessTest\.kt|ImageGenerationTest\.kt):(\d{1,4})",text)))[:10]:
                    status("GRAPHICS_EDIT_SOURCE_LOCATION",filename+":"+line)
                for marker in ("IMAGE_EDIT_INPUT","IMAGE_PROCESS_TESTS","IMAGE_GENERATION_COMPOSITION"):
                    match=re.search(r"(?m)^"+marker+r"=([0-9]{1,3}/[0-9]{1,3})(?: PASS)?\s*$",text)
                    if match:status(marker,match.group(1))
            if label=="ORIGINAL_T3_BUILD":
                # Only fixed public stage names and bounded codes emitted by the original adapter.
                allowed={"OUTPUT_SCOPE","SOURCE_PIN","EXCHANGE_PROFILE","SOURCE_LOCK","KERNEL_ARCHIVE","KERNEL_PIN",
                         "KERNEL_ARCHIVE_MEMBERS","KERNEL_ARCHIVE_ENTRY","KERNEL_BYTES","NPM_REQUIRED","NATIVE_MODULE_REQUIRED",
                         "MODULE_SOURCE","MODULE_IMPORT_MISSING","MODULE_STAGE_FAILED","DEPENDENCIES_FAILED",
                         "EXCHANGE_ADAPTER_TEST_FAILED","CONVERSATION_REGISTRATION_TEST_FAILED","MOBILE_WORKSPACE_PRESENTATION_TESTS_FAILED",
                         "TYPECHECK_FAILED","ORIGINAL_BUILD_FAILED","SOURCE_CHANGED","ASSEMBLER_FAILED","ORIGINAL_RECEIPT",
                         "DIST_ROOT","DIST_ENTRY","DIST_PATH","DIST_SIZE"}
                for code in sorted(set(re.findall(r"\bMOBILE_T3_([A-Z0-9_]{1,100})\b",text)) & allowed):
                    status("ORIGINAL_T3_BUILD_CODE",code)
                for code in sorted(set(re.findall(r"(?m)^MOBILE_T3_ASSEMBLER_CODE=((?:T3_AGENT_ONE_DIST_|T3_D1_DIST_|T2_QUALIFIED_KERNEL_STAGE_|T3_D5_MODULE_|T2_EXTERNAL_MODULE_|FACTORY2_WITNESS_|ERR_)[A-Z0-9_]{1,100})\s*$",text)))[:12]:
                    status("ORIGINAL_T3_BUILD_ASSEMBLER",code)
                for code in sorted(set(re.findall(r"(?m)^MOBILE_T3_TYPE_LOCATION=((?:NativeInferencePanel\.tsx|NativeInferenceLauncher\.tsx|ConversationArchivePanel\.tsx|native-t3-session\.d\.mts|ExportView\.tsx|ImportView\.tsx|android-package-file\.d\.mts|index\.ts):\d{1,5}:\d{1,4}:TS\d{4,5})\s*$",text)))[:12]:
                    status("ORIGINAL_T3_BUILD_TYPE_LOCATION",code)
            if label=="FULL_MOBILE_SOURCE_REGRESSION":
                source_summary(output)
                if "SOURCE_SUITE_INVENTORY_CHANGED" in text:
                    status(label+"_CODE","SOURCE_SUITE_INVENTORY_CHANGED")
                if "Missing UI fixture binding:" in text:
                    status(label+"_CODE","UI_FIXTURE_BINDING_MISSING")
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
            if label.startswith("PYTHON_GRADLE_CONFIGURATION"):
                # Report fixed public classifications only, never URLs, raw
                # exception messages, private coordinates or checkout paths.
                for item,pattern in (
                    ("HTTP_401_403",r"(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*(?:401|403)\b"),
                    ("HTTP_404",r"(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*404\b"),
                    ("HTTP_429",r"(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*429\b"),
                    ("HTTP_5XX",r"(?:status code|response code|HTTP(?: error)?)\s*[:=]?\s*5[0-9]{2}\b"),
                    ("DNS",r"UnknownHostException|Name or service not known|Temporary failure in name resolution"),
                    ("TIMEOUT",r"SocketTimeoutException|Read timed out|Connect timed out|Connection timed out"),
                    ("CONNECTION",r"Connection reset|Connection refused|Network is unreachable|Connection closed prematurely"),
                    ("TLS",r"SSLHandshakeException|PKIX path building failed|certificate verify failed"),
                    ("MISSING_ARTIFACT",r"Could not find [a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]+:"),
                    ("CHECKSUM",r"Checksum verification failed|Dependency verification failed|checksum mismatch"),
                ):
                    if re.search(pattern,text,re.IGNORECASE):status(label+"_RESOLUTION",item)
                for item,pattern in (
                    ("GOOGLE_MAVEN",r"https://(?:dl\.google\.com/dl/android/maven2|maven\.google\.com)/"),
                    ("MAVEN_CENTRAL",r"https://(?:repo\.maven\.apache\.org|repo1\.maven\.org)/"),
                    ("GRADLE_PLUGIN_PORTAL",r"https://plugins\.gradle\.org/"),
                    ("GRADLE_DISTRIBUTIONS",r"https://(?:services|downloads)\.gradle\.org/"),
                    ("CHAQUOPY",r"https://chaquo\.com/"),
                ):
                    if re.search(pattern,text,re.IGNORECASE):status(label+"_REPOSITORY",item)
            for code in sorted(set(re.findall(r"\bPYTHON_(?:QA|SOURCE|DEPENDENCIES|SCHEMA)_[A-Z0-9_]{2,80}\b",text))):
                # Fixed public QA codes, not arbitrary private exception contents.
                if code in {"PYTHON_QA_WHEELHOUSE_INCOMPLETE","PYTHON_QA_WHEEL_RECEIPT","PYTHON_QA_GRADLE_TEMPLATE",
                            "PYTHON_QA_PROJECT_NOT_CLEAN","PYTHON_QA_GENERATED_ANDROID_REQUIRED","PYTHON_QA_WHEEL_VERSION",
                            "PYTHON_SOURCE_INCOMPLETE","PYTHON_SOURCE_PIN_INVALID","PYTHON_SOURCE_TREE_MISMATCH",
                            "PYTHON_SOURCE_REVISION_MISMATCH","PYTHON_DEPENDENCIES_CHANGED","PYTHON_SCHEMA_INVALID"}:
                    status(label+"_CODE",code)
            for line in text.splitlines():
                m=re.search(r"(OriginalMemoryProductInstalledTest\.java|OriginalTaskProductInstalledTest\.java|OriginalMemoryPlugin\.java|OriginalPythonCoreRuntime\.java|OriginalTaskModel\.kt|OriginalCalendarReader\.java|KnowledgeVaultPlugin\.java|DocumentsUiWitness\.java|OriginalWorkPlugin\.java|OriginalWorkWake\.java|OriginalWorkJobService\.java|OriginalWorkBackgroundInstalledTest\.java|NativeModelAdmission\.kt|ModelFileIntegrity\.kt|LocalModelPlugin\.kt|NativeReasoningReceipt\.kt|InstalledRouteTest\.java|OriginalT3InstalledTest\.java|OriginalImageInstalledTest\.java|AndroidImageDecoder\.kt)(?::|\s*:)\(?(\d{1,4})(?:[:,]\s*(\d{1,3}))?",line)
                if m and ("error:" in line or line.startswith("e:")):
                    status(label+"_LOCATION",m[1]+":"+m[2]+":"+(m[3] or "0"))
                    if "keySet" in line:status(label+"_CODE","ANDROID_JSON_KEYSET")
        def stage(label,args,cwd=source,timeout=600,stdin=None,rate_limit_retry=False):
            status("STAGE_STARTED",label)
            for attempt in range(1 + len(RETRY_DELAYS) if rate_limit_retry else 1):
                try:
                    p=run(args,cwd,timeout,stdin=stdin)
                except subprocess.TimeoutExpired:
                    status(label,"TIMEOUT");raise StageFailure(label)
                if not p.returncode:
                    status(label,"PASS")
                    return p.stdout
                diagnose(label,p.stdout)
                delay=retry_delay(p.stdout,attempt) if rate_limit_retry else None
                if delay is None:
                    status(label,"FAIL");raise StageFailure(label)
                status(label+"_RETRY_REASON","HTTP_429")
                status(label+"_RETRY_DELAY_SECONDS",delay)
                time.sleep(delay)
                status(label+"_RETRY_ATTEMPT",attempt+2)
            raise StageFailure(label)
        def check(condition,label):
            if not condition:
                status(label,"FAIL");raise StageFailure(label)
        def native_source_case(adb,phase,case_id,label,expected,fail_codes=(),stages=(),alternatives=()):
            # Independent native scenarios must all run, but none is credited
            # unless the exact receipt set and JUnit result both pass.
            status("STAGE_STARTED",label)
            try:
                p=run([adb,"shell","am","instrument","-w","-r","-e","class",
                       "ru.iwxa.agent.mobile.OriginalTaskProductInstalledTest#installedTask",
                       "-e","iwxa_task_phase",phase,"-e","iwxa_task_case",case_id,
                       "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=600)
            except subprocess.TimeoutExpired:
                status(label,"TIMEOUT")
                return False
            received=[]
            last_stage=None
            for line in p.stdout.decode("utf-8","replace").splitlines():
                if line.startswith("INSTRUMENTATION_STATUS: iwxa_task_check="):
                    value=line.split("=",1)[1].strip()
                    if value in expected or value in alternatives:
                        received.append(value);status(label+"_CHECK",value)
                elif line.startswith("INSTRUMENTATION_STATUS: "+("iwxa_reply_stage" if phase=="message-reply" else "iwxa_watch_stage")+"="):
                    value=line.split("=",1)[1].strip()
                    if value in stages:
                        last_stage=value
                        status(label+"_STAGE",value)
            observed=set(received)
            variant=observed.intersection(alternatives)
            passed=(p.returncode==0 and len(received)==len(expected)+(1 if alternatives else 0) and
                    observed.difference(alternatives)==expected and len(variant)==(1 if alternatives else 0) and
                    re.search(rb"OK \(1 test\)",p.stdout) is not None)
            if variant:status(label+"_EDITOR_VARIANT",next(iter(variant)) if len(variant)==1 else "AMBIGUOUS")
            if not passed:
                if last_stage:status(label+"_LAST_STAGE",last_stage)
                diagnose(label,p.stdout)
                for code in fail_codes:
                    if code.encode() in p.stdout:status(label+"_FAILURE_CHECK",code)
                for classification,pattern in (
                    ("INSTRUMENTATION_CRASH",rb"Process crashed|INSTRUMENTATION_FAILED"),
                    ("ILLEGAL_STATE",rb"java\.lang\.IllegalStateException"),
                    ("SECURITY",rb"java\.lang\.SecurityException"),
                    ("NULL_POINTER",rb"java\.lang\.NullPointerException"),
                    ("JSON",rb"org\.json\.JSONException"),
                    ("IO",rb"java\.io\.IOException"),
                    ("STALE_OBJECT",rb"StaleObjectException"),
                    ("ACTIVITY_LIFECYCLE",rb"ActivityScenario|ActivityNotFoundException"),
                    ("MISSING_RECEIPT",rb"OK \(1 test\)"),
                ):
                    if re.search(pattern,p.stdout):status(label+"_FAILURE_CLASS",classification)
                # Fixed package identifiers only. A failed test must not leave
                # an active instrumented process before another witness.
                run([adb,"shell","am","force-stop","ru.iwxa.agent.mobile"],timeout=30)
            status(label,"PASS" if passed else "FAIL")
            return passed
        def seed_calendar_fixture(adb):
            # Disposable emulator only. A local account with two QA calendars.
            # Product APK never requests WRITE_CALENDAR. Root is used only to
            # populate the emulator provider and is removed before the witness.
            stage("CALENDAR_FIXTURE_ROOT",[adb,"root"],timeout=30)
            stage("CALENDAR_FIXTURE_DEVICE",[adb,"wait-for-device"],timeout=60)
            check(run([adb,"shell","id","-u"],timeout=20).stdout.strip()==b"0","CALENDAR_FIXTURE_ROOT")
            def shell(label,*args):
                return stage(label,[adb,"shell",shlex.join(args)],timeout=30)
            try:
                account="iwxa.qa"
                uri="content://com.android.calendar/calendars?caller_is_syncadapter=true&account_name=iwxa.qa&account_type=LOCAL"
                for name in ("IWXA-QA-SELECTED","IWXA-QA-OTHER"):
                    shell("CALENDAR_FIXTURE_CREATE","content","insert","--uri",uri,
                          "--bind","account_name:s:"+account,"--bind","account_type:s:LOCAL",
                          "--bind","name:s:"+name,"--bind","calendar_displayName:s:"+name,
                          "--bind","calendar_access_level:i:700","--bind","ownerAccount:s:"+account,
                          "--bind","visible:i:1","--bind","sync_events:i:1","--bind","calendar_timezone:s:UTC")
                raw=shell("CALENDAR_FIXTURE_QUERY","content","query","--uri","content://com.android.calendar/calendars",
                          "--projection","_id:calendar_displayName","--where","account_name='iwxa.qa' AND account_type='LOCAL'")
                matches=re.findall(r"_id=(\d+),\s*calendar_displayName=(IWXA-QA-(?:SELECTED|OTHER))",raw.decode("utf-8","replace"))
                ids={name:cid for cid,name in matches}
                check(len(matches)==2 and set(ids)=={"IWXA-QA-SELECTED","IWXA-QA-OTHER"},"CALENDAR_FIXTURE_IDENTITIES")
                day=date.fromisoformat(shell("CALENDAR_FIXTURE_DAY","date","+%Y-%m-%d").decode().strip())
                offset=shell("CALENDAR_FIXTURE_OFFSET","date","+%z").decode().strip()
                check(re.fullmatch(r"[+-][0-9]{4}",offset) is not None,"CALENDAR_FIXTURE_OFFSET")
                minutes=(int(offset[1:3])*60+int(offset[3:]))*(1 if offset[0]=="+" else -1)
                tz=timezone(timedelta(minutes=minutes))
                noon=datetime.combine(day,wall_time(12),tzinfo=tz)
                midnight=datetime.combine(day,wall_time(0),tzinfo=timezone.utc)
                def add_event(calendar,title,start,end,all_day):
                    event_uri="content://com.android.calendar/events?caller_is_syncadapter=true&account_name=iwxa.qa&account_type=LOCAL"
                    shell("CALENDAR_FIXTURE_EVENT","content","insert","--uri",event_uri,
                          "--bind","calendar_id:l:"+ids[calendar],"--bind","title:s:"+title,
                          "--bind","dtstart:l:"+str(int(start.timestamp()*1000)),
                          "--bind","dtend:l:"+str(int(end.timestamp()*1000)),
                          "--bind","eventTimezone:s:UTC","--bind","allDay:i:"+str(int(all_day)),
                          "--bind","eventStatus:i:1")
                add_event("IWXA-QA-SELECTED","IWXA-QA-TIMED",noon,noon+timedelta(hours=1),False)
                add_event("IWXA-QA-SELECTED","IWXA-QA-ALLDAY",midnight,midnight+timedelta(days=1),True)
                add_event("IWXA-QA-OTHER","IWXA-QA-OTHER-MEETING",noon,noon+timedelta(hours=1),False)
                check(shell("CALENDAR_FIXTURE_EVENT_QUERY","content","query","--uri","content://com.android.calendar/events",
                            "--projection","title","--where","title LIKE 'IWXA-QA-%'").count(b"Row:")==3,"CALENDAR_FIXTURE_EVENTS")
            finally:
                stage("CALENDAR_FIXTURE_UNROOT",[adb,"unroot"],timeout=30)
                stage("CALENDAR_FIXTURE_DEVICE",[adb,"wait-for-device"],timeout=60)
            check(run([adb,"shell","id","-u"],timeout=20).stdout.strip()!=b"0","CALENDAR_FIXTURE_UNROOT")
            status("CALENDAR_FIXTURE","PASS")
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
            py=sys.executable
            stage("NPM_CI",["npm","ci","--no-audit","--no-fund"],mobile,300)
            t3pin,t3tree=env["T3_PIN"],env["T3_TREE"]
            spec=json.loads((mobile/"product/t3-source.json").read_text())
            check(spec.get("repository")=="Faust-S/knowledge" and spec.get("revision")==t3pin and spec.get("tree")==t3tree,"T3_PIN")
            shared=root/"t3";shared.mkdir()
            stage("T3_INIT",["git","init","-q"],shared)
            stage("T3_FETCH",["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/knowledge.git",t3pin],shared,240)
            stage("T3_CHECKOUT",["git","checkout","--detach","-q",t3pin],shared)
            check(run(["git","rev-parse","HEAD^{tree}"],shared).stdout.decode().strip()==t3tree,"T3_TREE")
            t3build=root/"t3-build"
            stage("T3_MODULE_CLOSURE",[py,"mobile/qualification/test_t3_native_module_sources.py"],timeout=60)
            stage("ORIGINAL_T3_BUILD",[py,"mobile/scripts/prepare-original-t3.py",str(shared),str(t3build)],timeout=1800)
            env["IWXA_MOBILE_T3_BUILD_ROOT"]=str(t3build);env["IWXA_MOBILE_T3_REQUIRED"]="1"
            native=json.loads((mobile/"native/llama-source.json").read_text())
            sdk=tool("sdkmanager");avd=tool("avdmanager")
            stage("SDK_BUILD_INPUTS",[sdk,"--install","--channel=3","platforms;android-36","build-tools;36.0.0",
                   "ndk;"+native["ndk"],"cmake;"+native["cmake"]],timeout=1200,stdin=b"y\n"*100)
            stage("ANDROID_CONFIGURATION",["node","scripts/prepare-android.mjs","--configuration-only"],mobile,180)
            stage("LLAMA_NATIVE_INPUTS",["node","scripts/prepare-llama.mjs","--fetch"],mobile,2400)
            stage("SPEECH_NATIVE_INPUTS",["node","scripts/prepare-speech.mjs","--fetch"],mobile,600)
            stage("ANDROID_NATIVE_INPUTS",["node","scripts/prepare-android.mjs","--native-inputs-only"],mobile,600)
            # The UX lane has no original Python task runtime. Its separate
            # vision instrument directly references that optional runtime.
            # Remove it only from this generated test APK, never the checkout.
            tests=mobile/"android/app/src/androidTest/java/ru/iwxa/agent/mobile"
            optional=tests/"OriginalNativeVisionInstalledTest.java"
            check(optional.is_file() and (tests/"InstalledRouteTest.java").is_file(),"ANDROID_UX_TEST_INVENTORY")
            optional.unlink()
            status("OPTIONAL_NATIVE_VISION_TEST","NOT_COMPILED_IN_UX_LANE")
            stage("ANDROID_UX_DEBUG_APK",["bash","./gradlew",":app:assembleDebug",":app:assembleDebugAndroidTest",
                   "--no-daemon","--console=plain"],mobile/"android",3000,rate_limit_retry=True)
            app=mobile/"android/app"
            apk=app/"build/outputs/apk/debug/app-debug.apk"
            testapk=app/"build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"
            check(apk.is_file() and testapk.is_file(),"ANDROID_UX_APK_OUTPUT")
            for package in (apk,testapk):
                with zipfile.ZipFile(package) as z:
                    check(not any(x.endswith((".gguf",".safetensors")) for x in z.namelist()),"ANDROID_UX_NO_MODEL_FIXTURES")
            with zipfile.ZipFile(apk) as z:
                check(hashlib.sha256(z.read("assets/public/app.js")).hexdigest()==
                      hashlib.sha256((mobile/"www/app.js").read_bytes()).hexdigest(),"ANDROID_UX_WEBVIEW_BUNDLE")
                manifest=json.loads((t3build/"delivery.json").read_text())
                version=json.loads((mobile/"package.json").read_text())["version"]
                try:
                    count=verify_apk_t3(z,manifest,spec,version,(t3build/"original-receipt.json").read_bytes())
                except InventoryFailure as error:
                    raise StageFailure(str(error)) from None
                status("APK_T3_VERIFIED_FILES",count)
            status("RELEASE_ASSEMBLY","NOT_RUN")
            status("OPTIONAL_PYTHON_GRAPHICS_MODEL_ROUTES","NOT_RUN")
            image="system-images;android-35;google_apis;x86_64"
            stage("SDK_EMULATOR_INPUTS",[sdk,"--install","emulator",image],timeout=900,stdin=b"y\n"*100)
            if not Path("/dev/kvm").exists():
                run(["sudo","modprobe","kvm"],timeout=20)
                run(["sudo","modprobe","kvm_intel"],timeout=20)
            accelerated=Path("/dev/kvm").exists()
            if accelerated:stage("KVM",["sudo","chmod","a+rw","/dev/kvm"])
            Path(env["ANDROID_AVD_HOME"]).mkdir();Path(env["ANDROID_EMULATOR_HOME"]).mkdir()
            stage("AVD_CREATE",[avd,"create","avd","-n","iwxa_mobile_ci","-k",image,"--force"],stdin=b"no\n")
            adb=str(sdkroot/"platform-tools/adb")
            with (root/"emulator.log").open("wb") as elog:
                emulator=subprocess.Popen([str(sdkroot/"emulator/emulator"),"-avd","iwxa_mobile_ci","-no-window",
                    "-no-boot-anim","-no-snapshot","-gpu","swiftshader_indirect","-accel","on" if accelerated else "off",
                    "-memory","8192","-cores","4","-partition-size","16384"],env=env,stdout=elog,stderr=subprocess.STDOUT)
                end=time.monotonic()+(300 if accelerated else 600)
                ready=False
                while time.monotonic()<end and emulator.poll() is None:
                    try:
                        if run([adb,"shell","getprop","sys.boot_completed"],timeout=10).stdout.strip()==b"1":
                            if b"package:" in run([adb,"shell","pm","path","android"],timeout=10).stdout:
                                ready=True;break
                    except subprocess.TimeoutExpired:pass
                    time.sleep(5)
                check(ready,"ANDROID_EMULATOR")
                status("ANDROID_EMULATOR","PASS")
                # Use the platform's real cutout emulation overlay on the
                # disposable emulator only. The installed test also verifies
                # the actual display-cutout insets, not just overlay selection.
                overlay="com.android.internal.display.cutout.emulation.tall"
                overlay_list=run([adb,"shell","cmd","overlay","list","--user","0"],timeout=30)
                has_cutout=overlay_list.returncode==0 and re.search(
                    rb"(?m)^\s*\[[ x]\]\s+"+re.escape(overlay.encode())+rb"\s*$",
                    overlay_list.stdout) is not None
                if has_cutout:
                    stage("SAFE_WINDOW_ENABLE_CUTOUT",[adb,"shell","cmd","overlay","enable-exclusive","--category","--user","0",overlay],timeout=30)
                    selected=run([adb,"shell","cmd","overlay","list","--user","0"],timeout=30)
                    check(selected.returncode==0 and re.search(rb"(?m)^\s*\[x\]\s+"+
                          re.escape(overlay.encode())+rb"\s*$",selected.stdout) is not None,
                          "SAFE_WINDOW_CUTOUT_SELECTION")
                status("SAFE_WINDOW_EMULATED_CUTOUT","ENABLED" if has_cutout else "NOT_AVAILABLE")
                stage("PYTHON_QA_INSTALL_APP",[adb,"install",str(apk)],timeout=180)
                stage("PYTHON_QA_INSTALL_TEST",[adb,"install",str(testapk)],timeout=180)
                # Installed Files and History share the same debug build; no model or release route.
                # One build, no APK or private checkout upload.
                for args in (("cmd","connectivity","airplane-mode","enable"),
                             ("svc","wifi","disable"),("svc","data","disable")):
                    stage("MODEL_ROUTE_OFFLINE",[adb,"shell",*args],timeout=30)
                check(run([adb,"shell","getprop","ro.kernel.qemu"],timeout=30).stdout.strip()==b"1" and
                      run([adb,"emu","avd","name"],timeout=30).stdout.splitlines()[0].strip()==b"iwxa_mobile_ci",
                      "MODEL_ROUTE_DISPOSABLE_TARGET")
                package_name="ru.iwxa.agent.mobile"
                installed=run([adb,"shell","dumpsys","package",package_name],timeout=30)
                check(installed.returncode==0 and
                      re.search(rb"(?m)^\s*versionName=0\.5\.5-dev\.1\s*$",installed.stdout) and
                      re.search(rb"(?m)^\s*versionCode=5050001(?:[ \t]|$)",installed.stdout),"ANDROID_UX_INSTALLED_VERSION")
                status("ANDROID_UX_INSTALLED_VERSION","0.5.5-dev.1")
                result=run([adb,"shell","am","instrument","-w","-r","-e","class",
                            "ru.iwxa.agent.mobile.InstalledRouteTest#installedFilesUsability",
                            "-e","iwxaExpectCutout","true" if has_cutout else "false",
                            "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=850)
                allowed_ux={b"UX_FILE_HOME",b"UX_FILE_CHAT",b"UX_FILE_DRAFT",b"UX_FILE_DRAFT_BACK",
                            b"UX_FILE_TAB",b"UX_FILE_INPUT",b"UX_FILE_PICKER",b"UX_FILE_SELECT",
                            b"UX_FILE_RETURN",b"UX_FILE_PREVIEW",b"UX_FILE_COLLAPSE",b"UX_FILE_EXPAND",
                            b"UX_FILE_LANDSCAPE",b"UX_FILE_PORTRAIT",b"UX_FILE_ATTACH",b"UX_FILE_ATTACHED"}
                stages=re.findall(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_route_stage=(UX_FILE_[A-Z0-9_]+)\r?$",result.stdout)
                for name in stages:
                    if name in allowed_ux:status("ANDROID_UX_STAGE_REACHED",name.decode("ascii"))
                expected_failures=allowed_ux | {b"UX_FILE_FIXTURE",b"UX_FILE_CLEANUP"}
                for kind,name in re.findall(rb"(?m)^(?:INSTRUMENTATION_STATUS: stack=)?java\.lang\.AssertionError: (?:(INSTALLED_ROUTE_TIMEOUT|SAFE_WINDOW):)?(UX_FILE_[A-Z0-9_]+)(?:[: \r]|$)",result.stdout):
                    if name in expected_failures:
                        status("ANDROID_UX_ASSERTION",(kind+b":" if kind else b"").decode("ascii")+name.decode("ascii"))
                passed=result.returncode==0 and all(re.search(pattern,result.stdout) for pattern in (
                    rb"(?m)^INSTRUMENTATION_STATUS: iwxa_mobile_usability=PASS\r?$",
                    rb"(?m)^OK \(1 test\)\r?$",
                    rb"(?m)^INSTRUMENTATION_CODE: -1\r?$"))
                check(passed,"ANDROID_UX_INSTALLED")
                check(all(name in stages for name in (b"UX_FILE_PICKER",b"UX_FILE_PREVIEW",b"UX_FILE_LANDSCAPE",b"UX_FILE_ATTACHED")),"ANDROID_UX_FILES_EVIDENCE")
                status("ANDROID_UX_FILES","PASS")
                # Fresh app state for the second scenario, on the confirmed disposable emulator only.
                reset=run([adb,"shell","pm","clear",package_name],timeout=30)
                check(reset.returncode==0 and reset.stdout.strip()==b"Success","ANDROID_UX_RESET_FOR_HISTORY")
                result=run([adb,"shell","am","instrument","-w","-r","-e","class",
                            "ru.iwxa.agent.mobile.InstalledRouteTest#installedHistoryBackUsability",
                            "-e","iwxaExpectCutout","true" if has_cutout else "false",
                            "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=850)
                allowed_ux={b"UX_HOME",b"UX_FILES_OPEN",b"UX_FILES_PORTRAIT",b"UX_LANDSCAPE",
                            b"UX_FILES_LANDSCAPE_REOPEN",b"UX_FILES_LANDSCAPE",b"UX_PORTRAIT_RETURN",
                            b"UX_COMPACT_CHAT",b"UX_COMPACT_READY",b"UX_IME_INPUT",b"UX_IME_DRAFT",
                            b"UX_IME_DRAFT_RETAINED",b"UX_HISTORY_OPEN",b"UX_HISTORY_FOCUS",b"UX_HISTORY_TAB",
                            b"UX_HISTORY_STILL_OPEN",b"UX_HISTORY_DISMISSED",b"UX_HISTORY_CHAT_ROUTE",
                                b"UX_HISTORY_DRAFT_RESTORED",b"UX_HISTORY_BACKGROUND_READY",b"UX_HISTORY_OPENER_FOCUSED",b"UX_PLUS_OPEN",b"UX_NESTED_OPEN",b"UX_NESTED_FOCUS",
                            b"UX_NESTED_TAB",b"UX_NESTED_RESTORE",b"UX_PLUS_BACK_OPEN",b"UX_MODE_BACK_OPEN",
                            b"UX_MODE_BACK_RESTORE"}
                allowed_ux |= {b"UX_HISTORY_VISIBLE_CLOSE",b"UX_HISTORY_VISIBLE_CLOSE_RESTORE",
                               b"UX_HISTORY_BACK_OPEN",b"UX_HISTORY_BACK_CLOSE_FOCUSED",b"UX_HISTORY_BACK_IME_HIDDEN",
                               b"UX_HISTORY_SEARCH_OPEN",b"UX_HISTORY_SEARCH_TAP",b"UX_HISTORY_SEARCH_IME_VISIBLE",
                               b"UX_HISTORY_SEARCH_SECOND_BACK",b"UX_HISTORY_SEARCH_DISMISSED"}
                expected_back=(b"UX_IME_BACK",b"UX_HISTORY_BACK",b"UX_HISTORY_IME_BACK",
                               b"UX_HISTORY_SEARCH_SECOND_BACK",b"UX_MODE_ANDROID_BACK")
                accepted_back=[]
                for field,name in re.findall(
                    rb"(?m)^INSTRUMENTATION_STATUS: (iwxa_route_stage|iwxa_native_back_injected)=(UX_[A-Z0-9_]+)\r?$",
                    result.stdout):
                    if field==b"iwxa_route_stage" and name in allowed_ux:
                        status("ANDROID_UX_STAGE_REACHED",name.decode("ascii"))
                    elif field==b"iwxa_native_back_injected" and name in expected_back:
                        accepted_back.append(name)
                        status("ANDROID_UX_BACK_ACCEPTED",name.decode("ascii"))
                expected_failures=allowed_ux | {b"UX_IME_OPEN",b"UX_IME_CLOSED",b"UX_IME_BACK",
                    b"UX_HISTORY_BACK",b"UX_HISTORY_IME_BACK",b"UX_HISTORY_IME_CLOSED",b"UX_PORTRAIT",b"UX_NESTED_CLOSE",b"UX_NESTED_SUMMARY_FOCUS",
                    b"UX_MODE_ANDROID_BACK"}
                for kind,name in re.findall(rb"(?m)^(?:INSTRUMENTATION_STATUS: stack=)?java\.lang\.AssertionError: (?:(INSTALLED_ROUTE_TIMEOUT|SAFE_WINDOW):)?(UX_[A-Z0-9_]+)(?:[: \r]|$)",result.stdout):
                    if name in expected_failures:
                        status("ANDROID_UX_ASSERTION",(kind+b":" if kind else b"").decode("ascii")+name.decode("ascii"))
                passed=result.returncode==0 and all(re.search(pattern,result.stdout) for pattern in (
                    rb"(?m)^INSTRUMENTATION_STATUS: iwxa_mobile_usability=PASS\r?$",
                    rb"(?m)^OK \(1 test\)\r?$",
                    rb"(?m)^INSTRUMENTATION_CODE: -1\r?$"))
                check(passed,"ANDROID_UX_HISTORY")
                check(tuple(accepted_back)==expected_back,"ANDROID_UX_BACK_EVIDENCE")
                status("ANDROID_UX_HISTORY","PASS")
                status("ANDROID_UX_INSTALLED","PASS")
                status("PHYSICAL_ARM64","NOT_RUN")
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
