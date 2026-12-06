#!/usr/bin/env bash
set -euo pipefail
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
AGENT="$GITHUB_WORKSPACE/exact-agent"
NATIVE="$GITHUB_WORKSPACE/exact-native"
WORK="$RUNNER_TEMP/agent067-one-dist-proof"
LOG="$WORK/private.log"
test "$(git -C "$AGENT" rev-parse HEAD)" = "ca535aa4f8f3b7f81fff9586d7b6ac8c9766a8b7"
test "$(git -C "$AGENT" rev-parse 'HEAD^{tree}')" = "f8f8f138adc0d719186427d5a6aa5795195edf9a"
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

# A second actual Vite build, not a re-zip of the first build. The original
# assembler reads the same original protected candidate and exact Agent profile.
mv "$CORE/dist" "$WORK/first-compiled"
(
 cd "$CORE"
 npm run build >>"$LOG" 2>&1 || { echo REPRODUCIBLE_CORE_BUILD_FAIL; exit 1; }
)
node "$CORE/scripts/build-original-agent-one-dist.mjs" \
 --qualified-kernel-dist "$WORK/kernel" \
 --agent-profile "$AGENT/config/original-t2-agent-product.json" \
 --t3-build "$CORE/dist" --output "$WORK/dist-second" --receipt "$WORK/receipt-second.json" \
 --desktop-agent-control --qualification-kernel-candidate iwxa-kernel-k036-protected-history-20261204-candidate.3 \
 >>"$LOG" 2>&1 || { echo SECOND_ORIGINAL_ONE_DIST_ASSEMBLY_FAIL; exit 1; }
node --input-type=module - "$CORE" "$WORK" <<'JS'
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,lstatSync,readdirSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
const [core,work]=process.argv.slice(2);
const {collectDirectoryEntries,createStoredZip,readStoredZip}=await import(pathToFileURL(join(core,'scripts/zip-store.mjs')));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
function entries(root){
 function walk(path){
  const st=lstatSync(path);assert(!st.isSymbolicLink(),'UNEXPECTED_SYMLINK');
  if(st.isDirectory())for(const name of readdirSync(path))walk(join(path,name));else assert(st.isFile());
 }
 walk(root);
 const rows=collectDirectoryEntries(root).sort((a,b)=>a.name<b.name?-1:a.name>b.name?1:0);
 assert(rows.length>0&&rows.length<65535&&new Set(rows.map(r=>r.name)).size===rows.length);
 return rows;
}
function compare(first,second,code){
 const a=entries(first),b=entries(second);
 assert.deepEqual(a.map(x=>[x.name,sha(x.bytes)]),b.map(x=>[x.name,sha(x.bytes)]),code);
 return a;
}
const workspace=compare(join(work,'first-compiled'),join(core,'dist'),'COMPILED_WORKSPACE_MISMATCH');
const oneDist=compare(join(work,'dist'),join(work,'dist-second'),'ONE_DIST_MISMATCH');
const original=JSON.parse(readFileSync(join(work,'receipt.json'),'utf8'));
const rebuilt=JSON.parse(readFileSync(join(work,'receipt-second.json'),'utf8'));
for(const receipt of [original,rebuilt]){
 assert.equal(receipt.original_kernel_release_accepted,false);
 assert.equal(receipt.original_protected_history_write_activated,false);
 assert.equal(receipt.original_runtime_unchanged,true);
 assert.equal(receipt.original_kernel_candidate_archive_sha256,'fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e');
}
const zip=createStoredZip(oneDist),zip2=createStoredZip(entries(join(work,'dist-second')));
assert(zip.equals(zip2),'DETERMINISTIC_DIST_ARCHIVE_MISMATCH');
const roundtrip=readStoredZip(zip);
assert.equal(roundtrip.size,oneDist.length);
for(const row of oneDist)assert(roundtrip.get(row.name)?.equals(row.bytes),'ZIP_ROUNDTRIP_MISMATCH');
// Technical evidence only. The existing product graph authority and formal
// release acceptance/D4 must still bind the current exact subject. This
// archive is not a Factory2 release, .iwxa Exchange or accepted runtime.
writeFileSync(join(work,'qualification-only-one-dist.zip'),zip,{flag:'wx'});
console.log('REPRODUCIBLE_COMPILED_WORKSPACE=PASS');
console.log('REPRODUCIBLE_ORIGINAL_ONE_DIST=PASS');
console.log('QUALIFICATION_ONE_DIST_FILES='+oneDist.length);
console.log('QUALIFICATION_ONE_DIST_BYTES='+zip.length);
console.log('QUALIFICATION_ONE_DIST_ZIP_SHA256='+sha(zip));
console.log('QUALIFICATION_COMPILED_WORKSPACE_ZIP_SHA256='+sha(createStoredZip(workspace)));
console.log('QUALIFICATION_DIST_ROUNDTRIP=PASS');
// Record actual bytes from this run for the exact subject, not historical
// or inferred approval. Private qualification-only archive remains ephemeral.
writeFileSync(join(work,'observed-dist-digests.json'),JSON.stringify({
 workspaceSha256:sha(createStoredZip(workspace)),preAcceptanceDistSha256:sha(zip)
})+'\n',{flag:'wx'});
console.log('PRODUCT_GRAPH_ACCEPTANCE_BINDING=PENDING');
console.log('RUNTIME_ACCEPTANCE=PENDING');
console.log('D4=PENDING');
console.log('PRODUCTION_WRITE_ACTIVATED=false');
console.log('PRODUCT_ACCEPTED=false');
JS
