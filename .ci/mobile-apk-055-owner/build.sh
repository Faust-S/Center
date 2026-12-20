#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$RUNNER_TEMP/mobile-owner-055"
src="$root/source"
mobile="$src/mobile"
source_stage=host
ep=''
catalog_remote=''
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
  if [[ "$ep" =~ ^[0-9]+$ ]]; then kill "$ep" 2>/dev/null; fi
  exit "$code"
}
trap finish EXIT
exec >"$root/build.log" 2>&1
test -d "$src/.git" && test -d "$root/t3-source/.git"
test "$(git -C "$src" rev-parse HEAD)" = "$PIN"
test "$(git -C "$src" rev-parse 'HEAD^{tree}')" = "$TREE"
test -z "$(git -C "$src" status --porcelain)"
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
image='system-images;android-35;google_apis_ps16k;x86_64'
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
source_stage=arm-wheel-compile
export CIBW_TEST_SKIP='*'
export CIBW_ENVIRONMENT_ANDROID="CARGO_NET_RETRY=4 RUSTFLAGS='-C link-arg=-Wl,-z,max-page-size=16384 -C link-arg=-Wl,-z,common-page-size=16384'"
compile_arm_wheel() {
  local output
  output=$(mktemp -d "$root/arm-wheel-output.XXXXXXXX") || return "$?"
  python -m cibuildwheel --only cp313-android_arm64_v8a --output-dir "$output" upstream/rpds_py-2026.5.1 || return "$?"
  local wheels=("$output"/*.whl)
  test "${#wheels[@]}" = 1 && test -f "${wheels[0]}" && mv -- "${wheels[0]}" wheelhouse/
}
retry_arm_public_download compile_arm_wheel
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
cd "$mobile"
npm run qualify:release -- --assemble-device --fetch-public-inputs --local-image --local-vision --local-speech --local-tts
apk="$mobile/android/app/build/outputs/apk/debug/app-debug.apk"
testapk="$mobile/android/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"
test -s "$apk" && test -s "$testapk"
source_stage=apk-signature-and-abis
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$testapk"
python - "$apk" <<'PY'
import sys,zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    names=set(z.namelist())
    assert {"assets/public/app.js","assets/iwxa-original-python-core.zip","lib/arm64-v8a/libpython3.13.so","lib/x86_64/libpython3.13.so"}<=names
PY
printf 'APK_ASSEMBLED=PASS\n' >&3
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
install_witness() {
  local kind="$1" file="$2" package="$3" code=0 reason note
  case "$kind" in APP|TEST) ;; *) return 2 ;; esac
  source_stage="install-exact-$kind"
  note="$root/install-$kind.private.log"
  printf 'ANDROID_INSTALL_%s=START\n' "$kind" >&3
  timeout 180 adb install "$file" >"$note" 2>&1 || code=$?
  if [ "$code" -ne 0 ]; then
    reason=UNKNOWN
    if [ "$code" = 124 ]; then reason=TIMEOUT
    elif grep -Eiq 'device offline|no devices|device .*not found|transport error|closed connection' "$note"; then reason=TRANSPORT
    elif grep -Eq 'INSTALL_FAILED_INSUFFICIENT_STORAGE' "$note"; then reason=STORAGE
    elif grep -Eq 'INSTALL_FAILED_NO_MATCHING_ABIS|INSTALL_FAILED_CPU_ABI_INCOMPATIBLE' "$note"; then reason=ABI
    elif grep -Eq 'INSTALL_PARSE_FAILED_|INSTALL_FAILED_INVALID_APK' "$note"; then reason=INVALID_APK
    elif grep -Eq 'INSTALL_FAILED_UPDATE_INCOMPATIBLE|INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES' "$note"; then reason=SIGNATURE
    elif grep -Eq 'INSTALL_FAILED_ALREADY_EXISTS|INSTALL_FAILED_VERSION_DOWNGRADE' "$note"; then reason=EXISTING_PACKAGE
    elif grep -Eq 'INSTALL_FAILED_TEST_ONLY' "$note"; then reason=TEST_ONLY
    elif grep -Eq 'INSTALL_FAILED_[A-Z0-9_]+' "$note"; then reason=PACKAGE_MANAGER
    fi
    printf 'ANDROID_INSTALL_%s=%s\n' "$kind" "$reason" >&3
    return "$code"
  fi
  if ! timeout 20 adb shell pm path "$package" | tr -d '\r' | grep -Eq '^package:/[^[:cntrl:]]+\.apk
source_stage=installed-main-suite
main_result=0
main_log="$root/installed-main.log"
IWXA_OWNER_CATALOG_SEPARATE=1 npm run qualify:release -- --installed-only --local-vision --local-speech --local-tts >"$main_log" 2>&1 || main_result=$?
if [ "$main_result" = 0 ]; then
  printf 'INSTALLED_MAIN_SUITE=PASS\n' >&3
else
  printf 'INSTALLED_MAIN_SUITE=FAIL\n' >&3
  main_markers="$root/installed-main.markers"
  python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/diagnostic-markers.py" "$main_log" "$mobile/android/app/build/outputs/androidTest-results/connected" installed-main-suite >"$main_markers" 2>/dev/null || true
  cat "$main_markers" >&3
  timeout 15 adb logcat -d -b crash >"$root/installed-main.crash.private.log" 2>&1 || true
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
timeout 180 adb install -r "$apk"
timeout 180 adb install -r "$testapk"
timeout 20 adb shell pm path ru.iwxa.agent.mobile | grep -q '^package:'
timeout 20 adb shell pm path ru.iwxa.agent.mobile.test | grep -q '^package:'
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
    # Repeat only the two unchanged UI witnesses seen in the latest failed
    # run, each from cleared app data. These never override the mandatory result.
    for testcase in installedMobileUsability installedHistoryBackUsability; do
      adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
      case "$testcase" in
        installedMobileUsability) diagnostic=HISTORY_BACK ;;
        installedHistoryBackUsability) diagnostic=NESTED_OPEN ;;
        *) exit 1 ;;
      esac
      ui_note="$root/isolated-$diagnostic.private.log"
      ui_result=0
      timeout 360 adb shell am instrument -w -r -e class "ru.iwxa.agent.mobile.InstalledRouteTest#$testcase" ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$ui_note" 2>&1 || ui_result=$?
      if [ "$ui_result" = 0 ] && grep -Eq '^OK \(1 test\)[[:space:]]*$' "$ui_note" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$ui_note"; then
        printf 'ANDROID_ISOLATED_UI_%s=PASS\n' "$diagnostic" >&3
      else
        printf 'ANDROID_ISOLATED_UI_%s=FAIL\n' "$diagnostic" >&3
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_route_stage=UX_[A-Z0-9_]{1,48}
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
source_stage=seal-verified-apk
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
 | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_route_stage=/ANDROID_ISOLATED_UI_${diagnostic}_STAGE=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_TRUSTED_CLICK|TRUSTED_TARGET|TRUSTED_OTHER|NO_OBSERVATION)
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
source_stage=seal-verified-apk
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
 | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=/ANDROID_ISOLATED_UI_${diagnostic}_TAP=/" >&3 || true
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
source_stage=seal-verified-apk
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
; then
    printf 'ANDROID_INSTALL_%s=PACKAGE_NOT_VERIFIED\n' "$kind" >&3
    return 1
  fi
  printf 'ANDROID_INSTALL_%s=PASS\n' "$kind" >&3
}
install_witness APP "$apk" ru.iwxa.agent.mobile
install_witness TEST "$testapk" ru.iwxa.agent.mobile.test
source_stage=installed-main-suite
main_result=0
main_log="$root/installed-main.log"
IWXA_OWNER_CATALOG_SEPARATE=1 npm run qualify:release -- --installed-only --local-vision --local-speech --local-tts >"$main_log" 2>&1 || main_result=$?
if [ "$main_result" = 0 ]; then
  printf 'INSTALLED_MAIN_SUITE=PASS\n' >&3
else
  printf 'INSTALLED_MAIN_SUITE=FAIL\n' >&3
  main_markers="$root/installed-main.markers"
  python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/diagnostic-markers.py" "$main_log" "$mobile/android/app/build/outputs/androidTest-results/connected" installed-main-suite >"$main_markers" 2>/dev/null || true
  cat "$main_markers" >&3
  timeout 15 adb logcat -d -b crash >"$root/installed-main.crash.private.log" 2>&1 || true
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
timeout 180 adb install -r "$apk"
timeout 180 adb install -r "$testapk"
timeout 20 adb shell pm path ru.iwxa.agent.mobile | grep -q '^package:'
timeout 20 adb shell pm path ru.iwxa.agent.mobile.test | grep -q '^package:'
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
    # Repeat only the two unchanged UI witnesses seen in the latest failed
    # run, each from cleared app data. These never override the mandatory result.
    for testcase in installedMobileUsability installedHistoryBackUsability; do
      adb shell pm clear ru.iwxa.agent.mobile | grep -qx Success
      case "$testcase" in
        installedMobileUsability) diagnostic=HISTORY_BACK ;;
        installedHistoryBackUsability) diagnostic=NESTED_OPEN ;;
        *) exit 1 ;;
      esac
      ui_note="$root/isolated-$diagnostic.private.log"
      ui_result=0
      timeout 360 adb shell am instrument -w -r -e class "ru.iwxa.agent.mobile.InstalledRouteTest#$testcase" ru.iwxa.agent.mobile.test/androidx.test.runner.AndroidJUnitRunner >"$ui_note" 2>&1 || ui_result=$?
      if [ "$ui_result" = 0 ] && grep -Eq '^OK \(1 test\)[[:space:]]*$' "$ui_note" && grep -Eq '^INSTRUMENTATION_CODE: -1[[:space:]]*$' "$ui_note"; then
        printf 'ANDROID_ISOLATED_UI_%s=PASS\n' "$diagnostic" >&3
      else
        printf 'ANDROID_ISOLATED_UI_%s=FAIL\n' "$diagnostic" >&3
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_route_stage=UX_[A-Z0-9_]{1,48}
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
source_stage=seal-verified-apk
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
 | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_route_stage=/ANDROID_ISOLATED_UI_${diagnostic}_STAGE=/" >&3 || true
        tr -d '\r' <"$ui_note" | grep -E '^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=UX_(FILES_PORTRAIT|PLUS_CONFIRMED_OPEN):(NO_TRUSTED_CLICK|TRUSTED_TARGET|TRUSTED_OTHER|NO_OBSERVATION)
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
source_stage=seal-verified-apk
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
 | tail -1 | sed "s/^INSTRUMENTATION_STATUS: iwxa_history_tap_evidence=/ANDROID_ISOLATED_UI_${diagnostic}_TAP=/" >&3 || true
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
source_stage=seal-verified-apk
python "$GITHUB_WORKSPACE/.ci/mobile-apk-055-owner/seal.py" "$apk" "$testapk" "$RUNNER_TEMP/mobile-apk-055-encrypted"
printf 'ENCRYPTED_APK_READY=PASS\n' >&3
