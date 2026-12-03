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
