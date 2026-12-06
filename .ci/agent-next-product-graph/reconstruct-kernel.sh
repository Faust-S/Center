#!/usr/bin/env bash
set -euo pipefail
ROOT="$GITHUB_WORKSPACE/exact-t2"
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
BASE="$ROOT/t2/current/final-successor"
TARGET="$RUNNER_TEMP/personal-protected-k036"
LOG="$RUNNER_TEMP/personal-protected-private.log"
REPORT="$RUNNER_TEMP/personal-protected-report.json"
test "$(git -C "$ROOT" rev-parse HEAD)" = "2a85af7bb28c84eba3e2a69f4191707d3347c107"
test "$(git -C "$ROOT" rev-parse 'HEAD^{tree}')" = "d90cdfea6604e303e87aa97304a95d3173386d24"
test "$(git -C "$GITHUB_WORKSPACE/exact-core" rev-parse HEAD)" = "cba2c4b6d09f0665ae07091f632602b280ed222a"
test "$(git -C "$GITHUB_WORKSPACE/exact-core" rev-parse 'HEAD^{tree}')" = "c5463fea39700196c506158d38c16be06065a151"
echo EXACT_SOURCE_PINS=PASS
test "$(git -C "$GITHUB_WORKSPACE/exact-overlay" rev-parse HEAD)" = "29729fe5575a95b26709cbef7c1d33e4bb85c39e"
test "$(git -C "$GITHUB_WORKSPACE/exact-overlay" rev-parse 'HEAD^{tree}')" = "8a4378c8808bca60750f8eca7055e8b7e071b712"
HELPER="$GITHUB_WORKSPACE/exact-overlay/tools/ci/t3-041-original-k036-build.mjs"
# Reproduce the complete source inventory, including the exact dependency
# overlay, in two independent trees before either build modifies the tree.
materialize() {
 TARGET="$1"
 mkdir "$TARGET"
 node "$BASE/canonical-source/scripts/materialize-k035-atomic-graph-successor.mjs" "$BASE/canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json" "$ROOT" "$TARGET/k035" >> "$LOG" 2>&1 || { echo K035_MATERIALIZE_FAIL; exit 1; }
 node "$BASE/canonical-source/scripts/materialize-k036-atomic-graph-qualified.mjs" "$TARGET/k035" "$TARGET/k036" >> "$LOG" 2>&1 || { echo K036_MATERIALIZE_FAIL; exit 1; }
 node "$BASE/canonical-source/scripts/create-k036-import-time-candidate.mjs" "$TARGET/k036" "$TARGET/timestamp" >> "$LOG" 2>&1 || { echo K036_TIMESTAMP_FAIL; exit 1; }
 node "$BASE/canonical-source/scripts/create-k036-same-store-history-candidate.mjs" "$TARGET/timestamp" "$TARGET/db8" >> "$LOG" 2>&1 || { echo K036_DB8_FAIL; exit 1; }
 node "$BASE/kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs" "$TARGET/db8" "$TARGET/protected" >> "$LOG" 2>&1 || { echo PROTECTED_SOURCE_FAIL; exit 1; }
 node "$HELPER" prepare "$TARGET/protected" "$CORE/qualified-runtime-source/k036-security-20261204" >> "$LOG" 2>&1 || { echo ORIGINAL_DEPENDENCY_OVERLAY_FAIL; exit 1; }
}
FIRST="$TARGET"
SECOND="$TARGET-second"
materialize "$FIRST"
cp "$RUNNER_TEMP/k036-security-source-files.json" "$RUNNER_TEMP/agent-next-source-first.json"
materialize "$SECOND"
cp "$RUNNER_TEMP/k036-security-source-files.json" "$RUNNER_TEMP/agent-next-source-second.json"
cmp "$RUNNER_TEMP/agent-next-source-first.json" "$RUNNER_TEMP/agent-next-source-second.json"
TARGET="$FIRST"
cp "$RUNNER_TEMP/agent-next-source-first.json" "$RUNNER_TEMP/k036-security-source-files.json"
echo COMBINED_SOURCE_INVENTORY_REPRODUCIBLE=PASS
(
 cd "$TARGET/protected"
 npm ci --ignore-scripts --include=dev --no-audit --no-fund >> "$LOG" 2>&1 || { echo KERNEL_DEPENDENCIES_FAIL; exit 1; }
 node scripts/build.mjs >> "$LOG" 2>&1 || { echo ORIGINAL_FULL_BUILD_FAIL; exit 1; }
)
echo PINNED_ORIGINAL_REBUILD=PASS
node "$HELPER" verify "$TARGET/protected" >> "$LOG" 2>&1 || { echo ORIGINAL_DEPENDENCY_VERIFY_FAIL; exit 1; }
# Reuse the independently observed archive identity. Do not create a new
# combined archive outside its original archive-writer admission scope.
python - "$CORE" "$TARGET/protected/dist" <<'PY'
import hashlib,json,sys
from pathlib import Path
core,dist=map(Path,sys.argv[1:])
pin=json.loads((core/'scripts/protected-k036-combined-security-candidate-identity.json').read_text())
assert pin['archiveSha256']=='fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e'
assert pin['releaseAccepted'] is False and pin['productionActivation'] is False
assert len(pin['files'])==4
for f in pin['files']:
    p=dist/f['path']
    assert p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256']
print('REBUILT_COMBINED_KERNEL_EXACT_BYTES=PASS')
PY
