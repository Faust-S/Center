#!/usr/bin/env bash
set -euo pipefail
# All downloads here are public, before private access.
root="$(mktemp -d "$RUNNER_TEMP/iwxa-vulkan-sdk.XXXXXX")"
version=1.4.357.0
sha=0f09bf6a0625e346bf004be70b92907e934a4c76606b323441b2baf3a5a0e66d
archive="$root/sdk.tar.xz"
if ! curl --fail --location --retry 2 --connect-timeout 30 --max-time 900 --silent --show-error \
  "https://sdk.lunarg.com/sdk/download/$version/linux/vulkan_sdk.tar.xz" -o "$archive" >"$root/download.log" 2>&1; then
  echo 'VULKAN_SDK_DOWNLOAD=FAIL'; exit 1
fi
if ! printf '%s  %s\n' "$sha" "$archive" | sha256sum -c - >"$root/hash.log" 2>&1; then
  echo 'VULKAN_SDK_SHA256=FAIL'; exit 1
fi
echo "VULKAN_SDK_SHA256=$sha"
if ! tar -xf "$archive" -C "$root" >"$root/extract.log" 2>&1; then
  echo 'VULKAN_SDK_EXTRACT=FAIL'; exit 1
fi
rm -f "$archive"
sdk="$root/$version/x86_64"
mapfile -t configs < <(find "$sdk" -type f -name SPIRV-HeadersConfig.cmake)
if [ "${#configs[@]}" -ne 1 ] || [ ! -x "$sdk/bin/glslc" ] || [ ! -f "$sdk/include/vulkan/vulkan.hpp" ] || [ ! -f "$sdk/include/vulkan/vulkan_core.h" ]; then
  echo 'VULKAN_SDK_LAYOUT=FAIL'; exit 1
fi
if ! LD_LIBRARY_PATH="$sdk/lib" "$sdk/bin/glslc" --version >"$root/glslc.log" 2>&1; then
  echo 'VULKAN_GLSLC=FAIL'; exit 1
fi
echo 'VULKAN_SDK_LAYOUT=PASS'
printf '%s\n' "VULKAN_SDK=$sdk" "IWXA_SPIRV_HEADERS_DIR=$(dirname "${configs[0]}")" >>"$GITHUB_ENV"
if [ -z "${JAVA_HOME_17_X64:-}" ] || [ -z "${ANDROID_SDK_ROOT:-}" ]; then
  echo 'ANDROID_BUILD_ENVIRONMENT=FAIL'; exit 1
fi
export JAVA_HOME="$JAVA_HOME_17_X64"
export PATH="$JAVA_HOME/bin:$PATH"
if ! sdkmanager --install 'platforms;android-36' 'build-tools;36.0.0' 'ndk;29.0.13113456' 'cmake;3.31.6' >"$root/android-sdk.log" 2>&1; then
  echo 'ANDROID_SDK_PREPARE=FAIL'; exit 1
fi
if [ ! -d "$ANDROID_SDK_ROOT/ndk/29.0.13113456" ] || [ ! -x "$ANDROID_SDK_ROOT/cmake/3.31.6/bin/cmake" ]; then
  echo 'ANDROID_SDK_PIN=FAIL'; exit 1
fi
printf '%s\n' "JAVA_HOME=$JAVA_HOME" >>"$GITHUB_ENV"
printf '%s\n' "$JAVA_HOME/bin" >>"$GITHUB_PATH"
echo 'ANDROID_SDK_PREPARE=PASS'
