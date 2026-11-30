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
test "$(git -C "$GITHUB_WORKSPACE/exact-core" rev-parse HEAD)" = "c4194a9a73b20325158624a78910680f98193158"
test "$(git -C "$GITHUB_WORKSPACE/exact-core" rev-parse 'HEAD^{tree}')" = "881d4485540e07767231d4e1cea6f929b71b3308"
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

# Same exact rebuilt original runtime, with the original complete eight-family
# qualification and real authoring route under temporary signed DATA/ACTION.
code=0
node "$CORE/scripts/probe-k036-c3-mapping.mjs" --protected-personal-signed-lifecycle "$TARGET/protected" "$REPORT" >"$LOG" 2>&1 || code=$?
python - "$REPORT" "$code" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_file():
    print('SIGNED_LIFECYCLE=REPORT_MISSING')
    raise SystemExit(1)
r=json.loads(p.read_text())
print('SIGNED_LIFECYCLE_CHECKS='+str(len(r.get('checks',[]))))
if int(sys.argv[2]) or r.get('status')!='PASS_PERSONAL_SIGNED_PROTECTED_LIFECYCLE_QUALIFICATION_ONLY':
    e=r.get('error',{})
    code=e.get('code')
    if code in ('ERR_ASSERTION','RESERVED_CANONICAL_TAG','INVALID_CANONICAL_TAG_SHAPE','NON_CANONICAL_VALUE','T3_KERNEL_REVISION_RECEIPT_MISMATCH','T3_ACCESS_NOT_PERMITTED','QUALIFICATION_ROUTE_INTERRUPTED','T3_PROTECTED_OWNER_PRECONDITION_DENIED','PERMISSION_DENIED','CONFLICT','REVISION_CONFLICT','PROJECT_PROCESS_SOURCE_HEAD_MISMATCH','T3_PROTECTED_SOURCE_READER_SCOPE_CHANGED','T3_METHOD_AUTHORING_SCOPE_CHANGED'):
        print('SIGNED_LIFECYCLE_REASON='+code)
    # Public fixture check labels only, no raw private logs.
    checks=r.get('checks',[])
    if checks and isinstance(checks[-1],str) and checks[-1].isascii() and len(checks[-1])<160:
        print('SIGNED_LIFECYCLE_LAST_CHECK='+checks[-1])
    print('SIGNED_LIFECYCLE=FAIL')
    raise SystemExit(1)
assert r['runtimeSha256']=='3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa'
o=r['observations']['personalSignedProtectedLifecycle']
assert o['sourceFamilies']==8 and o['sourceRevisions']==24 and o['tombstones']==8
assert o['signedFamilyWrites']==24 and o['signedRouteWrites']==6
assert o['independentProtectedExchange'] and o['originalMethodRoute'] and o['partialRecovery'] and o['originalRuntimeReconnect']
assert not o['physicalBrowser'] and not o['productionWriteActivation'] and o['qualificationHarnessOnly']
for field in ('sourceFamilies','sourceRevisions','tombstones','signedFamilyWrites','signedMethodFixtureWrites','signedRouteWrites','signedProofs','signedImportReadProofs'):
    print('SIGNED_LIFECYCLE_'+field.upper()+'='+str(o[field]))
print('ORIGINAL_SIGNED_METHOD_ROUTE=PASS')
print('ORIGINAL_SIGNED_INDEPENDENT_EXCHANGE=PASS')
print('SIGNED_LIFECYCLE=PASS')
PY
