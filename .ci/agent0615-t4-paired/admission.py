"""Exact one-time public Center admission. No private bytes or credentials in request."""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

P=json.loads("{\"schema\":\"IWXA_AGENT0615_T4_PAIRED_REQUEST/1\",\"scope\":\"W04_EXACT_STABLE_AND_WORKING_PREVERSION_FULL_17_24_58_AND_ORIGINAL_DESKTOP\",\"source\":\"db620cdce65b647c0d4588800d48dab628243a11\",\"sourceTree\":\"388e87737035d349ad45f55ec9dd6c9511f7ed6c\",\"candidate\":\"a32458a6b3365d38deaf22d20884639ff930c995\",\"candidateTree\":\"51107d60fa75c051db9ceebcbcad115a4701b924\",\"baselineEntries\":4181,\"candidateEntries\":4186,\"allowedDelta\":{\"AGENTS.md\":[\"100644 blob ee65925b03093f81ba2aa5ed3231c2496a2d335b\",\"100644 blob 4443b9753d841288f8a64871d90ed89a772bedee\"],\"qualification/agent0615/t4-desktop-functional-witness.json\":[null,\"100644 blob a47fddc7967d33722bbf9ea50ee5e7ec6d5cb13d\"],\"qualification/agent0615/t4-integration-audit.json\":[null,\"100644 blob c3dd2745c730eae780879451e0d827dbcb16fa2d\"],\"qualification/agent0615/t4-large-source-workspace-ui-witness.json\":[null,\"100644 blob a2b8e6f0070e7c018e3894f55f36ad810e7d7f77\"],\"qualification/agent0615/t4-local-addressed-witness.json\":[null,\"100644 blob 01802bf3cab70e062dd1b2eba07114f2eba241c5\"],\"qualification/agent0615/t4-local-end-to-end-witness.json\":[null,\"100644 blob dd1de7f3ae1dd05eca74331bdcf61dab100692e1\"]},\"sharedPins\":{\"requirements-ci.txt\":\"02fb6d155c55fac9433ab00f074a2307dc393b58\",\"tests/test_t4_quantities_tool.py\":\"38f098b8e9cba0db2ade3e9b7b6535033936bc68\",\"runtime/personal_agent.py\":\"d834a1ddd2e16005120ebecf60eae0235837ed10\",\"runtime/daily_driver_engine.py\":\"f711593b0ee9ba5b9e930b2dce575632be773a9a\",\"runtime/durable_automation.py\":\"a3772f60ef0826e5293ea7aa60b667e92c419933\",\"tools/t3_one_core_payload.py\":\"772cd65ef8ff7308dcf451b7600d565fdd3379b5\",\"schemas/causal-binding.schema.json\":\"d1bd1c808b9e20e0ad9462982e195d9ca6330fa6\",\"schemas/typed-ref.schema.json\":\"cc2f4b34dc73081496b988769b81010c4eadea5b\",\"schemas/context-projection.schema.json\":\"a604fb557ed77f6da324d65cbfbebd4b5e2a0107\",\"schemas/automation-job.schema.json\":\"e47c3e430cd9ee448ba44e2e32b54b0dbef61e35\",\"desktop/package.json\":\"1c2e73ca885a2ea3874083aa16b41b0ea03f5555\",\"desktop/package-lock.json\":\"76ed308e610de20bdbbffc0565ee48598ac79242\",\"desktop/tsconfig.json\":\"96f0db734291286b0e2b1ed83cf27b6e150ccbd5\",\"desktop/src/workbench.tsx\":\"6dbd052727c96c33c1092c218bc0268b44934c39\",\"desktop/src/research-readiness-control.tsx\":\"b7ec066467fa06f2c15bd113a4e346cbf171facb\",\"desktop/tests/research-followup-control.test.mjs\":\"500da9b90d499898ef0984389ece8bd14f31615f\",\"desktop/tests/combined-research-control.test.mjs\":\"ac6bd1530276aa2d63b088ffa7f93dd6b26435c3\",\"desktop/tests/web-research-entry.test.mjs\":\"7b2f2de86a4f77fbecc57b08b344ac3607146f3e\",\"desktop/tests/tools-read-execution-route.test.mjs\":\"5ee0ef23bc860bbfde2ffe58da70389dd912914f\",\"desktop/tests/task-composer-workspace.test.mjs\":\"cc41c1ba412c37baa48c776522bfb25b1e9248e5\",\"desktop/tests/browser-pane-model.test.mjs\":\"576b7688c7560f1a924720c7e74c5c873c6af616\",\"desktop/tests/research-quantity-control.test.mjs\":\"b8cd43b8d1f20a866c379549b961e4fb58ad2a36\",\"desktop/tests/t2-domain-composer-readback.test.mjs\":\"83acd228908c83cbe9fc4703a5c31a1095a2a501\",\"desktop/tests/workbench-workspace-refresh.test.mjs\":\"587f63e36f0723c60ce1f919821b1e3de57ea655\",\"desktop/tests/workspace-navigation-integration.test.mjs\":\"1adac3fa21d023d5d8af9cc216fd356cf84945a7\",\"desktop/tests/workspace-navigation.test.mjs\":\"c802a480fff269f2d80ab4e3e47f7342c71cdc84\",\"desktop/tests/preview-dock-model.test.mjs\":\"ca2eaf9f92482509bf5b4dc0a7b164f3a205e81d\",\"desktop/tests/agent062-v8-progressive-ux.test.mjs\":\"efdedd9c8951e7427f2a3e0b47d79990bc821bdd\"},\"t4\":\"e1af2d98109fee97d454e8f6bdc6e41b718b0337\",\"t4Tree\":\"a6e04fcabf4f4ce2586551b267ee13c7a4d1f58f\",\"benchmarkBlob\":\"38f098b8e9cba0db2ade3e9b7b6535033936bc68\",\"historicalBenchmark\":49250855405,\"uiCases\":194,\"originalNodeChecks\":224,\"witnessesPerSide\":48,\"limitSeconds\":1800,\"prior\":[{\"id\":49018738913,\"sha\":\"d8b8e600a15ccca1febdd392a9bc81156b0fe565\",\"path\":\".github/workflows/t4-agent-full-paired.yml\",\"conclusion\":\"success\"},{\"id\":49109049308,\"sha\":\"3ef08ced7cfdc96c69160ce31004967242d002e7\",\"path\":\".github/workflows/t4-native-owner-integrity-regression.yml\",\"conclusion\":\"success\"},{\"id\":49131065642,\"sha\":\"689b707571d07cd7beb3ea020fc118a801fdc563\",\"path\":\".github/workflows/t4-projection-schema-short-pair.yml\",\"conclusion\":\"success\"},{\"id\":49155215997,\"sha\":\"7b3769408e4202ba3d430d4004c98b99dbdf8299\",\"path\":\".github/workflows/t4-automation-schema-attribution.yml\",\"conclusion\":\"success\"},{\"id\":49159439929,\"sha\":\"5633e3fc1ab43b4638940c35933ea2f831c3f240\",\"path\":\".github/workflows/t4-automation-readback-short-pair.yml\",\"conclusion\":\"success\"},{\"id\":49110981534,\"sha\":\"7915fb3f2711f633a9550f1d177edef8cf766970\",\"path\":\".github/workflows/t4-hardened-full-paired.yml\",\"conclusion\":\"failure\"},{\"id\":49140360819,\"sha\":\"b5ce4ebb3788b8359408ac7a4b5c2d45a62ebfcd\",\"path\":\".github/workflows/t4-projection-full-paired.yml\",\"conclusion\":\"failure\"},{\"id\":49016131758,\"sha\":\"feabc1e9adc6d087b193e8507e2133b45926b16c\",\"path\":\".github/workflows/t4-agent-discovery.yml\",\"conclusion\":\"success\"},{\"id\":49017100889,\"sha\":\"f75483faf97c2803b45a4b7d287dc41da22cef68\",\"path\":\".github/workflows/t4-agent-discovery.yml\",\"conclusion\":\"success\"},{\"id\":49112238575,\"sha\":\"098c523a27ebaf272a26cc02a8c0a4c309efc4e8\",\"path\":\".github/workflows/t4-hardened-functional-regression.yml\",\"conclusion\":\"success\"},{\"id\":49113269450,\"sha\":\"9351009ba052f0f5dc10b7d25fe7451b1b1c54cf\",\"path\":\".github/workflows/t4-hardened-source-package.yml\",\"conclusion\":\"success\"},{\"id\":49250855405,\"sha\":\"2c8607de76aa4d871c70df86cbed3716fe20ab2e\",\"path\":\".github/workflows/t4-automation-full-paired.yml\",\"conclusion\":\"success\"},{\"id\":49275330513,\"sha\":\"351ea4bf591f3cd8fc667e112166ae2824845446\",\"path\":\".github/workflows/t4-final-source-ui-owner.yml\",\"conclusion\":\"success\"},{\"id\":49299510968,\"sha\":\"834133f4c72d2845aa734e680a648110a9a72c39\",\"path\":\".github/workflows/agent0614-w154-flint-task.yml\",\"conclusion\":\"success\"},{\"id\":49323942893,\"sha\":\"d692dfb43f50935018cafb7da09bd850ef976358\",\"path\":\".github/workflows/agent0614-full-regression.yml\",\"conclusion\":\"success\"}],\"typescript\":\"5.9.3\",\"python\":\"3.12\",\"node\":\"22.16.0\",\"originalRunner\":\"43d43490b9e546c645382d989f25870e0264a554\",\"originalUiRunner\":\"5dd2daa00fa27ce6dba9d98b62cef2f7777f1a6e\",\"reason\":\"Complete exact private checkout and locked Desktop/Python toolchain unavailable in local extracted installation; one authorized public Center run.\",\"publish\":false,\"installedAccepted\":false,\"protectedWriteActivation\":false,\"productAccepted\":false}")
REQUEST=".github/ci-requests/agent0615-t4-paired.json"
PREFIX="refs/heads/ci/once/agent0615-t4-paired/"
ROOT=Path(__file__).resolve().parents[2]
HELPERS={
    ".ci/agent065-modeling/qualify.py":"50c1d4366eaf249fb0887511a84893e6bb2e7ea9",
    ".ci/agent065-modeling/public_lock.py":"8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    ".ci/agent065-modeling/failure_coordinates.py":"8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    ".ci/agent065-modeling/report_evidence.py":"12016a7c57b55ec7827cea95509b05fe28c647f9",
    ".ci/t4-automation-full-paired/qualify.py":P["originalRunner"],
}
def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,stderr=subprocess.DEVNULL).decode().strip()
def blob(path):
    raw=path.read_bytes()
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode("ascii")+raw).hexdigest()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]
    head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent))
        and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent
        and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads((ROOT/REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent}
        and all(git("rev-parse","HEAD:"+path)==sha and blob(ROOT/path)==sha
                for path,sha in HELPERS.items()))
def prior():
    token=os.environ.pop("QUALIFICATION_READ_TOKEN","")
    if not token:return False
    for p in P["prior"]:
        req=urllib.request.Request("https://api.github.com/repos/Faust-S/Center/actions/runs/"+str(p["id"]),
            headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json"})
        with urllib.request.urlopen(req,timeout=30) as response:
            row=json.load(response)
        if (row.get("id")!=p["id"] or row.get("repository",{}).get("full_name")!="Faust-S/Center"
            or row.get("head_sha")!=p["sha"] or row.get("path")!=p["path"]
            or row.get("run_attempt")!=1 or row.get("status")!="completed" or row.get("conclusion")!=p["conclusion"]):
            return False
    return True
if __name__=="__main__":
    try:
        ok=admit()
        print("EXACT_ADMISSION="+("PASS" if ok else "FAIL"),flush=True)
        if not ok:sys.exit(1)
        ok=prior()
        print("PRIOR_QUALIFICATIONS="+("PASS" if ok else "FAIL"),flush=True)
        sys.exit(0 if ok else 1)
    except Exception:
        print("ADMISSION_INTERNAL=FAIL",flush=True)
        sys.exit(1)
