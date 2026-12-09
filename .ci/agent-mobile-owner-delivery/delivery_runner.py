"""Build the existing owner ARM64 path and seal only the APK for its recipient."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from delivery_admit import EXPECTED, KEY_PATH
from delivery_crypto import PIN, TREE, encrypt_file

NAME = "IWXA-Mobile-Agent-ARM64-0.5.4-dev.3-cbda870e-bf2d88c2.apk.iwxae"
CIPHER_DIR = "iwxa-mobile-owner-cipher"


def status(key, value):
    print(key + "=" + str(value), flush=True)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def checked(args, cwd, env, timeout=600, stdin=None):
    return subprocess.run(args, cwd=cwd, env=env, input=stdin, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=timeout, check=False)


def stage(label, args, cwd, env, timeout=600, stdin=None):
    result = checked(args, cwd, env, timeout, stdin)
    status(label, "PASS" if result.returncode == 0 else "FAIL")
    require(result.returncode == 0, label + "_FAIL")
    return result.stdout.decode("utf-8", errors="replace")


def exact_checkout(label, url, pin, tree, dest, env, auth=None):
    dest.mkdir()
    stage(label + "_INIT", ["git", "init", "-q"], dest, env, 60)
    stage(label + "_FETCH", ["git", "fetch", "--no-tags", "--depth", "1", url, pin], dest, auth or env, 240)
    stage(label + "_CHECKOUT", ["git", "checkout", "--detach", "-q", pin], dest, env, 120)
    require(checked(["git", "rev-parse", "HEAD"], dest, env).stdout.decode().strip() == pin and
            checked(["git", "rev-parse", "HEAD^{tree}"], dest, env).stdout.decode().strip() == tree,
            label + "_PIN_MISMATCH")
    status(label + "_PIN", "PASS")


def source_diagnostics(report, mobile):
    # Print only bounded counts, fixed filenames from the release test list,
    # source line numbers and error categories. Never print private TAP bodies.
    script=(mobile/"scripts/qualify-release.mjs").read_text()
    allowed=set(re.findall(r"'qualification/([a-z0-9-]+\.test\.mjs)'",script))
    for label in ("tests","pass","fail","skipped","todo"):
        values=re.findall(r"(?m)^# "+label+r" (\d+)\s*$",report)
        if len(values)==1: status("OWNER_SOURCE_"+label.upper(),values[0])
    parts=re.split(r"(?m)^not ok (\d+)(?: [^\r\n]*)?\r?\n",report)
    for i in range(1,min(len(parts),401),2):
        idx=parts[i]
        body=parts[i+1].split("\n# Subtest:",1)[0].split("\nok ",1)[0]
        refs=re.findall(r"(?:qualification/)([a-z0-9-]+\.test\.mjs):(\d{1,6})(?::\d+)?",body)
        found=next(((name,line) for name,line in refs if name in allowed),("UNKNOWN","0"))
        kind=next((k for k in ("ReferenceError","SyntaxError","TypeError","AssertionError","ERR_ASSERTION","ERR_MODULE_NOT_FOUND") if k in body),"OTHER")
        status("OWNER_SOURCE_FAILURE",idx+":"+found[0]+":"+found[1]+":"+kind)
    for flag in ("SOURCE_PASS; NATIVE_NOT_RUN","ANDROID_GRADLE_WRAPPER_PASS",
                 "ANDROID_GRADLE_CONFIGURATION_PASS","ANDROID_GRADLE_ASSEMBLY_STARTED",
                 "IMAGE_PACKAGING_TESTS=PASS","IMAGE_OWNER_ARM64_APK_IDENTITY=PASS"):
        if flag in report.splitlines():status("OWNER_SOURCE_OBSERVED",flag)
    # Fixed paths from the existing release script are safe diagnostics.
    allowed_stages=set(re.findall(r"'((?:qualification|scripts)/[a-zA-Z0-9_./-]+\.(?:mjs|cjs|py))'",script))
    for code,stage_name in re.findall(r"(?m)^Error: (RELEASE_STAGE_FAILED|RELEASE_PROCESS_START_FAILED|[A-Z][A-Z0-9_]{1,70})(?:: ([^\r\n]*))?$",report):
        status("OWNER_SOURCE_ERROR",code)
        if stage_name in allowed_stages:
            status("OWNER_SOURCE_STAGE",stage_name)
    if re.search(r"(?m)^ModuleNotFoundError: No module named ['\"](?:jsonschema|pypdf|referencing|rpds|attrs|pytest)['\"]",report):
        status("OWNER_SOURCE_IMPORT","PINNED_HOST_DEPENDENCY_MISSING")


def assembly_receipt(report):
    lines = report.splitlines()
    required = ("OWNER_ARM64_CANDIDATE_BUILT; PHYSICAL_EXECUTION_AND_RELEASE_SIGNING_NOT_RUN",
                "IMAGE_OWNER_ARM64_APK_IDENTITY=PASS", "IMAGE_PACKAGING_TESTS=PASS",
                "IMAGE_GENERATION_COMPOSITION=12/12 PASS", "ANDROID_GRADLE_CONFIGURATION_PASS",
                "SPEECH_AAR_VERIFIED", "IMAGE_X86_CPU_PROFILE=AVX_F16C_SSE42")
    require(all(lines.count(marker) == 1 for marker in required), "OWNER_ASSEMBLY_RECEIPT")
    require(len(re.findall(r"(?m)^MOBILE_T3_APK_ASSETS_STAGED=[1-9][0-9]{0,3}\s*$", report)) == 1,
            "OWNER_T3_ASSETS_RECEIPT")
    counts = {}
    for label in ("tests", "pass", "fail", "skipped", "todo"):
        values = re.findall(r"(?m)^# " + label + r" (\d+)\s*$", report)
        require(len(values)==1,"OWNER_NODE_RECEIPT")
        counts[label]=int(values[0])
    require(counts["tests"]==1445 and counts["pass"]==counts["tests"] and
            counts["fail"]==counts["skipped"]==counts["todo"]==0,"OWNER_NODE_RECEIPT")
    require(re.search(r"(?m)^Ran 19 tests? in [0-9.]+s\s*$", report) is not None, "OWNER_IMAGE_POLICY_RECEIPT")
    require(not any("INSTALLED_AGENT_DEBUG_TRUST_PREPARED" in line or
                    "QA_IMAGE_NATIVE_INPUTS_PREPARED" in line for line in lines), "OWNER_QA_FIXTURE")
    status("OWNER_NODE_TESTS", counts["tests"])
    status("OWNER_IMAGE_POLICY", "19/19")
    status("OWNER_APK_IDENTITY", "PASS")


def package_receipt(badging):
    require(re.findall(r"(?m)^package: name='([^']+)'", badging) == ["ru.iwxa.agent.mobile"],
            "OWNER_PACKAGE_IDENTITY")
    abis = re.findall(r"(?m)^native-code:[ \t]*([^\r\n]+)$", badging)
    require(len(abis) == 1 and abis[0].split() == ["'arm64-v8a'"], "OWNER_PACKAGE_ABI")
    require(re.search(r"(?m)^application-debuggable\s*$", badging) is not None,
            "OWNER_PACKAGE_DEBUG_IDENTITY")
    require(re.findall(r"(?m)^package: name='[^']+' versionCode='[0-9]+' versionName='([^']+)'", badging)
            == ["0.5.4-dev.3"], "OWNER_PACKAGE_VERSION")


def verify_product_apk(apk, mobile, t3build):
    build = json.loads((mobile/"android/app/iwxa-original-python-product-receipt.json").read_text())
    require(build.get("revision")==PIN and build.get("tree")==TREE and
            build.get("wheel_count")==7 and build.get("release_variant") is True and
            build.get("scope")=="MEMORY_AUTOMATION_PRODUCT_PORT" and
            build.get("python")=="3.13","OWNER_PYTHON_RECEIPT")
    t3 = json.loads((t3build/"delivery.json").read_text())
    spec=json.loads((mobile/"product/t3-source.json").read_text())
    version=json.loads((mobile/"package.json").read_text())["version"]
    require(spec["revision"]==EXPECTED["original_t3"] and spec["tree"]==EXPECTED["original_t3_tree"],"OWNER_T3_SOURCE_PIN")
    with zipfile.ZipFile(apk) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and z.testzip() is None,"OWNER_ZIP_INTEGRITY")
        required={"assets/iwxa-original-python-core.zip","assets/iwxa-original-python-core-receipt.json",
                  "assets/public/app.js","lib/arm64-v8a/libpython3.13.so","assets/iwxa/recommended-models.json"}
        require(required<=set(names),"OWNER_PYTHON_APK_CONTENTS")
        require(json.loads(z.read("assets/iwxa-original-python-core-receipt.json"))==build and
                hashlib.sha256(z.read("assets/iwxa-original-python-core.zip")).hexdigest()==build["archive_sha256"],
                "OWNER_PYTHON_APK_IDENTITY")
        require(z.read("assets/iwxa/recommended-models.json")==
                (mobile/"native/recommended-models.json").read_bytes(),"OWNER_CATALOG_IDENTITY")
        require(not any(n.startswith("lib/x86") or n.startswith("lib/armeabi") or
                        Path(n).suffix.lower() in (".gguf",".safetensors") or
                        Path(n).name.startswith("iwxa_agent_qa_") for n in names),"OWNER_APK_UNEXPECTED_CONTENT")
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"agent-mobile-android"))
        from apk_t3_inventory import verify_apk_t3
        count=verify_apk_t3(z,t3,spec,version,(t3build/"original-receipt.json").read_bytes())
        require(count==69,"OWNER_T3_QUALIFIED_INVENTORY")
    status("OWNER_PYTHON_PRODUCT","PASS")
    status("OWNER_CATALOG_IDENTITY","PASS")
    status("OWNER_T3_VERIFIED_FILES",count)
    status("OWNER_ZIP_INTEGRITY","PASS")


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    require(bool(token) and PIN == EXPECTED["candidate"] and TREE == EXPECTED["tree"], "OWNER_PIN_OR_TOKEN")
    require(os.environ.get("PRIVATE_PIN") == PIN and os.environ.get("PRIVATE_TREE") == TREE and
            os.environ.get("T3_PIN") == EXPECTED["original_t3"] and
            os.environ.get("T3_TREE") == EXPECTED["original_t3_tree"], "OWNER_PIN_OR_TOKEN")
    public = Path(KEY_PATH).read_text(encoding="ascii").encode("ascii")
    require(hashlib.sha256(public).hexdigest() == EXPECTED["recipient_sha256"], "OWNER_RECIPIENT")
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    qualification=runner/"iwxa-qualified-owner-receipt.json"
    require(qualification.is_file() and not qualification.is_symlink() and qualification.stat().st_size<=8192,
            "OWNER_QUALIFICATION_RECEIPT")
    require(json.loads(qualification.read_text())=={"schema":"IWXA_MOBILE_OWNER_QUALIFICATION/1","runId":48394737398,"head":"f11ce40399f97765c07314244e0ed8aee03b7e94","candidate":"cbda870e59d6ae83630036827d9d2890622655e9","tree":"362dccf37a7944865290c279a717c216dd11d9d0","original_t3":"683fcede8ca8882c70ed2e4d95ae9a11a98e2edf","original_t3_tree":"5ac2508e8a4b36bade3cfc4110ae44e31570051b","nodeTests":1445,"t3Files":69,"imagePolicyTests":19,"imageStages":20,"imageMarkers":16,"generationMs":300539,"physical":"NOT_RUN"},
            "OWNER_QUALIFICATION_RECEIPT")
    cipher = runner / CIPHER_DIR
    require(not cipher.exists() and not cipher.is_symlink(), "OWNER_OUTPUT_EXISTS")
    created = False
    complete = False
    try:
        with tempfile.TemporaryDirectory(prefix="iwxa-owner-arm64-", dir=runner) as temporary:
            root = Path(temporary)
            source, shared = root / "source", root / "one-core-source"
            env = dict(os.environ)
            require(not env.get("IWXA_MOBILE_INSTALLED_QA_CA"), "OWNER_QA_TRUST_ENV")
            env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
                        "GRADLE_USER_HOME": str(root / "gradle"), "npm_config_cache": str(root / "npm-cache")})
            gradle_init = Path(env["GRADLE_USER_HOME"]) / "init.d"
            gradle_init.mkdir(parents=True)
            shutil.copyfile(Path(__file__).with_name("maven-central-mirror.gradle"),
                            gradle_init / "maven-central-mirror.gradle")
            status("GRADLE_MAVEN_CENTRAL_MIRROR", "CONFIGURED")
            if env.get("JAVA_HOME_21_X64"):
                env["JAVA_HOME"] = env["JAVA_HOME_21_X64"]
                env["PATH"] = str(Path(env["JAVA_HOME"]) / "bin") + os.pathsep + env["PATH"]
            # This runner is invoked through the encryption venv without
            # shell activation. All nested Node/Python commands must resolve
            # that same environment, including the release script's python3.
            python_bin=Path(sys.executable).absolute().parent
            require(sys.prefix!=sys.base_prefix and (python_bin/"python3").is_file(),
                    "OWNER_HOST_PYTHON_VENV")
            env["VIRTUAL_ENV"]=sys.prefix
            env["PATH"]=str(python_bin)+os.pathsep+env["PATH"]
            env.pop("PYTHONHOME",None)
            env.pop("PYTHONPATH",None)
            env["PYTHONNOUSERSITE"]="1"
            auth = dict(env)
            auth.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
                         "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + base64.b64encode(("x-access-token:" + token).encode()).decode()})
            exact_checkout("OWNER_SOURCE", "https://github.com/Faust-S/iwxa-personal-agent.git", PIN, TREE, source, env, auth)
            # The public workflow verified successful installed qualification
            # for this exact candidate and T3 tree before any private access.
            # Check every source manifest blob against the checked-out tree.
            after=json.loads((source/"mobile/product/remote-interaction-source.json").read_text())
            rows=after["sources"]
            require(len(rows)==23 and len({row["path"] for row in rows})==23,
                    "OWNER_PROVENANCE_CONTRACT")
            for row in rows:
                actual=checked(["git","rev-parse","HEAD:"+row["path"]],source,env,60)
                require(actual.returncode==0 and actual.stdout.decode().strip()==row["blob"],
                        "OWNER_PROVENANCE_PIN")
            status("OWNER_PROVENANCE_PINS","23/23")
            status("OWNER_QUALIFIED_SOURCE_EXACT","PASS")
            del auth, token
            mobile = source / "mobile"
            manifest = json.loads((mobile / "package.json").read_text())
            lock = json.loads((mobile / "package-lock.json").read_text())
            require(lock.get("lockfileVersion") == 3 and all(lock.get(k) == manifest[k] and
                    lock.get("packages", {}).get("", {}).get(k) == manifest[k] for k in ("name", "version")) and
                    all(lock.get("packages", {}).get("", {}).get(k) == manifest[k] for k in
                        ("dependencies", "devDependencies", "engines")), "OWNER_LOCK")
            stage("OWNER_NPM_CI", ["npm", "ci", "--no-audit", "--no-fund"], mobile, env, 600)
            # Match the already successful installed qualification's pinned
            # host dependencies. Android wheels remain separate inputs.
            stage("OWNER_HOST_PYTHON_DEPENDENCIES",
                  [sys.executable,"-m","pip","install","--disable-pip-version-check",
                   "-r","requirements.txt","pytest==9.0.2"],source,env,300)
            stage("OWNER_HOST_PYTHON_IMPORTS",[sys.executable,"-c",
                  "from jsonschema import Draft202012Validator, FormatChecker; import pypdf, referencing, rpds, pytest"],source,env,60)
            # Execute the exact subprocess convention used by qualify-release.mjs.
            # Compare prefixes, not resolved binary symlinks, to detect a
            # system interpreter that can otherwise look identical on disk.
            node_probe=("const {spawnSync}=require('node:child_process');"
                        "const r=spawnSync('python3',['-c',"
                        "'import sys,jsonschema,pypdf,referencing,rpds,pytest,cryptography; print(sys.prefix)'],"
                        "{encoding:'utf8'});"
                        "if(r.error||r.status!==0||r.stdout.trim()!==process.env.VIRTUAL_ENV)process.exit(1);")
            stage("OWNER_NODE_PYTHON_VENV",["node","-e",node_probe],mobile,env,60)
            # npm scripts prepend node_modules/.bin; verify their actual
            # interpreter search path too, without printing their environment.
            npm_env=checked(["npm","run","env","--silent"],mobile,env,60)
            require(npm_env.returncode==0,"OWNER_NPM_ENV")
            npm_paths=[row[5:] for row in npm_env.stdout.decode("utf-8","replace").splitlines()
                       if row.startswith("PATH=")]
            require(len(npm_paths)==1 and
                    shutil.which("python3",path=npm_paths[0])==str(python_bin/"python3"),
                    "OWNER_NPM_PYTHON_VENV")
            status("OWNER_NPM_PYTHON_VENV","PASS")
            preflight=checked(["npm","run","check:source"],mobile,env,600)
            preflight_report=preflight.stdout.decode("utf-8",errors="replace")
            source_diagnostics(preflight_report,mobile)
            status("OWNER_FULL_SOURCE_PREFLIGHT","PASS" if preflight.returncode==0 else "FAIL")
            require(preflight.returncode==0 and "SOURCE_PASS; NATIVE_NOT_RUN" in preflight_report.splitlines() and
                    re.findall(r"(?m)^# tests (\d+)\s*$",preflight_report)==["1445"] and
                    re.findall(r"(?m)^# pass (\d+)\s*$",preflight_report)==["1445"],
                    "OWNER_FULL_SOURCE_PREFLIGHT_FAILED")
            t3pin, t3tree = EXPECTED["original_t3"], EXPECTED["original_t3_tree"]
            t3spec = json.loads((mobile / "product/t3-source.json").read_text())
            require((t3spec.get("repository"), t3spec.get("revision"), t3spec.get("tree")) ==
                    ("Faust-S/knowledge", t3pin, t3tree), "OWNER_T3_PIN")
            exact_checkout("OWNER_T3_SOURCE", "https://github.com/Faust-S/knowledge.git", t3pin, t3tree, shared, env)
            t3build = root / "original-t3-build"
            report = stage("OWNER_T3_BUILD", [sys.executable, "mobile/scripts/prepare-original-t3.py",
                           str(shared), str(t3build)], source, env, 1800)
            require("MOBILE_T3_ONE_DIST=PASS" in report.splitlines(), "OWNER_T3_RECEIPT")
            env["IWXA_MOBILE_T3_BUILD_ROOT"] = str(t3build)
            env["IWXA_MOBILE_T3_REQUIRED"] = "1"
            wheelhouse = runner / "iwxa-python-wheels"
            require(wheelhouse.is_dir() and not wheelhouse.is_symlink(), "OWNER_PYTHON_WHEELHOUSE")
            env["IWXA_MOBILE_PYTHON_REQUIRED"] = "1"
            env["IWXA_MOBILE_PYTHON_WHEELHOUSE"] = str(wheelhouse)
            android = Path(env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT") or "/usr/local/lib/android/sdk")
            env["ANDROID_HOME"] = env["ANDROID_SDK_ROOT"] = str(android)
            sdk = shutil.which("sdkmanager", path=env["PATH"])
            if not sdk:
                candidates = [android / "cmdline-tools/latest/bin/sdkmanager",
                              *sorted(android.glob("cmdline-tools/*/bin/sdkmanager"), reverse=True)]
                sdk = next((str(p) for p in candidates if p.is_file() and os.access(p, os.X_OK)), None)
            require(bool(sdk), "OWNER_SDKMANAGER")
            native = json.loads((mobile / "native/llama-source.json").read_text())
            require(native["revision"] == "5220a2d4040aa75f52678ebf52d77a0fba85de9f" and
                    native["ndk"] == "29.0.13113456" and native["cmake"] == "3.31.6", "OWNER_NATIVE_TOOLCHAIN")
            stage("OWNER_SDK_INPUTS", [sdk, "--install", "--channel=3", "platforms;android-36", "build-tools;36.0.0",
                  "ndk;" + native["ndk"], "cmake;" + native["cmake"]], source, env, 1200, b"y\n" * 100)
            sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"agent-mobile-android"))
            from owner_release_retry import run_owner_release, reset_generated_android
            def reset_for_retry():
                reset_generated_android(source,PIN,TREE,checked,env)
                status("OWNER_GENERATED_ANDROID_RESET","PASS")
            result = run_owner_release(
                lambda timeout: checked(["npm","run","qualify:release","--","--owner-arm64","--fetch-public-inputs"],
                                        mobile,env,timeout),
                reset_for_retry,status,1445)
            report = result.stdout.decode("utf-8", errors="replace")
            status("OWNER_ASSEMBLY", "PASS" if result.returncode == 0 else "FAIL")
            if result.returncode:
                source_diagnostics(report,mobile)
                # Reuse the existing bounded public diagnostic categories, not raw compiler output.
                sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agent-mobile-android"))
                from gradle_diagnostics import failure_kinds, http_statuses
                for kind in failure_kinds(report):
                    status("OWNER_GRADLE_FAILURE_KIND", kind)
                for code in http_statuses(report):
                    status("OWNER_GRADLE_HTTP_STATUS", code)
                for flag in ("ANDROID_GRADLE_WRAPPER_PASS", "ANDROID_GRADLE_CONFIGURATION_PASS",
                             "ANDROID_GRADLE_ASSEMBLY_STARTED", "IMAGE_OWNER_ARM64_APK_IDENTITY=PASS"):
                    if flag in report.splitlines():
                        status("OWNER_OBSERVED", flag)
                require(False, "OWNER_ASSEMBLY_FAIL")
            assembly_receipt(report)
            apk = mobile / "android/app/build/outputs/apk/debug/app-debug.apk"
            require(apk.is_file() and not apk.is_symlink() and apk.stat().st_size > 0, "OWNER_APK_MISSING")
            verify_product_apk(apk, mobile, t3build)
            tools = android / "build-tools/36.0.0"
            stage("OWNER_APK_SIGNATURE", [str(tools / "apksigner"), "verify", "--verbose", str(apk)], mobile, env, 120)
            package_receipt(stage("OWNER_APK_BADGING", [str(tools / "aapt"), "dump", "badging", str(apk)], mobile, env, 120))
            status("OWNER_ABI", "arm64-v8a")
            status("OWNER_APK_BYTES", apk.stat().st_size)
            cipher.mkdir()
            created = True
            plain_sha, sealed_sha = encrypt_file(apk, cipher / NAME, public)
            require(tuple(p.name for p in cipher.iterdir()) == (NAME,), "OWNER_CIPHER_OUTPUT")
            status("OWNER_APK_SHA256", plain_sha)
            status("OWNER_CIPHER_SHA256", sealed_sha)
        complete = True
        status("OWNER_DELIVERY", "ENCRYPTED_CANDIDATE_NOT_ACCEPTED")
        status("PHYSICAL_ARM64", "NOT_RUN")
        return 0
    finally:
        if created and not complete:
            shutil.rmtree(cipher, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        code = str(error)
        status("OWNER_DELIVERY_FAILURE", code if re.fullmatch(r"OWNER_[A-Z0-9_]{1,100}", code) else type(error).__name__)
        sys.exit(1)
