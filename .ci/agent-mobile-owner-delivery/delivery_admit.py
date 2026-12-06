"""Admit a single exact encrypted-candidate delivery before reading private data."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys

WORKFLOW='agent-mobile-owner-delivery'
PREFIX='refs/heads/ci/once/'+WORKFLOW+'/'
REQUEST='.github/ci-requests/'+WORKFLOW+'.json'
PREPARED='.ci/agent-mobile-owner-delivery/delivery-request.json'
KEY_PATH='.ci/agent-mobile-owner-delivery/delivery-recipient.pem'
EXPECTED={
  "candidate": "a5ee628e3fa07e12263d59e411b08ad1efe35e54",
  "tree": "6c985ab606e0d020faefcbbe34fc49bd837ca580",
  "original_t3": "70596406435db66d6fda82ea735906f43fa1025d",
  "original_t3_tree": "0455a845e88a334a75aaa2e60d87569aff652959",
  "recipient_sha256": "a9062f645bea5acbbd5f175673bddee67866bdb37a318d2df372fee7316d75fe",
  "scope": "ENCRYPTED_ARM64_ONE_TIME_PRIVATE_CHAT_TRANSFER",
  "format": "IWXAENC1",
  "release_status": "CANDIDATE_NOT_ACCEPTED"
}
SHA=re.compile(r'[0-9a-f]{40}\Z')

def require(ok):
    if not ok: raise ValueError('DELIVERY_ADMISSION_DENIED')

def git(*args):
    return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode('utf-8').strip()

def read_json(path):
    p=Path(path);require(p.is_file() and not p.is_symlink() and p.stat().st_size<=8192)
    def unique(items):
        d={}
        for k,v in items:
            require(k not in d);d[k]=v
        return d
    return json.loads(p.read_text(encoding='utf-8'),object_pairs_hook=unique)

def admit(env,event):
    require(env.get('GITHUB_REPOSITORY')=='Faust-S/Center')
    require(env.get('GITHUB_EVENT_NAME')=='push')
    require(all(event.get(k) is False for k in ('created','deleted','forced')))
    ref=env.get('GITHUB_REF','');require(ref.startswith(PREFIX))
    parent=ref[len(PREFIX):];head=git('rev-parse','HEAD')
    require(SHA.fullmatch(parent) and SHA.fullmatch(head) and head==env.get('GITHUB_SHA'))
    require(event.get('ref')==ref and event.get('before')==parent and event.get('after')==head)
    require(git('rev-list','--parents','-n','1',head).split()==[head,parent])
    require(git('diff-tree','--no-commit-id','--name-status','-r',parent,head)=='A\t'+REQUEST)
    require(git('ls-tree',head,'--',REQUEST).split(' ',1)[0]=='100644')
    require(read_json(PREPARED)==EXPECTED)
    require(read_json(REQUEST)=={**EXPECTED,'workflow':WORKFLOW,'prepared_sha':parent})
    require(env.get('PRIVATE_PIN')==EXPECTED['candidate'] and env.get('PRIVATE_TREE')==EXPECTED['tree'])
    require(env.get('T3_PIN')==EXPECTED['original_t3'] and env.get('T3_TREE')==EXPECTED['original_t3_tree'])
    key=Path(KEY_PATH);require(key.is_file() and not key.is_symlink() and key.stat().st_size<=8192)
    require(hashlib.sha256(key.read_text(encoding='ascii').encode('ascii')).hexdigest()==EXPECTED['recipient_sha256'])
    return head

def main():
    try:
        p=Path(os.environ['GITHUB_EVENT_PATH']);require(p.is_file() and p.stat().st_size<=2_000_000)
        head=admit(os.environ,json.loads(p.read_text(encoding='utf-8')))
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        print('DELIVERY_ADMISSION=FAIL',flush=True);return 1
    print('DELIVERY_ADMISSION=PASS',flush=True)
    print('DELIVERY_REQUEST_HEAD='+head,flush=True);return 0

if __name__=='__main__': sys.exit(main())
