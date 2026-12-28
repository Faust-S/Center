#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$RUNNER_TEMP/mobile-owner-055"
src="$root/source"
mobile="$src/mobile"
source_stage=host
ep=''
catalog_remote=''
install_remote=''
exec 3>&1
finish() {
  code=$?
  trap - EXIT
  set +e
  if [ "$code" != 0 ]; then printf 'APK_STAGE_INCOMPLETE: %s\n' "$source_stage" >&3; fi
  if [ "$code" != 0 ] && [ "$source_stage" != full-source-regression ] && [ -s "$root/build.log" ]; then
    python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/diagnostic-markers.py" "$root/build.log" "$mobile/android/app/build/outputs/androidTest-results/connected" "$source_stage" >&3 2>/dev/null || true
  fi
  if [[ "$catalog_remote" =~ ^/data/local/tmp/center-owner-model\.[[:alnum:]]{8}$ ]]; then timeout 20 adb shell rm -rf "$catalog_remote" 2>/dev/null; fi
  if [[ "$install_remote" =~ ^/data/local/tmp/center-owner-install\.[[:alnum:]]{8}$ ]]; then
    timeout 20 adb shell rm -f "$install_remote/package.apk" >/dev/null 2>&1 || true
    timeout 20 adb shell rmdir "$install_remote" >/dev/null 2>&1 || true
  fi
  if [[ "$ep" =~ ^[0-9]+$ ]]; then kill "$ep" 2>/dev/null; fi
  exit "$code"
}
trap finish EXIT
case "$1" in assemble|qualify) phase="$1" ;; *) exit 2 ;; esac
exec >>"$root/build.log" 2>&1
test -d "$src/.git" && test -d "$root/t3-source/.git"
test "$(git -C "$src" rev-parse HEAD)" = "$PIN"
test "$(git -C "$src" rev-parse 'HEAD^{tree}')" = "$TREE"
if [ "$phase" = assemble ]; then test -z "$(git -C "$src" status --porcelain)"; fi
export JAVA_HOME="$JAVA_HOME_21_X64"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
export GRADLE_USER_HOME="$root/gradle"
export ANDROID_AVD_HOME="$root/avd"
export npm_config_cache="$root/npm-cache"
export PYTHONNOUSERSITE=1
test -x "$ANDROID_HOME/platform-tools/adb"
test -c /dev/kvm
sudo chgrp "$(id -gn)" /dev/kvm
sudo chmod g+rw /dev/kvm
test -r /dev/kvm && test -w /dev/kvm
mkdir -p "$GRADLE_USER_HOME/init.d" "$ANDROID_AVD_HOME"
get() { curl -fLsS --proto '=https' --proto-redir '=https' --connect-timeout 20 --max-time 240 --retry 1 "$1" -o "$2"; }
verify_sha() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
image='system-images;android-35;google_apis_ps16k;x86_64'
if [ "$phase" = assemble ]; then
source_stage=media-build-tools
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  timeout 300 sudo apt-get -o Acquire::Retries=2 update
  timeout 300 sudo apt-get -o Acquire::Retries=2 install -y --no-install-recommends ffmpeg
fi
command -v ffmpeg >/dev/null
command -v ffprobe >/dev/null
ffmpeg -hide_banner -encoders >"$root/media-encoders.log" 2>&1
grep -E '^[[:space:]]*A[^[:space:]]*[[:space:]]+aac[[:space:]]' "$root/media-encoders.log" >/dev/null
ffprobe -version >/dev/null
printf 'ANDROID_MEDIA_TOOLS=PASS\n' >&3
source_stage=host-python
python -m venv "$root/venv"
export VIRTUAL_ENV="$root/venv"
export PATH="$VIRTUAL_ENV/bin:$PATH"
python -c 'import sys;assert sys.version_info[:2]==(3,13)'
python -m pip --disable-pip-version-check install --no-cache-dir -r "$src/requirements.txt" 'pytest==9.0.2' 'cryptography==46.0.4' 'cibuildwheel==4.2.1'
source_stage=node-lock
cd "$mobile"
npm ci --no-audit --no-fund
node -e 'if(+process.versions.node.split(".")[0]!==22)process.exit(1)'
source_stage=full-source-regression
if ! npm run check:source >"$root/qa.log" 2>&1; then
  # The public run exposes allowed categories and suite ordinals, not
  # source test names, raw output, a shell transcript, or input contents.
  python - "$root/qa.log" "$mobile/scripts/qualify-release.mjs" >&3 <<'PY'
import pathlib,re,sys
log=pathlib.Path(sys.argv[1]).read_text(errors="replace")
gate=pathlib.Path(sys.argv[2]).read_text()
suites=list(dict.fromkeys(re.findall(r"'((?:qualification|scripts)/[a-zA-Z0-9_./-]+\.(?:mjs|cjs|py))'",gate)))
# Public diagnostics contain numeric source-relative positions only.
root=pathlib.Path(sys.argv[2]).parent.parent
pyfiles=sorted(p.relative_to(root).as_posix() for p in (root/"qualification").rglob("*.py"))
refs=[]
for name,n in re.findall(r'File "[^"\r\n]*/(qualification/[A-Za-z0-9_./-]+\.py)", line (\d{1,6})',log):
    if name in pyfiles:
        entry=(pyfiles.index(name)+1,n)
        if entry not in refs: refs.append(entry)
for index,line in refs[:40]: print(f"APK_PYTHON_REF={index}:{line}")
for count in re.findall(r"(?m)^Ran (\d{1,7}) tests?",log)[-10:]:
    print("APK_PYTHON_TEST_COUNT="+count)
for count in re.findall(r"(?m)^FAILED \((?:failures|errors)=(\d{1,7})",log)[-6:]:
    print("APK_PYTHON_FAILURE_COUNT="+count)
found=[]
for key,n in re.findall(r"(qualification/[a-zA-Z0-9_./-]+\.(?:mjs|cjs|py)):(\d{1,6})",log):
    if key in suites and (suites.index(key)+1,n) not in found:
        found.append((suites.index(key)+1,n))
for index,line in found[:25]: print(f"APK_SOURCE_REF={index}:{line}")
for kind in ("ReferenceError","SyntaxError","TypeError","AssertionError","ERR_MODULE_NOT_FOUND","ModuleNotFoundError","ENOENT","SOURCE_SUITE_INVENTORY_CHANGED","ACTIVE_CONVERSATION_CHANGED"):
    if re.search(r"\b"+kind+r"\b",log): print("APK_SOURCE_KIND="+kind)
for number in re.findall(r"(?m)^# fail (\d+)\s*$",log)[-1:]: print("APK_SOURCE_FAILED_COUNT="+number)
PY
  false
fi
printf 'SOURCE_REGRESSION=PASS\n' >&3
source_stage=t3-build
cd "$src"
python mobile/scripts/prepare-original-t3.py "$root/t3-source" "$root/t3"
export IWXA_MOBILE_T3_BUILD_ROOT="$root/t3"
export IWXA_MOBILE_T3_REQUIRED=1
source_stage=sdk-packages
ndk=$(node -p "require('./mobile/native/llama-source.json').ndk")
cmake=$(node -p "require('./mobile/native/llama-source.json').cmake")
imgndk=$(node -p "require('./mobile/native/image-source.json').qa.ndk")
[[ "$ndk" =~ ^[0-9.]+$ && "$cmake" =~ ^[0-9.]+$ && "$imgndk" =~ ^[0-9.]+$ ]]
printf 'y\n%.0s' {1..100} >"$root/sdk-replies"
sdk=(sdkmanager --install --channel=3 "platforms;android-36" "build-tools;36.0.0" "ndk;$ndk" "cmake;$cmake")
if [[ "$imgndk" != "$ndk" ]]; then sdk+=("ndk;$imgndk"); fi
timeout 1200 "${sdk[@]}" <"$root/sdk-replies"
timeout 900 sdkmanager --install --channel=0 emulator "$image" <"$root/sdk-replies"
source_stage=python-wheelhouse
cd "$root"
mkdir -p wheels/x86 wheels/pure wheelhouse
w='rpds_py-2026.5.1-cp313-cp313-android_24_x86_64.whl'
get "https://raw.githubusercontent.com/Faust-S/Center/03def8bdf6850a464d606eb5ede60fb8c3ba4c8f/public-inputs/$w" "$root/wheels/x86/$w"
verify_sha '71cf692d73fcd5c5116fc70a71c2c4263ddcd7e46fac208cd1057a1708c17072' "$root/wheels/x86/$w"
cat >"$root/pure.txt" <<'PINS'
attrs==26.1.0 --hash=sha256:c647aa4a12dfbad9333ca4e71fe62ddc36f4e63b2d260a37a8b83d2f043ac309
jsonschema==4.26.0 --hash=sha256:d489f15263b8d200f8387e64b4c3a75f06629559fb73deb8fdfb525f2dab50ce
jsonschema-specifications==2025.9.1 --hash=sha256:98802fee3a11ee76ecaca44429fda8a41bff98b00a0f2838151b113f210cc6fe
pypdf==6.21.4 --hash=sha256:33e4fb41ca352810eb4e9838aa0d82d6888a5f8bf682f43e99cce5faa666255c
referencing==0.37.0 --hash=sha256:381329a9f99628c9069361716891d34ad94af76e461dcb0335825aecc7692231
PINS
python -m pip --disable-pip-version-check download --require-hashes --no-deps --only-binary=:all: --dest wheels/pure -r "$root/pure.txt"
public='https://raw.githubusercontent.com/Faust-S/Center/47298b8d3cee840628230a9120ead0a8e869fb45/.ci/android-python-dependency'
get "$public/fetch.py" "$root/fetch.py"
get "$public/verify.py" "$root/verify.py"
arm_public_error_markers() {
  local log="$1"
  for code in 400 401 403 404 408 429 500 502 503 504; do
    if grep -Eiq "(HTTP(Error| status| code)?|response|status|returned error)[^0-9]{0,12}$code\b|$code (Client|Server|Error|Too Many)" "$log"; then
      printf 'ANDROID_ARM_HTTP_STATUS=%s\n' "$code" >&3
    fi
  done
  local pattern marker
  while IFS=' ' read -r marker pattern; do
    if grep -Eiq "$pattern" "$log"; then printf 'ANDROID_ARM_REMOTE=%s\n' "$marker" >&3; fi
  done <<'PATTERNS'
GITHUB_RELEASE release-assets\.githubusercontent\.com|github\.com/[^/ ]+/[^/ ]+/releases
CARGO index\.crates\.io|static\.crates\.io|crates\.io
PYPI pypi\.org|files\.pythonhosted\.org
ANDROID_SDK dl\.google\.com
RUST static\.rust-lang\.org
MAVEN_CENTRAL repo\.maven\.apache\.org|repo1\.maven\.org
PATTERNS
}
retry_arm_public_download() {
  local log="$root/arm-public-attempt.log" attempt rc
  for attempt in 1 2 3; do
    if "$@" >"$log" 2>&1; then
      cat "$log"
      return 0
    else
      rc=$?
    fi
    cat "$log"
    arm_public_error_markers "$log"
    for label in metadata-generation-failed maturin virtualenv rustup cargo-build wheel-build-failed failed-to-run-custom-build-command NoMatchingDistribution ModuleNotFoundError SSLError URLError FileNotFoundError PermissionError subprocess-exited-with-error RuntimeError; do
      if grep -Fqi "${label//-/ }" "$log" || grep -Fqi "$label" "$log"; then printf 'ARM_TOOL_MARKER=%s\n' "$label" >&3; fi
    done
    grep -Eo 'error\[E[0-9]{4}\]' "$log" | sort -u | head -8 >&3 || true
    if grep -Fq 'Installing target Python' "$log"; then printf 'ANDROID_ARM_PHASE=TARGET_PYTHON\n' >&3; fi
    if grep -Fq 'Setting up build environment' "$log"; then printf 'ANDROID_ARM_PHASE=BUILD_ENVIRONMENT\n' >&3; fi
    if [ "$attempt" -eq 3 ] || \
      grep -Eiq 'UPSTREAM_SOURCE_|hash mismatch|checksum (mismatch|failed)|(HTTP(Error| status| code)?|response|status|returned error)[^0-9]{0,12}(400|401|403|404)\b' "$log" || \
      ! grep -Eiq 'timed out|timeout was reached|connection reset|temporary failure|remote end closed|remote disconnected|failed to resolve|could not resolve|network is unreachable|connection refused|empty reply from server|(HTTP(Error| status| code)?|response|status|returned error)[^0-9]{0,12}(408|429|5[0-9][0-9])\b|failed to download.*(429|50[0234])\b' "$log"; then
      return "$rc"
    fi
    local delay retry_after
    delay=$((15 * attempt))
    if grep -Eiq '(HTTP(Error| status| code)?|response|status|returned error)[^0-9]{0,12}429\b' "$log"; then
      # Rate limits are not ordinary transient transport failures.
      # Honor an explicit Retry-After if it fits the job's retry budget.
      delay=$((120 * attempt))
      retry_after=$(sed -nE 's/^[[:space:]]*([Rr]etry-[Aa]fter):[[:space:]]*([0-9]{1,6}).*$/\2/p' "$log" | sort -nr | head -n 1)
      if [ -n "$retry_after" ]; then
        if [ "$((10#$retry_after))" -gt 900 ]; then
          printf 'ANDROID_RATE_LIMIT_DEFERRED=1\n' >&3
          return "$rc"
        fi
        if [ "$((10#$retry_after))" -gt "$delay" ]; then delay=$((10#$retry_after)); fi
      fi
    fi
    printf 'ANDROID_PUBLIC_NETWORK_RETRY=%s\n' "$attempt" >&3
    printf 'ANDROID_PUBLIC_RETRY_DELAY=%s\n' "$delay" >&3
    sleep "$delay"
  done
}
source_stage=arm-wheel-source-fetch
retry_arm_public_download python "$root/fetch.py"
source_stage=arm-wheel-pinned-public-python
export CIBW_CACHE_PATH="$RUNNER_TEMP/iwxa-public-cibw"
python - <<'PY'
from pathlib import Path
import hashlib, os
from cibuildwheel.platforms.android import all_python_configurations
config, = (x for x in all_python_configurations() if x.identifier == "cp313-android_arm64_v8a")
assert config.url == "https://repo.maven.apache.org/maven2/com/chaquo/python/python/3.13.15/python-3.13.15-aarch64-linux-android.tar.gz"
assert config.sha256 == "a51d1e153f68f1c40f612a5431e9f79870d993da795173b3d27564e42b056271"
path = Path(os.environ["CIBW_CACHE_PATH"]) / config.url.rsplit("/", 1)[-1]
assert path.is_file() and not path.is_symlink()
with path.open("rb") as stream:
    assert hashlib.file_digest(stream, "sha256").hexdigest() == config.sha256
PY
printf 'ANDROID_ARM_CPYTHON_PIN=PASS\n' >&3
# Materialize public build inputs separately from Android target dependencies.
source_stage=arm-host-python
pbs=cpython-3.13.15+20260901-x86_64-unknown-linux-gnu-install_only.tar.gz
pbs_url='https://github.com/astral-sh/python-build-standalone/releases/download/20260901/cpython-3.13.15%2B20260901-x86_64-unknown-linux-gnu-install_only.tar.gz'
curl --retry 4 --retry-all-errors --retry-max-time 240 -fsSL --proto '=https' --proto-redir '=https' "$pbs_url" -o "$CIBW_CACHE_PATH/$pbs"
verify_sha 0651dd7157d3debf769e15a52c1de9de7fbcdc36ba72faf79fde3c44f14d9461 "$CIBW_CACHE_PATH/$pbs"
printf 'ARM_HOST_PYTHON=PASS\n' >&3
source_stage=arm-cargo-inputs
export CARGO_NET_RETRY=5 CARGO_HTTP_MULTIPLEXING=false CARGO_HTTP_TIMEOUT=90
rustup target add aarch64-linux-android
cargo fetch --locked --manifest-path upstream/rpds_py-2026.5.1/Cargo.toml --target aarch64-linux-android
printf 'ARM_CARGO_INPUTS=PASS\n' >&3
source_stage=arm-wheel-compile
# Build the original locked Rust cdylib with the Android NDK. Use the exact
# public Python target previously verified, never the runner's host libpython.
(
set -euo pipefail
mkdir -p "$root/python-arm" "$root/arm-package"
tar -xzf "$CIBW_CACHE_PATH/python-3.13.15-aarch64-linux-android.tar.gz" -C "$root/python-arm"
lib=$(find "$root/python-arm" -name libpython3.13.so -print -quit)
test -n "$lib"
readelf -h "$lib" | grep AArch64
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$ANDROID_HOME/ndk/$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang"
test -x "$CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER"
export PYO3_CONFIG_FILE="$root/arm-pyo3.cfg"
cat >"$PYO3_CONFIG_FILE" <<PYCONF
implementation=CPython
version=3.13
shared=true
abi3=false
lib_name=python3.13
lib_dir=$(dirname "$lib")
pointer_width=64
PYCONF
export CARGO_TARGET_AARCH64_LINUX_ANDROID_RUSTFLAGS="-C link-arg=-Wl,-z,max-page-size=16384 -C link-arg=-Wl,-z,common-page-size=16384 -C link-arg=-Wl,--no-as-needed -C link-arg=-L$(dirname "$lib") -C link-arg=-lpython3.13"
cargo build --manifest-path upstream/rpds_py-2026.5.1/Cargo.toml --locked --target aarch64-linux-android --release
binary=upstream/rpds_py-2026.5.1/target/aarch64-linux-android/release/librpds.so
readelf -Ws "$binary" | grep 'PyInit_rpds$' >"$root/arm-symbol"
printf 'ARM_CDYLIB=PASS\n' >&3
# Reuse only the version-identical pure Python package wrapper, license
# and metadata of the SHA-pinned public package. Never copy an x86 binary.
python -m pip install --disable-pip-version-check 'wheel==0.45.1'
python - "$root/wheels/x86/$w" "$binary" "$root/arm-package" <<'PY'
from pathlib import Path
from zipfile import ZipFile
import sys
src,so,out=map(Path,sys.argv[1:])
with ZipFile(src) as z:
    for path in z.namelist():
        if "/sboms/" in path:continue
        if path.endswith((".so","/RECORD","/RECORD.jws","/RECORD.p7s","/")):continue
        assert not Path(path).is_absolute() and ".." not in Path(path).parts
        assert path.startswith(("rpds/","rpds_py-2026.5.1.dist-info/"))
        data=z.read(path)
        if path.endswith("/WHEEL"):
            data=b"Wheel-Version: 1.0\nGenerator: cargo-ndk\nRoot-Is-Purelib: false\nTag: cp313-cp313-android_24_arm64_v8a\n"
        assert not data.startswith(b"\x7fELF")
        (out/path).parent.mkdir(parents=True,exist_ok=True)
        (out/path).write_bytes(data)
assert (out/"rpds/__init__.py").is_file()
(out/"rpds/rpds.cpython-313-aarch64-linux-android.so").write_bytes(so.read_bytes())
PY
python -m wheel pack "$root/arm-package" -d wheelhouse
)
source_stage=arm-wheel-verify
python "$root/verify.py" arm64_v8a
mkdir wheels/arm
mv wheelhouse/*.whl wheelhouse/receipt.json wheels/arm/
cp "wheels/x86/$w" wheelhouse/
# This exact x86 public wheel already passed native 16 KiB runtime in Center 50494120839.
python "$root/verify.py" x86_64
mv wheelhouse/receipt.json wheels/x86/receipt.json
rm "wheelhouse/$w"
source_stage=arm-wheel-elf
python - "$root/wheels/arm" <<'PY'
from pathlib import Path
import struct, sys, zipfile
wheel,=Path(sys.argv[1]).glob("*.whl")
with zipfile.ZipFile(wheel) as z:
    name,=(n for n in z.namelist() if n.startswith("rpds/") and n.endswith(".so"))
    data=z.read(name)
phoff=struct.unpack_from("<Q",data,32)[0]
entsize,num=struct.unpack_from("<HH",data,54)
load=0
for i in range(num):
    t,flags,off,virt,_,filesz,memsz,align=struct.unpack_from("<IIQQQQQQ",data,phoff+i*entsize)
    if t==1:
        assert align>=16384 and off%16384==virt%16384
        load+=1
assert load>0
PY
export IWXA_MOBILE_PYTHON_WHEELHOUSE="$root/wheels"
export IWXA_MOBILE_PYTHON_REQUIRED=1
source_stage=android-assembly
# Keep the original connected suite, selectors and all delivery gates.
# Each installed test receives a fresh instrumentation process and app data.
cat > "$GRADLE_USER_HOME/init.d/owner-isolation.gradle" <<'GRADLE'
gradle.beforeProject { p ->
    if (p.path == ':app') {
        p.pluginManager.withPlugin('com.android.application') {
            p.android.defaultConfig.testInstrumentationRunnerArguments(['clearPackageData':'true', 'iwxaHistoryTouchWitness':'true'])
            p.android.testOptions.execution = 'ANDROIDX_TEST_ORCHESTRATOR'
            p.dependencies.add('androidTestUtil', 'androidx.test:orchestrator:1.6.1')
        }
    }
}
GRADLE
cd "$mobile"
run_owner_assembly() {
  local output="$root/assembly-attempt.private.log" summary="$root/gradle-configuration-summary.private.log"
  local rc=0 waited=0 status
  while true; do
    rc=0
    npm run qualify:release -- --assemble-device --fetch-public-inputs --local-image --local-vision --local-speech --local-tts >"$output" 2>&1 || rc=$?
    cat "$output"
    if [ "$rc" = 0 ]; then return 0; fi
    python - "$output" >"$summary" <<'PY'
from pathlib import Path
from urllib.parse import urlsplit
import re, sys
text = Path(sys.argv[1]).read_text(errors="replace")[-4_000_000:]
phase = "ANDROID_GRADLE_CONFIGURATION_STARTED"
if phase not in text:
    print("ANDROID_GRADLE_CONFIG_OBSERVATION=NOT_REACHED")
    raise SystemExit
text = text.rsplit(phase, 1)[-1]
if "ANDROID_GRADLE_CONFIGURATION_PASS" in text:
    print("ANDROID_GRADLE_CONFIG_OBSERVATION=PASSED_EARLIER")
    raise SystemExit
print("ANDROID_GRADLE_CONFIG_OBSERVATION=FAILED")
fail = text.split("What went wrong:",1)[-1]
fail = fail.split("* Try:",1)[0]
hosts=set()
for raw in re.findall(r"https://[^\s'\"<>()]+",fail):
    try:
        h=urlsplit(raw).hostname
    except ValueError:
        continue
    if h in {"dl.google.com","maven.google.com"}: hosts.add("GOOGLE_MAVEN")
    elif h in {"repo.maven.apache.org","repo1.maven.org"}: hosts.add("MAVEN_CENTRAL")
    elif h=="plugins.gradle.org": hosts.add("GRADLE_PLUGINS")
    elif h in {"services.gradle.org","downloads.gradle.org"}: hosts.add("GRADLE_DISTRIBUTION")
    else: hosts.add("OTHER")
for h in sorted(hosts):
    print("ANDROID_GRADLE_CONFIG_REMOTE="+h)
codes=set(re.findall(r"(?:status(?:\s+code)?|received|response(?:\s+code)?|HTTP(?:\s+Error)?)[^0-9\r\n]{0,16}(4\d\d|5\d\d)\b",fail,re.I))
for status in sorted(codes):
    print("ANDROID_GRADLE_CONFIG_HTTP="+status)
transport=re.search(r"read timed out|connect timed out|connection reset|temporary failure|remote end closed",fail,re.I)
if transport:
    print("ANDROID_GRADLE_CONFIG_TRANSPORT=TRANSIENT")
permanent=bool(re.search(r"sha256|checksum|certificate|PKIX|SSLHandshake|host key",fail,re.I))
if not permanent and not (codes-{"408","429","500","502","503","504"}) and (codes or transport):
    retry=[int(n) for n in re.findall(r"(?mi)^[ \t]*Retry-After:[ \t]*(\d{1,6})[ \t]*$",fail)]
    delay=max([120 if "429" in codes else 45]+retry)
    if delay <= 900:
        print("ANDROID_GRADLE_CONFIG_RETRY="+str(delay))
    else:
        print("ANDROID_GRADLE_CONFIG_RETRY_DEFERRED=1")
PY
    grep -E '^ANDROID_GRADLE_CONFIG_(OBSERVATION=(NOT_REACHED|PASSED_EARLIER|FAILED)|REMOTE=(GOOGLE_MAVEN|MAVEN_CENTRAL|GRADLE_PLUGINS|GRADLE_DISTRIBUTION|OTHER)|HTTP=[45][0-9]{2}|TRANSPORT=TRANSIENT|RETRY_DEFERRED=1)$' "$summary" >&3 || true
    status="$(sed -nE 's/^ANDROID_GRADLE_CONFIG_RETRY=([0-9]{1,3})$/\1/p' "$summary")"
    if [[ "$waited" = 1 || ! "$status" =~ ^[0-9]{1,3}$ ]]; then return "$rc"; fi
    printf 'ANDROID_GRADLE_CONFIG_RETRY=%s\n' "$status" >&3
    waited=1
    sleep "$status"
  done
}
run_owner_assembly
else
  source_stage=resume-qualification
  export VIRTUAL_ENV="$root/venv"
  export PATH="$VIRTUAL_ENV/bin:$PATH"
  export IWXA_MOBILE_T3_BUILD_ROOT="$root/t3" IWXA_MOBILE_T3_REQUIRED=1
  export IWXA_MOBILE_PYTHON_WHEELHOUSE="$root/wheels" IWXA_MOBILE_PYTHON_REQUIRED=1
  cd "$mobile"
fi
apk="$mobile/android/app/build/outputs/apk/debug/app-debug.apk"
testapk="$mobile/android/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"
test -s "$apk" && test -s "$testapk"
source_stage=apk-signature-and-abis
apk_build_sha="$(sha256sum "$apk" | cut -d ' ' -f 1)"
testapk_build_sha="$(sha256sum "$testapk" | cut -d ' ' -f 1)"
[[ "$apk_build_sha" =~ ^[0-9a-f]{64}$ && "$testapk_build_sha" =~ ^[0-9a-f]{64}$ ]]
assert_apk_pair_unchanged(){
  test "$(sha256sum "$apk" | cut -d ' ' -f 1)" = "$apk_build_sha"
  test "$(sha256sum "$testapk" | cut -d ' ' -f 1)" = "$testapk_build_sha"
}
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$testapk"
python - "$apk" <<'PY'
import sys,zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    names=set(z.namelist())
    assert {"assets/public/app.js","assets/iwxa-original-python-core.zip","lib/arm64-v8a/libpython3.13.so","lib/x86_64/libpython3.13.so"}<=names
PY
printf 'APK_ASSEMBLED=PASS\n' >&3
if [ "$phase" = assemble ]; then
source_stage=seal-owner-debug-apk
assert_apk_pair_unchanged
# One-time public delivery recipient for this run.
recipient="$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/owner.pub.pem"
cat > "$recipient" <<'PEM'
-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAmEh77V83+XSSB3CSg8+Q
SKM/G89pgq9/yRUrV2fC2i0r7l/6wURJ+3krcJyQzteT+vsT2RxtzVXpsQyc+GKK
KtJlO6YP7DfMdZoZEz0sRuu3PjxVHDE46x+kT+JKecedJsQfon9cQ4KEwOv+rdf5
YO6AXNugR4YuLJpX2xBZNW6dEW+DbN0lY4DtHxwPbAm+DP9jOX47p8aEGEUu5c3y
os8bQuLRi2ew5a/Rjq+eIM9KtD2WgHwRYwnoQA32QS0OtMfVA3wxK67mIis+Vuy+
tf4hYeq97rLepixjxVygDONOf2EeAfH5Y2uBTMntyrOpmL5e29MdaHFVZXU17+jp
BH4M0ppOFexADM8vqsKvbZvTUfQhK+PdHGgAOlccW230OVzS97UOoNPHoCRS37k+
Xto9szhHkixoaS0fFJA2jHyT0J51yzymsIk8dnlXou8KTO9txH6yHFXMi8q8/Rb5
qfdtxoxWYHtdCHQKkGVRIxt5pwBibehNJW3a8fdxcEoPAgMBAAE=
-----END PUBLIC KEY-----
PEM
verify_sha '70cd99f14471574a0ba938a0700ea9d70e84a6f78c87c9d2ca791406cbd80360' "$recipient"
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
sealed_path="$RUNNER_TEMP/mobile-apk-055-encrypted/IWXA-Mobile-Agent-0.5.7-dev.1-test.apk.iwxae"
sealed_sha="$(sha256sum "$sealed_path" | cut -d ' ' -f 1)"
[[ "$sealed_sha" =~ ^[0-9a-f]{64}$ ]]
assert_apk_pair_unchanged
printf '%s %s %s\n' "$apk_build_sha" "$testapk_build_sha" "$sealed_sha" >"$root/owner-identities"
printf 'APK_CIPHER_SHA256=%s\n' "$sealed_sha" >&3
printf 'APK_BYTES=%s\n' "$(stat -c %s "$apk")" >&3
printf 'OWNER_DEBUG_ENVELOPE=READY\n' >&3
exit 0
fi
source_stage=check-original-pair
read -r expected_app expected_test sealed_sha <"$root/owner-identities"
test "$expected_app" = "$apk_build_sha"
test "$expected_test" = "$testapk_build_sha"
[[ "$sealed_sha" =~ ^[0-9a-f]{64}$ ]]
sealed_path="$RUNNER_TEMP/mobile-apk-055-encrypted/IWXA-Mobile-Agent-0.5.7-dev.1-test.apk.iwxae"
verify_sha "$sealed_sha" "$sealed_path"
printf 'ANDROID_APK_IDENTITY_BEFORE_DEVICE=PASS\n' >&3
# Release host memory used by the build before starting the virtual device.
if [ -x "$mobile/android/gradlew" ]; then
  (cd "$mobile/android" && timeout 45 ./gradlew --stop) || true
fi
source_stage=emulator-create-avd
printf 'no\n' | avdmanager create avd -n iwxa_mobile_ci -k "$image" --force
printf 'ANDROID_EMULATOR_AVD=CREATED\n' >&3
source_stage=emulator-adb-server
timeout 45 adb start-server
source_stage=emulator-start
export ANDROID_SERIAL=emulator-5554
emulator -avd iwxa_mobile_ci -port 5554 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -memory 6144 -cores 4 >"$root/emulator.log" 2>&1 &
ep=$!
printf 'ANDROID_EMULATOR_PROCESS=STARTED\n' >&3
source_stage=emulator-transport
ready=0
boot=0
until_time=$((SECONDS + 520))
while [ "$SECONDS" -lt "$until_time" ]; do
  if ! kill -0 "$ep" 2>/dev/null; then
    reason=PROCESS_EXITED
    if grep -Eiq 'no space left|insufficient disk|not enough disk' "$root/emulator.log"; then reason=HOST_STORAGE
    elif grep -Eiq 'KVM.*(permission denied|not available)|acceleration.*not supported' "$root/emulator.log"; then reason=HOST_ACCELERATION
    elif grep -Eiq 'address already in use|port.*already in use' "$root/emulator.log"; then reason=HOST_PORT
    fi
    printf 'ANDROID_EMULATOR_PROCESS=%s\n' "$reason" >&3
    exit 1
  fi
  transport="$(timeout 8 adb -s "$ANDROID_SERIAL" get-state 2>/dev/null | tr -d '\r' || true)"
  if [ "$transport" = device ]; then
    if [ "$ready" = 0 ]; then
      printf 'ANDROID_EMULATOR_TRANSPORT=READY\n' >&3
      ready=1
    fi
    source_stage=emulator-android-readiness
    property="$(timeout 8 adb -s "$ANDROID_SERIAL" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
    if [ "$property" = 1 ]; then
      boot=1
      printf 'ANDROID_EMULATOR_ANDROID=READY\n' >&3
      break
    fi
  fi
  sleep 3
done
if [ "$boot" != 1 ]; then
  if [ "$ready" = 0 ]; then printf 'ANDROID_EMULATOR_TRANSPORT=TIMEOUT\n' >&3
  else printf 'ANDROID_EMULATOR_ANDROID=TIMEOUT\n' >&3
  fi
  exit 1
fi
source_stage=emulator-exact-avd
test "$(timeout 8 adb -s "$ANDROID_SERIAL" emu avd name | sed -n '1p' | tr -d '\r')" = iwxa_mobile_ci
printf 'ANDROID_EMULATOR_AVD=VERIFIED\n' >&3
source_stage=emulator-required-page-size
test "$(timeout 8 adb -s "$ANDROID_SERIAL" shell getconf PAGE_SIZE | tr -d '\r')" = 16384
printf 'ANDROID_EMULATOR_16K=PASS\n' >&3
# A boot property alone does not prove PackageManager is accepting commands.
# Require 30 seconds of consecutive successful reads on the same system_server.
wait_for_package_service() {
  local deadline=$((SECONDS+240)) pid='' previous='' stable=0
  while ((SECONDS < deadline)); do
    kill -0 "$ep" 2>/dev/null || return 1
    if pid="$(timeout 8 adb -s "$ANDROID_SERIAL" shell pidof system_server | tr -d '\r')" &&
       [[ "$pid" =~ ^[1-9][0-9]*$ ]] &&
       timeout 10 adb -s "$ANDROID_SERIAL" shell cmd package path android | tr -d '\r' | grep -Eq '^package:/[^[:cntrl:]]+\.apk$' &&
       timeout 10 adb -s "$ANDROID_SERIAL" shell cmd activity get-current-user | tr -d '\r' | grep -qx 0; then
      if [[ "$pid" != "$previous" ]]; then
        previous="$pid"
        stable=$SECONDS
      elif ((SECONDS-stable >= 30)); then
        return 0
      fi
    else
      previous=''
    fi
    sleep 3
  done
  return 1
}
source_stage=emulator-package-service
if ! wait_for_package_service; then
  printf 'ANDROID_PACKAGE_SERVICE=UNAVAILABLE\n' >&3
  exit 1
fi
printf 'ANDROID_PACKAGE_SERVICE=STABLE\n' >&3
installed_package_matches() {
  local package="$1" expected="$2" answer path actual
  case "$package" in ru.iwxa.agent.mobile|ru.iwxa.agent.mobile.test) ;; *) return 2;; esac
  [[ "$expected" =~ ^[a-f0-9]{64}$ ]] || return 2
  answer="$(timeout 20 adb shell pm path "$package" | tr -d '\r')" || return 1
  [[ "$answer" =~ ^package:/data/app/[A-Za-z0-9_./=+~-]+/base\.apk$ ]] || return 1
  path="${answer#package:}"
  actual="$(timeout 75 adb shell sha256sum "$path" | tr -d '\r' | cut -d ' ' -f 1)" || return 1
  [[ "$actual" = "$expected" ]]
}
install_witness() {
  local kind="$1" file="$2" package="$3" note size digest remote_size remote_digest args="" code=0 reason=UNKNOWN
  case "$kind" in APP|TEST) ;; APP_REINSTALL|TEST_REINSTALL) args="-r";; *) return 2;; esac
  source_stage="apk-device-transfer-$kind"
  note="$root/install-$kind.private.log"
  test -s "$file"
  size="$(stat -c %s "$file")"
  [[ "$size" =~ ^[1-9][0-9]{0,10}$ ]]
  digest="$(sha256sum "$file" | cut -d ' ' -f 1)"
  [[ "$digest" =~ ^[a-f0-9]{64}$ ]]
  install_remote="$(timeout 30 adb shell 'umask 077; mktemp -d /data/local/tmp/center-owner-install.XXXXXXXX' | tr -d '\r')"
  [[ "$install_remote" =~ ^/data/local/tmp/center-owner-install\.[[:alnum:]]{8}$ ]]
  printf 'ANDROID_INSTALL_%s=TRANSFER_START\n' "$kind" >&3
  timeout 180 adb push "$file" "$install_remote/package.apk" >"$note" 2>&1 || code=$?
  if [ "$code" -ne 0 ]; then
    if [ "$code" = 124 ]; then reason=TRANSFER_TIMEOUT
    elif grep -Eiq 'no space left|insufficient storage' "$note"; then reason=TRANSFER_STORAGE
    else reason=TRANSFER_FAILED
    fi
    printf 'ANDROID_INSTALL_%s=%s\n' "$kind" "$reason" >&3
    return "$code"
  fi
  source_stage="apk-device-hash-$kind"
  remote_size="$(timeout 45 adb shell stat -c %s "$install_remote/package.apk" | tr -d '\r')"
  remote_digest="$(timeout 75 adb shell sha256sum "$install_remote/package.apk" | tr -d '\r' | cut -d ' ' -f 1)"
  if [[ "$remote_size" != "$size" || "$remote_digest" != "$digest" ]]; then
    printf 'ANDROID_INSTALL_%s=TRANSFER_DIGEST_MISMATCH\n' "$kind" >&3
    return 1
  fi
  printf 'ANDROID_INSTALL_%s=DEVICE_BYTES_VERIFIED\n' "$kind" >&3
  source_stage="install-exact-$kind"
  # PackageManager opens the already hash-verified local APK by path. This
  # avoids an adb/shell stdin stream, without special install privileges.
  printf 'ANDROID_INSTALL_%s=STAGED_FILE_PATH\n' "$kind" >&3
  timeout 180 adb shell -T pm install $args "$install_remote/package.apk" >"$note" 2>&1 || code=$?
  if [ "$code" -ne 0 ] || ! tr -d '\r' <"$note" | grep -qx Success; then
    if [ "$code" = 20 ]; then reason=SERVICE_UNAVAILABLE
    elif [ "$code" = 224 ]; then reason=SERVICE_DISCONNECTED
    elif [ "$code" = 124 ]; then reason=TIMEOUT
    elif grep -Eiq 'device offline|no devices|device .*not found|transport error|closed connection' "$note"; then reason=TRANSPORT
    elif grep -Ei 'INSTALL_FAILED_INSUFFICIENT_STORAGE|no space left' "$note" >/dev/null; then reason=STORAGE
    elif grep -Eq 'INSTALL_FAILED_NO_MATCHING_ABIS|INSTALL_FAILED_CPU_ABI_INCOMPATIBLE' "$note"; then reason=ABI
    elif grep -Eq 'INSTALL_FAILED_UPDATE_INCOMPATIBLE|INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES' "$note"; then reason=SIGNATURE
    elif grep -Eq 'INSTALL_PARSE_FAILED_|INSTALL_FAILED_INVALID_APK' "$note"; then reason=INVALID_APK
    elif grep -Eq 'INSTALL_FAILED_ALREADY_EXISTS|INSTALL_FAILED_VERSION_DOWNGRADE' "$note"; then reason=EXISTING_PACKAGE
    elif grep -q 'INSTALL_FAILED_TEST_ONLY' "$note"; then reason=TEST_ONLY
    elif grep -Eq 'INSTALL_FAILED_[A-Z0-9_]+' "$note"; then reason=PACKAGE_MANAGER
    elif grep -Eiq 'failed to (read|open|write)|broken pipe|file not found|permission denied' "$note"; then reason=INPUT_STREAM
    fi
    printf 'ANDROID_INSTALL_%s=%s\n' "$kind" "$reason" >&3
    return "$((code == 0 ? 1 : code))"
  fi
  if ! installed_package_matches "$package" "$digest"; then
    printf 'ANDROID_INSTALL_%s=INSTALLED_BYTES_NOT_VERIFIED\n' "$kind" >&3
    return 1
  fi
  printf 'ANDROID_INSTALL_%s=INSTALLED_BYTES_VERIFIED\n' "$kind" >&3
  timeout 20 adb shell rm -f "$install_remote/package.apk"
  timeout 20 adb shell rmdir "$install_remote"
  install_remote=''
  printf 'ANDROID_INSTALL_%s=PASS\n' "$kind" >&3
}
install_witness APP "$apk" ru.iwxa.agent.mobile
install_witness TEST "$testapk" ru.iwxa.agent.mobile.test
source_stage=project-wake
probe_log="$root/project-wake.private.log"
if timeout 750 adb shell am instrument -w -r -e projectWake emulator -e class 'ru.iwxa.agent.mobile.OriginalWorkBackgroundInstalledTest#projectWake' ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$probe_log" 2>&1 && grep -Eq '^OK \(1 test\)[[:space:]]*
main_result=0
main_log="$root/installed-main.log"
main_crash_fresh=0
if timeout 15 adb logcat -c -b crash >/dev/null 2>&1; then main_crash_fresh=1; fi
IWXA_OWNER_CATALOG_SEPARATE=1 npm run qualify:release -- --installed-only --local-vision --local-speech --local-tts >"$main_log" 2>&1 || main_result=$?
apk_identity_changed=0
if assert_apk_pair_unchanged; then
  printf 'ANDROID_APK_IDENTITY_AFTER_CONNECTED=PASS\n' >&3
else
  printf 'ANDROID_APK_IDENTITY_AFTER_CONNECTED=CHANGED\n' >&3
  apk_identity_changed=1
fi
if [ "$main_result" = 0 ]; then
  printf 'INSTALLED_MAIN_SUITE=PASS\n' >&3
else
  printf 'INSTALLED_MAIN_SUITE=FAIL\n' >&3
  main_markers="$root/installed-main.markers"
  python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/diagnostic-markers.py" "$main_log" "$mobile/android/app/build/outputs/androidTest-results/connected" installed-main-suite >"$main_markers" 2>/dev/null || true
  cat "$main_markers" >&3
  timeout 15 adb logcat -d -b crash >"$root/installed-main.crash.private.log" 2>&1 || true
  if [ "$main_crash_fresh" = 1 ]; then
    python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/crash-category.py" "$root/installed-main.crash.private.log" >&3 2>/dev/null || true
  else
    printf 'ANDROID_MAIN_CRASH_MODULE=BUFFER_NOT_ISOLATED\n' >&3
  fi
  for signature in SIGSEGV SIGABRT SIGBUS SIGILL OutOfMemoryError; do
    if grep -qw "$signature" "$root/installed-main.crash.private.log"; then
      printf 'ANDROID_MAIN_CRASH_SIGNATURE=%s\n' "$signature" >&3
    fi
  done
fi
# The catalog invocation is mandatory, not a skip: it uses real weights from
# the existing pinned catalog, in the same installed candidate, on the emulator.
# No physical-device performance claim is made.
source_stage=installed-catalog-fetch
catalog_model="$root/catalog-owner-model.gguf"
catalog_filename='10000000-0000-4000-8000-000000000001_qwen2.5-0.5b-instruct-q4_k_m.gguf'
catalog_url='https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/6dd44a1fb35d11b5d1b28902876ce3cc9e882d0e/qwen2.5-0.5b-instruct-q4_k_m.gguf'
catalog_digest='74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
catalog_bytes=491400032
verified=0
for variant in '' '?download=true'; do
  rm -f "$catalog_model.part"
  if ! get "$catalog_url$variant" "$catalog_model.part"; then
    printf 'INSTALLED_REAL_CATALOG_INPUT=TRANSPORT_FAIL\n' >&3
  elif [[ "$(stat -c %s "$catalog_model.part")" != "$catalog_bytes" ]]; then
    printf 'INSTALLED_REAL_CATALOG_INPUT=HOST_SIZE_FAIL\n' >&3
  elif ! verify_sha "$catalog_digest" "$catalog_model.part"; then
    printf 'INSTALLED_REAL_CATALOG_INPUT=HOST_SHA_FAIL\n' >&3
  else
    mv "$catalog_model.part" "$catalog_model"
    verified=1
    break
  fi
done
rm -f "$catalog_model.part"
test "$verified" = 1
printf 'INSTALLED_REAL_CATALOG_INPUT=HOST_VERIFIED\n' >&3
source_stage=installed-catalog-reinstall
# Gradle connected instrumentation owns its app installations and may remove
# them at teardown. Reinstall the exact already verified APK pair before
# the separate mandatory real model test. Do not rely on prior app state.
install_witness APP_REINSTALL "$apk" ru.iwxa.agent.mobile
install_witness TEST_REINSTALL "$testapk" ru.iwxa.agent.mobile.test
printf 'INSTALLED_REAL_CATALOG_INPUT=EXACT_APK_REINSTALLED\n' >&3
source_stage=installed-catalog-clear
timeout 45 adb shell pm clear ru.iwxa.agent.mobile | tr -d '\r' | grep -qx Success
source_stage=installed-catalog-stage
test "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1
source_stage=installed-catalog-device-temp
catalog_remote="$(timeout 30 adb shell 'mktemp -d /data/local/tmp/center-owner-model.XXXXXXXX' | tr -d '\r')"
[[ "$catalog_remote" =~ ^/data/local/tmp/center-owner-model\.[[:alnum:]]{8}$ ]]
source_stage=installed-catalog-push
timeout 300 adb push "$catalog_model" "$catalog_remote/weights.gguf"
source_stage=installed-catalog-app-copy
timeout 240 adb shell -T "run-as ru.iwxa.agent.mobile sh -c 'umask 077; mkdir -p no_backup/gguf && cat > no_backup/gguf/$catalog_filename' < '$catalog_remote/weights.gguf'"
timeout 30 adb shell rm -rf "$catalog_remote"
catalog_remote=''
printf 'INSTALLED_REAL_CATALOG_INPUT=DEVICE_STAGED\n' >&3
source_stage=installed-catalog-device-size
catalog_device_bytes="$(timeout 60 adb shell run-as ru.iwxa.agent.mobile stat -c %s "no_backup/gguf/$catalog_filename" | tr -d '\r')"
test "$catalog_device_bytes" = "$catalog_bytes"
source_stage=installed-catalog-device-sha
catalog_sha="$(timeout 90 adb shell run-as ru.iwxa.agent.mobile sha256sum "no_backup/gguf/$catalog_filename" | tr -d '\r' | cut -d ' ' -f 1)"
test "$catalog_sha" = "$catalog_digest"
rm -f "$catalog_model"
printf 'INSTALLED_REAL_CATALOG_INPUT=DEVICE_VERIFIED\n' >&3
source_stage=installed-real-catalog
catalog_result=0
catalog_report="$root/installed-real-catalog.private.log"
timeout 1300 adb shell am instrument -w -r -e class 'ru.iwxa.agent.mobile.InstalledRouteTest#installedCatalogTextModel' -e iwxaCatalogKey light -e iwxaCatalogMode compact ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner > "$catalog_report" 2>&1 || catalog_result=$?
if [ "$catalog_result" = 0 ] && grep -Eq '^OK \(1 test\)[[:space:]]*$' "$catalog_report" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$catalog_report" && grep -Eq '^INSTRUMENTATION_STATUS: iwxa_catalog_product_cpu=PASS[[:space:]]*$' "$catalog_report"; then
  printf 'INSTALLED_REAL_CATALOG=PASS\n' >&3
else
  printf 'INSTALLED_REAL_CATALOG=FAIL\n' >&3
  grep -Eo '(CATALOG_[A-Z_]{3,50}|INSTRUMENTATION_FAILED|Process crashed)' "$catalog_report" | sort -u | head -15 >&3 || true
  catalog_result=1
fi
adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
if [ "$main_result" != 0 ]; then
  # Additional observation only; the original mandatory suite never becomes green here.
  if test -s "$root/installed-main.markers"; then
    source_stage=installed-clean-ui-diagnostic
    # Replay the observed files/history failures from cleared app data.
    # Isolated outcomes never override the mandatory result.
    for testcase in installedFilesUsability installedMobileUsability installedHistoryBackUsability embeddedBrowserOpensAndCloses; do
      adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
      case "$testcase" in
        installedFilesUsability) diagnostic=FILES ;;
        installedMobileUsability) diagnostic=HISTORY_BACK ;;
        installedHistoryBackUsability) diagnostic=NESTED_OPEN ;;
        embeddedBrowserOpensAndCloses) diagnostic=BROWSER_TABS ;;
        *) exit 1 ;;
      esac
      ui_note="$root/isolated-$diagnostic.private.log"
      ui_result=0
      ui_crash_fresh=0
      if timeout 15 adb logcat -c -b crash >/dev/null 2>&1; then ui_crash_fresh=1; fi
      timeout 360 adb shell am instrument -w -r -e iwxaHistoryTouchWitness true -e class "ru.iwxa.agent.mobile.InstalledRouteTest#$testcase" ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$ui_note" 2>&1 || ui_result=$?
      if [ "$ui_result" = 0 ] && grep -Eq '^OK \(1 test\)[[:space:]]*$' "$ui_note" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$ui_note"; then
        printf 'ANDROID_ISOLATED_UI_%s=PASS\n' "$diagnostic" >&3
      else
        printf 'ANDROID_ISOLATED_UI_%s=FAIL\n' "$diagnostic" >&3
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_route_stage=UX_[A-Z0-9_]{1,48}$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_route_stage=/ANDROID_ISOLATED_UI_${diagnostic}_STAGE=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_TRUSTED_CLICK|TRUSTED_TARGET|TRUSTED_OTHER|NO_OBSERVATION)$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=/ANDROID_ISOLATED_UI_${diagnostic}_TAP=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_pointer_evidence=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_POINTER|DOWN_TARGET|DOWN_OTHER|UP_TARGET|UP_OTHER|CANCELLED)$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_pointer_evidence=/ANDROID_ISOLATED_UI_${diagnostic}_POINTER=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_window_touch=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_WINDOW_TOUCH|DOWN_IN_WEBVIEW|DOWN_OUTSIDE_WEBVIEW|UP_FROM_WEBVIEW|UP_OUTSIDE_WEBVIEW|WINDOW_CANCELLED)$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_window_touch=/ANDROID_ISOLATED_UI_${diagnostic}_WINDOW_TOUCH=/" >&3 || true
        if [ "$diagnostic" = BROWSER_TABS ]; then
          grep -Eo 'NATIVE_BROWSER_(CLOSE_NOT_FOUND|NEW_TAB|TAB_COUNT|TAB_LIST|TAB_CLOSE)' "$ui_note" | sort -u | sed 's/^/ANDROID_ISOLATED_UI_BROWSER_STAGE=/' >&3 || true
        fi
        if [ "$ui_crash_fresh" = 1 ]; then
          ui_crash="$root/isolated-$diagnostic.crash.private.log"
          timeout 15 adb logcat -d -b crash >"$ui_crash" 2>&1 || true
          python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/crash-category.py" "$ui_crash" 2>/dev/null | sed "s/^ANDROID_MAIN_CRASH_MODULE=/ANDROID_ISOLATED_UI_${diagnostic}_CRASH_MODULE=/" >&3 || true
        fi
      fi
    done
    adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
    timeout 15 adb logcat -c -b crash >/dev/null 2>&1 || true
    source_stage=installed-native-fixture-diagnostic
    fixture_stage_lines() {
      tr -d '\r' | grep -E '^INSTRUMENTATION_STATUS: iwxa_route_stage=LLAMA_[A-Z0-9_]{1,48}$' | sed 's/^INSTRUMENTATION_STATUS: iwxa_route_stage=/ANDROID_FIXTURE_STAGE=/'
    }
    fixture_passed() {
      grep -Eq '^OK \(1 test\)[[:space:]]*$' "$1" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$1"
    }
    fixture_example="$root/fixture-format-example.private.log"
    for newline in '\n' '\r\n'; do
      printf '%s%b%s%b%s%b' 'INSTRUMENTATION_STATUS: iwxa_route_stage=LLAMA_LOAD' "$newline" 'OK (1 test)' "$newline" 'INSTRUMENTATION_CODE: -1' "$newline" >"$fixture_example"
      test "$(fixture_stage_lines <"$fixture_example")" = ANDROID_FIXTURE_STAGE=LLAMA_LOAD
      fixture_passed "$fixture_example"
      printf '%s%b%s%b%s%b' 'INSTRUMENTATION_STATUS: iwxa_route_stage=LLAMA_LOAD not-allowed' "$newline" 'FAILURES!!!' "$newline" 'INSTRUMENTATION_CODE: -1' "$newline" >"$fixture_example"
      if fixture_passed "$fixture_example" || fixture_stage_lines <"$fixture_example" >/dev/null; then exit 1; fi
    done
    fixture_log="$root/installed-native-fixture.private.log"
    fixture_result=0
    timeout 1450 adb shell am instrument -w -r -e class 'ru.iwxa.agent.mobile.InstalledRouteTest#originalLlamaGeneratesFromInstalledApp' ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$fixture_log" 2>&1 || fixture_result=$?
    if [ "$fixture_result" = 0 ] && fixture_passed "$fixture_log"; then
      printf 'INSTALLED_FIXTURE_DIAGNOSTIC=PASS\n' >&3
    else
      printf 'INSTALLED_FIXTURE_DIAGNOSTIC=FAIL\n' >&3
      fixture_stage_lines <"$fixture_log" | tail -5 >&3 || true
      timeout 15 adb logcat -d -b crash >"$root/installed-fixture.crash.private.log" 2>&1 || true
      for signature in SIGSEGV SIGABRT SIGBUS SIGILL OutOfMemoryError; do
        if grep -qw "$signature" "$root/installed-fixture.crash.private.log"; then
          printf 'ANDROID_FIXTURE_CRASH_SIGNATURE=%s\n' "$signature" >&3
        fi
      done
    fi
  fi
  source_stage=installed-main-suite
  exit "$main_result"
fi
if [ "$catalog_result" != 0 ]; then exit "$catalog_result"; fi
for phase in native-vision-only native-speech-only native-tts-only native-voice-dialogue-only navigation-draft-only; do
  source_stage="installed-$phase"
  adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
  python qualification/installed-t3-route.py "$ANDROID_HOME/platform-tools/adb" "--$phase"
done
for phase in device device-fast device-edit; do
  source_stage="graphics-$phase"
  adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
  python qualification/image_qualification.py "$phase" "$ANDROID_HOME/platform-tools/adb" .native-inputs/iwxa-image
done
printf 'INSTALLED_QA_SELECTED_ROUTES=PASS\n' >&3
source_stage=verify-tested-envelope
verify_sha "$sealed_sha" "$sealed_path"
test "$apk_identity_changed" = 0
assert_apk_pair_unchanged
installed_package_matches ru.iwxa.agent.mobile "$apk_build_sha"
installed_package_matches ru.iwxa.agent.mobile.test "$testapk_build_sha"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$testapk"
printf 'ANDROID_APK_IDENTITY_AFTER_QUALIFICATION=PASS\n' >&3
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
 "$probe_log" && ! grep -Eq 'INSTRUMENTATION_STATUS_CODE: -[234]' "$probe_log"; then
  echo 'ANDROID_PROJECT_WAKE=PASS' >&3
  project_result=0
else
  echo 'ANDROID_PROJECT_WAKE=FAILED' >&3
  project_result=1
fi
adb shell pm clear ru.iwxa.agent.mobile >/dev/null
source_stage=installed-main-suite
main_result=0
main_log="$root/installed-main.log"
main_crash_fresh=0
if timeout 15 adb logcat -c -b crash >/dev/null 2>&1; then main_crash_fresh=1; fi
IWXA_OWNER_CATALOG_SEPARATE=1 npm run qualify:release -- --installed-only --local-vision --local-speech --local-tts >"$main_log" 2>&1 || main_result=$?
apk_identity_changed=0
if assert_apk_pair_unchanged; then
  printf 'ANDROID_APK_IDENTITY_AFTER_CONNECTED=PASS\n' >&3
else
  printf 'ANDROID_APK_IDENTITY_AFTER_CONNECTED=CHANGED\n' >&3
  apk_identity_changed=1
fi
if [ "$main_result" = 0 ]; then
  printf 'INSTALLED_MAIN_SUITE=PASS\n' >&3
else
  printf 'INSTALLED_MAIN_SUITE=FAIL\n' >&3
  main_markers="$root/installed-main.markers"
  python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/diagnostic-markers.py" "$main_log" "$mobile/android/app/build/outputs/androidTest-results/connected" installed-main-suite >"$main_markers" 2>/dev/null || true
  cat "$main_markers" >&3
  timeout 15 adb logcat -d -b crash >"$root/installed-main.crash.private.log" 2>&1 || true
  if [ "$main_crash_fresh" = 1 ]; then
    python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/crash-category.py" "$root/installed-main.crash.private.log" >&3 2>/dev/null || true
  else
    printf 'ANDROID_MAIN_CRASH_MODULE=BUFFER_NOT_ISOLATED\n' >&3
  fi
  for signature in SIGSEGV SIGABRT SIGBUS SIGILL OutOfMemoryError; do
    if grep -qw "$signature" "$root/installed-main.crash.private.log"; then
      printf 'ANDROID_MAIN_CRASH_SIGNATURE=%s\n' "$signature" >&3
    fi
  done
fi
# The catalog invocation is mandatory, not a skip: it uses real weights from
# the existing pinned catalog, in the same installed candidate, on the emulator.
# No physical-device performance claim is made.
source_stage=installed-catalog-fetch
catalog_model="$root/catalog-owner-model.gguf"
catalog_filename='10000000-0000-4000-8000-000000000001_qwen2.5-0.5b-instruct-q4_k_m.gguf'
catalog_url='https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/6dd44a1fb35d11b5d1b28902876ce3cc9e882d0e/qwen2.5-0.5b-instruct-q4_k_m.gguf'
catalog_digest='74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
catalog_bytes=491400032
verified=0
for variant in '' '?download=true'; do
  rm -f "$catalog_model.part"
  if ! get "$catalog_url$variant" "$catalog_model.part"; then
    printf 'INSTALLED_REAL_CATALOG_INPUT=TRANSPORT_FAIL\n' >&3
  elif [[ "$(stat -c %s "$catalog_model.part")" != "$catalog_bytes" ]]; then
    printf 'INSTALLED_REAL_CATALOG_INPUT=HOST_SIZE_FAIL\n' >&3
  elif ! verify_sha "$catalog_digest" "$catalog_model.part"; then
    printf 'INSTALLED_REAL_CATALOG_INPUT=HOST_SHA_FAIL\n' >&3
  else
    mv "$catalog_model.part" "$catalog_model"
    verified=1
    break
  fi
done
rm -f "$catalog_model.part"
test "$verified" = 1
printf 'INSTALLED_REAL_CATALOG_INPUT=HOST_VERIFIED\n' >&3
source_stage=installed-catalog-reinstall
# Gradle connected instrumentation owns its app installations and may remove
# them at teardown. Reinstall the exact already verified APK pair before
# the separate mandatory real model test. Do not rely on prior app state.
install_witness APP_REINSTALL "$apk" ru.iwxa.agent.mobile
install_witness TEST_REINSTALL "$testapk" ru.iwxa.agent.mobile.test
printf 'INSTALLED_REAL_CATALOG_INPUT=EXACT_APK_REINSTALLED\n' >&3
source_stage=installed-catalog-clear
timeout 45 adb shell pm clear ru.iwxa.agent.mobile | tr -d '\r' | grep -qx Success
source_stage=installed-catalog-stage
test "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1
source_stage=installed-catalog-device-temp
catalog_remote="$(timeout 30 adb shell 'mktemp -d /data/local/tmp/center-owner-model.XXXXXXXX' | tr -d '\r')"
[[ "$catalog_remote" =~ ^/data/local/tmp/center-owner-model\.[[:alnum:]]{8}$ ]]
source_stage=installed-catalog-push
timeout 300 adb push "$catalog_model" "$catalog_remote/weights.gguf"
source_stage=installed-catalog-app-copy
timeout 240 adb shell -T "run-as ru.iwxa.agent.mobile sh -c 'umask 077; mkdir -p no_backup/gguf && cat > no_backup/gguf/$catalog_filename' < '$catalog_remote/weights.gguf'"
timeout 30 adb shell rm -rf "$catalog_remote"
catalog_remote=''
printf 'INSTALLED_REAL_CATALOG_INPUT=DEVICE_STAGED\n' >&3
source_stage=installed-catalog-device-size
catalog_device_bytes="$(timeout 60 adb shell run-as ru.iwxa.agent.mobile stat -c %s "no_backup/gguf/$catalog_filename" | tr -d '\r')"
test "$catalog_device_bytes" = "$catalog_bytes"
source_stage=installed-catalog-device-sha
catalog_sha="$(timeout 90 adb shell run-as ru.iwxa.agent.mobile sha256sum "no_backup/gguf/$catalog_filename" | tr -d '\r' | cut -d ' ' -f 1)"
test "$catalog_sha" = "$catalog_digest"
rm -f "$catalog_model"
printf 'INSTALLED_REAL_CATALOG_INPUT=DEVICE_VERIFIED\n' >&3
source_stage=installed-real-catalog
catalog_result=0
catalog_report="$root/installed-real-catalog.private.log"
timeout 1300 adb shell am instrument -w -r -e class 'ru.iwxa.agent.mobile.InstalledRouteTest#installedCatalogTextModel' -e iwxaCatalogKey light -e iwxaCatalogMode compact ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner > "$catalog_report" 2>&1 || catalog_result=$?
if [ "$catalog_result" = 0 ] && grep -Eq '^OK \(1 test\)[[:space:]]*$' "$catalog_report" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$catalog_report" && grep -Eq '^INSTRUMENTATION_STATUS: iwxa_catalog_product_cpu=PASS[[:space:]]*$' "$catalog_report"; then
  printf 'INSTALLED_REAL_CATALOG=PASS\n' >&3
else
  printf 'INSTALLED_REAL_CATALOG=FAIL\n' >&3
  grep -Eo '(CATALOG_[A-Z_]{3,50}|INSTRUMENTATION_FAILED|Process crashed)' "$catalog_report" | sort -u | head -15 >&3 || true
  catalog_result=1
fi
adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
if [ "$main_result" != 0 ]; then
  # Additional observation only; the original mandatory suite never becomes green here.
  if test -s "$root/installed-main.markers"; then
    source_stage=installed-clean-ui-diagnostic
    # Replay the observed files/history failures from cleared app data.
    # Isolated outcomes never override the mandatory result.
    for testcase in installedFilesUsability installedMobileUsability installedHistoryBackUsability embeddedBrowserOpensAndCloses; do
      adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
      case "$testcase" in
        installedFilesUsability) diagnostic=FILES ;;
        installedMobileUsability) diagnostic=HISTORY_BACK ;;
        installedHistoryBackUsability) diagnostic=NESTED_OPEN ;;
        embeddedBrowserOpensAndCloses) diagnostic=BROWSER_TABS ;;
        *) exit 1 ;;
      esac
      ui_note="$root/isolated-$diagnostic.private.log"
      ui_result=0
      ui_crash_fresh=0
      if timeout 15 adb logcat -c -b crash >/dev/null 2>&1; then ui_crash_fresh=1; fi
      timeout 360 adb shell am instrument -w -r -e iwxaHistoryTouchWitness true -e class "ru.iwxa.agent.mobile.InstalledRouteTest#$testcase" ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$ui_note" 2>&1 || ui_result=$?
      if [ "$ui_result" = 0 ] && grep -Eq '^OK \(1 test\)[[:space:]]*$' "$ui_note" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$ui_note"; then
        printf 'ANDROID_ISOLATED_UI_%s=PASS\n' "$diagnostic" >&3
      else
        printf 'ANDROID_ISOLATED_UI_%s=FAIL\n' "$diagnostic" >&3
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_route_stage=UX_[A-Z0-9_]{1,48}$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_route_stage=/ANDROID_ISOLATED_UI_${diagnostic}_STAGE=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_TRUSTED_CLICK|TRUSTED_TARGET|TRUSTED_OTHER|NO_OBSERVATION)$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=/ANDROID_ISOLATED_UI_${diagnostic}_TAP=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_pointer_evidence=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_POINTER|DOWN_TARGET|DOWN_OTHER|UP_TARGET|UP_OTHER|CANCELLED)$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_pointer_evidence=/ANDROID_ISOLATED_UI_${diagnostic}_POINTER=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_window_touch=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_WINDOW_TOUCH|DOWN_IN_WEBVIEW|DOWN_OUTSIDE_WEBVIEW|UP_FROM_WEBVIEW|UP_OUTSIDE_WEBVIEW|WINDOW_CANCELLED)$' | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_window_touch=/ANDROID_ISOLATED_UI_${diagnostic}_WINDOW_TOUCH=/" >&3 || true
        if [ "$diagnostic" = BROWSER_TABS ]; then
          grep -Eo 'NATIVE_BROWSER_(CLOSE_NOT_FOUND|NEW_TAB|TAB_COUNT|TAB_LIST|TAB_CLOSE)' "$ui_note" | sort -u | sed 's/^/ANDROID_ISOLATED_UI_BROWSER_STAGE=/' >&3 || true
        fi
        if [ "$ui_crash_fresh" = 1 ]; then
          ui_crash="$root/isolated-$diagnostic.crash.private.log"
          timeout 15 adb logcat -d -b crash >"$ui_crash" 2>&1 || true
          python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/crash-category.py" "$ui_crash" 2>/dev/null | sed "s/^ANDROID_MAIN_CRASH_MODULE=/ANDROID_ISOLATED_UI_${diagnostic}_CRASH_MODULE=/" >&3 || true
        fi
      fi
    done
    adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
    timeout 15 adb logcat -c -b crash >/dev/null 2>&1 || true
    source_stage=installed-native-fixture-diagnostic
    fixture_stage_lines() {
      tr -d '\r' | grep -E '^INSTRUMENTATION_STATUS: iwxa_route_stage=LLAMA_[A-Z0-9_]{1,48}$' | sed 's/^INSTRUMENTATION_STATUS: iwxa_route_stage=/ANDROID_FIXTURE_STAGE=/'
    }
    fixture_passed() {
      grep -Eq '^OK \(1 test\)[[:space:]]*$' "$1" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$1"
    }
    fixture_example="$root/fixture-format-example.private.log"
    for newline in '\n' '\r\n'; do
      printf '%s%b%s%b%s%b' 'INSTRUMENTATION_STATUS: iwxa_route_stage=LLAMA_LOAD' "$newline" 'OK (1 test)' "$newline" 'INSTRUMENTATION_CODE: -1' "$newline" >"$fixture_example"
      test "$(fixture_stage_lines <"$fixture_example")" = ANDROID_FIXTURE_STAGE=LLAMA_LOAD
      fixture_passed "$fixture_example"
      printf '%s%b%s%b%s%b' 'INSTRUMENTATION_STATUS: iwxa_route_stage=LLAMA_LOAD not-allowed' "$newline" 'FAILURES!!!' "$newline" 'INSTRUMENTATION_CODE: -1' "$newline" >"$fixture_example"
      if fixture_passed "$fixture_example" || fixture_stage_lines <"$fixture_example" >/dev/null; then exit 1; fi
    done
    fixture_log="$root/installed-native-fixture.private.log"
    fixture_result=0
    timeout 1450 adb shell am instrument -w -r -e class 'ru.iwxa.agent.mobile.InstalledRouteTest#originalLlamaGeneratesFromInstalledApp' ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$fixture_log" 2>&1 || fixture_result=$?
    if [ "$fixture_result" = 0 ] && fixture_passed "$fixture_log"; then
      printf 'INSTALLED_FIXTURE_DIAGNOSTIC=PASS\n' >&3
    else
      printf 'INSTALLED_FIXTURE_DIAGNOSTIC=FAIL\n' >&3
      fixture_stage_lines <"$fixture_log" | tail -5 >&3 || true
      timeout 15 adb logcat -d -b crash >"$root/installed-fixture.crash.private.log" 2>&1 || true
      for signature in SIGSEGV SIGABRT SIGBUS SIGILL OutOfMemoryError; do
        if grep -qw "$signature" "$root/installed-fixture.crash.private.log"; then
          printf 'ANDROID_FIXTURE_CRASH_SIGNATURE=%s\n' "$signature" >&3
        fi
      done
    fi
  fi
  source_stage=installed-main-suite
  exit "$main_result"
fi
if [ "$catalog_result" != 0 ]; then exit "$catalog_result"; fi
for phase in native-vision-only native-speech-only native-tts-only native-voice-dialogue-only navigation-draft-only; do
  source_stage="installed-$phase"
  adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
  python qualification/installed-t3-route.py "$ANDROID_HOME/platform-tools/adb" "--$phase"
done
for phase in device device-fast device-edit; do
  source_stage="graphics-$phase"
  adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
  python qualification/image_qualification.py "$phase" "$ANDROID_HOME/platform-tools/adb" .native-inputs/iwxa-image
done
printf 'INSTALLED_QA_SELECTED_ROUTES=PASS\n' >&3
source_stage=verify-tested-envelope
verify_sha "$sealed_sha" "$sealed_path"
test "$apk_identity_changed" = 0
assert_apk_pair_unchanged
installed_package_matches ru.iwxa.agent.mobile "$apk_build_sha"
installed_package_matches ru.iwxa.agent.mobile.test "$testapk_build_sha"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$testapk"
printf 'ANDROID_APK_IDENTITY_AFTER_QUALIFICATION=PASS\n' >&3
printf 'ENCRYPTED_APK_READY=PASS\n' >&3

if [ "$phase" = qualify ]; then test "$project_result" = 0; fi
