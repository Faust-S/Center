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
assert json.loads(Path(request).read_text())=={'prepared':parent,**json.loads("{\"core\":\"105738cdba6c4ed6c412e989577ee01b709d50ba\",\"coreTree\":\"6548bed4f8387e4cb05fe77f77ac47bf5b4efb76\",\"agent\":\"c4fad7bd0ea99c5df89a12c9fa085e87f5355ceb\",\"agentTree\":\"6d719833fe95009122b18a8d25b3a4315d69cceb\",\"scope\":\"W08_43_EXACT_AGENT_WITNESS_CONSTRAINED_IFRAME\",\"product_accepted\":false}")}
print('EXACT_EDITOR_PROBE_ADMISSION=PASS')
