#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$GITHUB_WORKSPACE"
tools=.ci/agent0612-d4
work="$RUNNER_TEMP/agent0612-d4"
core="$GITHUB_WORKSPACE/exact-core/packages/t3-core"
admit="$work/admitted"
dist="$RUNNER_TEMP/agent067-one-dist-proof"
graph="$RUNNER_TEMP/agent-next-current-subject"
one="$RUNNER_TEMP/personal-protected-k036/protected"
two="$graph/rebuilt/protected"
mkdir "$work" "$work/result"
run_step() { local name="$1"; shift; "$@" >"$work/result/$name.log" 2>&1 || exit 1; printf '%s\n' "$name" >> "$work/phases"; }
run_step admission python "$tools/private-input.py" "$GITHUB_WORKSPACE/exact-d4-data" "$core" "$admit"
python "$tools/preflight.py" "$GITHUB_WORKSPACE" "$admit/stage.json" >>"$work/result/admission.log" 2>&1
cp "$tools/verify-materialization.mjs" "$admit/canonical/scripts/verify-c3-current-stage-d-materialization.mjs"
run_step original-kernel-first-build bash .ci/agent-next-prebind/run-personal-writer.sh
if ! bash .ci/agent0612-materialization/build-one-dist.sh >"$work/result/two-workspaces-and-one-dists.log" 2>&1; then
  if test -f "$dist/private.log" && test ! -L "$dist/private.log"; then
    tail -c 32768 "$dist/private.log" >"$work/result/one-dist-error.log"
  fi
  exit 1
fi
printf '%s\n' two-workspaces-and-one-dists >> "$work/phases"
run_step independent-reconstruction-and-graph bash .ci/agent0612-materialization/review-current-subject.sh
run_step second-kernel-build-and-source-integrity bash "$tools/verify-builds.sh"
python - "$work" <<'PY'
import json,os,sys
from pathlib import Path
w=Path(sys.argv[1])
with (w/'result/ledger.json').open('x') as handle:
 json.dump(dict(runId=os.environ['GITHUB_RUN_ID'],headSha=os.environ['GITHUB_SHA'],phases=(w/'phases').read_text().splitlines()),handle)
PY
python "$tools/kernel-witness.py" "$one/dist" "$two/dist" "$core/scripts/protected-k036-combined-security-candidate-identity.json" "$admit/stage.json" "$work/kernel-witness.zip" >"$work/result/kernel-witness.log" 2>&1
node "$tools/verify-run.mjs" "$admit" "$graph" "$dist" "$core" "$work/kernel-witness.zip" "$work/result" >"$work/result/verify.log" 2>&1
