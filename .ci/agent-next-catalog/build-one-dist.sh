#!/usr/bin/env bash
set -euo pipefail
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
AGENT="$GITHUB_WORKSPACE/exact-agent"
NATIVE="$GITHUB_WORKSPACE/exact-native"
WORK="$RUNNER_TEMP/agent067-one-dist-proof"
LOG="$WORK/private.log"
test "$(git -C "$AGENT" rev-parse HEAD)" = "d98a0219b3838a863a018c75814ff7547a879701"
test "$(git -C "$AGENT" rev-parse 'HEAD^{tree}')" = "f3cc91c6f49b33b3a0596559a5eabd6937a08792"
test "$(git -C "$NATIVE" rev-parse HEAD)" = "98755b1214e6b0cf4ca775370c62805a505b60c7"
test "$(git -C "$NATIVE" rev-parse 'HEAD^{tree}')" = "d33299f7c7b84d1a208863402286921e38dfdccc"
test "$(git -C "$CORE" rev-parse HEAD)" = "cba2c4b6d09f0665ae07091f632602b280ed222a"
test "$(git -C "$CORE" rev-parse 'HEAD^{tree}')" = "c5463fea39700196c506158d38c16be06065a151"
mkdir "$WORK"
echo EXACT_PRODUCT_INPUTS=PASS
python - "$CORE" "$RUNNER_TEMP/personal-protected-k036/protected/dist" "$WORK/kernel" <<'PY'
import hashlib,json,sys,shutil
from pathlib import Path
core,src,out=map(Path,sys.argv[1:])
pin=json.loads((core/'scripts/protected-k036-combined-security-candidate-identity.json').read_text())
assert pin['artifactId']=='iwxa-kernel-k036-protected-history-20261204-candidate.3'
assert pin['archiveSha256']=='fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e'
assert pin['releaseAccepted'] is False and pin['productionActivation'] is False
assert len(pin['files'])==4
out.mkdir()
for f in pin['files']:
    p=src/f['path']
    assert p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256']
    target=out/f['path'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
    assert target.read_bytes()==p.read_bytes()
print('ACTUAL_COMBINED_KERNEL_FILES=PASS')
PY
(
 cd "$CORE"
 npm ci --ignore-scripts --no-audit --no-fund >>"$LOG" 2>&1 || { echo CORE_DEPENDENCIES_FAIL; exit 1; }
 npm run build >>"$LOG" 2>&1 || { echo CORE_BUILD_FAIL; exit 1; }
)
echo T3_041_COMPILED_WORKSPACE=PASS
node "$CORE/scripts/build-original-agent-one-dist.mjs" \
 --qualified-kernel-dist "$WORK/kernel" \
 --agent-profile "$AGENT/config/original-t2-agent-product.json" \
 --t3-build "$CORE/dist" --output "$WORK/dist" --receipt "$WORK/receipt.json" \
 --desktop-agent-control --qualification-kernel-candidate iwxa-kernel-k036-protected-history-20261204-candidate.3 \
 >>"$LOG" 2>&1 || { echo ACTUAL_ONE_DIST_ASSEMBLY_FAIL; exit 1; }
echo ACTUAL_ONE_DIST_ASSEMBLY=PASS
(
 cd "$AGENT"
 python - "$CORE" "$NATIVE" "$WORK" >>"$LOG" 2>&1 <<'PY'
import hashlib,json,sys,shutil
from pathlib import Path
from tools.t3_one_core_payload import prepared_original_one_core_payload,prepared_original_native_employee_owner_payload,PROTECTED_ACTIVATION_PATH
from tools.t3_kernel_candidate import COMBINED_HISTORY_CANDIDATE_ID
from runtime.t3_candidate_identity import _PROTECTED_SCHEMA_IDS,COMBINED_HISTORY_FILES
core,native,work=map(Path,sys.argv[1:])
dist=work/'dist'
receipt=work/'receipt.json'
r=json.loads(receipt.read_text())
assert r['original_kernel_release_accepted'] is False
assert r['original_protected_history_read_registered'] is True
assert r['original_protected_history_write_activated'] is False
assert not (dist/PROTECTED_ACTIVATION_PATH).exists()
assert r['original_runtime_unchanged'] is True
for name,digest in COMBINED_HISTORY_FILES.items():
    assert hashlib.sha256((dist/name).read_bytes()).hexdigest()==digest
passport=json.loads((dist/'_iwxa/services/iwxa.personal-agent.workspace.json').read_text())
assert _PROTECTED_SCHEMA_IDS.issubset(passport['permissions']['objects']['read'])
assert not _PROTECTED_SCHEMA_IDS.intersection(passport['permissions']['objects']['write'])
assert not _PROTECTED_SCHEMA_IDS.intersection(passport['output_object_types'])
assert passport['permissions']['objects']['delete']==[]
rows=prepared_original_one_core_payload(core,dist,Path('config/public-module-sources.json'),receipt,qualification_kernel_candidate=COMBINED_HISTORY_CANDIDATE_ID)
rows+=prepared_original_native_employee_owner_payload(native,qualification_kernel_candidate=COMBINED_HISTORY_CANDIDATE_ID)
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
echo PRODUCT_ACCEPTED=false


# The original combined runtime and actual assembled payload are used. Do
# not rebuild a native Windows product just to establish catalogue admission.
code=0
node --check "$AGENT/tests/probe_combined_workspace_catalog.mjs" >> "$LOG" 2>&1 || { echo CATALOG_PROBE_SYNTAX=FAIL; exit 1; }
echo CATALOG_PROBE_SYNTAX=PASS
node "$AGENT/tests/probe_combined_workspace_catalog.mjs" "$CORE" "$WORK/stage" "$RUNNER_TEMP/personal-protected-k036/protected" > "$WORK/catalog.private.log" 2>&1 || code=$?
python - "$WORK/catalog.private.log" "$code" <<'PY'
from pathlib import Path
import sys
lines=Path(sys.argv[1]).read_text(encoding='utf-8',errors='replace').splitlines()
methods=('getWorkspace','getObject','listObjects','listEventsSince','getObjectRevision','listAssets','getAsset','commitObjectGraph')
allowed={'COMBINED_ACTUAL_ASSEMBLY','ORIGINAL_SIGNED_WORKSPACE_CREATE','COMBINED_ORIGINAL_NATIVE_RELAY','COMBINED_METHOD_ATLAS_ROUTE','ORIGINAL_EMPTY_METHOD_CATALOG_READ','PROTECTED_WRITER_REMAINS_DISABLED','COMBINED_CATALOG_QUALIFICATION','ORIGINAL_HTTP_NATIVE_ATTACH','ORIGINAL_HTTP_SIGNED_FIRST_USE','ORIGINAL_HTTP_METHOD_ATLAS_CATALOG','ORIGINAL_HTTP_OWNER_REOPEN'}|{p+m for m in methods for p in ('ORIGINAL_GRANT_','ORIGINAL_METHOD_')}
phases={'ASSEMBLY','RUNTIME_CONNECT','SIGNED_WORKSPACE','NATIVE_RELAY','ROUTE_MOUNT','CATALOG_READ','WRITE_FENCE','NATIVE_HTTP_HOST','NATIVE_HTTP_ATTACH','NATIVE_HTTP_FIRST_USE','NATIVE_HTTP_CATALOG','NATIVE_HTTP_REOPEN'}
errors={'ERR_ASSERTION','EADDRINUSE','T3_D1_CONTROL_INVALIDATION_UNAVAILABLE','T3_D1_ORIGINAL_KERNEL_METHOD_FORBIDDEN','T3_D1_OWNER_OPERATION_UNAVAILABLE','T3_D3_ORIGINAL_KERNEL_RELAY_DENIED','T3_D3_ORIGINAL_KERNEL_RELAY_TRANSPORT_LOST','T3_D1_CONTROL_ROUTE_DENIED','T3_D1_OWNER_NOT_CONNECTED','T3_D1_ORIGINAL_ONE_DIST_REQUIRED','T3_D1_TRUSTED_CONTROL_REQUIRED','T3_D6_EXISTING_ORIGINAL_HOST_REQUIRED','T3_METHOD_ROUTE_OWNER_UNAVAILABLE','T3_PERSONAL_WORKSPACE_ORIGINAL_STATE_REQUIRED','T3_PERSONAL_OWNER_ORIGINAL_PROFILE_REQUIRED','T3_D3_ORIGINAL_KERNEL_SESSION_CHANGED','T3_D3_ORIGINAL_KERNEL_POLL_IN_PROGRESS','MODULE_NOT_FOUND','ERR_MODULE_NOT_FOUND','ERR_INVALID_ARG_TYPE','ERR_UNSUPPORTED_DIR_IMPORT','PERMISSION_DENIED','VALIDATION_ERROR','WORKSPACE_NOT_FOUND','T3_D3_ORIGINAL_KERNEL_OPERATIONS_REQUIRED','T3_D3_ORIGINAL_KERNEL_OWNER_ATTACH_FAILED','T3_D3_ORIGINAL_KERNEL_NOT_CONNECTED','T3_D3_ORIGINAL_KERNEL_OUTCOME_UNKNOWN','T3_D3_ORIGINAL_KERNEL_RESULT_DENIED','T3_ATLAS_MATERIAL_CONTEXT_CHANGED','T3_ATLAS_MATERIAL_ORIGINAL_OWNER_REQUIRED','T3_METHOD_ROUTE_OWNER_REQUIRED','T3_METHOD_ROUTE_CONTEXT_CHANGED','T3_METHOD_STAGE_WORKSPACE_REQUIRED','T3_PROTECTED_SOURCE_READER_HOST_REQUIRED','T3_PROTECTED_SOURCE_READER_ACCESS_REQUIRED','T3_PROTECTED_SOURCE_READER_HISTORY_ACCESS_REQUIRED','T3_PROTECTED_SOURCE_READER_SCOPE_CHANGED','T3_METHOD_STAGE_TRUSTED_HOST_REQUIRED','T3_METHOD_ROUTE_PORT_INVALID','T3_AGENT_PERSONAL_WORKFLOW_CORE_REQUIRED','T3_AGENT_PERSONAL_WORKFLOW_CORE_UNAVAILABLE','T3_PERSONAL_WORKSPACE_OPERATION_DENIED','T3_SUBJECT_WORKSPACE_OUT_OF_SCOPE','T3_ACCESS_NOT_PERMITTED'}
seen=set()
for line in lines:
    key,sep,val=line.partition('=')
    if sep and ((key in allowed and val=='PASS') or (key=='COMBINED_CATALOG_PHASE' and val in phases) or (key=='COMBINED_CATALOG_ERROR' and val in errors)):
        print(line);seen.add(line)
print('PHYSICAL_WINDOWS_GUI=NOT_RUN')
print('PRODUCTION_WRITE_ACTIVATED=false')
print('PRODUCT_ACCEPTED=false')
assert int(sys.argv[2])==0 and all(k+'=PASS' in seen for k in allowed)
PY
