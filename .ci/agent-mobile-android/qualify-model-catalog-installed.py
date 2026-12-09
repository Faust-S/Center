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
    catalog_keys=os.environ.get("IWXA_CATALOG_TEXT_ONLY","")
    if catalog_keys:catalog_receipt_self_test()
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
            if env.get("IWXA_SOURCE_ONLY")=="1":
                stage("NPM_CI",["npm","ci","--no-audit","--no-fund"],mobile,300)
                source_summary(stage("FULL_MOBILE_SOURCE_REGRESSION",["npm","run","check:source"],mobile,900))
                status("ANDROID_BUILD","NOT_RUN")
                status("INSTALLED_PRODUCT_ROUTES","NOT_RUN")
                status("PHYSICAL_ARM64","NOT_RUN")
                return 0
            # Retain the previously successful pre-build gates on the exact
            # new source; do not run unrelated installed product routes.
            # All child output remains captured.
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
            check(len(catalog)==192,"M3410_HOST_CATALOG_SIZE")
            check(host.returncode==0 and observations.get("INTEGRATION")=="PASS" and
                  observations.get("TESTS")==192 and observations.get("FAILURES")==0 and
                  observations.get("SKIPS")==0,"M30_HOST_INTEGRATION")
            status("M30_HOST_INTEGRATION","PASS")
            # Exact new model tests, prior lifecycle wiring and native rollback.
            js=run(["node","--test","--test-reporter=tap",
                    "mobile/qualification/model-state.test.mjs",
                    "mobile/qualification/model-catalog-view.test.mjs",
                    "mobile/qualification/llama-adapter.test.mjs",
                    "mobile/qualification/native-wiring.test.mjs",
                    "mobile/qualification/model-independent-conversation.test.mjs"],timeout=180)
            counts={}
            for line in js.stdout.decode("utf-8","replace").splitlines():
                match=re.fullmatch(r"# (tests|pass|fail|skipped) ([0-9]{1,5})",line.strip())
                if match:counts[match[1]]=int(match[2])
                fail=re.match(r"not ok ([0-9]+)(?: |$)",line)
                if fail:status("M0502_NODE_FAILED_INDEX",fail[1])
            for key,value in sorted(counts.items()):status("M0502_NODE_"+key.upper(),value)
            check(js.returncode==0 and counts.get("tests",0)>=122 and counts.get("pass")==counts.get("tests") and
                  counts.get("fail")==0 and counts.get("skipped")==0,"M0502_NODE_REGRESSION")
            raw=stage("NATIVE_ROLLBACK",["node","mobile/qualification/run-llama-load-rollback.mjs"],timeout=120)
            check(b"ROLLBACK_FAULT_MATRIX=12/12" in raw and b"CONTEXT_ALLOCATION_MATRIX=10/10" in raw and b"MEMORY_MODE_MATRIX=8/8" in raw,"M3413_CONTEXT_MEMORY_MATRIX")
            status("M3410_CONTEXT_MATRIX","10/10")
            status("M3410_ROLLBACK_MATRIX","12/12")
            status("M3413_MEMORY_MODE_MATRIX","8/8")
            js=run(["node","--test","--test-reporter=tap",
                    "mobile/qualification/t3-native-session.test.mjs",
                    "mobile/qualification/t3-staging.test.mjs"],timeout=180)
            counts={}
            for line in js.stdout.decode("utf-8","replace").splitlines():
                match=re.fullmatch(r"# (tests|pass|fail|skipped) ([0-9]{1,5})",line.strip())
                if match:counts[match[1]]=int(match[2])
                fail=re.match(r"not ok ([0-9]+)(?: |$)",line)
                if fail:status("M3413_T3_FAILED_INDEX",fail[1])
            for key,value in sorted(counts.items()):status("M3413_T3_NODE_"+key.upper(),value)
            # Exact inventory for the pinned candidate: 42 + 21 T3 tests.
            check(js.returncode==0 and counts.get("tests")==63 and counts.get("pass")==63 and
                  counts.get("fail")==0 and counts.get("skipped")==0,"M3413_T3_NODE")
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
            source_summary(stage("FULL_MOBILE_SOURCE_REGRESSION",["npm","run","check:source"],mobile,900))
            for case,files in (
                ("PERSISTENT_LIBRARY",["ModelFileLibrary.kt"]),
                ("PROJECTOR_LIBRARY",["ModelProjectorFile.kt"]),
            ):
                test="ModelFileLibraryTest.kt" if case=="PERSISTENT_LIBRARY" else "ModelProjectorFileTest.kt"
                jar=root/(case+".jar")
                stage(case+"_COMPILE",["kotlinc","native/android/ModelFileIntegrity.kt",*["native/android/"+f for f in files],"qualification/"+test,"-include-runtime","-d",str(jar)],mobile,180)
                stage(case+"_TEST",["java","-jar",str(jar)],mobile,180)

            t3pin,t3tree=env["T3_PIN"],env["T3_TREE"]
            spec=json.loads((mobile/"product/t3-source.json").read_text())
            check(spec.get("repository")=="Faust-S/knowledge" and spec.get("revision")==t3pin and spec.get("tree")==t3tree,"T3_PIN")
            for case,test in (("GRAPHICS_LOCATION","ImageModelLocationTest.kt"),("GRAPHICS_MOVE","ImageModelMoveTest.kt")):
                jar=root/(case+".jar")
                stage(case+"_COMPILE",["kotlinc","native/android/ModelFileIntegrity.kt","native/android/ImageModelFile.kt","qualification/"+test,"-include-runtime","-d",str(jar)],mobile,180)
                stage(case+"_TEST",["java","-jar",str(jar)],mobile,180)
            graphics=stage("GRAPHICS_EDIT_SOURCE",["npm","run","check:image"],mobile,900)
            for label,count in re.findall(rb"(?m)^(IMAGE_EDIT_INPUT|IMAGE_PROCESS_TESTS|IMAGE_GENERATION_COMPOSITION)=([0-9]{1,3}/[0-9]{1,3})(?: PASS)?\s*$",graphics):
                status(label.decode("ascii"),count.decode("ascii"))
            check(re.search(rb"(?m)^IMAGE_EDIT_INPUT=9/9 PASS\s*$",graphics) is not None,"GRAPHICS_EDIT_INPUT_RECEIPT")
            policy=stage("GRAPHICS_RECEIPT_POLICY",[sys.executable,"qualification/test_image_qualification.py"],mobile,120)
            check(re.findall(rb"(?m)^Ran ([0-9]+) tests? in [0-9.]+s\s*$",policy)==[b"19"] and
                  re.search(rb"(?m)^OK\s*$",policy) is not None,"GRAPHICS_RECEIPT_POLICY_COUNT")
            status("GRAPHICS_RECEIPT_POLICY_TESTS","19/19")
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
            image_pin=json.loads((mobile/"native/image-source.json").read_text())
            if image_pin["qa"]["ndk"] != native["ndk"]:
                stage("GRAPHICS_NDK_INPUT",[sdk,"--install","--channel=3","ndk;"+image_pin["qa"]["ndk"]],timeout=1200,stdin=b"y\n"*100)
            stage("ANDROID_CONFIGURATION",["node","scripts/prepare-android.mjs","--configuration-only","--local-image","--device"],mobile,180)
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
            stage("LLAMA_NATIVE_INPUTS",["node","scripts/prepare-llama.mjs","--fetch"],mobile,2400)
            stage("SPEECH_NATIVE_INPUTS",["node","scripts/prepare-speech.mjs","--fetch"],mobile,600)
            stage("PUBLIC_QA_MODEL_INPUT",["node","scripts/prepare-qa-model.mjs","--fetch"],mobile,300)
            stage("GRAPHICS_NATIVE_INPUTS",["node","scripts/prepare-image.mjs","--fetch"],mobile,2700)
            stage("ANDROID_NATIVE_INPUTS",["node","scripts/prepare-android.mjs","--native-inputs-only","--device","--local-image"],mobile,600)
            # Disposable graphics QA build, not a release APK.
            stage("PYTHON_PRODUCT_DEBUG_APK",[ "bash","./gradlew",":app:assembleDebug",":app:assembleDebugAndroidTest","--no-daemon","--console=plain"],mobile/"android",3000,rate_limit_retry=True)
            status("RELEASE_ASSEMBLY","NOT_RUN")
            apk=app/"build/outputs/apk/debug/app-debug.apk"
            testapk=app/"build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"
            check(apk.is_file() and testapk.is_file(),"PYTHON_QA_APK_OUTPUT")
            verified=stage("GRAPHICS_APK_IDENTITY",[py,"qualification/image_qualification.py","apk",
                str(mobile/".native-inputs/iwxa-image"),str(apk),str(testapk)],mobile,180)
            check(re.findall(rb"(?m)^IMAGE_APK_IDENTITY=(PASS)\s*$",verified)==[b"PASS"],"GRAPHICS_APK_RECEIPT")
            with zipfile.ZipFile(testapk) as test_archive:
                qa_model=test_archive.read("assets/qa-model.gguf")
                check(hashlib.sha256(qa_model).hexdigest()==native["fixture"]["sha256"],"QA_MODEL_APK_IDENTITY")
                del qa_model
            status("QA_MODEL_APK_IDENTITY","PASS")
            for kind,package in (("DEBUG",apk),):
                with zipfile.ZipFile(package) as archive:
                    names=set(archive.namelist())
                    expected={"assets/iwxa-original-python-core.zip","assets/iwxa-original-python-core-receipt.json",
                              "assets/public/app.js","lib/arm64-v8a/libpython3.13.so","lib/x86_64/libpython3.13.so"}
                    check(expected<=names and "assets/qa-model.gguf" not in names,"PYTHON_PRODUCT_"+kind+"_CONTENTS")
                    check(hashlib.sha256(archive.read("assets/iwxa-original-python-core.zip")).hexdigest()==receipt["archive_sha256"] and
                          json.loads(archive.read("assets/iwxa-original-python-core-receipt.json"))==build,
                          "PYTHON_PRODUCT_"+kind+"_IDENTITY")
                    try:
                        manifest=json.loads((t3build/"delivery.json").read_text())
                        version=json.loads((mobile/"package.json").read_text())["version"]
                        count=verify_apk_t3(archive,manifest,spec,version,(t3build/"original-receipt.json").read_bytes())
                    except InventoryFailure as error:
                        raise StageFailure(str(error)) from None
                    except (OSError,ValueError,KeyError,zipfile.BadZipFile,RuntimeError):
                        raise StageFailure("APK_T3_READBACK") from None
                    status("APK_T3_VERIFIED_FILES",count)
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
                # Qualify the existing three installed routes and loopback transport against the same build;
                # other work/image/vision/release paths remain NOT_RUN.
                # One build, no APK or private checkout upload.
                for args in (("cmd","connectivity","airplane-mode","enable"),
                             ("svc","wifi","disable"),("svc","data","disable")):
                    stage("MODEL_ROUTE_OFFLINE",[adb,"shell",*args],timeout=30)
                check(run([adb,"shell","getprop","ro.kernel.qemu"],timeout=30).stdout.strip()==b"1" and
                      run([adb,"emu","avd","name"],timeout=30).stdout.splitlines()[0].strip()==b"iwxa_mobile_ci",
                      "MODEL_ROUTE_DISPOSABLE_TARGET")
                failures=0
                allowed={"HOME","NAVIGATION","DOMAINS","MODELS","LOCAL_STATUS","RECOMMENDED_MODELS",
                         "SAFE_WINDOW_LANDSCAPE","SAFE_WINDOW_PORTRAIT","SAFE_WEB_HEADER","ANDROID_BACK","ANDROID_BACK_PANEL","CHAT_ACTIONS","CHAT_ACTIONS_OPEN","REMOTE_CONNECTION","REMOTE_TOKEN_MASK","REMOTE_WORKS_DISCONNECTED","REMOTE_CHATS_DISCONNECTED","ATTENTION_DISCONNECTED","PROVIDER_CATALOG","DOMAIN_IDENTITIES","LOCAL_IMPORT_CONTROL","PERSISTENT_PRODUCT_FRAME","CAPABILITIES_OVERVIEW","CAPABILITIES_NATIVE_STATE","CAPABILITIES_MODEL_ROUTE","CAPABILITIES_BACK","UI_BACK","UI_BACK_REMOTE","MODEL_NETWORK_LINK","MORE_REMOTE_LINK","CATALOG_SEARCH_14B","CATALOG_SEARCH_CLEAR","CATALOG_COMPARE","CATALOG_ARM64_MEMORY","LLAMA_COMPARISON_TEXT","LLAMA_HOME","LLAMA_FIXTURE",
                         "LLAMA_CONTEXT_SETTINGS","LLAMA_CONTEXT_2048","LLAMA_MEMORY_SETTINGS","LLAMA_MEMORY_MODE","LLAMA_ACTIVATION_READY","LLAMA_ACTIVATION_CLICK","LLAMA_CONTEXT_PREFERENCE_READY","LLAMA_CONTEXT_PREFERENCE_CHANGE","LLAMA_WORKSPACE_COMPACT_GEOMETRY","LLAMA_WORKSPACE_COMPACT_PLUS","LLAMA_WORKSPACE_COMPACT_COVER","LLAMA_WORKSPACE_COMPACT_SETTINGS","LLAMA_WORKSPACE_COMPACT_BACK","LLAMA_WORKSPACE_COMPACT_RESTORE","LLAMA_WORKSPACE_COMPACT_MODEL","LLAMA_WORKSPACE_COMPACT_RESIDENT","LLAMA_WORKSPACE_STATE","LLAMA_WORKSPACE_ENTRY","LLAMA_WORKSPACE_BACK","LLAMA_WORKSPACE_DRAFT","LLAMA_LOAD","LLAMA_GENERATE",
                         "LLAMA_TRANSCRIPT_CATALOG","LLAMA_TRANSCRIPT_CHECKPOINT","LLAMA_TRANSCRIPT_CLEANUP","LLAMA_TRANSCRIPT_CREATE","LLAMA_TRANSCRIPT_CREATED","LLAMA_TRANSCRIPT_NO_WRITE","LLAMA_TRANSCRIPT_PANEL","LLAMA_TRANSCRIPT_PREVIEW","LLAMA_TRANSCRIPT_READBACK","LLAMA_TRANSCRIPT_RESIDENT","LLAMA_TRANSCRIPT_RETURN","LLAMA_TRANSCRIPT_SAVE","LLAMA_TRANSCRIPT_SELECTION","LLAMA_TRANSCRIPT_STAGE","LLAMA_TRANSCRIPT_WORKSPACE","LLAMA_IME_DRAFT","LLAMA_IME_FOCUS","LLAMA_IME_INPUT_TARGET","LLAMA_IME_OPEN","LLAMA_SEND_HIT_TARGET","LLAMA_SEND_TAP","LLAMA_SEND_POINTER","LLAMA_SEND_DISPATCH",
                         "LLAMA_SECOND_TURN","IME_OPEN","IME_EDITOR_VISIBLE","IME_DRAFT","IME_BACK","IME_DRAFT_CLEAR","LLAMA_NAVIGATION_DURING_GENERATION","LLAMA_OFFSCREEN_COMPLETION","LLAMA_CONTEXT_PREFERENCE","LLAMA_CONTEXT_UNCHANGED",
                         "LLAMA_PROCESS_RSS","LLAMA_UNLOAD_DRAFT","LLAMA_UNLOAD_OPEN","LLAMA_UNLOAD_CLICK","LLAMA_UNLOAD_ACK","LLAMA_UNLOAD_NATIVE","LLAMA_UNLOAD_CONTINUATION","LLAMA_UNLOAD_MODEL_FILES",
                         "LLAMA_NATIVE_CONTEXT","LLAMA_CONTEXT_RESTORED","LLAMA_RECREATED",
                         "LLAMA_NATIVE_CANCEL_RECOVERY","LLAMA_NATIVE_REFRESH","LLAMA_PICKER_CANCEL",
                         "NETWORK_BROWSER_PROFILE_WINDOW","NETWORK_BROWSER_SURFACE_READY","NETWORK_BROWSER_SURFACE_ERROR","NETWORK_BROWSER_SURFACE_ATTACHED","NETWORK_BROWSER_AGENT_RETAINED","NETWORK_BROWSER_SURFACE_RESIZE","NETWORK_BROWSER_SURFACE_CLOSED","NETWORK_BROWSER_SURFACE_CLOSE_ERROR","IME_EDITOR_HIT_TARGET",
                         "WB_BROWSER_WEBVIEW","WB_BROWSER_HOME","WB_BROWSER_CHAT_ENTRY","WB_BROWSER_CHAT_OPEN","WB_BROWSER_CHAT","WB_BROWSER_DRAFT","WB_BROWSER_TAB",
                         "WB_BROWSER_ADDRESS","WB_BROWSER_OPEN","WB_BROWSER_READY","WB_BROWSER_READY_NATIVE_TIMEOUT","WB_BROWSER_READY_NATIVE_BOUNDS","WB_BROWSER_READY_GEOMETRY","WB_BROWSER_READY_SLOT","WB_BROWSER_NATIVE_VIEW","WB_BROWSER_VISIBLE","WB_BROWSER_PROXY",
                         "WB_BROWSER_NATIVE_TAB_CONTROL","WB_BROWSER_NATIVE_TAB_ADDED","WB_BROWSER_FILES","WB_BROWSER_FILES_HIDDEN",
                         "WB_BROWSER_RETURN","WB_BROWSER_SAME_SURFACE","WB_BROWSER_TAB_RETAINED","WB_BROWSER_HISTORY","WB_BROWSER_HISTORY_HIDDEN",
                         "WB_BROWSER_HISTORY_CLOSE","WB_BROWSER_HISTORY_RETURN","WB_BROWSER_CHAT_PRESERVED","WB_BROWSER_CLOSE","WB_BROWSER_CLOSED","WB_BROWSER_NATIVE_REMOVED",
                         "TASK_OFFICE_EXCEL","TASK_OFFICE_SLIDES","TASK_OFFICE_UI_CONTROL","TASK_OFFICE_UI_FILE","TASK_OFFICE_DRAFT","TASK_OFFICE_NO_MODEL",
                         "TASK_PRODUCT_OFFICE_READY","TASK_PRODUCT_OFFICE_CHAT","TASK_PRODUCT_OFFICE_EXCEL_UI","TASK_PRODUCT_OFFICE_EXCEL_ATTACH","TASK_PRODUCT_OFFICE_SLIDES_UI","TASK_PRODUCT_OFFICE_SLIDES_ATTACH","TASK_PRODUCT_OFFICE_WORK_DRAFT","TASK_PRODUCT_OFFICE_CHAT_RETURN",
                         "LLAMA_PICKER_RETURN","LLAMA_PICKER_IMPORT","WEBVIEW_TIMEOUT","FIELD_MUTATION"}
                for label,klass,method in (
                        ("INSTALLED_CATALOG","InstalledRouteTest","installedNavigationAndNativeStatus"),
                        ("INSTALLED_MODEL_CONTEXT","InstalledRouteTest","originalLlamaGeneratesFromInstalledApp"),
                        ("INSTALLED_T3_SHARED_CONTEXT","OriginalT3InstalledTest","installedSharedContextPreference"),
                        ("INSTALLED_LOCAL_APP_TRANSPORT","NetworkRouteInstalledTest","localAppDirectListUsesOnlyLoopbackAndRejectsRedirect"),
                        ("INSTALLED_PROFILE_BROWSER_WINDOW","NetworkRouteInstalledTest","installedProfileBrowserUsesProxy"),
                        ("INSTALLED_PROFILE_BROWSER_SURFACE","NetworkRouteInstalledTest","installedEmbeddedProfileBrowserUsesProxy"),
                        ("INSTALLED_WORKBENCH_BROWSER","NetworkRouteInstalledTest","installedWorkbenchBrowserKeepsChat"),
                        ("INSTALLED_WORKBENCH_OFFICE","OriginalTaskProductInstalledTest","installedOfficeDocuments"),
                        ("INSTALLED_WORKBENCH_T3","OriginalT3InstalledTest","installedWorkbenchWorkspaceKeepsChat"),
                        ("INSTALLED_WORKBENCH_HISTORY","OriginalT3InstalledTest","installedWorkbenchHistoryRestoresConversation")):
                    cleared=stage("MODEL_ROUTE_RESET",[adb,"shell","pm","clear","ru.iwxa.agent.mobile"],timeout=60)
                    check(cleared.strip()==b"Success","MODEL_ROUTE_RESET")
                    status("STAGE_STARTED",label)
                    try:
                        result=run([adb,"shell","am","instrument","-w","-r","-e","class",
                                   "ru.iwxa.agent.mobile."+klass+"#"+method,
                                   "-e","iwxaExpectCutout","true" if has_cutout else "false",
                                   "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=1100)
                    except subprocess.TimeoutExpired:
                        status(label,"TIMEOUT");failures+=1;continue
                    passed=result.returncode==0 and re.search(rb"(?m)^OK \(1 test\)\s*$",result.stdout) is not None
                    if not passed:
                        failures+=1
                        route_stages=[x.decode() for x in re.findall(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_route_stage=([A-Z_0-9]+)\r?$",result.stdout) if x.decode() in allowed]
                        if route_stages:status(label+"_LAST_STAGE",route_stages[-1])
                        for code in sorted(set(re.findall(rb"(?:AssertionError|AssertionFailedError|ComparisonFailure): ([A-Z_0-9]+)(?=[\s:]|$)",result.stdout))):
                            if code.decode() in allowed:status(label+"_ASSERTION_STAGE",code.decode())
                        for code in sorted(set(re.findall(rb"INSTALLED_ROUTE_TIMEOUT:([A-Z_0-9]+)",result.stdout))):
                            if code.decode() in allowed:status(label+"_FAILED_STAGE",code.decode())
                        if label in ("INSTALLED_T3_SHARED_CONTEXT","INSTALLED_WORKBENCH_T3","INSTALLED_WORKBENCH_HISTORY"):
                            t3_allowed={"HOME","MORE","MOBILE_WORKSPACE_LIGHT","MOBILE_WORKSPACE_HEADER","MOBILE_WORKSPACE_MENU","MOBILE_WORKSPACE_RETURN","MOBILE_CREATE_INLINE","MOBILE_CREATE_BACK","MOBILE_MATERIALS_DEFAULT","MOBILE_TOOLS","MOBILE_TOOLS_BACK","T3_DRAFT_RETURN","T3_MEMORY_ACTION_RETURN","T3_HEADER_RETURN_VISIBLE","T3_HEADER_RETURN_TAP","T3_HEADER_RETURN_HOME","T3_CATALOG_BACK_READY","T3_CATALOG_BACK","T3_ENTRY_BACK","ANDROID_BACK","T3_RESIDENT_KEEP","T3_RESIDENT_HISTORY","T3_EXPLICIT_RELEASE","T3_CONTEXT_SETTINGS","MODEL_FIELD","T3_SECTION","T3_OPEN",
                                "CATALOG","T3_ENTRY_RESIDENCY","EMPTY_ORIGINAL_STORE","NEW_WORKSPACE","CONFIRM_CREATE",
                                "CREATED_ROUTE","CREATED_ID","CREATE_READBACK","NATIVE_LAUNCHER","NATIVE_PANEL",
                                "NATIVE_WORKSPACE_OPTION","NATIVE_WORKSPACE_SELECT","NATIVE_WORKSPACE_SELECTED",
                                "NATIVE_MODEL_OPTION","NATIVE_ACTIVATE","NATIVE_READY","T3_CONTEXT_SHARED",
                                "NATIVE_CONTEXT_RECEIPT","NATIVE_GENERATE","NATIVE_GENERATED","NATIVE_EXPLICIT_SAVE",
                                "NATIVE_SAVE","NATIVE_SAVED","NATIVE_DRAFT_READBACK","NATIVE_DRAFT_CONTENT",
                                "NATIVE_DRAFT_ID","T3_CONTEXT_UNLOAD","OFFLINE","MODEL_FIXTURE","WEBVIEW"}
                            if label!="INSTALLED_T3_SHARED_CONTEXT":
                                t3_allowed.update({"HISTORY_COPY","WB_HISTORY_ARCHIVE","WB_HISTORY_ARCHIVE_FILTER","WB_HISTORY_ARCHIVE_HIDDEN","WB_HISTORY_ARCHIVE_READBACK","WB_HISTORY_AREA","WB_HISTORY_AREA_CREATED","WB_HISTORY_AUTO_LIST","WB_HISTORY_CATALOG","WB_HISTORY_CREATE_CONFIRM","WB_HISTORY_CREATE_READY","WB_HISTORY_CURRENT_PROMPT","WB_HISTORY_CURRENT_READY","WB_HISTORY_CURRENT_SEED","WB_HISTORY_DRAFT_PRESERVED","WB_HISTORY_DRAWER","WB_HISTORY_GROUP","WB_HISTORY_GROUP_READBACK","WB_HISTORY_HOME","WB_HISTORY_OLD_DRAFT_CLEARED","WB_HISTORY_OPEN","WB_HISTORY_ORIGINAL_READBACK","WB_HISTORY_PIN","WB_HISTORY_PIN_FILTER","WB_HISTORY_PIN_FILTER_READBACK","WB_HISTORY_PIN_READBACK","WB_HISTORY_RESTORED","WB_HISTORY_SAVED_SEED","WB_HISTORY_WORKSPACE","WB_T3_AREA","WB_T3_CATALOG","WB_T3_CHAT","WB_T3_CHAT_ENTRY","WB_T3_CHAT_OPEN","WB_T3_CLOSE","WB_T3_CLOSED","WB_T3_CREATED","WB_T3_CREATE_CONFIRM","WB_T3_CREATE_READY","WB_T3_FINAL_CLOSE","WB_T3_FINAL_CLOSED","WB_T3_HIDDEN","WB_T3_HIDE","WB_T3_HOME","WB_T3_OBJECT_ATTACH","WB_T3_OBJECT_CHAT","WB_T3_OBJECT_COPY","WB_T3_OBJECT_PREVIEW","WB_T3_OBJECT_RETURN","WB_T3_OBJECT_SEED","WB_T3_OBJECT_SELECT","WB_T3_OBJECT_UNCHANGED","WB_T3_OPEN","WB_T3_ORIGINAL_READ","WB_T3_PERSISTED","WB_T3_PERSISTED_READ","WB_T3_REOPEN","WB_T3_RETURN","WB_T3_SAME_HOST"})
                            for code in sorted(set(re.findall(rb"INSTALLED_T3_STAGE:([A-Z_0-9]+)",result.stdout))):
                                if code.decode() in t3_allowed:status(label+"_FAILED_STAGE",code.decode())
                            stages=[x.decode() for x in re.findall(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_stage=([A-Z_0-9]+)\r?$",result.stdout) if x.decode() in t3_allowed]
                            if stages:status(label+"_LAST_STAGE",stages[-1])
                        if b"FIELD_MUTATION" in result.stdout:status(label+"_FAILED_STAGE","FIELD_MUTATION")
                        if b"LLAMA_MEMORY_MODE" in result.stdout:status(label+"_FAILED_STAGE","LLAMA_MEMORY_MODE")
                        for code in ("CATALOG_COMPARE","CATALOG_ARM64_MEMORY","LLAMA_COMPARISON_TEXT","LLAMA_PROCESS_RSS","LLAMA_UNLOAD_DRAFT","LLAMA_UNLOAD_OPEN","LLAMA_UNLOAD_CLICK","LLAMA_UNLOAD_ACK","LLAMA_UNLOAD_NATIVE","LLAMA_UNLOAD_CONTINUATION","LLAMA_UNLOAD_MODEL_FILES"):
                            if re.search(rb"\b"+code.encode()+rb"\b",result.stdout):status(label+"_FAILED_STAGE",code)
                        for kind,pattern in (
                            ("ASSERTION",rb"(?:AssertionError|AssertionFailedError|ComparisonFailure)"),
                            ("NULL_REFERENCE",rb"NullPointerException"),
                            ("ILLEGAL_STATE",rb"IllegalStateException"),
                            ("JSON",rb"JSONException"),
                            ("UI_AUTOMATION",rb"UiObjectNotFoundException|StaleObjectException|UiAutomation.*(?:not connected|disconnect)"),
                            ("ACTIVITY_STATE",rb"ActivityScenario.*(?:destroyed|state)|Cannot run onActivity"),
                            ("PROCESS_CRASH",rb"Process crashed|INSTRUMENTATION_FAILED"),
                        ):
                            if re.search(pattern,result.stdout):status(label+"_FAILURE_CLASS",kind)
                        for name,line in sorted(set(re.findall(rb"\bat ru\.iwxa\.agent\.mobile\.(InstalledRouteTest|OriginalT3InstalledTest|NetworkRouteInstalledTest|OriginalTaskProductInstalledTest)(?:\$[A-Za-z0-9_$]+)?\.[A-Za-z0-9_$<>]+\(\1\.java:([1-9][0-9]{0,3})\)",result.stdout)))[:4]:
                            status(label+"_WITNESS_LOCATION",name.decode()+":"+line.decode())
                        diagnose(label,result.stdout)
                    if label in {"INSTALLED_CATALOG","INSTALLED_MODEL_CONTEXT"}:
                        safe_expected={"HOME","LANDSCAPE","PORTRAIT_RETURN","REMOTE_CONNECTION"} if label=="INSTALLED_CATALOG" else {"IME_OPEN","IME_CLOSED"}
                        safe_pass={code.decode() for code in re.findall(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_safe_window_pass=([A-Z_0-9]+)\r?$",result.stdout)} & safe_expected
                        safe_fail={code.decode() for code in re.findall(rb"SAFE_WINDOW:(HOME|LANDSCAPE|PORTRAIT_RETURN|REMOTE_CONNECTION|IME_OPEN|IME_CLOSED):",result.stdout)} & safe_expected
                        for code in sorted(safe_pass):status("SAFE_WINDOW_PASSED_STAGE",code)
                        for code in sorted(safe_fail):status("SAFE_WINDOW_FAILED_STAGE",code)
                        geometry="FAIL" if safe_fail else "PASS" if safe_pass==safe_expected else "PARTIAL" if safe_pass else "NOT_RUN"
                        key="SAFE_WINDOW_NATIVE_GEOMETRY" if label=="INSTALLED_CATALOG" else "SAFE_WINDOW_IME_GEOMETRY"
                        status(key,geometry)
                        if label=="INSTALLED_CATALOG":
                            if b"SAFE_WEB_HEADER" in result.stdout and not passed:status("SAFE_WEB_HEADER","FAIL")
                            status("SAFE_WINDOW_CUTOUT_GEOMETRY",geometry if has_cutout else "NOT_RUN")
                        if passed and geometry!="PASS":passed=False;failures+=1
                    if label=="INSTALLED_MODEL_CONTEXT":
                        history=re.search(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_workspace_history=PASS\r?$",result.stdout) is not None
                        status("WORKSPACE_NATIVE_HISTORY_RETURN","PASS" if history else "NOT_CONFIRMED")
                        if passed and not history:passed=False;failures+=1
                        sent=re.search(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_send_dispatch=PASS\r?$",result.stdout) is not None
                        status("ANDROID_TRUSTED_SEND_DISPATCH","PASS" if sent else "NOT_CONFIRMED")
                        if passed and not sent:passed=False;failures+=1
                        transcript=re.search(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_embedded_transcript=PASS\r?$",result.stdout) is not None
                        status("WORKSPACE_EMBEDDED_TRANSCRIPT_READBACK","PASS" if transcript else "NOT_CONFIRMED")
                        if passed and not transcript:passed=False;failures+=1
                        compact=re.search(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_workspace_compact_controls=PASS\r?$",result.stdout) is not None
                        status("WORKSPACE_COMPACT_CONTROLS_RETAINED","PASS" if compact else "NOT_CONFIRMED")
                        if passed and not compact:passed=False;failures+=1
                    if label=="INSTALLED_T3_SHARED_CONTEXT":
                        retained=re.search(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_workspace_resident=PASS\r?$",result.stdout) is not None
                        status("WORKSPACE_NATIVE_RESIDENT_RETURN","PASS" if retained else "NOT_CONFIRMED")
                        if passed and not retained:passed=False;failures+=1
                    status(label,"PASS" if passed else "FAIL")
                status("MODEL_ROUTE_INSTALLED","PASS" if failures==0 else "FAIL")
                # The persistent route owns the isolated emulator reset, imports real
                # weights through the native picker, migrates both slots and reinstalls.
                status("STAGE_STARTED","NATIVE_REAL_IMG2IMG_AFTER_REINSTALL")
                graphics_ok=False
                try:
                    edit=run([py,"qualification/image_qualification.py","device-edit-persistent",adb,
                              str(mobile/"native/image-source.json"),str(apk),str(testapk)],mobile,timeout=5400)
                    report=edit.stdout.decode("utf-8","replace")
                    expected=("OFFLINE_START","ENGINE_PRESENT","SHARED_MODELS_REDISCOVERED","SHARED_MODELS_VERIFIED",
                              "UI_EDIT_SOURCE_SELECTED","UI_EDIT_BOUND","UI_EDIT_PIXELS_CHANGED","UI_GENERATED",
                              "UI_PREVIEW","STALE_REJECTED","UI_EXPORT_CANCEL","UI_EXPORT","UI_EXPORT_EXPECTED",
                              "UI_CANCEL_REPLACEMENT","UI_CLEAR","MODEL_REMOVED","SHARED_ADAPTER_RETAINED",
                              "SHARED_ADAPTER_REMOVED","UI_EDIT_ORIGINAL_UNCHANGED","OFFLINE_END")
                    observed=tuple(re.findall(r"(?m)^IMAGE_DEVICE_STAGE=([A-Z_]+)\s*$",report))
                    for value in observed:
                        if value in expected:status("IMG2IMG_STAGE",value)
                    required=("IMAGE_DEVICE_FIXTURE_HOST","IMAGE_DEVICE_FIXTURE_READBACK",
                              "IMAGE_DEVICE_LCM_FIXTURE_HOST","IMAGE_DEVICE_LCM_FIXTURE_READBACK",
                              "IMAGE_STORAGE_SEED","IMAGE_STORAGE_MOVE","IMAGE_STORAGE_UNINSTALL",
                              "IMAGE_STORAGE_SURVIVED_UNINSTALL","IMAGE_STORAGE_REINSTALL","IMAGE_STORAGE_DELETE",
                              "IMAGE_EDIT_SOURCE_READBACK","IMAGE_EDIT_SOURCE_UNCHANGED","IMAGE_EDIT_MEDIA_SOURCE_UNCHANGED",
                              "IMAGE_DEVICE_EXPORT_READBACK","IMAGE_DEVICE_CLEANUP","IMAGE_DEVICE_ROUTE")
                    markers=True
                    for key in required:
                        ok=re.findall(r"(?m)^"+key+r"=(PASS)\s*$",report)==["PASS"]
                        status("IMG2IMG_"+key,"PASS" if ok else "NOT_CONFIRMED")
                        markers=markers and ok
                    profile=re.findall(r"(?m)^IMAGE_DEVICE_PROFILE=([A-Z_]+)\s*$",report)==["STANDARD"]
                    operation=re.findall(r"(?m)^IMAGE_DEVICE_OPERATION=([A-Z0-9_]+)\s*$",report)==["IMG2IMG"]
                    progress=re.findall(r"(?m)^IMAGE_DEVICE_PROGRESS=([A-Z_]+)\s*$",report)==["MISSING"]
                    elapsed=re.findall(r"(?m)^IMAGE_DEVICE_GENERATION_MS=([1-9][0-9]{0,6})\s*$",report)
                    timing=len(elapsed)==1 and 1<=int(elapsed[0])<=1300000
                    if timing:status("IMG2IMG_GENERATION_MS",elapsed[0])
                    for code in re.findall(r"(?m)^IMAGE_DEVICE_FAILURE_CLASS=(ENGINE|MEMORY|PICKER|MODEL|LCM|GENERATION|EDIT|PERSISTENT|PREVIEW|STALE|EXPORT|CANCEL|CLEANUP|OFFLINE|WEBVIEW)\s*$",report):
                        status("IMG2IMG_FAILURE_CLASS",code)
                    for code in re.findall(r"(?m)^IMAGE_DEVICE_EDIT_FAILURE=(FIXTURE|FIXTURE_HASH|FIXTURE_BYTES|MEDIA_INSERT|MEDIA_WRITE|MEDIA_PUBLISH|MEDIA_READBACK|MEDIA_CHANGED|MEDIA_CLEANUP|PICKER_PICKER_LOST|PICKER_ROOTS_UNAVAILABLE|PICKER_ROOT_UNAVAILABLE|PICKER_LOCATION_UNCONFIRMED|PICKER_ALBUM_UNAVAILABLE|PICKER_ALBUM_UNCONFIRMED|PICKER_FILE_UNAVAILABLE|PICKER_RETURN|PICKER_RESUMED|SOURCE|STRENGTH|SELECTED|PREPARED|PIXELS)\s*$",report):
                        status("IMG2IMG_EDIT_FAILURE",code)
                    for code in re.findall(r"(?m)^IMAGE_QUALIFICATION_FAILURE=(IMAGE_[A-Z_]{1,60}|TimeoutExpired|OSError)\s*$",report):
                        if code in ("IMAGE_DEVICE_RECEIPT_INVALID","IMAGE_EDIT_FIXTURE_BYTES","IMAGE_EDIT_SOURCE_READBACK","IMAGE_EDIT_SOURCE_CHANGED","IMAGE_EDIT_PROGRESS_UNCONFIRMED","IMAGE_DEVICE_EXPORT_MISMATCH","IMAGE_ADB_OR_DOWNLOAD_FAILED","IMAGE_DEVICE_FIXTURE_HASH","IMAGE_DEVICE_CLEANUP","IMAGE_OFFLINE_NOT_CONFIRMED","IMAGE_MODEL_HASH","IMAGE_MODEL_SIZE","IMAGE_LCM_SIZE","IMAGE_LCM_HASH","IMAGE_LCM_READBACK",
                                    "IMAGE_STORAGE_APK_REQUIRED","IMAGE_STORAGE_COLLISION","IMAGE_STORAGE_RESET",
                                    "IMAGE_STORAGE_SEED","IMAGE_STORAGE_MOVE","IMAGE_STORAGE_SHARED_HASH",
                                    "IMAGE_STORAGE_UNINSTALL","IMAGE_STORAGE_REINSTALL","IMAGE_STORAGE_DELETE","TimeoutExpired","OSError"):
                            status("IMG2IMG_FAILURE_CODE",code)
                    graphics_ok=edit.returncode==0 and observed==expected and markers and profile and operation and progress and timing
                except subprocess.TimeoutExpired:
                    status("IMG2IMG_FAILURE_CODE","TIMEOUT")
                status("NATIVE_REAL_IMG2IMG_AFTER_REINSTALL","PASS" if graphics_ok else "FAIL")
                # The image driver restores network settings on exit. Keep the
                # persistent language model witness offline as before.
                for args in (("cmd","connectivity","airplane-mode","enable"),("svc","wifi","disable"),("svc","data","disable")):
                    stage("MODEL_ROUTE_OFFLINE",[adb,"shell",*args],timeout=30)
                # Independently exercise persistent storage even when a non-storage route fails.
                # The aggregate gate below still rejects any earlier route failure.
                # Reinstall a real APK on the disposable emulator. No user device.
                check(run([adb,"shell","getprop","ro.kernel.qemu"],timeout=30).stdout.strip()==b"1" and
                      run([adb,"emu","avd","name"],timeout=30).stdout.splitlines()[0].strip()==b"iwxa_mobile_ci","SHARED_STORAGE_DISPOSABLE_EMULATOR")
                stage("SHARED_STORAGE_RESET",[adb,"shell","pm","clear","ru.iwxa.agent.mobile"],timeout=60)
                def grant_storage():
                    stage("SHARED_STORAGE_PERMISSION",[adb,"shell","appops","set","--uid","ru.iwxa.agent.mobile","MANAGE_EXTERNAL_STORAGE","allow"],timeout=30)
                def shared_witness(phase):
                    label="SHARED_STORAGE_"+phase.upper()
                    status("STAGE_STARTED",label)
                    result=run([adb,"shell","am","instrument","-w","-r","-e","class",
                                "ru.iwxa.agent.mobile.InstalledRouteTest#installedSharedModelStorage",
                                "-e","iwxaSharedStoragePhase",phase,
                                "ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner"],timeout=600)
                    passed=result.returncode==0 and re.search(rb"(?m)^OK \(1 test\)\s*$",result.stdout) is not None
                    # Emit only bounded stage identifiers and known witness receipts.
                    stages=re.findall(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_route_stage=(SHARED_STORAGE_[A-Z_0-9]{1,64})\r?$",result.stdout)
                    if stages:status(label+"_LAST_STAGE",stages[-1].decode("ascii"))
                    receipts=set(re.findall(rb"(?m)^INSTRUMENTATION_STATUS: iwxa_shared_storage_pass=(DISCOVERY|NATIVE|MOVE_UI|MOVE_VERIFIED|REINSTALL_GENERATE_DELETE_VERIFIED)\r?$",result.stdout))
                    for receipt in sorted(receipts):status(label+"_PASSED_STAGE",receipt.decode("ascii"))
                    expected={b"DISCOVERY",b"NATIVE",b"MOVE_UI",b"MOVE_VERIFIED"} if phase=="seed" else {b"DISCOVERY",b"NATIVE",b"REINSTALL_GENERATE_DELETE_VERIFIED"}
                    passed=passed and expected<=receipts
                    if not passed:
                        for code in sorted(set(re.findall(rb"\bINSTALLED_ROUTE_TIMEOUT:(SHARED_STORAGE_[A-Z_0-9]{1,64})\b",result.stdout)))[:4]:
                            status(label+"_TIMEOUT_STAGE",code.decode("ascii"))
                        for line in sorted(set(re.findall(rb"\bat ru\.iwxa\.agent\.mobile\.InstalledRouteTest\.[A-Za-z0-9_$<>]+\(InstalledRouteTest\.java:([1-9][0-9]{0,3})\)",result.stdout)))[:6]:
                            status(label+"_WITNESS_LINE",line.decode("ascii"))
                        for code in sorted(set(re.findall(rb"\bSHARED_STORAGE_[A-Z_0-9]+\b",result.stdout)))[:12]:
                            status(label+"_CODE",code.decode("ascii"))
                        diagnose(label,result.stdout)
                    status(label,"PASS" if passed else "FAIL")
                    check(passed,label)
                grant_storage()
                shared_witness("seed")
                stage("SHARED_STORAGE_UNINSTALL_TEST",[adb,"uninstall","ru.iwxa.agent.mobile.test"],timeout=60)
                stage("SHARED_STORAGE_UNINSTALL_APP",[adb,"uninstall","ru.iwxa.agent.mobile"],timeout=60)
                stage("SHARED_STORAGE_REINSTALL_APP",[adb,"install",str(apk)],timeout=180)
                stage("SHARED_STORAGE_REINSTALL_TEST",[adb,"install",str(testapk)],timeout=180)
                grant_storage()
                shared_witness("reinstall")
                status("SHARED_STORAGE_REINSTALL_QUALIFICATION","PASS")
                if catalog_keys:
                    try:
                        ok=run_catalog(adb,apk,mobile,root,env,catalog_keys,status)
                    except (RuntimeError,OSError,ValueError,KeyError,subprocess.TimeoutExpired):
                        status("CATALOG_CPU_QUALIFICATION","BLOCKED")
                        return 1
                    status("CATALOG_CPU_QUALIFICATION","PASS" if ok else "FAIL")
                    check(ok,"CATALOG_CPU_QUALIFICATION")
                check(failures==0,"MODEL_ROUTE_INSTALLED")
                check(graphics_ok,"NATIVE_REAL_IMG2IMG_AFTER_REINSTALL")

            status("MODEL_ROUTE_APK","PASS")
            status("ANDROID_HYBRID_REAL_WEIGHTS","NOT_RUN")
            status("OTHER_INSTALLED_PRODUCT_ROUTES","NOT_RUN")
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
