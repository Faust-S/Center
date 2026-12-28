"""Print only fixed, non-sensitive build diagnostic labels, never log excerpts."""
from pathlib import Path
import re
import sys

contents = Path(sys.argv[1]).read_text(errors="replace")[-8_000_000:]
milestones = {
    "IMAGE_PACKAGING_TESTS=PASS": "image-fixtures",
    "ANDROID_GRADLE_WRAPPER_STARTED": "gradle-wrapper-start",
    "ANDROID_GRADLE_WRAPPER_PASS": "gradle-wrapper-pass",
    "ANDROID_GRADLE_CONFIGURATION_STARTED": "gradle-config-start",
    "ANDROID_GRADLE_CONFIGURATION_PASS": "gradle-config-pass",
    "ANDROID_GRADLE_ASSEMBLY_STARTED": "gradle-assemble-start",
    "DEBUG_APK_BUILT": "gradle-assemble-pass",
    "NATIVE_IMAGE_RUNTIME_ASSEMBLED": "image-package-pass",
    "INSTALLED_INSTRUMENTATION_PASS": "connected-instrumentation-pass",
}
for token, label in milestones.items():
    if token in contents:
        print("ANDROID_CHECKPOINT=" + label)
signatures = {
    "java-resource-conflict": r"files found with path|MergeJavaResWorkAction|DuplicateRelativeFileException",
    "gradle-assembly-error": r"Execution failed for task|BUILD FAILED",
    "python-packages": r"Chaquopy:|pip install failed",
    "gradle-jvm": r"Java heap space|GC overhead limit|Metaspace|exit value 137",
    "storage-full": r"No space left on device|not enough space",
    "worker-memory": r"OutOfMemoryError|daemon disappeared|not enough memory to start",
    "gradle-dependency": r"Could not resolve all|Could not resolve [^\r\n]+|Could not find [^\r\n]+\.[a-z]+",
    "gradle-configuration": r"failed to apply plugin|A problem occurred configuring",
    "network": r"Could not (?:GET|HEAD)|Read timed out|Connect timed out|SSLHandshake|HTTPError|ECONNRESET|status code (?:403|404|429|5\d\d)",
    "sdk-or-ndk": r"NDK not configured|NDK at .* did not have|SDK location not found|Failed to install the following Android SDK",
    "native-cmake": r"CMake Error|ninja: build stopped",
    "native-compiler": r"clang\+\+: error:|ld\.lld: error:|fatal error:",
    "android-kotlin": r"(?m)^e: (?:file:|[A-Za-z]:)",
    "android-java": r"\.java:\d+: error:|Compilation failed; see",
    "android-resources": r"AAPT2|Android resource linking failed|Manifest merger failed",
    "gradle-test": r"There were failing tests|(?m:^\S+ > .* FAILED\s*$)",
    "instrumentation": r"INSTRUMENTATION_(?:FAILED|PHASE_INVALID)|INSTALL_FAILED",
    "input-digest": r"sha256sum: WARNING|[A-Z0-9_]+_(?:SHA256|CHECKSUM|DIGEST)_(?:INVALID|MISMATCH)",
    "python-assertion": r"(?m)^AssertionError\b",
}
for label, expression in signatures.items():
    if re.search(expression, contents, re.IGNORECASE):
        print("ANDROID_FAILURE_KIND=" + label)
stages = {
    "qualification/run-image-process.mjs": "image-process",
    "qualification/test_image_qualification.py": "image-qualification",
    "scripts/prepare-android.mjs": "prepare-android",
    "scripts/prepare-original-python-qa.py": "python-runtime",
    "scripts/prepare-llama.mjs": "llama",
    "scripts/prepare-speech.mjs": "speech",
    "scripts/prepare-qa-model.mjs": "text-fixture",
    "scripts/prepare-qa-vision.mjs": "vision-fixtures",
    "scripts/prepare-qa-speech.mjs": "speech-fixtures",
    "scripts/prepare-qa-tts.mjs": "tts-fixtures",
    "scripts/prepare-image.mjs": "image-runtime",
    "qualification/image_qualification.py": "image-package-qualification",
    ":app:assembleDebug": "assemble",
    ":app:connectedDebugAndroidTest": "connected",
    "help": "gradle-help",
    "--version": "gradle-version",
    "--test": "js-tests",
}
for token in set(re.findall(r"RELEASE_STAGE_FAILED: ([A-Za-z0-9_./:-]+)", contents)):
    if token in stages:
        print("ANDROID_FAILURE_STAGE=" + stages[token])
tasks = {"mergeDebugJavaResource":"java-resources","mergeDebugAndroidTestJavaResource":"test-resources","compileDebugAndroidTestJavaWithJavac":"test-javac","compileDebugUnitTestJavaWithJavac":"unit-javac","compileDebugJavaWithJavac": "javac", "compileDebugKotlin": "kotlin", "mergeDebugNativeLibs": "merge-libs",
    "processDebugResources": "resources", "testDebugUnitTest": "unit-tests", "packageDebug": "packaging",
    "checkDebugAarMetadata": "aar-metadata", "checkDebugDuplicateClasses": "duplicates"}
for token in set(re.findall(r"(?:Execution failed for task ':app:|> Task :app:)([A-Za-z0-9]+)", contents)):
    if token in tasks and (f":app:{token}'" in contents or f":app:{token} FAILED" in contents):
        print("ANDROID_FAILURE_TASK=" + tasks[token])
for fn, line in list(dict.fromkeys(re.findall(r'File "[^"\r\n]*/mobile/(?:qualification|scripts)/([A-Za-z0-9_-]{1,80}\.py)", line (\d{1,6})', contents)))[:15]:
    label = next((v for k, v in stages.items() if k.endswith("/" + fn)), None)
    if label:
        print(f"ANDROID_FAILURE_LINE={label}:{line}")

# Use exact exception codes from the qualification tools; never log the raw exception stack.
safe_error = set("""
ANDROID_PREPARE_FAILED ANDROID_CONFIGURATION_REQUIRED ANDROID_PREPARE_MODE_INVALID
LLAMA_AAR_REQUIRED LLAMA_AAR_PIN_MISMATCH LLAMA_SOURCE_PIN_MISMATCH
SPEECH_AAR_REQUIRED SPEECH_AAR_PIN_INVALID SPEECH_AAR_HASH_MISMATCH SPEECH_LICENSE_PIN_MISMATCH
QA_MODEL_REQUIRED QA_MODEL_HASH_MISMATCH GRADLE_ARGUMENT_INVALID CATALOG_SEPARATE_CENTER_REQUIRED ASSEMBLED_DEVICE_INPUTS_REQUIRED
QA_VISION_DEVICE_REQUIRED QA_VISION_PIN_INVALID QA_VISION_FIXTURE_REQUIRED QA_VISION_HASH_MISMATCH
QA_SPEECH_DEVICE_REQUIRED QA_SPEECH_PIN_INVALID QA_SPEECH_FIXTURE_REQUIRED QA_SPEECH_FIXTURE_IDENTITY
QA_SPEECH_MEDIA_FFMPEG_MISSING QA_SPEECH_MEDIA_FFPROBE_MISSING QA_SPEECH_MEDIA_ENCODE_TIMEOUT
QA_SPEECH_MEDIA_ENCODE QA_SPEECH_MEDIA_SOURCE QA_SPEECH_MEDIA_FORMAT QA_SPEECH_MEDIA_PROBE
QA_TTS_DEVICE_REQUIRED QA_TTS_PIN_INVALID QA_TTS_FIXTURE_REQUIRED
QA_IMAGE_DEVICE_REQUIRED IMAGE_BUNDLE_FILE_MISSING IMAGE_BUNDLE_FILE_EMPTY IMAGE_BUNDLE_RECEIPT_REQUIRED
IMAGE_BUNDLE_PIN_MISMATCH IMAGE_PACKAGE_COPY_MISMATCH IMAGE_ELF_INVALID
ENOENT EACCES ENOSPC EROFS EMFILE
""".split())
for code in list(dict.fromkeys(re.findall(r"(?m)^(?:Error|[A-Za-z]+Error): ([A-Z][A-Z0-9_]{3,80})(?:[: ,]|\r?$)", contents)))[-12:]:
    if code in safe_error:
        print("ANDROID_ERROR_CODE=" + code)
last_names = {"prepare-android.mjs": "android-preparation", "qa-speech-media.mjs": "speech-media",
             "image-bundle.mjs": "image-bundle", "prepare-qa-speech.mjs": "speech-fixture",
             "prepare-qa-tts.mjs": "tts-fixture", "prepare-qa-vision.mjs": "vision-fixture", "prepare-llama.mjs": "llama"}
js_stack = re.findall(r"(?m)^\s*(?:at [^\r\n]*?)?file:///[^\r\n]*?/mobile/scripts/([A-Za-z0-9_.-]+\.mjs):(\d{1,6}):\d{1,6}", contents)
for name,line in list(dict.fromkeys(js_stack))[-20:]:
    if name in last_names:
        print("ANDROID_JS_REF=" + last_names[name] + ":" + line)

# Connected Android tests also produce JUnit results. Keep message text,
# device identifiers, logs and source private; print only known test ordinals,
# error buckets and a line number from that same allowlisted source.
if len(sys.argv) == 4 and sys.argv[3] == "installed-main-suite":
    import xml.etree.ElementTree as ET
    methods = {
        "InstalledRouteTest": (
            "installedMobileUsability", "installedFilesUsability",
            "installedHistoryBackUsability", "installedNavigationAndNativeStatus",
            "embeddedBrowserOpensAndCloses", "installedSharedModelStorage",
            "installedCatalogTextModel", "originalLlamaGeneratesFromInstalledApp",
        ),
        "NetworkRouteInstalledTest": (
            "localAppDirectListUsesOnlyLoopbackAndRejectsRedirect",
            "nativeJsonVisualEnvelopeFitsOriginalAgentLimit",
            "nativeHttpConnectNoFallback", "nativeHttpProxyAuthTunnelOnly",
            "nativeSocksConnectNoFallback", "installedProfileBrowserUsesProxy",
            "installedEmbeddedProfileBrowserUsesProxy", "installedWorkbenchBrowserKeepsChat",
            "nativeProfileCookieIsolation",
        ),
        "OriginalPythonCoreInstalledTest": ("originalOwners",),
    }
    outcomes = {}
    def info(cls, name, raw):
        bare = cls.split(".")[-1]
        if bare not in methods or name not in methods[bare]:
            return
        key = (list(methods).index(bare) + 1, methods[bare].index(name) + 1)
        buckets = (
            ("not-installed", r"INSTALL_FAILED|Unable to find instrumentation"),
            ("environment", r"No connected devices|No emulators|Process crashed|Unable to instantiate instrumentation|DeadObjectException"),
            ("timeout", r"TimeoutException|timed out|TimeoutError|condition.*not met"),
            ("assertion", r"AssertionError|AssertionFailedError|expected:"),
            ("security", r"SecurityException|Permission Denial"),
            ("runtime", r"IllegalStateException|NullPointerException|IllegalArgumentException|UnsatisfiedLinkError"),
        )
        kind = next((k for k,p in buckets if re.search(p,raw,re.I)), "other")
        line = re.search(r"\b" + re.escape(bare) + r"\.java:(\d{1,5})\b", raw)
        stage = re.search(r"INSTALLED_ROUTE_TIMEOUT:((?:UX|LLAMA|HOME|WORKBENCH|CATALOG)_[A-Z0-9_]{1,48})\b", raw)
        outcomes[key] = (kind, line.group(1) if line else "", stage.group(1) if stage else "")
    xml = Path(sys.argv[2])
    files = sorted(p for p in xml.rglob("*.xml") if p.is_file() and p.stat().st_size < 4_000_000)[:24] if xml.is_dir() else []
    for file in files:
        try:
            root = ET.parse(file).getroot()
        except (OSError, ET.ParseError):
            continue
        for case in root.iter("testcase"):
            for result in case:
                if result.tag in ("failure","error"):
                    info(case.get("classname",""), case.get("name",""), result.get("type","")+" "+result.get("message","")+" "+(result.text or ""))
    if not outcomes:
        for cls, name in re.findall(r"(?m)([A-Za-z][A-Za-z0-9_.]+)\s+>\s+([A-Za-z][A-Za-z0-9_]+)(?:\[[^\r\n]*\])?\s+FAILED", contents):
            info(cls,name,"")
    for (suite,test), (kind,line,stage) in sorted(outcomes.items())[:18]:
        print(f"ANDROID_INSTALLED_FAILURE={suite}:{test}:{kind}" + (f":{line}" if line else ""))
        if stage:
            print(f"ANDROID_INSTALLED_STEP={suite}:{test}:{stage}")
    print("ANDROID_INSTALLED_RESULT_XML=" + ("PRESENT" if files else "MISSING"))
    print("ANDROID_INSTALLED_FAILURE_IDS=" + str(len(outcomes)))
    status = {
        "device-unavailable": r"No connected devices|No emulators found|device.*offline",
        "instrumentation-crashed": r"INSTRUMENTATION_FAILED|Process crashed|Instrumentation run failed",
        "no-tests": r"No tests found|Tests on .* failed: There was .*test",
        "connected-test-task": r"connectedDebugAndroidTest",
    }
    for key, pattern in status.items():
        if re.search(pattern,contents,re.I):
            print("ANDROID_INSTALLED_STATUS="+key)
