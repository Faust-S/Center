"""Reuse exact prior qualification and owner ciphertext; no private source is published."""
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen

from admit import CANDIDATE_PIN, CANDIDATE_TREE, PRIOR_RUN, PRIOR_ATTEMPT, PRIOR_ARTIFACT

PRIOR_HEAD = 'c0b2279b289d62c0484ab950b79c317965bf523b'
PRIOR_BRANCH = 'ci/once/agent066-browser-source/92f0607caed01173fea34db24c2b1d37bb07496a'
REPO_ID = 1444864852
WORKFLOW_ID = 432495794
ARTIFACT_NAME = 'IWXA-Agent-0.6.6-clean-candidate-ae38edd3-encrypted'
ARTIFACT_SIZE = 70424025
ARTIFACT_DIGEST = 'sha256:80a68eec1efcd59ccf42ecb44c6ea82b2feec17df3729ae30090382fa62d2a79'
SETUP_SHA = 'd42c2fd111148ad37a151361f3bcd19ca247d2dfe0ed6be6bd32cf90196d28d2'
SEALED_SHA = 'c608ced2400a5fe2ce831b213ae8c58cf89c6efc0b157e34338f465e49761afb'
JOBS = {
    'qualify / core': (141073013185, 'success'),
    'qualify / ocr': (141073013468, 'success'),
    'qualify / desktop-source': (141073013448, 'success'),
    'qualify / bundle': (141073013465, 'success'),
    'qualify / desktop': (141073013403, 'success'),
    'qualify / upgrade': (141073013435, 'failure'),
    'delivery / qualified owner package': (141082500165, 'skipped'),
}

WITNESS_CHANGES = {
    b'tests/test_setup_core_browser_installed.py': ('82137f0317ea716af85e30aed65de8def42b5098','a539f9d6fdbbe769a20124c240c6843666ddcaf3'),
    b'tools/qualify_setup_core_browser_gui.ps1': ('4490bb7a4ad80233e64d946cb8692dd467a4d89f','ff4195f0b5d0d12683c3f034071d598279e52a6f'),
    b'tools/qualify_setup_core_browser_installed.py': ('dec7b867ab6e0c6d0542772b18e88ffece394714','db8ba0eeb9ee521a6a1f3cfed0709667b97a3462'),
}


def require(ok):
    if not ok:
        raise ValueError('REUSE_EVIDENCE_INVALID')


def matches(row, expected):
    return isinstance(row, dict) and all(type(row.get(k)) is type(v) and row.get(k) == v for k,v in expected.items())


def step_ok(row, name, conclusion):
    steps = [s for s in row.get('steps', []) if s.get('name') == name]
    return len(steps) == 1 and matches(steps[0], {'status':'completed','conclusion':conclusion})


def verify_prior(run, jobs, artifacts):
    require(matches(run, {'id':PRIOR_RUN,'run_attempt':PRIOR_ATTEMPT,'workflow_id':WORKFLOW_ID,
                          'head_sha':PRIOR_HEAD,'head_branch':PRIOR_BRANCH,'status':'completed','conclusion':'failure',
                          'path':'.github/workflows/agent066-browser-source.yml'}))
    require(matches(run.get('repository'), {'id':REPO_ID}) and matches(run.get('head_repository'), {'id':REPO_ID}))
    require(jobs.get('total_count') == len(JOBS) and len(jobs.get('jobs', [])) == len(JOBS))
    seen = set()
    for row in jobs['jobs']:
        name = row.get('name')
        require(name in JOBS and name not in seen)
        seen.add(name)
        ident, conclusion = JOBS[name]
        require(matches(row, {'id':ident,'status':'completed','conclusion':conclusion,
                              'run_attempt':PRIOR_ATTEMPT,'head_sha':PRIOR_HEAD}))
        if name.startswith('qualify / '):
            require(step_ok(row,'Admit exact one-time request before private access','success'))
            require(step_ok(row,'Grouped verification on temporary private checkout',conclusion))
            require(step_ok(row,'Preserve encrypted clean-installed candidate','success' if name == 'qualify / desktop' else 'skipped'))
    require(seen == set(JOBS))
    require(artifacts.get('total_count') == 1 and len(artifacts.get('artifacts', [])) == 1)
    artifact = artifacts['artifacts'][0]
    require(matches(artifact, {'id':PRIOR_ARTIFACT,'name':ARTIFACT_NAME,'size_in_bytes':ARTIFACT_SIZE,
                               'digest':ARTIFACT_DIGEST,'expired':False}))
    require(matches(artifact.get('workflow_run'), {'id':PRIOR_RUN,'repository_id':REPO_ID,'head_repository_id':REPO_ID,
                                                   'head_branch':PRIOR_BRANCH,'head_sha':PRIOR_HEAD}))


def prior_from_api(token):
    require(isinstance(token,str) and bool(token))
    base = 'https://api.github.com/repos/Faust-S/Center/actions/runs/'+str(PRIOR_RUN)
    def fetch(suffix):
        req = Request(base+suffix,headers={'Accept':'application/vnd.github+json','Authorization':'Bearer '+token,
                                         'X-GitHub-Api-Version':'2022-11-28','User-Agent':'IWXA-release-evidence'})
        with urlopen(req,timeout=30) as res:
            require(res.status == 200 and res.geturl().startswith(base))
            data = res.read(4_000_001)
        require(len(data) <= 4_000_000)
        return json.loads(data)
    verify_prior(fetch(''),fetch('/attempts/'+str(PRIOR_ATTEMPT)+'/jobs?per_page=100'),fetch('/artifacts?per_page=100'))


def tree_entries(raw):
    require(isinstance(raw,bytes) and raw.endswith(b'\0'))
    rows = {}
    for line in raw[:-1].split(b'\0'):
        ident,path = line.split(b'\t',1)
        require(bool(path) and path not in rows)
        rows[path] = ident
    return rows


def verify_witness_trees(before, after, parents):
    require(parents == [CANDIDATE_PIN])
    require(len(before) == len(after) == 3364 and set(before) == set(after))
    changed = {p for p in before if before[p] != after[p]}
    require(changed == set(WITNESS_CHANGES))
    for path,(old,new) in WITNESS_CHANGES.items():
        require(before[path] == ('100644 blob '+old).encode('ascii') and after[path] == ('100644 blob '+new).encode('ascii'))


def verify_witness_checkouts(candidate, witness):
    def git(q,*args):
        return subprocess.check_output(['git',*args],cwd=q.src,env=q.env,stderr=subprocess.DEVNULL,timeout=90)
    before = tree_entries(git(candidate,'ls-tree','-r','-z','HEAD'))
    after = tree_entries(git(witness,'ls-tree','-r','-z','HEAD'))
    parents = [line[7:].decode('ascii') for line in git(witness,'cat-file','-p','HEAD').split(b'\n\n',1)[0].splitlines() if line.startswith(b'parent ')]
    verify_witness_trees(before,after,parents)


def verify_delivery(folder):
    from delivery import NAME, HEADER, verify_envelope
    folder = Path(folder)
    require(verify_envelope(folder) == SEALED_SHA)
    with (folder/NAME).open('rb') as stream:
        _,pin,tree,_,plain_sha,_,_ = HEADER.unpack(stream.read(HEADER.size))
    require(pin == CANDIDATE_PIN.encode('ascii') and tree == CANDIDATE_TREE.encode('ascii') and plain_sha.hex() == SETUP_SHA)


def main():
    try:
        if sys.argv[1:] == ['prior']:
            prior_from_api(os.environ.pop('GH_TOKEN',''))
            print('PRIOR_FIVE_GROUPS=PASS',flush=True)
            print('PRIOR_CLEAN_INSTALLER_ARTIFACT='+str(PRIOR_ARTIFACT),flush=True)
        elif len(sys.argv) == 3 and sys.argv[1] == 'delivery':
            verify_delivery(sys.argv[2])
            print('DELIVERY_SETUP_SHA256='+SETUP_SHA,flush=True)
            print('DELIVERY_ENCRYPTED_SHA256='+SEALED_SHA,flush=True)
            print('DELIVERY_ENCRYPTED_PACKAGE=PASS',flush=True)
            print('DELIVERY_RELEASE_STATUS=QUALIFIED_CANDIDATE_NOT_OWNER_ACCEPTED',flush=True)
        else:
            raise ValueError('invalid input')
    except Exception:
        print('REUSE_EVIDENCE=FAIL',flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
