#!/usr/bin/env bash
set -euo pipefail
ROOT="$GITHUB_WORKSPACE/exact-t2"
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
BASE="$ROOT/t2/current/final-successor"
TARGET="$RUNNER_TEMP/personal-protected-k036"
LOG="$RUNNER_TEMP/personal-protected-private.log"
REPORT="$RUNNER_TEMP/personal-protected-report.json"
test "$(git -C "$ROOT" rev-parse HEAD)" = "0ef367272ce58d9f72d1126ed291590a0a3e45e2"
test "$(git -C "$ROOT" rev-parse 'HEAD^{tree}')" = "2163af2af15b8c1a0bb49e1516bd0c5f39c6fa10"
test "$(git -C "$GITHUB_WORKSPACE/exact-core" rev-parse HEAD)" = "d34b0866ebdb9f033d0879576902b1dff6ae9a00"
test "$(git -C "$GITHUB_WORKSPACE/exact-core" rev-parse 'HEAD^{tree}')" = "3ce2e8fbb878de63c78b7530a443a0d0e3f82dbb"
echo EXACT_SOURCE_PINS=PASS
mkdir "$TARGET"
node "$BASE/canonical-source/scripts/materialize-k035-atomic-graph-successor.mjs" "$BASE/canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json" "$ROOT" "$TARGET/k035" >> "$LOG" 2>&1 || { echo K035_MATERIALIZE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/materialize-k036-atomic-graph-qualified.mjs" "$TARGET/k035" "$TARGET/k036" >> "$LOG" 2>&1 || { echo K036_MATERIALIZE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/create-k036-import-time-candidate.mjs" "$TARGET/k036" "$TARGET/timestamp" >> "$LOG" 2>&1 || { echo K036_TIMESTAMP_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/create-k036-same-store-history-candidate.mjs" "$TARGET/timestamp" "$TARGET/db8" >> "$LOG" 2>&1 || { echo K036_DB8_FAIL; exit 1; }
node "$BASE/kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs" "$TARGET/db8" "$TARGET/protected" >> "$LOG" 2>&1 || { echo PROTECTED_SOURCE_FAIL; exit 1; }
(
 cd "$TARGET/protected"
 npm ci --ignore-scripts --no-audit --no-fund >> "$LOG" 2>&1 || { echo KERNEL_DEPENDENCIES_FAIL; exit 1; }
 node scripts/build.mjs >> "$LOG" 2>&1 || { echo ORIGINAL_FULL_BUILD_FAIL; exit 1; }
)
echo PINNED_ORIGINAL_REBUILD=PASS
python "$CORE/scripts/prepare-protected-k036-candidate.py" --rebuild "$CORE/qualified-runtime/iwxa-kernel-k036-same-store-history-20261019-qualified.1.zip" "$TARGET/protected/dist" "$RUNNER_TEMP/personal-protected-candidate"
code=0
node "$CORE/scripts/probe-k036-c3-mapping.mjs" --protected-personal-signed-write "$TARGET/protected" "$REPORT" > "$LOG" 2>&1 || code=$?
# Emit only fixed status/check counts and bounded protocol codes; never
# publish private runtime, raw diagnostics, source files or build artifacts.
python - "$REPORT" "$code" <<'PY'
import json,sys,re
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_file():
    print('SIGNED_PROTECTED_WRITER=REPORT_MISSING')
    raise SystemExit(1)
r=json.loads(p.read_text())
checks=r.get('checks',[])
print('SIGNED_PROTECTED_WRITER_CHECKS='+str(len(checks)))
print('ACTUAL_RUNTIME_DIGEST_MATCH='+('PASS' if r.get('runtimeSha256')=='3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa' else 'FAIL'))
if int(sys.argv[2]) or r.get('status')!='PASS_PERSONAL_SIGNED_PROTECTED_WRITE_QUALIFICATION_ONLY':
    e=r.get('error') or {}
    code=e.get('code')
    if isinstance(code,str) and re.fullmatch('[A-Z0-9_]{1,100}',code):print('WRITER_FAILURE_CODE='+code)
    print('SIGNED_PROTECTED_WRITER=FAIL')
    raise SystemExit(1)
o=r['observations']['personalSignedProtectedWrite']
assert r['runtimeSha256']=='3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa'
assert o['actualRuntime'] and o['originalRuntimeReconnect'] and o['graphDispatches']==7
assert o['partialRevisionRecoveryAfterReconnect'] is True and o['retainedExactRequest'] is True
print('ORIGINAL_PARTIAL_REVISION_RECOVERY=PASS')
assert o['productionWriteActivation'] is False and o['productionGrant'] is False
assert o['qualificationHarnessOnly'] is True
print('ORIGINAL_GRAPH_DISPATCHES='+str(o['graphDispatches']))
print('SIGNED_PERSONAL_PROOFS='+str(o['realSignedPersonalProofs']))
print('SIGNED_PROTECTED_WRITER=PASS')
PY
