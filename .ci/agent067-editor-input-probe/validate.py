import json,os,subprocess
from pathlib import Path
def git(*args): return subprocess.check_output(['git',*args],text=True).strip()
event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
head=git('rev-parse','HEAD')
parent=event['before']
assert os.environ['GITHUB_REPOSITORY']=='Faust-S/Center'
assert os.environ['GITHUB_EVENT_NAME']=='push' and all(event[k] is False for k in ('created','deleted','forced'))
assert os.environ['GITHUB_SHA']==head==event['after']
assert os.environ['GITHUB_REF']==event['ref']=='refs/heads/ci/once/agent067-editor-input-probe/'+parent
assert git('rev-list','--parents','-n','1',head)==head+' '+parent
request='.github/ci-requests/agent067-editor-input-probe.json'
assert git('diff','--name-status',parent,head)=='A\t'+request
assert json.loads(Path(request).read_text())=={'prepared':parent,**json.loads("{\"core\":\"105738cdba6c4ed6c412e989577ee01b709d50ba\",\"coreTree\":\"6548bed4f8387e4cb05fe77f77ac47bf5b4efb76\",\"agent\":\"5493587baffe29c2fb2bd2e8b43b28ded0d99911\",\"agentTree\":\"d2bca092a42440cf1c5854898ddc567f89a00fde\",\"scope\":\"W08_44_EXACT_EXISTING_PREVIEW_UIA_READBACK\",\"product_accepted\":false}")}
print('EXACT_EDITOR_PROBE_ADMISSION=PASS')
