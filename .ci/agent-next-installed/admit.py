import json,os,re,subprocess
from pathlib import Path
EXPECTED={"agent":"8c21a8f4f848913438ceaa320de093f50c969504","agentTree":"8b293ece6671fa96fb0389c6e3a0b8b01e5a6618","core":"74efdca457d5ec7b5c79c19e8edefaea022e02fb","coreTree":"6f18559cdff138391de25a3368b3f185ea581969","t2":"2a85af7bb28c84eba3e2a69f4191707d3347c107","t2Tree":"d90cdfea6604e303e87aa97304a95d3173386d24","t3":"98755b1214e6b0cf4ca775370c62805a505b60c7","t3Tree":"d33299f7c7b84d1a208863402286921e38dfdccc","overlay":"29729fe5575a95b26709cbef7c1d33e4bb85c39e","overlayTree":"8a4378c8808bca60750f8eca7055e8b7e071b712","atlas":"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3","atlasTree":"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1","scope":"PREPARATORY_ORIGINAL_WORKSPACE_WINDOWS_CATALOG","productionActivation":False,"publish":False,"version":"0.6.12","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d"}
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    ref=os.environ["GITHUB_REF"]
    prefix="refs/heads/ci/once/agent067-protected-history/"
    assert os.environ["GITHUB_REPOSITORY"]=="Faust-S/Center" and os.environ["GITHUB_EVENT_NAME"]=="push" and os.environ["RUNNER_ENVIRONMENT"]=="github-hosted"
    assert ref.startswith(prefix)
    parent=ref[len(prefix):]
    head=git("rev-parse","HEAD")
    request=".github/ci-requests/agent-next-installed.json"
    assert re.fullmatch("[a-f0-9]{40}",parent)
    assert all(event.get(k) is False for k in ("created","deleted","forced"))
    assert event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
    assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
    assert git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+request
    assert json.loads(Path(request).read_text())=={**EXPECTED,"prepared_sha":parent}
    print("EXACT_PREPARATORY_INSTALLED_ADMISSION=PASS")
