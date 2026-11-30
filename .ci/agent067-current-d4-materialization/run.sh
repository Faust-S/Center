#!/usr/bin/env bash
set -euo pipefail
CORE="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
TOOLS="$GITHUB_WORKSPACE/review-tools/packages/t3-core"
AGENT="$GITHUB_WORKSPACE/exact-agent"
T2="$GITHUB_WORKSPACE/exact-t2"
SOURCE="$RUNNER_TEMP/agent067-current-source-review"
WORK="$RUNNER_TEMP/agent067-current-d4-materialization"
LOG="$WORK/private.log"
test "$(git -C "$TOOLS" rev-parse HEAD)" = '768b1ac256ba8c47c8de49a4342ae14c5f1b38dd'
test "$(git -C "$TOOLS" rev-parse 'HEAD^{tree}')" = '0b890420c50c4c21a38f04f00b3631f1eee5ff99'
test "$(git -C "$AGENT" rev-parse HEAD)" = '5493587baffe29c2fb2bd2e8b43b28ded0d99911'
test "$(git -C "$AGENT" rev-parse 'HEAD^{tree}')" = 'd2bca092a42440cf1c5854898ddc567f89a00fde'
mkdir "$WORK"
# Reuse the original two-source reconstruction and original Factory2 seals.
# This exact invocation has no authority to accept or activate a candidate.
bash .ci/agent067-current-source-review/run.sh
node --test "$TOOLS/tests/c3-current-stage-d-materialization.test.mjs" >"$LOG" 2>&1 || { echo D4_MATERIALIZATION_CONTROLS_FAIL; exit 1; }
echo D4_MATERIALIZATION_CONTROLS=4/4
# Two fresh Kernel builds from separately reconstructed original sources.
for copy in first second; do
 cp -a "$SOURCE/$copy/protected" "$WORK/kernel-$copy"
 (
  cd "$WORK/kernel-$copy"
  npm ci --ignore-scripts --no-audit --no-fund >>"$LOG" 2>&1 || { echo D4_KERNEL_DEPENDENCIES_FAIL; exit 1; }
  node scripts/build.mjs >>"$LOG" 2>&1 || { echo D4_KERNEL_BUILD_FAIL; exit 1; }
 )
done
python "$CORE/scripts/prepare-protected-k036-candidate.py" \
 "$CORE/qualified-runtime/iwxa-kernel-k036-same-store-history-20261019-qualified.1.zip" \
 "$WORK/kernel-first/dist" "$WORK/kernel-second/dist" "$WORK/candidate" >>"$LOG" 2>&1 || { echo D4_KERNEL_PACKAGE_FAIL; exit 1; }
python - "$WORK" <<'PY'
import hashlib,sys,zipfile
from pathlib import Path
w=Path(sys.argv[1])
archive=w/'candidate/iwxa-kernel-k036-protected-history-20261129-candidate.1.zip'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='97e59135e6cc692107ef3082c89ef23c79b48b454f3885f7a3d7014f81ac38e3'
with zipfile.ZipFile(archive) as z:z.extractall(w/'kernel-dist')
print('D4_ORIGINAL_KERNEL_INDEPENDENT_BUILDS=2/2')
PY
(
 cd "$CORE"
 npm ci --ignore-scripts --no-audit --no-fund >>"$LOG" 2>&1 || { echo D4_WORKSPACE_DEPENDENCIES_FAIL; exit 1; }
)
for copy in first second; do
 (
  cd "$CORE"
  test ! -e dist
  npm run build >>"$LOG" 2>&1 || { echo D4_WORKSPACE_BUILD_FAIL; exit 1; }
  node scripts/verify-dist.mjs >>"$LOG" 2>&1 || { echo D4_WORKSPACE_DIST_VERIFY_FAIL; exit 1; }
 )
 mv "$CORE/dist" "$WORK/workspace-$copy"
 node "$CORE/scripts/build-original-agent-one-dist.mjs" \
 --qualified-kernel-dist "$WORK/kernel-dist" --agent-profile "$AGENT/config/original-t2-agent-product.json" \
 --t3-build "$WORK/workspace-$copy" --output "$WORK/one-dist-$copy" --receipt "$WORK/receipt-$copy.json" \
 --desktop-agent-control --qualification-kernel-candidate iwxa-kernel-k036-protected-history-20261129-candidate.1 \
 >>"$LOG" 2>&1 || { echo D4_ONE_DIST_ASSEMBLY_FAIL; exit 1; }
done
echo D4_WORKSPACE_BUILD_AND_DIST_VERIFY=2/2
echo D4_ORIGINAL_ONE_DIST_ASSEMBLY=2/2
# Compare every original source file after both builds. Never log source paths
# or bytes, and do not use any generated directory as the original inventory.
python - "$SOURCE" "$WORK" <<'PY'
import hashlib,sys
from pathlib import Path
source,work=map(Path,sys.argv[1:])
for copy in ('first','second'):
    root=source/copy/'protected'
    files=[p for p in root.rglob('*') if p.is_file()]
    assert len(files)==444
    for p in files:
        built=work/('kernel-'+copy)/p.relative_to(root)
        assert not p.is_symlink() and built.is_file() and not built.is_symlink()
        assert hashlib.sha256(p.read_bytes()).digest()==hashlib.sha256(built.read_bytes()).digest()
print('D4_ORIGINAL_SOURCE_FILES_UNCHANGED=888/888')
PY
for checkout in "$T2" "$CORE" "$AGENT" "$TOOLS"; do
 git -C "$checkout" diff --quiet HEAD -- || { echo D4_TRACKED_SOURCE_CHANGED; exit 1; }
done
echo D4_TRACKED_SOURCE_INTEGRITY=PASS
python - "$TOOLS" "$SOURCE" "$WORK" <<'PY'
import json,sys
from pathlib import Path
tools,source,w=map(Path,sys.argv[1:])
doc=tools/'docs'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
m={'platformArchive':source/'platform-inputs.zip','platformManifest':source/'t3-platform-inputs.json',
   'kernelArchive':w/'candidate/iwxa-kernel-k036-protected-history-20261129-candidate.1.zip',
   'workspaceFirst':w/'workspace-first','workspaceSecond':w/'workspace-second',
   'oneDistFirst':w/'one-dist-first','oneDistSecond':w/'one-dist-second',
   'receiptFirst':w/'receipt-first.json','receiptSecond':w/'receipt-second.json'}
value={'technicalReview':read(doc/'C3_T3_040_K036_CURRENT_SUBJECT_TECHNICAL_REVIEW.json'),
       'observations':read(doc/'C3_T3_040_K036_CURRENT_RUN_OBSERVATIONS.json'),
       'observedGraphReview':read(source/'candidate-current-subject-review.json'),
       'materialized':{k:str(v) for k,v in m.items()},'approvedEvidence':None}
(w/'verification-input.json').write_text(json.dumps(value),encoding='utf-8')
PY
node "$TOOLS/scripts/verify-c3-current-stage-d-materialization.mjs" "$WORK/verification-input.json" "$WORK/raw-materialization.json" >>"$LOG" 2>&1 || {
 grep -E '^(CURRENT_D4_[A-Z_]+)$' "$LOG" || true
 echo D4_MATERIALIZATION_VERIFY_FAIL
 exit 1
}
python - "$WORK/raw-materialization.json" <<'PY'
import json,re,sys
from pathlib import Path
r=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
assert r['status']=='TECHNICAL_REHEARSAL_MATERIALIZATION_VERIFIED'
assert r['reconstructedSourceGraphVerified'] and r['releaseByteIdentityToPreAcceptance']
assert r['executionSubjectSha256'] is None and r['runtimeAcceptanceReceiptSha256'] is None
assert r['fullStageDExecuted'] is False and r['stageDPassed'] is False
assert r['productionWriteActivation'] is False and r['productAccepted'] is False
assert re.fullmatch('[a-f0-9]{64}',r['materializationSha256'])
print('CURRENT_D4_MATERIALIZED_ARTIFACTS=PASS')
print('CURRENT_D4_MATERIALIZATION_SHA256='+r['materializationSha256'])
print('D4_ONE_DIST_FILES='+str(r['artifacts']['oneDist']['files']))
print('D4_TECHNICAL_REHEARSAL=PASS')
print('D4=NOT_ACCEPTED')
print('PRODUCTION_WRITE_ACTIVATED=false')
print('PRODUCT_ACCEPTED=false')
PY
