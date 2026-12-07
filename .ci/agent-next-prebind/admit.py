import json,os,re,subprocess
from pathlib import Path
P={"agent":"873622a02fcf06b4380d90023242d905ee2656d5","core":"cba2c4b6d09f0665ae07091f632602b280ed222a","kernelSource":"2a85af7bb28c84eba3e2a69f4191707d3347c107","native":"98755b1214e6b0cf4ca775370c62805a505b60c7","scope":"COMBINED_041_EXACT_PREBIND_GRAPH_NONPROMOTING","productionActivation":False,"publish":False,"agentTree":"7102001b39d26eab04b79ebf80500356e504b393","platform":"d055952b2fb56371dcf36559187d2afb9b70db89"}
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
ref=os.environ["GITHUB_REF"]
prefix="refs/heads/ci/once/agent067-protected-history/"
assert os.environ["GITHUB_REPOSITORY"]=="Faust-S/Center" and os.environ["GITHUB_EVENT_NAME"]=="push" and os.environ["RUNNER_ENVIRONMENT"]=="github-hosted"
assert ref.startswith(prefix)
parent=ref[len(prefix):]
head=git("rev-parse","HEAD")
request=".github/ci-requests/agent-next-prebind.json"
assert re.fullmatch("[a-f0-9]{40}",parent)
assert all(event.get(k) is False for k in ("created","deleted","forced"))
assert event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
assert git("rev-list","--parents","-n","1",head).split()==[head,parent]
assert git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+request
assert json.loads(Path(request).read_text())=={**P,"prepared_sha":parent}
for script in ("run-personal-writer.sh","build-one-dist.sh","review-current-subject.sh"):
    subprocess.run(["bash","-n",str(Path(__file__).parent/script)],check=True)
for script in ("review-current-subject.mjs","bind-current-candidate.mjs"):
    subprocess.run(["node","--check",str(Path(__file__).parent/script)],check=True)
print("EXACT_PREBIND_ADMISSION=PASS")
