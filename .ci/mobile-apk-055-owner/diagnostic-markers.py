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
tasks = {"compileDebugJavaWithJavac": "javac", "compileDebugKotlin": "kotlin", "mergeDebugNativeLibs": "merge-libs",
    "processDebugResources": "resources", "testDebugUnitTest": "unit-tests", "packageDebug": "packaging",
    "checkDebugAarMetadata": "aar-metadata", "checkDebugDuplicateClasses": "duplicates"}
for token in set(re.findall(r"(?:Execution failed for task ':app:|> Task :app:)([A-Za-z0-9]+)", contents)):
    if token in tasks and (f":app:{token}'" in contents or f":app:{token} FAILED" in contents):
        print("ANDROID_FAILURE_TASK=" + tasks[token])
for fn, line in list(dict.fromkeys(re.findall(r'File "[^"\r\n]*/mobile/(?:qualification|scripts)/([A-Za-z0-9_-]{1,80}\.py)", line (\d{1,6})', contents)))[:15]:
    label = next((v for k, v in stages.items() if k.endswith("/" + fn)), None)
    if label:
        print(f"ANDROID_FAILURE_LINE={label}:{line}")
