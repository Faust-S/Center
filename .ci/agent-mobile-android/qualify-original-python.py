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
from gradle_retry import retry_delay, native_input_retry_delay
import qwen_reply_input as qwen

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
            if label.startswith("PYTHON_GRADLE_CONFIGURATION") or label == "LLAMA_NATIVE_INPUTS":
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
                m=re.search(r"(OriginalNativeVisionInstalledTest\.java|OriginalMemoryProductInstalledTest\.java|OriginalTaskProductInstalledTest\.java|OriginalMemoryPlugin\.java|OriginalPythonCoreRuntime\.java|OriginalTaskModel\.kt|OriginalCalendarReader\.java|KnowledgeVaultPlugin\.java|DocumentsUiWitness\.java|OriginalWorkPlugin\.java|OriginalWorkWake\.java|OriginalWorkJobService\.java|OriginalWorkBackgroundInstalledTest\.java|NativeModelAdmission\.kt|ModelFileIntegrity\.kt|LocalModelPlugin\.kt)(?::|\s*:)\(?(\d{1,4})(?:[:,]\s*(\d{1,3}))?",line)
                if m and ("error:" in line or line.startswith("e:")):
                    status(label+"_LOCATION",m[1]+":"+m[2]+":"+(m[3] or "0"))
                    if "keySet" in line:status(label+"_CODE","ANDROID_JSON_KEYSET")
        def stage(label,args,cwd=source,timeout=600,stdin=None,rate_limit_retry=False):
            status("STAGE_STARTED",label)
            for attempt in range(2 if rate_limit_retry else 1):
                try:
                    p=run(args,cwd,timeout,stdin=stdin)
                except subprocess.TimeoutExpired:
                    status(label,"TIMEOUT");raise StageFailure(label)
                if not p.returncode:
                    status(label,"PASS")
                    return p.stdout
                diagnose(label,p.stdout)
                policy=native_input_retry_delay if label=="LLAMA_NATIVE_INPUTS" else retry_delay
                delay=policy(p.stdout) if rate_limit_retry and attempt==0 else None
                if delay is None:
                    status(label,"FAIL");raise StageFailure(label)
                status(label+"_RETRY_REASON","HTTP_429")
                status(label+"_RETRY_DELAY_SECONDS",delay)
                time.sleep(delay)
                status(label+"_RETRY_ATTEMPT",2)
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
                elif line.startswith("INSTRUMENTATION_STATUS: "+("iwxa_reply_stage" if phase.startswith("message-reply") else "iwxa_watch_stage")+"="):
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
                    ("REGEX_SYNTAX",rb"PatternSyntaxException|U_REGEX_RULE_SYNTAX"),
                    ("CLASS_INITIALIZATION",rb"ExceptionInInitializerError|NoClassDefFoundError"),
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
            # Run exact original host tests before spending time on Android.
            # Checkout credentials are already discarded. All child output
            # remains captured; only fixed numeric results leave the runner.
            stage("HOST_DEPENDENCIES",[sys.executable,"-m","pip","install","--disable-pip-version-check",
                  "-r","requirements.txt","pytest==9.0.2"],timeout=300)
            host=run([sys.executable,"mobile/qualification/qualify-original-work-graph.py",
                      "--source",str(source),"--revision",pin,"--tree",tree],timeout=900)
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
            for index in sorted(set(indices)):
                status("M30_HOST_FAILED_CASE_INDEX",index)
            status("M30_HOST_FAILURE_INDEX_COUNT",len(set(indices)))
            check(len(catalog)==186,"M30_HOST_CATALOG_SIZE")
            check(host.returncode==0 and observations.get("INTEGRATION")=="PASS" and
                  observations.get("TESTS")==186 and observations.get("FAILURES")==0 and
                  observations.get("SKIPS")==0,"M30_HOST_INTEGRATION")
            status("M30_HOST_INTEGRATION","PASS")
            # New UI and readback tests use the original selected-source route.
            js=run(["node","--test","--test-reporter=tap","mobile/qualification/local-document-source.test.mjs",
                    "mobile/qualification/meeting-source.test.mjs",
                    "mobile/qualification/daily-work-review.test.mjs","mobile/qualification/morning-plan.test.mjs",
                    "mobile/qualification/project-watch.test.mjs","mobile/qualification/knowledge-sources.test.mjs",
                    "mobile/qualification/github-comparison.test.mjs","mobile/qualification/photo-report-source.test.mjs"],timeout=120)
            counts={}
            for line in js.stdout.decode("utf-8","replace").splitlines():
                match=re.fullmatch(r"# (tests|pass|fail|skipped) ([0-9]{1,5})",line.strip())
                if match:counts[match[1]]=int(match[2])
            for key,value in sorted(counts.items()):
                status("M30_DOCUMENT_JS_"+key.upper(),value)
            check(js.returncode==0 and counts.get("tests")==97 and counts.get("pass")==97 and
                  counts.get("fail")==0 and counts.get("skipped")==0,"M30_DOCUMENT_JS")
            status("M30_DOCUMENT_JS","PASS")
            stage("BACKGROUND_WITNESS_SYNTAX",[sys.executable,"-m","py_compile",
                  "mobile/qualification/installed-background-work-route.py","mobile/scripts/prepare-original-python-qa.py"],timeout=120)
            stage("BACKGROUND_DIAGNOSTIC_REGRESSION",[sys.executable,"mobile/qualification/test_background_witness_diagnostics.py"],timeout=60)
            source_archive=root/"source.zip"
            raw=stage("ORIGINAL_PYTHON_STAGE",[sys.executable,"mobile/scripts/stage-original-python-core.py",
                      "--source",str(source),"--revision",pin,"--tree",tree,"--output",str(source_archive)],timeout=180)
            receipt=json.loads(raw)
            check(receipt.get("revision")==pin and receipt.get("tree")==tree and
                  receipt.get("archive_sha256")==hashlib.sha256(source_archive.read_bytes()).hexdigest(),
                  "ORIGINAL_SOURCE_RECEIPT")
            status("ORIGINAL_PYTHON_FILES",receipt["files"])
            py=sys.executable
            source_receipt=root/"staged-source-receipt.json"
            source_receipt.write_text(json.dumps(receipt,sort_keys=True),encoding="utf-8")
            witness=Path(__file__).resolve().with_name("installed-task-route.py")
            stage("TASK_RECEIPT_REGRESSION",[py,str(witness.with_name("test-task-build-receipt.py"))],timeout=60)
            stage("NPM_CI",["npm","ci","--no-audit","--no-fund"],mobile)
            t3pin,t3tree=env["T3_PIN"],env["T3_TREE"]
            spec=json.loads((mobile/"product/t3-source.json").read_text())
            check(spec.get("repository")=="Faust-S/knowledge" and spec.get("revision")==t3pin and spec.get("tree")==t3tree,"T3_PIN")
            shared=root/"t3";shared.mkdir()
            stage("T3_INIT",["git","init","-q"],shared)
            stage("T3_FETCH",["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/knowledge.git",t3pin],shared,240)
            stage("T3_CHECKOUT",["git","checkout","--detach","-q",t3pin],shared)
            check(run(["git","rev-parse","HEAD^{tree}"],shared).stdout.decode().strip()==t3tree,"T3_TREE")
            t3build=root/"t3-build"
            stage("ORIGINAL_T3_BUILD",[py,"mobile/scripts/prepare-original-t3.py",str(shared),str(t3build)],timeout=1800)
            env["IWXA_MOBILE_T3_BUILD_ROOT"]=str(t3build);env["IWXA_MOBILE_T3_REQUIRED"]="1"
            native=json.loads((mobile/"native/llama-source.json").read_text())
            sdk=tool("sdkmanager");avd=tool("avdmanager")
            stage("SDK_BUILD_INPUTS",[sdk,"--install","--channel=3","platforms;android-36","build-tools;36.0.0",
                   "ndk;"+native["ndk"],"cmake;"+native["cmake"]],timeout=1200,stdin=b"y\n"*100)
            stage("ANDROID_CONFIGURATION",["node","scripts/prepare-android.mjs","--configuration-only"],mobile,180)
            stage("PYTHON_QA_PREPARE",[sys.executable,"mobile/scripts/prepare-original-python-qa.py",
                  "--product","--source",str(source),"--revision",pin,"--tree",tree,"--wheelhouse",
                  str(Path(env["RUNNER_TEMP"])/"iwxa-python-wheels")],timeout=180)
            app=mobile/"android/app"
            build_receipt=app/"iwxa-original-python-product-receipt.json"
            build=json.loads(build_receipt.read_text())
            check(build.get("archive_sha256")==receipt["archive_sha256"] and build.get("wheel_count")==7 and
                  build.get("release_variant") is True and build.get("scope")=="MEMORY_AUTOMATION_PRODUCT_PORT","PYTHON_PRODUCT_BUILD_RECEIPT")
            stage("TASK_RECEIPT_PREFLIGHT",[py,str(witness),"--adb",str(sdkroot/"platform-tools/adb"),
                   "--receipt",str(build_receipt),"--source-receipt",str(source_receipt),"--receipt-only"],timeout=60)
            stage("PYTHON_GRADLE_CONFIGURATION",["bash","./gradlew","help","--no-daemon","--console=plain"],mobile/"android",600,rate_limit_retry=True)
            stage("LLAMA_NATIVE_INPUTS",["node","scripts/prepare-llama.mjs","--fetch"],mobile,2400,rate_limit_retry=True)
            stage("SPEECH_NATIVE_INPUTS",["node","scripts/prepare-speech.mjs","--fetch"],mobile,600)
            stage("PUBLIC_QA_MODEL_INPUT",["node","scripts/prepare-qa-model.mjs","--fetch"],mobile,300)
            stage("PUBLIC_QA_VISION_INPUT",["node","scripts/prepare-qa-vision.mjs","--fetch"],mobile,1300)
            stage("ANDROID_NATIVE_INPUTS",["node","scripts/prepare-android.mjs","--native-inputs-only","--device","--local-vision"],mobile,600)
            # Only the diagnostic module changed. Do not rebuild the already qualified release variant.
            stage("PYTHON_PRODUCT_DEBUG_APK",[ "bash","./gradlew",":app:assembleDebug",":app:assembleDebugAndroidTest","--no-daemon","--console=plain"],mobile/"android",3000)
            status("RELEASE_ASSEMBLY","NOT_RUN")
            apk=app/"build/outputs/apk/debug/app-debug.apk"
            testapk=app/"build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"
            check(apk.is_file() and testapk.is_file(),"PYTHON_QA_APK_OUTPUT")
            with zipfile.ZipFile(testapk) as test_archive:
                qa_model=test_archive.read("assets/qa-model.gguf")
                check(hashlib.sha256(qa_model).hexdigest()==native["fixture"]["sha256"],"QA_MODEL_APK_IDENTITY")
                del qa_model
                vision_pin=json.loads((mobile/"native/qa-vision.json").read_text(encoding="utf-8"))
                check(json.loads(test_archive.read("assets/qa-vision.json"))==vision_pin,"QA_VISION_APK_PIN")
                for role in ("model","projector"):
                    name="assets/qa-vision-"+role+".gguf"
                    check(test_archive.getinfo(name).file_size==vision_pin[role]["bytes"],"QA_VISION_APK_SIZE")
                    with test_archive.open(name) as weights:
                        check(hashlib.file_digest(weights,"sha256").hexdigest()==vision_pin[role]["sha256"],"QA_VISION_APK_DIGEST")
            status("QA_VISION_APK_IDENTITY","PASS")
            status("QA_MODEL_APK_IDENTITY","PASS")
            for kind,package in (("DEBUG",apk),):
                with zipfile.ZipFile(package) as archive:
                    names=set(archive.namelist())
                    expected={"assets/iwxa-original-python-core.zip","assets/iwxa-original-python-core-receipt.json",
                              "assets/public/app.js","lib/arm64-v8a/libpython3.13.so","lib/x86_64/libpython3.13.so"}
                    check(expected<=names and not {"assets/qa-model.gguf","assets/qa-vision-model.gguf","assets/qa-vision-projector.gguf","assets/qa-vision.json"}.intersection(names),"PYTHON_PRODUCT_"+kind+"_CONTENTS")
                    check(hashlib.sha256(archive.read("assets/iwxa-original-python-core.zip")).hexdigest()==receipt["archive_sha256"] and
                          json.loads(archive.read("assets/iwxa-original-python-core-receipt.json"))==build,
                          "PYTHON_PRODUCT_"+kind+"_IDENTITY")
                status("PYTHON_PRODUCT_"+kind+"_APK_BYTES",package.stat().st_size)
                status("PYTHON_PRODUCT_"+kind+"_ORIGINAL_CORE","PASS")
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
                    "-memory","4096","-cores","4","-partition-size","8192"],env=env,stdout=elog,stderr=subprocess.STDOUT)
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
                stage("PYTHON_QA_INSTALL_APP",[adb,"install",str(apk)],timeout=180)
                stage("PYTHON_QA_INSTALL_TEST",[adb,"install",str(testapk)],timeout=180)
                # Product-model witnesses are additional; never substitute them
                # for TinyStories or the existing installed regression.
                status("M33_PRODUCT_WITNESSES_FIRST","PASS")
                check(run([adb,"shell","getprop","ro.kernel.qemu"],timeout=30).stdout.strip()==b"1" and
                      run([adb,"emu","avd","name"],timeout=30).stdout.splitlines()[0].strip()==b"iwxa_mobile_ci",
                      "QWEN_DISPOSABLE_EMULATOR")
                for args in (("cmd","connectivity","airplane-mode","enable"),
                             ("svc","wifi","disable"),("svc","data","disable")):
                    stage("QWEN_OFFLINE",[adb,"shell",*args],timeout=30)
                try:
                    model_id=qwen.profile(json.loads((mobile/"native/recommended-models.json").read_text(encoding="utf-8")))
                except (ValueError,KeyError,TypeError):
                    raise StageFailure("QWEN_CATALOG_PIN")
                status("QWEN_CATALOG_PIN","PASS")
                weight=root/"qwen-public.gguf"
                stage("QWEN_PUBLIC_DOWNLOAD",qwen.download_args(weight),timeout=630)
                check(qwen.verify_file(weight,qwen.PUBLIC["bytes"],qwen.PUBLIC["sha256"]),"QWEN_HOST_BYTES")
                status("QWEN_HOST_BYTES","PASS")
                commands=qwen.remote_commands(model_id)
                def reset_reply():
                    cleared=stage("QWEN_DISPOSABLE_RESET",[adb,"shell","pm","clear",qwen.PACKAGE],timeout=60)
                    check(cleared.strip()==b"Success","QWEN_DISPOSABLE_RESET")
                def provision_reply():
                    status("STAGE_STARTED","QWEN_DEVICE_TRANSFER")
                    # Stream through the debug app UID, never via world-readable
                    # files, product APK assets, or an uploaded artifact.
                    with weight.open("rb") as inp:
                        copied=subprocess.run([adb,"shell","-T",commands["receive"]],cwd=source,env=env,
                            stdin=inp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
                    check(copied.returncode==0,"QWEN_DEVICE_TRANSFER")
                    h=stage("QWEN_DEVICE_HASH",[adb,"shell","-T",commands["hash"]],timeout=120).split()
                    n=stage("QWEN_DEVICE_SIZE",[adb,"shell","-T",commands["size"]],timeout=60).split()
                    check(bool(h) and h[0]==qwen.PUBLIC["sha256"].encode("ascii") and
                          bool(n) and n[0]==str(qwen.PUBLIC["bytes"]).encode("ascii"),"QWEN_DEVICE_BYTES")
                    stage("QWEN_DEVICE_PUBLISH",[adb,"shell","-T",commands["publish"]],timeout=30)
                    status("QWEN_DEVICE_BYTES","PASS")
                # Keep the exact original vision receipt verifier. MA-07 adds
                # six ordered stages and a separate process-restart witness.
                vision_gate=runpy.run_path(str(mobile/"qualification/native_vision_receipt.py"))
                vision_base=vision_gate["EXPECTED_NATIVE_VISION"]
                photo_expected=(*vision_base[:-1],"MA07_REPORT_MODEL_PIN","MA07_SELECTED_SOURCE",
                    "MA07_ORIGINAL_JOB","MA07_ORIGINAL_RESULT","MA07_REPORT_FACTS",
                    "MA07_HUMAN_REVIEW",vision_base[-1])
                cold_expected=("MA07_COLD_READBACK",)
                def photo_receipt(stages):
                    return "".join("INSTRUMENTATION_STATUS: iwxa_native_vision_stage="+s+"\n" for s in stages)+"\nOK (1 test)\nINSTRUMENTATION_CODE: -1\n"
                verify=vision_gate["_verify"]
                for expected in (photo_expected,cold_expected):
                    check(verify(photo_receipt(expected),0,"vision",expected),"MA07_RECEIPT_PREFLIGHT")
                    check(not verify(photo_receipt(expected),1,"vision",expected),"MA07_RECEIPT_PREFLIGHT")
                    check(not verify(photo_receipt(expected+expected[:1]),0,"vision",expected),"MA07_RECEIPT_PREFLIGHT")
                    for i in range(len(expected)):
                        check(not verify(photo_receipt(expected[:i]+expected[i+1:]),0,"vision",expected),"MA07_RECEIPT_PREFLIGHT")
                check(not verify(photo_receipt(vision_base),0,"vision",photo_expected),"MA07_RECEIPT_PREFLIGHT")
                status("MA07_RECEIPT_PREFLIGHT","PASS")
                def vision_case(method,label,expected):
                    status("STAGE_STARTED",label)
                    try:
                        result=run([adb,"shell","am","instrument","-w","-r","-e","class",
                            "ru.iwxa.agent.mobile.OriginalNativeVisionInstalledTest#"+method,
                            "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=1200)
                    except subprocess.TimeoutExpired:
                        status(label,"TIMEOUT")
                        return False
                    raw=result.stdout.decode("utf-8","replace")
                    for value in re.findall(r"(?m)^INSTRUMENTATION_STATUS: iwxa_native_vision_stage=([^\r\n]*)\r?$",raw):
                        if value in expected:status(label+"_CHECK",value)
                    diagnostics={
                        "MA07_DIAG_RUN_CLICKED","MA07_DIAG_UI_SETTLED","MA07_DIAG_READBACK_FAILED",
                        "MA07_DIAG_RESULT_STATE","MA07_DIAG_RESULT_READY","MA07_DIAG_UI_RESULT_UNCONFIRMED",
                        "MA07_DIAG_NOT_CLAIMED","MA07_DIAG_JOB_OTHER","MA07_DIAG_JOB_LOCAL_TASK_TIMEOUT",
                        "MA07_DIAG_JOB_LOCAL_TASK_ENGINE_UNAVAILABLE","MA07_DIAG_JOB_LOCAL_TASK_CONVERSATION_RESIDENT","MA07_DIAG_JOB_LOCAL_TASK_BUSY",
                        "MA07_DIAG_JOB_LOCAL_CONTEXT_LIMIT","MA07_DIAG_JOB_LOCAL_TASK_CONTEXT_INVALID","MA07_DIAG_JOB_LOCAL_TASK_INFERENCE_FAILED",
                        "MA07_DIAG_JOB_LOCAL_TASK_GENERATION_INCOMPLETE","MA07_DIAG_JOB_LOCAL_TASK_RESPONSE_TOO_LARGE","MA07_DIAG_JOB_LOCAL_MODEL_NOT_FOUND",
                        "MA07_DIAG_JOB_MOBILE_PHOTO_REPORT_FORMAT","MA07_DIAG_JOB_MOBILE_PHOTO_REPORT_DRAFT_MISSING",
                        "MA07_DIAG_JOB_MOBILE_PHOTO_REPORT_DRAFT_INVALID","MA07_DIAG_JOB_MOBILE_PHOTO_REPORT_UNCERTAINTIES_INVALID",
                        "MA07_DIAG_JOB_LOCAL_MODEL_HASH_MISMATCH","MA07_DIAG_JOB_LOCAL_TASK_STOPPED","MA07_DIAG_JOB_MOBILE_TASK_MODEL_RESPONSE_INVALID",
                        "MA07_DIAG_JOB_MOBILE_TASK_MODEL_RESPONSE_CHANGED","MA07_DIAG_JOB_MOBILE_TASK_CONTEXT_TOO_LARGE","MA07_DIAG_JOB_MOBILE_DOCUMENT_INVALID",
                        "MA07_DIAG_JOB_MOBILE_WORK_RESULT_BINDING_INVALID","MA07_DIAG_JOB_mobile_task_failed",
                    }
                    for value in re.findall(r"(?m)^INSTRUMENTATION_STATUS: iwxa_native_vision_diagnostic=([^\r\n]*)\r?$",raw):
                        if value in diagnostics:status(label+"_DIAGNOSTIC",value)
                    passed=verify(raw,result.returncode,"vision",expected)
                    if not passed:
                        diagnose(label,result.stdout)
                        # Strict allowlist: never emit private text or arbitrary errors.
                        for code in ("MA07_SINGLE_JOB","MA07_REPORT_MODEL","MA07_REPORT_PANEL","MA07_EDITOR",
                            "MA07_NO_IMPLICIT_JOB","MA07_PREVIEW_IDENTITY","MA07_EDITOR_SOURCE","MA07_MODEL_SELECTION",
                            "MA07_DIALOG_TITLE","MA07_DIALOG_BUTTON","MA07_DIALOG_LABEL","MA07_DIALOG_SOURCE",
                            "MA07_RELEASE_ENGINE","MA07_RELEASE_VISION","MA07_EXECUTION",
                            "MA07_JOB","MA07_RELEASE_NAV","MA07_RELEASE_CONTROL","MA07_RELEASE","MA07_WORK_NAV","MA07_RUN",
                            "MA07_RESULT","MA07_SOURCE_BINDING","MA07_IMAGE_IDENTITY","MA07_OBSERVATION_IDENTITY",
                            "MA07_REVIEWED_TEXT","MA07_VISION_MODEL","MA07_VISION_CONVERSATION","MA07_VISION_FINISH",
                            "MA07_REPORT_FORMAT","MA07_REPORT_SUBJECT","MA07_REPORT_COLOR","MA07_REPORT_OTHER_COLOR",
                            "MA07_REPORT_TRUNCATED","MA07_ACCEPTED","MA07_IMMUTABLE","MA07_COLD_JOB","MA07_COLD_SOURCE",
                            "MA07_COLD_REVIEW","MA07_COLD_HOME","MA07_COLD_OPEN","MA07_COLD_RESULT",
                            "NATIVE_VISION_UI_SELECT","NATIVE_VISION_UI_ACTIVATE","NATIVE_VISION_ANSWER_MISMATCH",
                            "NATIVE_VISION_WEBVIEW_TIMEOUT","NATIVE_VISION_BUNDLE_INSTALL","NATIVE_VISION_UI_HASH"):
                            if code in raw:status(label+"_FAILURE_CHECK",code)
                    status(label,"PASS" if passed else "FAIL")
                    return passed
                reset_reply()
                provision_reply()
                try:
                    photo_ok=vision_case("photoReportThroughOriginalTask","M33_PHOTO_NATIVE",photo_expected)
                    # Stop the app process, not its data. The second test
                    # must reopen the accepted original work, not a UI cache.
                    stage("M33_PHOTO_FORCE_STOP",[adb,"shell","am","force-stop",qwen.PACKAGE],timeout=30)
                    cold_ok=vision_case("photoReportColdReadback","M33_PHOTO_COLD",cold_expected) if photo_ok else False
                    if not photo_ok:status("M33_PHOTO_COLD","NOT_RUN_PREREQUISITE")
                finally:
                    reset_reply()
                filter_ok=native_source_case(adb,"message-reply-filter",
                    "0000000000004000800000000000000c","M32_REPLY_FILTER",
                    {"NATIVE_REPLY_FILTER_KNOWN","NATIVE_REPLY_FILTER_UNKNOWN","NATIVE_REPLY_FILTER_FORMAT","NATIVE_REPLY_FILTER_DIAGNOSTICS"},
                    fail_codes=("TASK_REPLY_FILTER_FORMAT","TASK_REPLY_FILTER_KNOWN","TASK_REPLY_FILTER_DATE",
                                "TASK_REPLY_FILTER_TIME","TASK_REPLY_FILTER_NUMBERS","TASK_REPLY_FILTER_UNKNOWN",
                                "TASK_REPLY_FILTER_UNICODE_BOUNDARY","TASK_REPLY_FILTER_RELATIVE_DATE",
                                "TASK_REPLY_FILTER_UNCERTAINTY","TASK_REPLY_FILTER_DIAGNOSTICS","TASK_PRODUCT_OFFLINE"))
                status("M32_REPLY_FILTER_PREREQUISITE","PASS" if filter_ok else "FAIL")
                qwen_expected={"NATIVE_REPLY_COLD_SHARE","NATIVE_REPLY_SELECTED_SOURCE","NATIVE_REPLY_ORIGINAL_JOB",
                               "NATIVE_REPLY_MODEL_RESULT","NATIVE_REPLY_REVIEW","NATIVE_REPLY_COPY","NATIVE_REPLY_RETAINED_EDIT",
                               "NATIVE_REPLY_ANDROID_CHOOSER","NATIVE_REPLY_INSTALLED","NATIVE_REPLY_EDITOR_MODEL_DRAFT",
                               "NATIVE_REPLY_QWEN_PIN","NATIVE_REPLY_QWEN_FORMAT","NATIVE_REPLY_QWEN_FACTS"}
                qwen_fail=("TASK_REPLY_QWEN_PROFILE","TASK_REPLY_QWEN_FILE","TASK_REPLY_QWEN_PIN",
                           "TASK_REPLY_QWEN_BINDING","TASK_REPLY_QWEN_RESULT_MODEL","TASK_REPLY_QWEN_DRAFT_REQUIRED",
                           "TASK_REPLY_QWEN_DRAFT_FORMAT","TASK_REPLY_QWEN_DRAFT_FACTS","TASK_REPLY_QWEN_TRUNCATED",
                           "TASK_PRODUCT_REPLY_RESULT","TASK_REPLY_SCHEDULE_SOURCE","TASK_REPLY_SCHEDULE_DIALOG",
                           "TASK_REPLY_REVIEW_DIALOG","TASK_REPLY_CHOOSER_RETURN","TASK_PRODUCT_REPLY_RETURN_SCREEN",
                           "TASK_REPLY_IMMUTABLE","TASK_REPLY_CLEANUP","TASK_PRODUCT_OFFLINE",
                           "LOCAL_TASK_TIMEOUT","LOCAL_TASK_INFERENCE_FAILED","LOCAL_CONTEXT_LIMIT")
                qwen_stages=("OFFLINE","MANIFEST","MODEL_FIXTURE","ACTIVITY_LAUNCH","ACTIVITY_RESUMED","BRIDGE_READY",
                             "INBOX","WORK_NAVIGATION","MODEL_SELECTION","SCHEDULE","RUN","REVIEW","EDITOR","COPY",
                             "EDITOR_REOPEN","CHOOSER","CHOOSER_CANCEL_REQUEST","CHOOSER_BACK_REPORTED_TRUE",
                             "CHOOSER_BACK_REPORTED_FALSE","CHOOSER_RETURNED","READBACK","DIALOG_TITLE_FOUND",
                             "DIALOG_BUTTON_FOUND","DIALOG_LABEL_DIFFERENT","DIALOG_LABEL_CASE_TRANSFORMED",
                             "UI_NATIVE_UNAVAILABLE","UI_NATIVE_BUSY","UI_PAGE_CHANGED","UI_REPLY_INVALID",
                             "UI_REPLY_CHANGED","UI_MODEL_REQUIRED","UI_DOCUMENT_INVALID","UI_BACKGROUND_RUNNING",
                             "UI_UNCONFIRMED","UI_RESPONSE_INVALID","UI_BUSY","UI_OTHER_STATUS","UI_NO_STATUS","UI_UI_UNAVAILABLE",
                             "QWEN_RESPONSE_FORMAT_INVALID","QWEN_RESPONSE_DRAFT_MISSING","QWEN_RESPONSE_DRAFT_INVALID",
                             "QWEN_RESPONSE_TOKEN_LIMIT","QWEN_DRAFT_PRESENT","QWEN_DRAFT_ABSENT",
                             "QWEN_FORMAT_SHORT","QWEN_FORMAT_LONG","QWEN_FORMAT_SCHEMA","QWEN_FORMAT_LANGUAGE",
                             "QWEN_FACT_DATE_MISSING","QWEN_FACT_TIME_MISSING","QWEN_FACT_EXTRA_NUMBERS",
                             "QWEN_FACT_UNKNOWN_MISSING","QWEN_FACT_RELATIVE_DATE")
                qwen_results=[]
                try:
                    for mode,case_id,label in (
                        ("known","0000000000004000800000000000000a","M32_QWEN_KNOWN"),
                        ("unknown","0000000000004000800000000000000b","M32_QWEN_UNKNOWN"),
                        ("known","0000000000004000800000000000000d","M32_QWEN_KNOWN_REPEAT"),
                        ("unknown","0000000000004000800000000000000e","M32_QWEN_UNKNOWN_REPEAT")) if filter_ok else ():
                        reset_reply()
                        provision_reply()
                        qwen_results.append(native_source_case(adb,"message-reply-qwen-"+mode,case_id,label,
                            qwen_expected,fail_codes=qwen_fail,stages=qwen_stages))
                finally:
                    reset_reply()
                qwen_ok=filter_ok and len(qwen_results)==4 and all(qwen_results)
                status("M32_QWEN_NATIVE","PASS" if qwen_ok else "FAIL")
                for args in (("cmd","connectivity","airplane-mode","disable"),("svc","wifi","enable"),("svc","data","enable")):
                    stage("PRODUCT_WITNESSES_ONLINE",[adb,"shell",*args],timeout=30)
                # Reply uses a fresh disposable Android installation. Run it
                # independently before the background witness, then reset only
                # this synthetic emulator app so that DEFAULT_OFF and all
                # existing regression preconditions remain unchanged.
                for args in (("cmd","connectivity","airplane-mode","enable"),
                             ("svc","wifi","disable"),("svc","data","disable")):
                    stage("REPLY_OFFLINE",[adb,"shell",*args],timeout=30)
                try:
                    reply_ok=native_source_case(adb,"message-reply","00000000000040008000000000000009","M32_REPLY_NATIVE",
                        {"NATIVE_REPLY_COLD_SHARE","NATIVE_REPLY_SELECTED_SOURCE","NATIVE_REPLY_ORIGINAL_JOB",
                         "NATIVE_REPLY_MODEL_RESULT","NATIVE_REPLY_REVIEW","NATIVE_REPLY_COPY","NATIVE_REPLY_RETAINED_EDIT",
                         "NATIVE_REPLY_ANDROID_CHOOSER","NATIVE_REPLY_INSTALLED"},
                        fail_codes=("TASK_REPLY_ARGUMENTS","TASK_REPLY_MANIFEST","TASK_REPLY_INTENT_ACTION","TASK_REPLY_INTENT_TYPE",
                                    "TASK_REPLY_INTENT_SCRUB","TASK_PRODUCT_OFFLINE","TASK_PRODUCT_FIXTURE_DIR","TASK_PRODUCT_FIXTURE_FRESH",
                                    "TASK_PRODUCT_FIXTURE_DIGEST","TASK_PRODUCT_WEBVIEW_TIMEOUT","TASK_REPLY_SOURCE","TASK_REPLY_DRAFT",
                                    "TASK_REPLY_MODEL","TASK_REPLY_SCHEDULE_DIALOG","TASK_REPLY_SCHEDULE_SOURCE","TASK_REPLY_JOB",
                                    "TASK_REPLY_RESULT_SOURCE","TASK_REPLY_REVIEW_REQUIRED","TASK_REPLY_EXTERNAL",
                                    "TASK_REPLY_NO_PREAPPROVAL_SHARE","TASK_REPLY_REVIEW_DIALOG","TASK_REPLY_ACCEPTED",
                                    "TASK_REPLY_IMMUTABLE","TASK_REPLY_SHARE_CONTROL","TASK_REPLY_EDITOR","TASK_REPLY_EDITOR_PREFILL",
                                    "TASK_REPLY_EDITOR_MANUAL","TASK_REPLY_EDITED","TASK_REPLY_COPY_DIALOG","TASK_REPLY_CLIPBOARD",
                                    "TASK_REPLY_CLIPBOARD_SENSITIVE","TASK_REPLY_EDITOR_REOPEN",
                                    "TASK_REPLY_SHARE_DIALOG","TASK_REPLY_CHOOSER_TEXT","TASK_REPLY_CHOOSER_PACKAGE",
                                    "TASK_REPLY_CHOOSER_CANCEL","TASK_REPLY_CHOOSER_CANCEL_TARGET","TASK_REPLY_CHOOSER_RETURN",
                                    "TASK_PRODUCT_REPLY_RETURN_SCREEN","TASK_REPLY_CLEANUP",
                                    "TASK_PRODUCT_REPLY_READY","TASK_PRODUCT_REPLY_INBOX","TASK_PRODUCT_REPLY_SOURCE",
                                    "TASK_PRODUCT_REPLY_DRAFT","TASK_PRODUCT_REPLY_JOB","TASK_PRODUCT_REPLY_RESULT",
                                    "TASK_PRODUCT_REPLY_ACCEPTED","TASK_PRODUCT_REPLY_COPIED","TASK_PRODUCT_REPLY_CONTROL","TASK_PRODUCT_REPLY_MODEL",
                                    "TASK_REPLY_SCHEDULE_DIALOG_TITLE","TASK_REPLY_SCHEDULE_DIALOG_BUTTON","TASK_REPLY_SCHEDULE_DIALOG_LABEL",
                                    "TASK_REPLY_REVIEW_DIALOG_TITLE","TASK_REPLY_REVIEW_DIALOG_BUTTON","TASK_REPLY_REVIEW_DIALOG_LABEL",
                                    "TASK_REPLY_COPY_DIALOG_TITLE","TASK_REPLY_COPY_DIALOG_BUTTON","TASK_REPLY_COPY_DIALOG_LABEL",
                                    "TASK_REPLY_SHARE_DIALOG_TITLE","TASK_REPLY_SHARE_DIALOG_BUTTON","TASK_REPLY_SHARE_DIALOG_LABEL"),
                        stages=("OFFLINE","MANIFEST","MODEL_FIXTURE","ACTIVITY_LAUNCH","ACTIVITY_RESUMED","BRIDGE_READY",
                                "INBOX","WORK_NAVIGATION","MODEL_SELECTION","SCHEDULE","RUN","REVIEW","EDITOR","COPY",
                                "EDITOR_REOPEN","CHOOSER","CHOOSER_CANCEL_REQUEST","CHOOSER_BACK_REPORTED_TRUE",
                                "CHOOSER_BACK_REPORTED_FALSE","CHOOSER_RETURNED","READBACK","DIALOG_TITLE_FOUND","DIALOG_BUTTON_FOUND",
                                "DIALOG_LABEL_DIFFERENT","DIALOG_LABEL_CASE_TRANSFORMED","UI_NATIVE_UNAVAILABLE","UI_NATIVE_BUSY",
                                "UI_PAGE_CHANGED","UI_REPLY_INVALID","UI_REPLY_CHANGED","UI_MODEL_REQUIRED","UI_DOCUMENT_INVALID",
                                "UI_BACKGROUND_RUNNING","UI_UNCONFIRMED","UI_RESPONSE_INVALID","UI_BUSY","UI_OTHER_STATUS",
                                "UI_NO_STATUS","UI_UI_UNAVAILABLE"),
                        alternatives={"NATIVE_REPLY_EDITOR_MODEL_DRAFT","NATIVE_REPLY_EDITOR_MANUAL_DRAFT"})
                finally:
                    check(run([adb,"shell","getprop","ro.kernel.qemu"],timeout=30).stdout.strip()==b"1" and
                          run([adb,"emu","avd","name"],timeout=30).stdout.splitlines()[0].strip()==b"iwxa_mobile_ci",
                          "REPLY_DISPOSABLE_RESET_TARGET")
                    cleared=stage("REPLY_DISPOSABLE_RESET",[adb,"shell","pm","clear","ru.iwxa.agent.mobile"],timeout=60)
                    check(cleared.strip()==b"Success","REPLY_DISPOSABLE_RESET")
                # The current candidate has passed its own original host gate.
                # Run the installed background regression without reusing old receipts.
                # This installed witness does not reimplement the scheduler
                # or substitute any answer. A system job is delivered after
                # the application process has actually exited. The source
                # remains in the disposable checkout; only allowlisted
                # observations, never private logs or job ids, are printed.
                outcome=run([py,"mobile/qualification/installed-background-work-route.py",
                             "--adb",adb,"--receipt",str(build_receipt)],timeout=2100)
                expected_background={
                    "DEFAULT_OFF","UI_ORIGINAL_SCHEDULE","NATIVE_CANCEL_NO_WAKE",
                    "NATIVE_CONFIRM_PERSISTED_WAKE","PROCESS_STOPPED_WITHOUT_FORCE_STOP",
                    "SYSTEM_WAKE_SURVIVES_PROCESS_EXIT","SYSTEM_JOB_TRIGGER",
                    "COLD_SYSTEM_JOB_COMPLETED_WITHOUT_ACTIVITY","COLD_ORIGINAL_LLAMA_RESULT",
                    "LOCAL_MINIMIZED_NOTIFICATION","NOTIFICATION_OPENS_ORIGINAL_WORK",
                    "DISABLE_PRESERVES_ORIGINAL_RESULT"}
                observed=[]
                for line in outcome.stdout.decode("utf-8","replace").splitlines():
                    if line.startswith("BACKGROUND_PRODUCT_CHECK="):
                        value=line.split("=",1)[1]
                        if value in expected_background:
                            observed.append(value);status("BACKGROUND_PRODUCT_CHECK",value)
                    elif re.fullmatch(r"BACKGROUND_PRODUCT_(?:PHASE=(?:prepare|verify)|(?:BATTERY_HOLD|PREPARE|VERIFY|INSTALLED)=PASS|FAILURE(?:_CODE)?=[A-Z0-9_]{1,100})",line):
                        status(*line.split("=",1))
                check(outcome.returncode==0 and b"BACKGROUND_PRODUCT_INSTALLED=PASS" in outcome.stdout and
                      b"BACKGROUND_PRODUCT_BATTERY_HOLD=PASS" in outcome.stdout and
                      len(observed)==len(expected_background) and set(observed)==expected_background,
                      "BACKGROUND_PRODUCT_INSTALLED")
                status("NATIVE_ORIGINAL_BACKGROUND","PASS")
                # New native-only sequence witness. No production model output
                # or private logs are emitted; the emulator is disposable.
                for args in (("cmd","connectivity","airplane-mode","enable"),
                             ("svc","wifi","disable"),("svc","data","disable")):
                    stage("SEQUENCE_OFFLINE",[adb,"shell",*args],timeout=30)
                try:
                    sequence=run([adb,"shell","am","instrument","-w","-r","-e","class",
                         "ru.iwxa.agent.mobile.OriginalTaskProductInstalledTest#installedTask",
                         "-e","iwxa_task_phase","sequence","-e","iwxa_task_case",
                         "00000000000040008000000000000003",
                         "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=600)
                    fixed={"NATIVE_SEQUENCE_FIRST","NATIVE_SEQUENCE_SECOND","NATIVE_SEQUENCE_LIMIT",
                           "NATIVE_SEQUENCE_RELEASE","NATIVE_SEQUENCE_INSTALLED"}
                    received=[]
                    for line in sequence.stdout.decode("utf-8","replace").splitlines():
                        if line.startswith("INSTRUMENTATION_STATUS: iwxa_task_check="):
                            value=line.split("=",1)[1].strip()
                            if value in fixed:
                                received.append(value);status("M30_NATIVE_CHECK",value)
                    check(sequence.returncode==0 and len(received)==len(fixed) and set(received)==fixed and
                          re.search(rb"OK \(1 test\)",sequence.stdout) is not None,"M30_NATIVE_SEQUENCE")
                    status("M30_NATIVE_SEQUENCE","PASS")
                    docs=run([adb,"shell","am","instrument","-w","-r","-e","class",
                         "ru.iwxa.agent.mobile.OriginalTaskProductInstalledTest#installedTask",
                         "-e","iwxa_task_phase","documents","-e","iwxa_task_case",
                         "00000000000040008000000000000004",
                         "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=600)
                    fixed={"NATIVE_DOCUMENT_PDF","NATIVE_DOCUMENT_WORD","NATIVE_DOCUMENT_RESULT",
                           "NATIVE_DOCUMENT_REVIEW","NATIVE_DOCUMENT_INSTALLED"}
                    received=[]
                    for line in docs.stdout.decode("utf-8","replace").splitlines():
                        if line.startswith("INSTRUMENTATION_STATUS: iwxa_task_check="):
                            value=line.split("=",1)[1].strip()
                            if value in fixed:
                                received.append(value);status("M30_DOCUMENT_NATIVE_CHECK",value)
                    check(docs.returncode==0 and len(received)==len(fixed) and set(received)==fixed and
                          re.search(rb"OK \(1 test\)",docs.stdout) is not None,"M30_DOCUMENT_NATIVE")
                    status("M30_DOCUMENT_NATIVE","PASS")
                    seed_calendar_fixture(adb)
                    calendar=run([adb,"shell","am","instrument","-w","-r","-e","class",
                         "ru.iwxa.agent.mobile.OriginalTaskProductInstalledTest#installedTask",
                         "-e","iwxa_task_phase","calendar","-e","iwxa_task_case",
                         "00000000000040008000000000000005",
                         "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=600)
                    fixed={"NATIVE_CALENDAR_DENIED","NATIVE_CALENDAR_CATALOG","NATIVE_CALENDAR_SELECTED_EVENTS",
                           "NATIVE_CALENDAR_ORIGINAL_RESULT","NATIVE_CALENDAR_REVIEW","NATIVE_CALENDAR_READ_ONLY","NATIVE_CALENDAR_INSTALLED"}
                    received=[]
                    for line in calendar.stdout.decode("utf-8","replace").splitlines():
                        if line.startswith("INSTRUMENTATION_STATUS: iwxa_task_check="):
                            value=line.split("=",1)[1].strip()
                            if value in fixed:
                                received.append(value);status("M31_NATIVE_CHECK",value)
                    if calendar.returncode!=0 or set(received)!=fixed:
                        for code in ("TASK_CALENDAR_READ_NOT_GRANTED","TASK_CALENDAR_PERMISSION_DENIED","TASK_CALENDAR_READ_GRANTED",
                                     "TASK_CALENDAR_READ_ONLY","TASK_CALENDAR_BRIDGE","TASK_CALENDAR_SELECTED","TASK_CALENDAR_OTHER",
                                     "TASK_CALENDAR_EVENT_COUNT","TASK_CALENDAR_SELECTED_ONLY","TASK_CALENDAR_ALLDAY",
                                     "TASK_CALENDAR_SELECTION_CHANGED","TASK_CALENDAR_EXECUTION","TASK_CALENDAR_REPORT_COUNT",
                                     "TASK_CALENDAR_REPORT_ALLDAY","TASK_CALENDAR_REPORT_BINDING","TASK_CALENDAR_RESULT",
                                     "TASK_CALENDAR_REVIEW","TASK_CALENDAR_READBACK","TASK_CALENDAR_NO_MUTATION"):
                            if code.encode() in calendar.stdout:status("M31_NATIVE_FAILURE_CHECK",code)
                    check(calendar.returncode==0 and len(received)==len(fixed) and set(received)==fixed and
                          re.search(rb"OK \(1 test\)",calendar.stdout) is not None,"M31_CALENDAR_NATIVE")
                    status("M31_CALENDAR_NATIVE","PASS")
                    watch_ok=native_source_case(adb,"project-watch","00000000000040008000000000000006","M31_WATCH_NATIVE",
                        {"NATIVE_WATCH_SAF","NATIVE_WATCH_UNCHANGED","NATIVE_WATCH_STALE_SELECTION",
                         "NATIVE_WATCH_CHANGED","NATIVE_WATCH_REVIEW","NATIVE_WATCH_REVOKED","NATIVE_WATCH_INSTALLED"},
                        fail_codes=("TASK_WATCH_FIXTURE_CREATED_TEE","TASK_WATCH_FIXTURE_CREATED",
                                     "TASK_WATCH_FIXTURE_CHANGED_TEE","TASK_WATCH_FIXTURE_CHANGED","TASK_WATCH_PICKER",
                                     "TASK_WATCH_FOLDER_PICKER_LOST","TASK_WATCH_FOLDER_ROOTS_UNAVAILABLE","TASK_WATCH_FOLDER_ROOT_UNAVAILABLE",
                                     "TASK_WATCH_FOLDER_LOCATION_UNCONFIRMED","TASK_WATCH_FOLDER_DIRECTORY_UNAVAILABLE",
                                     "TASK_WATCH_FOLDER_DIRECTORY_UNCONFIRMED","TASK_WATCH_FOLDER_FOLDER_UNAVAILABLE",
                                     "TASK_WATCH_FOLDER_FOLDER_UNCONFIRMED","TASK_WATCH_SELECT_FOLDER","TASK_WATCH_FOLDER_BINDING",
                                     "TASK_WATCH_GRANT_DIALOG","TASK_WATCH_GRANT","TASK_WATCH_INITIAL_BYTES",
                                     "TASK_WATCH_UNCHANGED_RUN","TASK_WATCH_UNCHANGED","TASK_WATCH_UNCHANGED_COPY",
                                     "TASK_WATCH_UNCHANGED_MODEL","TASK_WATCH_CHANGED_BYTES","TASK_WATCH_STALE_SELECTION",
                                     "TASK_WATCH_CHANGED_RUN","TASK_WATCH_CHANGED","TASK_WATCH_CHANGED_BEFORE",
                                     "TASK_WATCH_CHANGED_CURRENT","TASK_WATCH_CHANGED_LINES","TASK_WATCH_CHANGED_MODEL",
                                     "TASK_WATCH_REVIEW_REQUIRED","TASK_WATCH_EXTERNAL","TASK_WATCH_REVIEW",
                                     "TASK_WATCH_READBACK","TASK_WATCH_NO_MUTATION","TASK_WATCH_FORGET",
                                     "TASK_WATCH_REVOKED","TASK_WATCH_SAVED_AFTER_REVOKE")+("TASK_WATCH_STORAGE_MANAGER","TASK_WATCH_STORAGE_VOLUME",
                            "TASK_PRODUCT_WATCH_READY","TASK_PRODUCT_WATCH_GRANT","TASK_PRODUCT_WATCH_FORGET_READY",
                            "TASK_PRODUCT_WATCH_FORGET","TASK_PRODUCT_WEBVIEW_TIMEOUT","MOBILE_WATCH_INVALID",
                            "MOBILE_WATCH_UNAVAILABLE","MOBILE_WATCH_SOURCE_CHANGED","TASK_PRODUCT_OFFLINE"),
                        stages={"OFFLINE","FIXTURE_DIRECTORY","FIXTURE_WRITE","STORAGE_VOLUME","ACTIVITY_LAUNCH",
                                "BRIDGE_READY","PICKER_REQUEST","PICKER_NAVIGATION","PICKER_SELECTION","GRANT_DIALOG",
                                "GRANT_READBACK","SOURCE_READ","MODEL_STAGE","SCHEDULE_UNCHANGED","RUN_UNCHANGED",
                                "SCHEDULE_CHANGED","FIXTURE_UPDATE","RUN_CHANGED","REVIEW","REVOKE"})
                    comparison_ok=native_source_case(adb,"github-comparison","00000000000040008000000000000007","M31_GITHUB_NATIVE",
                        {"NATIVE_GITHUB_CAPTURED_PAIR","NATIVE_GITHUB_RESULT","NATIVE_GITHUB_REVIEW","NATIVE_GITHUB_INSTALLED"},
                        fail_codes=("TASK_GITHUB_ARGUMENTS","TASK_GITHUB_JOB","TASK_GITHUB_EXECUTION",
                                    "TASK_GITHUB_SOURCE","TASK_GITHUB_REVIEW","TASK_GITHUB_EXTERNAL",
                                    "TASK_GITHUB_READBACK","TASK_GITHUB_CLEANUP"))
                finally:
                    for args in (("cmd","connectivity","airplane-mode","disable"),
                                 ("svc","wifi","enable"),("svc","data","enable")):
                        run([adb,"shell",*args],timeout=30)
                status("M32_OFFLINE_NATIVE_SCENARIOS","PASS" if watch_ok and comparison_ok and reply_ok else "FAIL")
                public_watch_ok=native_source_case(adb,"public-github-watch","00000000000040008000000000000008","M31_PUBLIC_WATCH_NATIVE",
                    {"NATIVE_PUBLIC_WATCH_LIVE_READ","NATIVE_PUBLIC_WATCH_CANCELLED_READ","NATIVE_PUBLIC_WATCH_SCHEDULED",
                     "NATIVE_PUBLIC_WATCH_UNCHANGED","NATIVE_PUBLIC_WATCH_READBACK","NATIVE_PUBLIC_WATCH_INSTALLED"},
                    fail_codes=("TASK_PUBLIC_WATCH_ARGUMENTS","TASK_PUBLIC_WATCH_NETWORK","TASK_PUBLIC_WATCH_READ_MOBILE_WATCH_INVALID",
                                "TASK_PUBLIC_WATCH_READ_MOBILE_WATCH_UNAVAILABLE","TASK_PUBLIC_WATCH_READ_MOBILE_WATCH_NETWORK_UNAVAILABLE",
                                "TASK_PUBLIC_WATCH_COMMIT","TASK_PUBLIC_WATCH_BLOB","TASK_PUBLIC_WATCH_BYTES","TASK_PUBLIC_WATCH_DIGEST",
                                "TASK_PUBLIC_WATCH_CANCELLED_READ","TASK_PUBLIC_WATCH_SCHEDULE_MOBILE_WATCH_SOURCE_CHANGED",
                                "TASK_PUBLIC_WATCH_SCHEDULE_MOBILE_WATCH_NETWORK_UNAVAILABLE","TASK_PUBLIC_WATCH_JOB",
                                "TASK_PUBLIC_WATCH_EXECUTION_MOBILE_WATCH_NETWORK_UNAVAILABLE","TASK_PUBLIC_WATCH_UNCHANGED",
                                "TASK_PUBLIC_WATCH_NO_COPY","TASK_PUBLIC_WATCH_NO_MODEL","TASK_PUBLIC_WATCH_CANCEL",
                                "TASK_PUBLIC_WATCH_READBACK","TASK_PUBLIC_WATCH_CLEANUP","TASK_PUBLIC_WATCH_NETWORK_INTERNET"),
                    stages=("PUBLIC_NETWORK_VALIDATED","PUBLIC_NETWORK_UNVALIDATED","PUBLIC_WATCH_DNS",
                            "PUBLIC_WATCH_TIMEOUT","PUBLIC_WATCH_TLS","PUBLIC_WATCH_CONNECT",
                            "PUBLIC_WATCH_HTTP_403","PUBLIC_WATCH_HTTP_429","PUBLIC_WATCH_HTTP_5XX","PUBLIC_WATCH_TRANSPORT_OTHER"))
                check(watch_ok and comparison_ok and public_watch_ok and reply_ok and filter_ok and qwen_ok and photo_ok and cold_ok,"M33_NATIVE_SCENARIOS")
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
