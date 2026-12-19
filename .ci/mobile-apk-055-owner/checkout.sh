#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$RUNNER_TEMP/mobile-owner-055"
src="$root/source"
shared="$root/t3-source"
test ! -e "$root"
mkdir -p "$root" "$src" "$shared"
command="$1"
exec 3>&1
stage=entry
finish() {
  code=$?
  trap - EXIT
  if [[ $code != 0 ]]; then
    printf 'APK_STAGE_INCOMPLETE: %s\n' "$stage" >&3
    log="$root/checkout.log"
    if grep -Eiq 'could not read Username|authentication failed|would you like to authenticate|HTTP.*(401|403)|repository not found' "$log"; then printf 'APK_CHECKOUT_DETAIL: authorization\n' >&3
    elif grep -Eiq 'no space left|file too large' "$log"; then printf 'APK_CHECKOUT_DETAIL: disk\n' >&3
    elif grep -Eiq 'invalid path|unable to create|file name too long' "$log"; then printf 'APK_CHECKOUT_DETAIL: path\n' >&3
    elif grep -Eiq 'early EOF|RPC failed|unexpected disconnect|connection timed out|SSL connect' "$log"; then printf 'APK_CHECKOUT_DETAIL: transport\n' >&3
    elif grep -Eiq 'not our ref|couldn.t find remote ref|bad object' "$log"; then printf 'APK_CHECKOUT_DETAIL: git-object\n' >&3
    fi
  fi
  exit "$code"
}
# Checkout leaves only the authenticated exact tree in runner temporary storage.
# No downloaded dependency, APK, log or installer is uploaded by this script.
trap finish EXIT
printf 'SOURCE_INPUT_READY\n' >&3
exec >"$root/checkout.log" 2>&1
[[ "$command" = checkout && -n "$IWXA_EXISTING_READ" ]]
stage=private-source
h=$(printf 'x-access-token:%s' "$IWXA_EXISTING_READ" | base64 -w0)
unset IWXA_EXISTING_READ
export GIT_TERMINAL_PROMPT=0 GIT_LFS_SKIP_SMUDGE=1
git -C "$src" init -q
stage=private-fetch
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.https://github.com/Faust-S/iwxa-personal-agent.git.extraheader GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $h" \
    git -C "$src" fetch --no-tags --depth 1 https://github.com/Faust-S/iwxa-personal-agent.git "$PIN"
unset h
stage=private-checkout
git -C "$src" checkout --detach -q FETCH_HEAD
stage=private-identity
test "$(git -C "$src" rev-parse HEAD)" = "$PIN"
test "$(git -C "$src" rev-parse 'HEAD^{tree}')" = "$TREE"
stage=t3-source
git -C "$shared" init -q
git -C "$shared" fetch --no-tags --depth 1 https://github.com/Faust-S/knowledge.git 683fcede8ca8882c70ed2e4d95ae9a11a98e2edf
git -C "$shared" checkout --detach -q 683fcede8ca8882c70ed2e4d95ae9a11a98e2edf
test "$(git -C "$shared" rev-parse 'HEAD^{tree}')" = 5ac2508e8a4b36bade3cfc4110ae44e31570051b
printf 'EXACT_PRIVATE_SOURCE_AND_T3=PASS\n' >&3
