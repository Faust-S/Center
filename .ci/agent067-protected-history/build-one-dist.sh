#!/usr/bin/env bash
set -euo pipefail
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
AGENT="$GITHUB_WORKSPACE/exact-agent"
NATIVE="$GITHUB_WORKSPACE/exact-native"
WORK="$RUNNER_TEMP/agent067-one-dist-proof"
LOG="$WORK/private.log"
test "$(git -C "$AGENT" rev-parse HEAD)" = "ac8cbe9d45900991c574ddd63014ff77545276fc"
test "$(git -C "$AGENT" rev-parse 'HEAD^{tree}')" = "5798a5c592439082bd55ef3d5d8c4b6093537eac"
test "$(git -C "$NATIVE" rev-parse HEAD)" = "c80df61ca0970b638898e099d45bc74c469d984e"
test "$(git -C "$NATIVE" rev-parse 'HEAD^{tree}')" = "1e70e1301f9583dbd184d31f340843d9dc73228d"
test "$(git -C "$CORE" rev-parse HEAD)" = "d34b0866ebdb9f033d0879576902b1dff6ae9a00"
test "$(git -C "$CORE" rev-parse 'HEAD^{tree}')" = "3ce2e8fbb878de63c78b7530a443a0d0e3f82dbb"
mkdir "$WORK"
echo EXACT_PRODUCT_INPUTS=PASS
python - "$RUNNER_TEMP/personal-protected-candidate" "$WORK/kernel" <<'PY'
import hashlib,sys,zipfile
from pathlib import Path
src,out=map(Path,sys.argv[1:])
archive=src/'iwxa-kernel-k036-protected-history-20261129-candidate.1.zip'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='97e59135e6cc692107ef3082c89ef23c79b48b454f3885f7a3d7014f81ac38e3'
out.mkdir()
with zipfile.ZipFile(archive) as z:
    z.extractall(out) # exact pinned, previously validated deterministic archive
print('ACTUAL_PROTECTED_ARCHIVE=PASS')
PY
(
 cd "$CORE"
 npm ci --ignore-scripts --no-audit --no-fund >>"$LOG" 2>&1 || { echo CORE_DEPENDENCIES_FAIL; exit 1; }
 npm run build >>"$LOG" 2>&1 || { echo CORE_BUILD_FAIL; exit 1; }
)
echo T3_040_COMPILED_WORKSPACE=PASS
node "$CORE/scripts/build-original-agent-one-dist.mjs" \
 --qualified-kernel-dist "$WORK/kernel" \
 --agent-profile "$AGENT/config/original-t2-agent-product.json" \
 --t3-build "$CORE/dist" --output "$WORK/dist" --receipt "$WORK/receipt.json" \
 --desktop-agent-control --qualification-kernel-candidate iwxa-kernel-k036-protected-history-20261129-candidate.1 \
 >>"$LOG" 2>&1 || { echo ACTUAL_ONE_DIST_ASSEMBLY_FAIL; exit 1; }
echo ACTUAL_ONE_DIST_ASSEMBLY=PASS
(
 cd "$AGENT"
 python - "$CORE" "$NATIVE" "$WORK" >>"$LOG" 2>&1 <<'PY'
import hashlib,json,sys,shutil
from pathlib import Path
from tools.t3_one_core_payload import prepared_original_one_core_payload,prepared_original_native_employee_owner_payload,PROTECTED_ACTIVATION_PATH
from tools.t3_kernel_candidate import PROTECTED_HISTORY_CANDIDATE_ID
from runtime.t3_candidate_identity import _PROTECTED_SCHEMA_IDS,PROTECTED_HISTORY_FILES
core,native,work=map(Path,sys.argv[1:])
dist=work/'dist'
receipt=work/'receipt.json'
r=json.loads(receipt.read_text())
assert r['original_kernel_release_accepted'] is False
assert r['original_protected_history_read_registered'] is True
assert r['original_protected_history_write_activated'] is False
assert not (dist/PROTECTED_ACTIVATION_PATH).exists()
assert r['original_runtime_unchanged'] is True
for name,digest in PROTECTED_HISTORY_FILES.items():
    assert hashlib.sha256((dist/name).read_bytes()).hexdigest()==digest
passport=json.loads((dist/'_iwxa/services/iwxa.personal-agent.workspace.json').read_text())
assert _PROTECTED_SCHEMA_IDS.issubset(passport['permissions']['objects']['read'])
assert not _PROTECTED_SCHEMA_IDS.intersection(passport['permissions']['objects']['write'])
assert not _PROTECTED_SCHEMA_IDS.intersection(passport['output_object_types'])
assert passport['permissions']['objects']['delete']==[]
rows=prepared_original_one_core_payload(core,dist,Path('config/public-module-sources.json'),receipt,qualification_kernel_candidate=PROTECTED_HISTORY_CANDIDATE_ID)
rows+=prepared_original_native_employee_owner_payload(native,qualification_kernel_candidate=PROTECTED_HISTORY_CANDIDATE_ID)
assert len({name for name,_ in rows})==len(rows)
stage=work/'stage'
for name,source in rows:
    target=stage/name
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,target)
    assert target.read_bytes()==source.read_bytes()
print('EXACT_QUALIFICATION_PAYLOAD_FILES='+str(len(rows)))
print('EXACT_QUALIFICATION_PAYLOAD_BYTES='+str(sum(p.stat().st_size for _,p in rows)))
print('ACTUAL_PROTECTED_READ_ONLY_PASSPORT=PASS')
print('ACTUAL_PROTECTED_SETUP_PAYLOAD=PASS')
PY
) || { echo ACTUAL_PROTECTED_SETUP_PAYLOAD_FAIL; exit 1; }
grep -E '^(EXACT_QUALIFICATION_PAYLOAD_(FILES|BYTES)=[0-9]+|ACTUAL_PROTECTED_(READ_ONLY_PASSPORT|SETUP_PAYLOAD)=PASS)$' "$LOG"
node --input-type=module - "$WORK/stage" <<'JS'
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const stage=process.argv[2];
const host=await import(pathToFileURL(join(stage,'t3-one-core/src/t3/workspace-method-stage-reader.mjs')).href);
assert.equal(host.readInstalledProtectedProjectProcessActivation(join(stage,'t3-one-dist')),null);
const native=await import(pathToFileURL(join(stage,'t3-original-owner/interop/server.mjs')).href);
assert.equal(typeof native.startInteropServer,'function');
console.log('STAGED_ORIGINAL_READ_ONLY_HOST=PASS');
JS
# Run the existing actual product passport/runtime verifier, not merely
# the packaging inventory test. Protected history remains read-only here.
product_report="$WORK/actual-product-report.json"
node "$CORE/scripts/verify-protected-agent-one-dist.mjs" "$WORK/dist" "$WORK/receipt.json" "$RUNNER_TEMP/personal-protected-k036/protected" >"$product_report" 2>>"$LOG" || { echo ACTUAL_AGENT_RUNTIME_FAIL; exit 1; }
python - "$product_report" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
assert r['status']=='PASS_ACTUAL_AGENT_ONE_DIST'
assert r['actualProductPassport'] and r['originalRuntime'] and r['protectedHistoryRead']
assert not r['protectedHistoryWriteActivation'] and not r['installedWindows']
print('ACTUAL_AGENT_RUNTIME_CHECKS='+str(r['checks']))
print('ACTUAL_AGENT_RUNTIME=PASS')
PY
# Use the original full eight-family/Exchange witness with actual strict
# producer schemas. All test workspaces and archives are disposable.
exchange_report="$WORK/exchange-report.json"
code=0
node "$CORE/scripts/probe-k036-c3-mapping.mjs" --protected-exchange-producers "$RUNNER_TEMP/personal-protected-k036/protected" "$exchange_report" >"$LOG" 2>&1 || code=$?
python - "$exchange_report" "$code" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_file():
    print('ORIGINAL_PROTECTED_EXCHANGE=REPORT_MISSING')
    raise SystemExit(1)
r=json.loads(p.read_text())
print('ORIGINAL_PROTECTED_EXCHANGE_CHECKS='+str(len(r['checks'])))
if int(sys.argv[2]) or r['status']!='PASS_PROTECTED_EXCHANGE_COPY':
    e=r.get('error',{}).get('code')
    if e in ('COPY_PRODUCER_REFERENCE_MISSING','PERMISSION_DENIED','CONFLICT','CAPABILITY_DENIED','INVALID_INPUT','SCHEMA_VALIDATION_FAILED','ERR_ASSERTION'):
        print('ORIGINAL_PROTECTED_EXCHANGE_REASON='+e)
    print('ORIGINAL_PROTECTED_EXCHANGE=FAIL')
    raise SystemExit(1)
assert r['runtimeSha256']=='3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa'
o=r['observations']['protectedExchange']
family=o['eightFamilyIndependentCopy']
assert family['status']=='RETURNED' and family['families']==8 and family['objects']==8 and family['records']==24 and family['tombstones']==8
assert family['exactHistory'] and family['sourceAbsent']
assert all(o[k]['status']=='RETURNED' for k in ('sameIdRestore','completeIndependentCopy','restoredCopy','copyOfCopy'))
assert o['incompletePlan']['status']=='REJECTED' and not o['incompletePlan']['workspaceCreated']
assert o['missingCopyMap']['status']=='REJECTED' and not o['missingCopyMap']['workspaceCreated']
assert not o['productionAdapterApproved']
print('ORIGINAL_PRODUCER_FAMILIES='+str(family['families']))
print('ORIGINAL_PRODUCER_REVISIONS='+str(family['records']))
print('ORIGINAL_PRODUCER_TOMBSTONES='+str(family['tombstones']))
print('ORIGINAL_INDEPENDENT_EXCHANGE=PASS')
print('ORIGINAL_PROTECTED_EXCHANGE=PASS')
PY
echo PRODUCT_ACCEPTED=false
