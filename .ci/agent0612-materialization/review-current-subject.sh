#!/usr/bin/env bash
set -euo pipefail
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
T2="$GITHUB_WORKSPACE/exact-t2"
BASE="$T2/t2/current/final-successor"
PLATFORM_SOURCE="$GITHUB_WORKSPACE/exact-platform"
PLATFORM_COPY="$RUNNER_TEMP/agent-next-current-subject/platform-build-copy"
PLATFORM="$PLATFORM_COPY/packages/t3-core"
HELPER="$GITHUB_WORKSPACE/exact-overlay/tools/ci/t3-041-original-k036-build.mjs"
WORK="$RUNNER_TEMP/agent-next-current-subject"
LOG="$WORK/private-review.log"
mkdir "$WORK"
platform_commit='d055952b2fb56371dcf36559187d2afb9b70db89'
test "$(git -C "$PLATFORM_SOURCE" rev-parse HEAD)" = "$platform_commit"
git -C "$PLATFORM_SOURCE" diff --quiet HEAD --
git clone --quiet --shared --no-checkout "$PLATFORM_SOURCE" "$PLATFORM_COPY" >>"$LOG" 2>&1
git -C "$PLATFORM_COPY" checkout --quiet --detach "$platform_commit" >>"$LOG" 2>&1
test "$(git -C "$PLATFORM" rev-parse 'HEAD^{tree}')" = "$(git -C "$PLATFORM_SOURCE" rev-parse 'HEAD^{tree}')"
cp "$RUNNER_TEMP/k036-security-source-files.json" "$WORK/first-source-inventory.json"
# Reconstruct the same original source independently and apply the original,
# already qualified security dependency overlay. Never modify the first build.
TARGET="$WORK/rebuilt"
mkdir "$TARGET"
node "$BASE/canonical-source/scripts/materialize-k035-atomic-graph-successor.mjs" "$BASE/canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json" "$T2" "$TARGET/k035" >>"$LOG" 2>&1 || { echo GRAPH_K035_SOURCE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/materialize-k036-atomic-graph-qualified.mjs" "$TARGET/k035" "$TARGET/k036" >>"$LOG" 2>&1 || { echo GRAPH_K036_SOURCE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/create-k036-import-time-candidate.mjs" "$TARGET/k036" "$TARGET/timestamp" >>"$LOG" 2>&1 || { echo GRAPH_TIMESTAMP_SOURCE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/create-k036-same-store-history-candidate.mjs" "$TARGET/timestamp" "$TARGET/db8" >>"$LOG" 2>&1 || { echo GRAPH_DB8_SOURCE_FAIL; exit 1; }
node "$BASE/kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs" "$TARGET/db8" "$TARGET/protected" >>"$LOG" 2>&1 || { echo GRAPH_PROTECTED_SOURCE_FAIL; exit 1; }
node "$HELPER" prepare "$TARGET/protected" "$CORE/qualified-runtime-source/k036-security-20261204" >>"$LOG" 2>&1 || { echo GRAPH_DEPENDENCY_OVERLAY_FAIL; exit 1; }
cp "$RUNNER_TEMP/k036-security-source-files.json" "$WORK/second-source-inventory.json"
# Original published-platform identity is verified by an actual rebuild,
# not a release URL or a claim inferred from an old qualification run.
(
 cd "$PLATFORM"
 export npm_config_registry=https://registry.npmjs.org
 export npm_config_omit_lockfile_registry_resolved=true
 npm ci --ignore-scripts --include=dev --no-audit --no-fund >>"$LOG" 2>&1 || { echo PLATFORM_041_DEPENDENCIES_FAIL; exit 1; }
 node scripts/qualify-bli-inherited-host.mjs >>"$LOG" 2>&1 || { echo PLATFORM_041_BUILD_FAIL; exit 1; }
 node scripts/package-t3-portable-platform.mjs "$WORK/platform" d055952b2fb56371dcf36559187d2afb9b70db89 "$GITHUB_RUN_ID" >>"$LOG" 2>&1 || { echo PLATFORM_041_PACKAGE_FAIL; exit 1; }
)
git -C "$PLATFORM_SOURCE" diff --quiet HEAD -- || { echo ORIGINAL_PLATFORM_SOURCE_CHANGED; exit 1; }
echo ORIGINAL_PLATFORM_SOURCE_UNCHANGED=PASS
diagnostic_log=source.log
node .ci/agent-next-prebind/review-current-subject.mjs "$T2" "$CORE" "$WORK" "$RUNNER_TEMP/agent067-one-dist-proof" "$GITHUB_WORKSPACE/exact-agent" "$GITHUB_WORKSPACE/exact-native" >"$WORK/source.log" 2>&1 || { echo EXACT_041_SUBJECT_REVIEW=FAIL; sed -nE 's#^.*at .*\/(review-current-subject|bind-current-candidate)\.mjs:([0-9]+):[0-9]+.*$#CI_ASSERTION_LINE=\1:\2#p' "$WORK/${diagnostic_log}" | head -n 1; exit 1; }
grep -E '^(ORIGINAL_SOURCE_INVENTORY_FILES=[0-9]+|ORIGINAL_SOURCE_INVENTORY_REPRODUCIBLE=PASS|K036_PROTECTED_SOURCE_TREE_SHA256=[a-f0-9]{64}|T3_PLATFORM_041_EXACT_REBUILD=PASS|CURRENT_041_ONE_DIST_SHA256=[a-f0-9]{64}|CURRENT_041_WORKSPACE_SHA256=[a-f0-9]{64}|TECHNICAL_REVIEW_SHA256=[a-f0-9]{64}|PRODUCTION_WRITE_ACTIVATED=false|PRODUCT_ACCEPTED=false)$' "$WORK/source.log"
diagnostic_log=graph.log
node .ci/agent-next-prebind/bind-current-candidate.mjs "$T2" "$CORE" "$WORK" >"$WORK/graph.log" 2>&1 || { echo ORIGINAL_041_GRAPH_CANDIDATE=FAIL; sed -nE 's#^.*at .*\/(review-current-subject|bind-current-candidate)\.mjs:([0-9]+):[0-9]+.*$#CI_ASSERTION_LINE=\1:\2#p' "$WORK/${diagnostic_log}" | head -n 1; exit 1; }
grep -E '^(ORIGINAL_FACTORY2_SEAL_ALGORITHM=PASS|COMPONENT_(commonModules|domainEngineering|domainKeys|kernel|studio|workspace)=0\.(3\.6|4\.1):[a-f0-9]{64}|SEAL_FILES_(commonModules|domainEngineering|domainKeys|studio)=[0-9]+|SIX_COMPONENT_CANDIDATE_BINDING=PASS|PRODUCT_GRAPH_CANDIDATE_SHA256=[a-f0-9]{64}|CURRENT_CANDIDATE_SUBJECT_SHA256=[a-f0-9]{64}|CURRENT_CANDIDATE_REVIEW_SHA256=[a-f0-9]{64}|GRAPH_SUBSTITUTION_CONTROLS=8/8|CURRENT_GRAPH_OWNER_ADOPTION=PENDING|PRODUCTION_WRITE_ACTIVATED=false|PRODUCT_ACCEPTED=false)$' "$WORK/graph.log"
echo EXACT_041_SUBJECT_REVIEW=PASS
echo ORIGINAL_041_GRAPH_CANDIDATE=PASS
