#!/usr/bin/env bash
set -euo pipefail
T2="$GITHUB_WORKSPACE/exact-t2"
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
BASE="$T2/t2/current/final-successor"
WORK="$RUNNER_TEMP/agent067-current-source-review"
LOG="$WORK/private.log"
test "$(git -C "$T2" rev-parse HEAD)" = "0ef367272ce58d9f72d1126ed291590a0a3e45e2"
test "$(git -C "$T2" rev-parse 'HEAD^{tree}')" = "2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10"
test "$(git -C "$CORE" rev-parse HEAD)" = "105738cdba6c4ed6c412e989577ee01b709d50ba"
test "$(git -C "$CORE" rev-parse 'HEAD^{tree}')" = "6548bed4f8387e4cb05fe77f77ac47bf5b4efb76"
mkdir "$WORK"
for copy in first second; do
 target="$WORK/$copy"
 mkdir "$target"
 node "$BASE/canonical-source/scripts/materialize-k035-atomic-graph-successor.mjs" "$BASE/canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json" "$T2" "$target/k035" >>"$LOG" 2>&1 || { echo K035_SOURCE_FAIL; exit 1; }
 node "$BASE/canonical-source/scripts/materialize-k036-atomic-graph-qualified.mjs" "$target/k035" "$target/k036" >>"$LOG" 2>&1 || { echo K036_SOURCE_FAIL; exit 1; }
 node "$BASE/canonical-source/scripts/create-k036-import-time-candidate.mjs" "$target/k036" "$target/timestamp" >>"$LOG" 2>&1 || { echo K036_TIMESTAMP_SOURCE_FAIL; exit 1; }
 node "$BASE/canonical-source/scripts/create-k036-same-store-history-candidate.mjs" "$target/timestamp" "$target/db8" >>"$LOG" 2>&1 || { echo K036_DB8_SOURCE_FAIL; exit 1; }
 node "$BASE/kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs" "$target/db8" "$target/protected" >>"$LOG" 2>&1 || { echo K036_PROTECTED_SOURCE_FAIL; exit 1; }
done
echo TWO_EXACT_SOURCE_MATERIALIZATIONS=PASS
for name in platform-inputs.zip t3-platform-inputs.json; do
 curl --fail --silent --show-error --location --retry 2 --max-time 120 --output "$WORK/$name" "https://github.com/Faust-S/knowledge/releases/download/t3-platform-v0.4.0/$name" >>"$LOG" 2>&1 || { echo PLATFORM_PUBLICATION_FETCH_FAIL; exit 1; }
done
node .ci/agent067-current-source-review/review.mjs "$T2" "$CORE" "$WORK" >>"$LOG" 2>&1 || { echo EXACT_SOURCE_REVIEW=FAIL; exit 1; }
grep -E '^(ORIGINAL_SOURCE_INVENTORY_FILES=[0-9]+|ORIGINAL_SOURCE_INVENTORY_REPRODUCIBLE=PASS|K036_PROTECTED_SOURCE_TREE_SHA256=[a-f0-9]{64}|T3_PLATFORM_PUBLICATION_BYTES=PASS|HISTORICAL_PRODUCT_GRAPH_AUTHENTIC=PASS|CURRENT_PRODUCT_GRAPH_AUTHORITY=PENDING|TECHNICAL_REVIEW_SHA256=[a-f0-9]{64}|PRODUCTION_WRITE_ACTIVATED=false|PRODUCT_ACCEPTED=false)$' "$LOG"
echo EXACT_SOURCE_REVIEW=PASS

node .ci/agent067-current-source-review/bind-candidate.mjs "$T2" "$CORE" "$WORK" >>"$WORK/graph.log" 2>&1 || { echo ORIGINAL_GRAPH_CANDIDATE=FAIL; exit 1; }
grep -E '^(ORIGINAL_FACTORY2_SEAL_ALGORITHM=PASS|COMPONENT_(commonModules|domainEngineering|domainKeys|kernel|studio|workspace)=0\.(3\.6|4\.0):[a-f0-9]{64}|SEAL_FILES_(commonModules|domainEngineering|domainKeys|studio)=[0-9]+|SIX_COMPONENT_CANDIDATE_BINDING=PASS|PRODUCT_GRAPH_CANDIDATE_SHA256=[a-f0-9]{64}|CURRENT_CANDIDATE_SUBJECT_SHA256=[a-f0-9]{64}|CURRENT_CANDIDATE_REVIEW_SHA256=[a-f0-9]{64}|GRAPH_SUBSTITUTION_CONTROLS=8/8|CURRENT_GRAPH_OWNER_ADOPTION=PENDING|PRODUCTION_WRITE_ACTIVATED=false|PRODUCT_ACCEPTED=false)$' "$WORK/graph.log"
echo ORIGINAL_GRAPH_CANDIDATE=PASS
