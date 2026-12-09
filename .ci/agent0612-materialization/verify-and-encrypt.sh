#!/usr/bin/env bash
set -euo pipefail
umask 077
root="$GITHUB_WORKSPACE"
graph="$RUNNER_TEMP/agent-next-current-subject"
dist="$RUNNER_TEMP/agent067-one-dist-proof"
first="$RUNNER_TEMP/personal-protected-k036/protected"
second="$graph/rebuilt/protected"
core="$root/exact-core/packages/t3-core"
helper="$root/exact-overlay/tools/ci/t3-041-original-k036-build.mjs"
work="$RUNNER_TEMP/agent0612-materialization"
mkdir "$work"
(
 cd "$second"
 npm ci --ignore-scripts --include=dev --no-audit --no-fund
 node scripts/build.mjs
 node "$helper" verify "$second"
) > "$work/second.private.log" 2>&1 || { echo SECOND_ORIGINAL_KERNEL_BUILD_FAIL; exit 1; }
python - "$first" "$second" "$graph" "$core" <<'PY'
import json,hashlib,sys
from pathlib import Path
first,second,graph,core=map(Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pin=json.loads((core/'scripts/protected-k036-combined-security-candidate-identity.json').read_text())
assert pin['archiveSha256']=='fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e'
assert pin['releaseAccepted'] is False and pin['productionActivation'] is False
assert first.resolve()!=second.resolve()
for row in pin['files']:
    for tree in (first,second):
        p=tree/'dist'/row['path']
        assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(tree.resolve())
        assert sha(p)==row['sha256']
for copy,root in [('first',first),('second',second)]:
    rows=json.loads((graph/(copy+'-source-inventory.json')).read_text())
    assert rows and len({r['path'] for r in rows})==len(rows)
    for row in rows:
        p=root/row['path']
        assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve())
        assert sha(p)==row['sha256']
r=json.loads((graph/'candidate-current-subject-review.json').read_text())
s=r['currentT3Subject']
assert s['agentSourceCommit']=='8c21a8f4f848913438ceaa320de093f50c969504' and s['coreSourceCommit']=='74efdca457d5ec7b5c79c19e8edefaea022e02fb'
assert s['coreTreeSha']=='6f18559cdff138391de25a3368b3f185ea581969'
assert s['kernelArchiveSha256']=='fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e'
assert r['subjectSha256']!='089bc5cbee255810e8c872bbd766045bf23d0707a82ec1919e1204fc0a47b7f9'
assert r['subjectSha256']=='14fa21323caaffa725eaa887df1798209521c10e83692c3f7ad6018b38723059'
assert s['productGraphSha256']=='ea5c4b846e234463976d3bc8cabdf4fbf3ea43f59c01d2ff68ae9833fc212005'
assert s['workspaceSha256']=='3ed64bdceff4091c7fa05451b19b7528b90077e9332564427d7c459708513285'
assert s['preAcceptanceDistSha256']=='898f6308438540c1b810502c106f9b80fb6b535160ccf754a5a95504ae651f3f'
print('EXACT_PREACCEPTANCE_BYTES_MATCH=PASS')
assert r['productionWriteActivation'] is False and r['productAccepted'] is False
print('TWO_ORIGINAL_KERNEL_BUILDS_EXACT_FILES=8/8')
print('BOTH_ORIGINAL_SOURCE_INVENTORIES_UNCHANGED=PASS')
PY
for source in exact-agent exact-t2 exact-native exact-core exact-overlay exact-platform; do
 git -C "$root/$source" diff --quiet HEAD -- || { echo "TRACKED_SOURCE_CHANGED_CHECKOUT=$source"; exit 1; }
done
echo TRACKED_SOURCE_UNCHANGED=PASS
mkdir "$work/payload"
cp -a "$dist/first-compiled" "$work/payload/workspace-first"
cp -a "$core/dist" "$work/payload/workspace-second"
cp -a "$dist/dist" "$work/payload/one-dist-first"
cp -a "$dist/dist-second" "$work/payload/one-dist-second"
cp "$dist/receipt.json" "$work/payload/receipt-first.json"
cp "$dist/receipt-second.json" "$work/payload/receipt-second.json"
cp "$graph/candidate-current-subject-review.json" "$work/payload/graph-review.json"
cp "$graph/platform/platform-inputs.zip" "$work/payload/platform-inputs.zip"
python - "$work" <<'PY'
from pathlib import Path
import zipfile,sys
w=Path(sys.argv[1]); root=w/'payload'
total=0
with zipfile.ZipFile(w/'materialization.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
    for p in sorted(root.rglob('*')):
        assert not p.is_symlink() and p.resolve().is_relative_to(root.resolve())
        if p.is_dir():continue
        assert p.is_file()
        total+=p.stat().st_size
        assert total<300_000_000
        z.write(p,p.relative_to(root).as_posix())
PY
openssl cms -encrypt -binary -aes-256-gcm -outform DER -in "$work/materialization.zip" \
 -out "$RUNNER_TEMP/agent0612-materialization.cms" .ci/agent0612-materialization/recipient.pem
echo ENCRYPTED_MATERIALIZATION_ONLY=PASS
echo D4=NOT_ACCEPTED
echo PRODUCTION_WRITE_ACTIVATED=false
echo PRODUCT_ACCEPTED=false
