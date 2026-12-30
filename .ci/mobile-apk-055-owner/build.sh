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
get() {
  local opts=(-fLsS --proto '=https' --proto-redir '=https' --connect-timeout 20 --max-time 240 --retry 2)
  if curl "${opts[@]}" "$1" -o "$2"; then return 0; fi
  [[ "$1" =~ ^https://raw\.githubusercontent\.com/Faust-S/Center/([a-f0-9]{40})/(.+)$ ]] || return 1
  local revision="${BASH_REMATCH[1]}" item="${BASH_REMATCH[2]}"
  curl "${opts[@]}" -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repos/Faust-S/Center/contents/$item?ref=$revision" -o "$2"
}
verify_sha() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
image='system-images;android-35;google_apis_ps16k;x86_64'
if [ "$phase" = assemble ]; then
source_stage=media-build-tools
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  apt_opts=(-o Acquire::Retries=2 -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o Acquire::ForceIPv4=true)
  if test -s /etc/apt/sources.list.d/ubuntu.sources; then
    apt_opts+=(-o Dir::Etc::sourcelist=/etc/apt/sources.list.d/ubuntu.sources -o Dir::Etc::sourceparts=-)
  fi
  source_stage=ubuntu-index
  timeout 600 sudo apt-get "${apt_opts[@]}" update
  source_stage=ubuntu-ffmpeg
  timeout 600 sudo apt-get "${apt_opts[@]}" install -y --no-install-recommends ffmpeg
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
source_stage=wheel-fetch-script
get "$public/fetch.py" "$root/fetch.py"
source_stage=wheel-verify-script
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
    npm run qualify:release -- --owner-arm64 --fetch-public-inputs --unsigned-release >"$output" 2>&1 || rc=$?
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
fi
source_stage=seal-release
apk="$mobile/android/app/build/outputs/apk/release/app-release-unsigned.apk"
test -s "$apk"
ci="$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner"
verify_sha af691503f28a7ad5899b38a4d0e756e9c5558f56d20fa1226524e05ab10632d8 "$ci/owner.pub.pem"
out="$RUNNER_TEMP/mobile-apk-055-encrypted"
mkdir -p "$out"
python - "$ci" "$apk" "$out" >&3 <<'PY'
import sys,os
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import delivery_crypto as d
assert d.PIN==os.environ["PIN"] and d.TREE==os.environ["TREE"]
apk=Path(sys.argv[2])
_,sha=d.encrypt_file(apk,Path(sys.argv[3])/'IWXA-Mobile-Agent-0.5.7.1.apk.iwxae',(Path(sys.argv[1])/'owner.pub.pem').read_bytes())
print("APK_BYTES="+str(apk.stat().st_size))
print("APK_CIPHER_SHA256="+sha)
PY
