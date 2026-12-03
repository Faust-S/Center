"""One disposable private checkout. Public output is restricted to status and fixed counters."""
import base64
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile

from admit import admit


def status(key, value):
    print(key + "=" + str(value), flush=True)


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    pin = admit(os.environ)
    if not token:
        status("PRIVATE_READ", "TOKEN_UNAVAILABLE")
        return 1
    with tempfile.TemporaryDirectory(prefix="iwxa-mobile-vulkan-", dir=os.environ["RUNNER_TEMP"]) as temp:
        root = pathlib.Path(temp)
        source = root / "source"
        source.mkdir()
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1",
                   GRADLE_USER_HOME=str(root / "gradle"), npm_config_cache=str(root / "npm-cache"),
                   CMAKE_BUILD_PARALLEL_LEVEL="2")
        env.pop("IWXA_TEMP_READ_TOKEN", None)

        def run(args, cwd=source, custom=None, timeout=120, label="process"):
            log = root / (label + ".log")
            with log.open("wb") as out:
                process = subprocess.Popen(args, cwd=cwd, env=custom if custom is not None else env,
                                           stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    code = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                    return None, log
            return code, log

        def stage(label, args, timeout, required=()):
            code, log = run(args, source / "mobile", timeout=timeout, label=label)
            if code is None:
                status(label, "TIMEOUT")
                return False
            # Do not copy raw logs or compiler diagnostics to the public job.
            seen = set()
            for line in log.open("r", encoding="utf-8", errors="replace"):
                line = line.strip()
                for marker in required:
                    if re.fullmatch(marker, line):
                        seen.add(marker)
                if re.fullmatch(r"# (tests|pass|fail) [0-9]+", line):
                    status(label + "_" + line.split()[1].upper(), line.split()[2])
                if re.fullmatch(r"(?:LLAMA_AAR_BUILT|LLAMA_ADAPTER_APPLIED)=[0-9a-f]{64}", line):
                    print(line, flush=True)
                if line in ("LLAMA_EXECUTION_WITNESS_ASSEMBLED", "CMAKE_VULKAN_INPUT_MATRIX=41/41",
                            "ROLLBACK_FAULT_MATRIX=12/12", "CONTEXT_ALLOCATION_MATRIX=10/10",
                            "MEMORY_MODE_MATRIX=8/8", "EXECUTION_SELECTION_MATRIX=18/18",
                            "EXECUTION_OBSERVATION_MATRIX=28/28"):
                    print(line, flush=True)
                # Fixed diagnostic identifiers only.
                for code in ("NDK_LOADER", "GLSLC", "VULKAN_HEADERS", "SPIRV_HEADERS"):
                    if "IWXA_VULKAN_INPUT_MISSING:" + code in line:
                        seen.add("failure:VULKAN_" + code + "_MISSING")
                for name, pattern in (
                    ("CMAKE_FIND_VULKAN", r"Could NOT find Vulkan"),
                    ("CMAKE_FIND_SPIRV_HEADERS", r"Could not find a package configuration file provided by .SPIRV-Headers"),
                    ("NATIVE_COMPILATION", r"fatal error:|(?:^|:\s)error:"),
                    ("NATIVE_LINK", r"ld\.lld: error:|undefined reference|undefined symbol"),
                    ("KOTLIN_COMPILATION", r"^e: .*|Compilation error\. See log"),
                    ("GRADLE_DEPENDENCY", r"Could not resolve all (?:files|dependencies)|Could not resolve "),
                    ("GRADLE_JVM", r"Unsupported class file major version|UnsupportedClassVersionError"),
                    ("RESOURCE_EXHAUSTED", r"No space left on device|Killed signal terminated program|out of memory"),
                ):
                    if re.search(pattern, line, re.IGNORECASE):
                        seen.add("failure:" + name)
                for fixed in ("VULKAN_SDK_PATH_REQUIRED", "VULKAN_SDK_INPUT_MISSING",
                              "IWXA_VULKAN_ANDROID_TARGET_REQUIRED", "IWXA_VULKAN_INPUT_MISSING",
                              "LLAMA_AAR_EXECUTION_PROFILE_MISMATCH", "LLAMA_ADAPTER_BASE_MISMATCH",
                              "LLAMA_ADAPTER_ANCHOR_MISMATCH", "LLAMA_PREPARE_FAILED", "QA_MODEL_HASH_MISMATCH"):
                    if fixed in line:
                        seen.add("failure:" + fixed)
            for failure in sorted(x[8:] for x in seen if x.startswith("failure:")):
                status(label + "_DIAGNOSTIC", failure)
            ok = code == 0 and all(m in seen for m in required)
            status(label, "PASS" if ok else "FAIL")
            return ok

        code, _ = run(["git", "init", "-q"], label="init")
        if code != 0:
            status("PRIVATE_READ", "INIT_FAIL")
            return 1
        auth = dict(env, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                    GIT_CONFIG_VALUE_0="AUTHORIZATION: basic " + base64.b64encode(("x-access-token:" + token).encode()).decode())
        code, _ = run(["git", "fetch", "--no-tags", "--depth", "1",
                       "https://github.com/Faust-S/iwxa-personal-agent.git", pin["candidate"]],
                      custom=auth, timeout=180, label="fetch")
        del auth, token
        if code != 0 or run(["git", "checkout", "--detach", "-q", pin["candidate"]], label="checkout")[0] != 0:
            status("PRIVATE_READ", "FETCH_FAIL")
            return 1
        def rev(name):
            code, log = run(["git", "rev-parse", name], label="revision")
            return log.read_text().strip() if code == 0 else ""
        if rev("HEAD") != pin["candidate"] or rev("HEAD^{tree}") != pin["tree"]:
            status("PRIVATE_READ", "PIN_MISMATCH")
            return 1
        status("PRIVATE_READ", "PASS")
        status("SOURCE_PIN", pin["candidate"])
        status("SOURCE_TREE", pin["tree"])
        checks = [
            ("MODEL_NATIVE_SOURCE", ["node", "--test", "qualification/llama-adapter.test.mjs",
                                     "qualification/native-wiring.test.mjs", "qualification/model-catalog-view.test.mjs",
                                     "qualification/model-state.test.mjs"], 180, ()),
            ("VULKAN_CMAKE_MATRIX", ["python3", "qualification/test_llama_vulkan_cmake.py"], 180,
             (r"CMAKE_VULKAN_INPUT_MATRIX=41/41",)),
            ("NATIVE_LOAD_ROLLBACK", ["node", "qualification/run-llama-load-rollback.mjs"], 180,
             (r"ROLLBACK_FAULT_MATRIX=12/12", r"CONTEXT_ALLOCATION_MATRIX=10/10", r"MEMORY_MODE_MATRIX=8/8", r"EXECUTION_SELECTION_MATRIX=18/18")),
            ("NATIVE_EXECUTION_OBSERVATION", ["node", "qualification/run-llama-execution-observation.mjs"], 180,
             (r"EXECUTION_OBSERVATION_MATRIX=28/28",)),
            ("VULKAN_ANDROID_ASSEMBLY", ["node", "scripts/prepare-llama.mjs", "--fetch",
                                         "--vulkan-experiment", "--assemble-execution-witness"], 6600,
             (r"LLAMA_AAR_BUILT=[0-9a-f]{64}", r"LLAMA_EXECUTION_WITNESS_ASSEMBLED")),
        ]
        for label, command, timeout, required in checks:
            if not stage(label, command, timeout, required):
                return 1
        status("PHYSICAL_EXECUTION", "NOT_RUN")
        status("RELEASE_QUALIFICATION", "NOT_RUN")
    status("PRIVATE_TEMPORARY_CHECKOUT", "REMOVED")
    status("ANDROID_VULKAN_BUILD", "PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        status("QUALIFICATION_EXCEPTION", "FAIL")
        sys.exit(1)
