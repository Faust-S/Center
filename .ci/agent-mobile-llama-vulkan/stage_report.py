"""Project a qualification subprocess result into bounded public status lines."""
import re

MATRIX_LINES = frozenset((
    "CATALOG_WITNESS_APK_VERIFIED", "LLAMA_EXECUTION_WITNESS_ASSEMBLED", "CMAKE_VULKAN_INPUT_MATRIX=41/41",
    "ROLLBACK_FAULT_MATRIX=12/12", "CONTEXT_ALLOCATION_MATRIX=10/10",
    "MEMORY_MODE_MATRIX=8/8", "EXECUTION_SELECTION_MATRIX=18/18",
    "EXECUTION_OBSERVATION_MATRIX=28/28", "HEXAGON_DRIVER_ABI_MATRIX=21/21",
    "WITNESS_HEXAGON_MANIFEST_VERIFIED", "WITNESS_BUNDLE_SAVED",
))
VULKAN_INPUTS = ("NDK_LOADER", "GLSLC", "VULKAN_HEADERS", "SPIRV_HEADERS")
DIAGNOSTICS = (
    ("CMAKE_FIND_VULKAN", r"Could NOT find Vulkan"),
    ("CMAKE_FIND_SPIRV_HEADERS", r"Could not find a package configuration file provided by .SPIRV-Headers"),
    ("NATIVE_COMPILATION", r"fatal error:|(?:^|:\s)error:"),
    ("NATIVE_LINK", r"ld\.lld: error:|undefined reference|undefined symbol"),
    ("KOTLIN_COMPILATION", r"^e: .*|Compilation error\. See log"),
    ("GRADLE_DEPENDENCY", r"Could not resolve all (?:files|dependencies)|Could not resolve "),
    ("GRADLE_JVM", r"Unsupported class file major version|UnsupportedClassVersionError"),
    ("RESOURCE_EXHAUSTED", r"No space left on device|Killed signal terminated program|out of memory"),
)
FIXED_ERRORS = (
    "VULKAN_SDK_PATH_REQUIRED", "VULKAN_SDK_INPUT_MISSING",
    "IWXA_VULKAN_ANDROID_TARGET_REQUIRED", "IWXA_VULKAN_INPUT_MISSING",
    "LLAMA_AAR_EXECUTION_PROFILE_MISMATCH", "LLAMA_ADAPTER_BASE_MISMATCH",
    "LLAMA_ADAPTER_ANCHOR_MISMATCH", "LLAMA_PREPARE_FAILED", "QA_MODEL_HASH_MISMATCH",
    "CATALOG_WITNESS_PINS", "CATALOG_WITNESS_APK_REQUIRED", "CATALOG_WITNESS_APK_IDENTITY", "CATALOG_WITNESS_APK_CONTENT",
    "HEXAGON_ACCESS_MANIFEST", "WITNESS_INPUTS_CHANGED", "WITNESS_APK_CHANGED", "WITNESS_BUNDLE_RECEIPT",
)


def assess_stage(label, exit_code, lines, required=(), *, emit=print):
    def status(key, value):
        emit(key + "=" + str(value))

    if exit_code is None:
        status(label, "TIMEOUT")
        return False
    status(label + "_EXIT", exit_code)
    observed = set()
    failures = set()
    for raw in lines:
        line = raw.strip()
        for marker in required:
            if re.fullmatch(marker, line):
                observed.add(marker)
        counts = re.fullmatch(r"# (tests|pass|fail) ([0-9]+)", line)
        if counts:
            status(label + "_" + counts.group(1).upper(), counts.group(2))
        if (re.fullmatch(r"(?:LLAMA_AAR_BUILT|LLAMA_ADAPTER_APPLIED|WITNESS_APK_SHA256|WITNESS_INPUTS_SHA256)=[0-9a-f]{64}", line)
                or line in MATRIX_LINES):
            emit(line)
        for component in VULKAN_INPUTS:
            if "IWXA_VULKAN_INPUT_MISSING:" + component in line:
                failures.add("VULKAN_" + component + "_MISSING")
        for name, pattern in DIAGNOSTICS:
            if re.search(pattern, line, re.IGNORECASE):
                failures.add(name)
        for fixed in FIXED_ERRORS:
            if fixed in line:
                failures.add(fixed)
    for failure in sorted(failures):
        status(label + "_DIAGNOSTIC", failure)
    missing = len(set(required) - observed)
    if missing:
        status(label + "_REQUIRED_MISSING", missing)
    ok = exit_code == 0 and missing == 0
    status(label, "PASS" if ok else "FAIL")
    return ok
