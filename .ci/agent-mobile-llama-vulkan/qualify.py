"""One disposable private checkout. Public output is restricted to status and fixed counters."""
import base64
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile

from admit import admit
from stage_report import assess_stage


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
            exit_code, log = run(args, source / "mobile", timeout=timeout, label=label)
            with log.open("r", encoding="utf-8", errors="replace") as lines:
                return assess_stage(label, exit_code, lines, required, emit=lambda line: print(line, flush=True))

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
                                     "qualification/model-state.test.mjs"], 180,
             (r"# tests 135", r"# pass 135", r"# fail 0")),
            ("CATALOG_WITNESS_SOURCE", ["node", "--test", "qualification/llama-catalog-witness.test.mjs"], 180,
             (r"# tests 9", r"# pass 9", r"# fail 0")),
            ("WITNESS_BUNDLE_SOURCE", ["node", "--test", "qualification/llama-witness-bundle.test.mjs"], 180,
             (r"# tests 7", r"# pass 7", r"# fail 0")),
            ("WITNESS_DEVICE_SOURCE", ["node", "--test", "qualification/llama-witness-device.test.mjs"], 180,
             (r"# tests 6", r"# pass 6", r"# fail 0")),
            ("HEXAGON_DRIVER_ABI", ["python3", "qualification/test_hexagon_access.py"], 180,
             (r"HEXAGON_DRIVER_ABI_MATRIX=21/21",)),
            ("VULKAN_CMAKE_MATRIX", ["python3", "qualification/test_llama_vulkan_cmake.py"], 180,
             (r"CMAKE_VULKAN_INPUT_MATRIX=41/41",)),
            ("NATIVE_LOAD_ROLLBACK", ["node", "qualification/run-llama-load-rollback.mjs"], 180,
             (r"ROLLBACK_FAULT_MATRIX=12/12", r"CONTEXT_ALLOCATION_MATRIX=10/10", r"MEMORY_MODE_MATRIX=8/8", r"EXECUTION_SELECTION_MATRIX=18/18")),
            ("NATIVE_EXECUTION_OBSERVATION", ["node", "qualification/run-llama-execution-observation.mjs"], 180,
             (r"EXECUTION_OBSERVATION_MATRIX=28/28",)),
            ("VULKAN_ANDROID_ASSEMBLY", ["node", "scripts/prepare-llama.mjs", "--fetch",
                                         "--vulkan-experiment", "--assemble-execution-witness"], 6600,
             (r"LLAMA_AAR_BUILT=[0-9a-f]{64}", r"CATALOG_WITNESS_APK_VERIFIED", r"WITNESS_HEXAGON_MANIFEST_VERIFIED", r"WITNESS_BUNDLE_SAVED", r"WITNESS_APK_SHA256=[0-9a-f]{64}", r"WITNESS_INPUTS_SHA256=[0-9a-f]{64}", r"LLAMA_EXECUTION_WITNESS_ASSEMBLED")),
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
