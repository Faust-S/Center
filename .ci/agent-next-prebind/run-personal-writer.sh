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
mkdir "$TARGET"
node "$BASE/canonical-source/scripts/materialize-k035-atomic-graph-successor.mjs" "$BASE/canonical-source-inputs/k035-rc20/SOURCE_AUTHORITY.json" "$ROOT" "$TARGET/k035" >> "$LOG" 2>&1 || { echo K035_MATERIALIZE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/materialize-k036-atomic-graph-qualified.mjs" "$TARGET/k035" "$TARGET/k036" >> "$LOG" 2>&1 || { echo K036_MATERIALIZE_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/create-k036-import-time-candidate.mjs" "$TARGET/k036" "$TARGET/timestamp" >> "$LOG" 2>&1 || { echo K036_TIMESTAMP_FAIL; exit 1; }
node "$BASE/canonical-source/scripts/create-k036-same-store-history-candidate.mjs" "$TARGET/timestamp" "$TARGET/db8" >> "$LOG" 2>&1 || { echo K036_DB8_FAIL; exit 1; }
node "$BASE/kernel-successors/k036-protected-object-history-candidate/create-candidate.mjs" "$TARGET/db8" "$TARGET/protected" >> "$LOG" 2>&1 || { echo PROTECTED_SOURCE_FAIL; exit 1; }
test "$(git -C "$GITHUB_WORKSPACE/exact-overlay" rev-parse HEAD)" = "29729fe5575a95b26709cbef7c1d33e4bb85c39e"
test "$(git -C "$GITHUB_WORKSPACE/exact-overlay" rev-parse 'HEAD^{tree}')" = "8a4378c8808bca60750f8eca7055e8b7e071b712"
HELPER="$GITHUB_WORKSPACE/exact-overlay/tools/ci/t3-041-original-k036-build.mjs"
node "$HELPER" prepare "$TARGET/protected" "$CORE/qualified-runtime-source/k036-security-20261204" >> "$LOG" 2>&1 || { echo ORIGINAL_DEPENDENCY_OVERLAY_FAIL; exit 1; }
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
print('ACTUAL_RUNTIME_DIGEST_MATCH='+('PASS' if r.get('runtimeSha256')=='0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e' else 'FAIL'))
if int(sys.argv[2]) or r.get('status')!='PASS_PERSONAL_SIGNED_PROTECTED_WRITE_QUALIFICATION_ONLY':
    e=r.get('error') or {}
    code=e.get('code')
    if isinstance(code,str) and re.fullmatch('[A-Z0-9_]{1,100}',code):print('WRITER_FAILURE_CODE='+code)
    print('SIGNED_PROTECTED_WRITER=FAIL')
    raise SystemExit(1)
o=r['observations']['personalSignedProtectedWrite']
assert r['runtimeSha256']=='0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e'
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
assert r['runtimeSha256']=='0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e'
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
