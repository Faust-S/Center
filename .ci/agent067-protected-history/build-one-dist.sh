#!/usr/bin/env bash
set -euo pipefail
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
AGENT="$GITHUB_WORKSPACE/exact-agent"
NATIVE="$GITHUB_WORKSPACE/exact-native"
WORK="$RUNNER_TEMP/agent067-one-dist-proof"
LOG="$WORK/private.log"
test "$(git -C "$AGENT" rev-parse HEAD)" = "5493587baffe29c2fb2bd2e8b43b28ded0d99911"
test "$(git -C "$AGENT" rev-parse 'HEAD^{tree}')" = "d2bca092a42440cf1c5854898ddc567f89a00fde"
test "$(git -C "$NATIVE" rev-parse HEAD)" = "c80df61ca0970b638898e099d45bc74c469d984e"
test "$(git -C "$NATIVE" rev-parse 'HEAD^{tree}')" = "1e70e1301f9583dbd184d31f340843d9dc73228d"
test "$(git -C "$CORE" rev-parse HEAD)" = "105738cdba6c4ed6c412e989577ee01b709d50ba"
test "$(git -C "$CORE" rev-parse 'HEAD^{tree}')" = "6548bed4f8387e4cb05fe77f77ac47bf5b4efb76"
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
echo PRODUCT_ACCEPTED=false

# Verify that the physical recovery qualification used the exact same
# executable source tree and changed only these qualification inputs.
# Do not substitute a newer commit for the installed product pin.
git -C "$CORE" fetch --no-tags --depth=1 origin 9921da67c75813481b7fdfd82887b6b76047d1a9 >>"$LOG" 2>&1
test "$(git -C "$CORE" rev-parse FETCH_HEAD)" = "9921da67c75813481b7fdfd82887b6b76047d1a9"
test "$(git -C "$CORE" rev-parse 'FETCH_HEAD^{tree}')" = "eb415ff0d8d962fdaa6bbf3e8560b01fb5007cf6"
git -C "$GITHUB_WORKSPACE/exact-core" diff --name-only HEAD FETCH_HEAD > "$WORK/recovery-source-diff.txt"
python - "$WORK/recovery-source-diff.txt" <<'PY'
import sys
from pathlib import Path
paths=set(Path(sys.argv[1]).read_text().splitlines())
assert paths=={
 'packages/t3-core/docs/IWXA_WORKSPACE_WORKFLOW_DEVELOPMENT_RU.md',
 'packages/t3-core/scripts/qualify-k036-personal-signed-protected-write.mjs'}
print('PHYSICAL_RECOVERY_EXECUTABLE_SOURCE_EQUIVALENCE=PASS')
PY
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
 --desktop-agent-control --qualification-kernel-candidate iwxa-kernel-k036-protected-history-20261129-candidate.1 \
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
 assert.equal(receipt.original_kernel_candidate_archive_sha256,'97e59135e6cc692107ef3082c89ef23c79b48b454f3885f7a3d7014f81ac38e3');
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
console.log('PRODUCT_GRAPH_ACCEPTANCE_BINDING=PENDING');
console.log('RUNTIME_ACCEPTANCE=PENDING');
console.log('D4=PENDING');
console.log('PRODUCTION_WRITE_ACTIVATED=false');
console.log('PRODUCT_ACCEPTED=false');
JS
