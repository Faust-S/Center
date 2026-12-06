import json,os,re,subprocess
from pathlib import Path
EXPECTED={"agent":"ce77e95cf7f011052b91fa1ab51d4ea6dd3cdcde","agentTree":"a9990ca8a0f8f310b73266c8285390ec0c90aae3","core":"cba2c4b6d09f0665ae07091f632602b280ed222a","coreTree":"c5463fea39700196c506158d38c16be06065a151","t2":"2a85af7bb28c84eba3e2a69f4191707d3347c107","t2Tree":"d90cdfea6604e303e87aa97304a95d3173386d24","t3":"98755b1214e6b0cf4ca775370c62805a505b60c7","t3Tree":"d33299f7c7b84d1a208863402286921e38dfdccc","overlay":"29729fe5575a95b26709cbef7c1d33e4bb85c39e","overlayTree":"8a4378c8808bca60750f8eca7055e8b7e071b712","atlas":"649ceccec0aeb104f0d92d026d1ef2c0e2b96f49","atlasTree":"e266b7166ce9eeb580351db8795289222d644fd0","scope":"NEXT_AGENT_COMBINED_INSTALLED_READ_ONLY","productionActivation":False,"publish":False}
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
    print("EXACT_INSTALLED_ADMISSION=PASS")
