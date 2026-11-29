"""Exercise the existing exact Agent Setup source and One Dist admission.
No private source, artifacts or signed/user data are published.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

agent, source, dist, receipt, target = map(lambda s: Path(s).resolve(), sys.argv[1:])
sys.path.insert(0,str(agent))
from tools.t3_one_core_payload import (
    prepared_original_one_core_payload, _WORKFLOW_NATIVE_FILES,
    _WORKFLOW_NATIVE_ENTRIES,
)
def require(ok, code):
    if not ok:
        raise AssertionError(code)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

lock=agent/"config/public-module-sources.json"
rows=prepared_original_one_core_payload(source,dist,lock,receipt)
by_name=dict(rows)
require(len(rows)==len(by_name),"EXACT_MEMBER_NAMES")
for name in (*_WORKFLOW_NATIVE_FILES,*sorted(_WORKFLOW_NATIVE_ENTRIES)):
    require("t3-one-core/"+name in by_name,"ORIGINAL_WORKFLOW_MODULE_MISSING")
require(not target.exists(),"FRESH_STAGE_REQUIRED")
target.mkdir()
for name,p in rows:
    dest=target/name
    require(dest.resolve().is_relative_to(target),"MEMBER_OUTSIDE_STAGE")
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(p,dest)
    require(sha(dest)==sha(p),"ORIGINAL_MEMBER_CHANGED")
require(sha(target/"t3-one-dist/_iwxa/runtime/0.3.6/runtime.js")==sha(dist/"_iwxa/runtime/0.3.6/runtime.js"),"ORIGINAL_KERNEL_CHANGED")
require((target/"t3-one-dist/workspace/signed-workspace.html").is_file(),"ORIGINAL_SIGNED_HOST_MISSING")
entry=(target/"t3-one-core/src/t3/workspace-method-stage-reader.mjs").as_uri()
company=(target/"t3-one-core/src/t3/original-company-workspace-persistence.mjs").as_uri()
script=f"""
import assert from 'node:assert/strict';
const reader=await import({json.dumps(entry)});
const company=await import({json.dumps(company)});
assert.equal(typeof reader.createTrustedWorkspaceMethodProgramInputReader,'function');
assert.equal(typeof reader.createTrustedWorkspaceMethodStageReader,'function');
assert.equal(typeof reader.createTrustedWorkspaceMethodCorporateInputReader,'function');
assert.equal(typeof company.createTrustedCompanyAcceptedWorkflowResultReader,'function');
assert.equal(typeof company.createTrustedOriginalCompanyWorkspacePersistence,'function');
"""
subprocess.run(["node","--input-type=module","-e",script],cwd=target,check=True)
print("ORIGINAL_AGENT_ONE_DIST_ADMISSION_PASS")
print("NATIVE_WORKFLOW_SOURCE_CLOSURE_PASS files="+str(len(_WORKFLOW_NATIVE_FILES)))
print("EXACT_STAGED_MEMBER_READBACK_PASS members="+str(len(rows)))
