"""Prepare only public Android build dependencies, with bounded diagnostics."""
import os
import pathlib
import re
import shutil
import subprocess
import sys

PACKAGES = ("platforms;android-36", "build-tools;36.0.0", "ndk;29.0.13113456", "cmake;3.31.6")


def status(key, value):
    print(f"{key}={value}", flush=True)


def executable(path):
    return path.is_file() and os.access(path, os.X_OK)


def properties(path):
    try:
        return dict(line.strip().split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()
                    if "=" in line and not line.lstrip().startswith("#"))
    except OSError:
        return {}


def package_problem(root, package):
    kind, version = package.split(";", 1)
    path = root / kind / version
    if not path.is_dir():
        return "DIRECTORY_MISSING"
    props = {k.strip(): v.strip() for k, v in properties(path / "source.properties").items()}
    if not props:
        return "METADATA_MISSING"
    if kind == "platforms":
        if props.get("AndroidVersion.ApiLevel") != "36":
            return "REVISION_MISMATCH"
        return None if (path / "android.jar").is_file() else "INPUT_MISSING"
    revision = props.get("Pkg.Revision")
    # Google publishes this exact package as r29-beta1. The SDK package ID
    # uses the base revision, but source.properties has a preview suffix.
    # Accept the documented alias only, not arbitrary preview revisions.
    if kind == "ndk" and version == "29.0.13113456":
        if revision == version + "-beta1":
            if props.get("Pkg.BaseRevision") != version or props.get("Pkg.ReleaseName") != "r29-beta1":
                return "REVISION_MISMATCH"
        elif revision != version or props.get("Pkg.BaseRevision", version) != version or props.get("Pkg.ReleaseName", "r29-beta1") != "r29-beta1":
            return "REVISION_MISMATCH"
    elif revision != version:
        return "REVISION_MISMATCH"
    program = {"build-tools": "aapt2", "ndk": "toolchains/llvm/prebuilt/linux-x86_64/bin/clang", "cmake": "bin/cmake"}[kind]
    return None if executable(path / program) else "INPUT_MISSING"


def missing_packages(root):
    return [package for package in PACKAGES if package_problem(root, package)]


def report_packages(root, phase):
    for package in PACKAGES:
        key = package.split(";", 1)[0].upper().replace("-", "_")
        status("ANDROID_" + phase + "_" + key, package_problem(root, package) or "PASS")


def sdkmanager(root, env):
    tools = root / "cmdline-tools"
    def version(path):
        return tuple(int(x) for x in re.findall(r"\d+", path.name))
    candidates = [tools / "latest" / "bin/sdkmanager"]
    candidates.extend(p / "bin/sdkmanager" for p in sorted(tools.glob("*"), key=version, reverse=True) if p.name != "latest")
    candidates.append(root / "tools/bin/sdkmanager")
    for path in candidates:
        if executable(path):
            return str(path)
    return shutil.which("sdkmanager", path=env.get("PATH", ""))


def diagnostic(result):
    if result.returncode == 0:
        return "PASS"
    output = result.stdout or ""
    for name, pattern in (
        ("JAVA_RUNTIME", r"UnsupportedClassVersionError|class file version|Java [0-9]+ or higher|JAVA_HOME|Could not create the Java Virtual Machine"),
        ("LICENSE", r"license.*(?:not accepted|not been accepted)|licenses? not accepted"),
        ("PACKAGE_NOT_FOUND", r"Failed to find package|package.*not found"),
        ("SDK_ROOT", r"Could not determine SDK root|SDK root.*(?:invalid|not found)"),
        ("DISK_SPACE", r"No space left|insufficient disk space"),
        ("NETWORK", r"UnknownHostException|SocketTimeoutException|SSLHandshakeException|failed to download|connection (?:reset|refused)"),
    ):
        if re.search(pattern, output, re.IGNORECASE):
            return name
    return "NONZERO_EXIT"


def prepare(env, run=subprocess.run):
    root = next((pathlib.Path(p) for p in (env.get("ANDROID_HOME"), env.get("ANDROID_SDK_ROOT"), "/usr/local/lib/android/sdk") if p and pathlib.Path(p).is_dir()), None)
    if root is None:
        status("ANDROID_SDK_ROOT", "MISSING")
        return 1
    java17 = pathlib.Path(env.get("JAVA_HOME_17_X64") or "/__missing_java17__")
    java21 = pathlib.Path(env.get("JAVA_HOME_21_X64") or "/__missing_java21__")
    if not executable(java17 / "bin/java"):
        status("ANDROID_GRADLE_JAVA17", "MISSING")
        return 1
    missing = missing_packages(root)
    report_packages(root, "BEFORE")
    status("ANDROID_BUILD_INPUTS_MISSING", len(missing))
    if missing:
        if not executable(java21 / "bin/java"):
            status("ANDROID_SDK_JAVA21", "MISSING")
            return 1
        manager = sdkmanager(root, env)
        if not manager:
            status("ANDROID_SDKMANAGER", "MISSING")
            return 1
        install_env = dict(env, ANDROID_HOME=str(root), ANDROID_SDK_ROOT=str(root), JAVA_HOME=str(java21),
                           PATH=str(java21 / "bin") + os.pathsep + env.get("PATH", ""))
        for label, args, timeout, stdin in (
            ("ANDROID_SDKMANAGER_VERSION", [manager, "--sdk_root=" + str(root), "--version"], 60, ""),
            ("ANDROID_SDK_INSTALL", [manager, "--sdk_root=" + str(root), "--install", "--channel=3", *missing], 1200, "y\n" * 100),
        ):
            try:
                result = run(args, env=install_env, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, errors="replace", timeout=timeout)
            except subprocess.TimeoutExpired:
                status(label, "TIMEOUT")
                return 1
            except OSError:
                status(label, "START_FAILED")
                return 1
            code = diagnostic(result)
            status(label, code)
            if code != "PASS":
                status(label + "_EXIT", result.returncode)
                return 1
    report_packages(root, "AFTER")
    if missing_packages(root):
        status("ANDROID_SDK_PIN", "FAIL")
        return 1
    # Keep the upstream Java 17 Gradle toolchain, independently of sdkmanager.
    with open(env["GITHUB_ENV"], "a", encoding="utf-8") as out:
        out.write(f"ANDROID_HOME={root}\nANDROID_SDK_ROOT={root}\nJAVA_HOME={java17}\n")
    with open(env["GITHUB_PATH"], "a", encoding="utf-8") as out:
        out.write(str(java17 / "bin") + "\n")
    status("ANDROID_SDK_PIN", "PASS")
    status("ANDROID_SDK_PREPARE", "PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(prepare(os.environ))
    except (OSError, KeyError, ValueError):
        status("ANDROID_SDK_PREPARE", "FAIL")
        sys.exit(1)
