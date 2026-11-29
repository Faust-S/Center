"""Public request admission. No private credentials are read here."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
CANDIDATE_PIN = 'ae38edd3c773910ee2dfd81c7fc3d1acb85d61f9'
CANDIDATE_TREE = '30c83b78b2255d777b21c2c3e269c852f885b114'
BASELINE_PIN = '68128b4c9a2c7140ec3503ff0f775e5bcb50743e'
BASELINE_TREE = '73c17aa7fcdbe5182f278a2fe49eb3d8c93294e2'
WITNESS_PIN = '47c1a649c69b1905c2db1a3ba949fd9939120241'
WITNESS_TREE = 'baaa1f728cbeb17e546da667602c8f7ea72727fb'
PRIOR_RUN = 46175463759
PRIOR_ATTEMPT = 1
PRIOR_ARTIFACT = 15275798390
SCOPE = 'B066_WITNESS_ONLY_UPGRADE'
GROUPS = ('upgrade',)

WORKFLOW = 'agent066-browser-source'
PREFIX = 'refs/heads/ci/once/' + WORKFLOW + '/'
REQUEST = '.github/ci-requests/' + WORKFLOW + '.json'
PREPARED = '.ci/agent066-browser-source/request.json'
SHA = re.compile(r'[0-9a-f]{40}\Z')


def require(ok):
    if not ok:
        raise ValueError('ADMISSION_DENIED')


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL).decode('utf-8').strip()


def read_json(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 8192)
    def unique(pairs):
        result = {}
        for key, val in pairs:
            require(key not in result)
            result[key] = val
        return result
    return json.loads(p.read_text(encoding='utf-8'), object_pairs_hook=unique)


def expected_request():
    return {'candidate':CANDIDATE_PIN,'tree':CANDIDATE_TREE,
            'baseline':BASELINE_PIN,'baseline_tree':BASELINE_TREE,
            'witness':WITNESS_PIN,'witness_tree':WITNESS_TREE,
            'prior_run':PRIOR_RUN,'prior_attempt':PRIOR_ATTEMPT,'prior_artifact':PRIOR_ARTIFACT,
            'scope':SCOPE,'installed_gui':'REQUIRED'}


def admit(env, event):
    require(env.get('GITHUB_REPOSITORY') == 'Faust-S/Center')
    require(env.get('GITHUB_EVENT_NAME') == 'push')
    require(all(event.get(k) is False for k in ('created','deleted','forced')))
    ref, head = env.get('GITHUB_REF',''), git('rev-parse','HEAD')
    require(ref.startswith(PREFIX))
    parent = ref[len(PREFIX):]
    require(SHA.fullmatch(parent) and SHA.fullmatch(head) and head == env.get('GITHUB_SHA'))
    require(event.get('ref') == ref and event.get('before') == parent and event.get('after') == head)
    require(git('rev-list','--parents','-n','1',head).split() == [head,parent])
    require(git('diff-tree','--no-commit-id','--name-status','-r',parent,head) == 'A\t' + REQUEST)
    require(git('ls-tree',head,'--',REQUEST).split(' ',1)[0] == '100644')
    expected = read_json(PREPARED)
    require(expected == expected_request())
    require(expected['candidate'] == env.get('PRIVATE_PIN') and expected['tree'] == env.get('PRIVATE_TREE'))
    require(expected['baseline'] == env.get('BASELINE_PIN') and expected['baseline_tree'] == env.get('BASELINE_TREE'))
    require(expected['witness'] == env.get('WITNESS_PIN') and expected['witness_tree'] == env.get('WITNESS_TREE'))
    require(all(SHA.fullmatch(expected[k]) for k in ('candidate','tree','baseline','baseline_tree','witness','witness_tree')))
    require(read_json(REQUEST) == {**expected,'workflow':WORKFLOW,'prepared_sha':parent})
    require(env.get('QUALIFICATION_GROUP') in GROUPS)
    return head


def main():
    try:
        event_path = Path(os.environ['GITHUB_EVENT_PATH'])
        require(event_path.is_file() and event_path.stat().st_size <= 2_000_000)
        event = json.loads(event_path.read_text(encoding='utf-8'))
        head = admit(os.environ, event)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print('CI_REQUEST_ADMISSION=FAIL',flush=True)
        return 1
    print('CI_REQUEST_ADMISSION=PASS',flush=True)
    print('CI_REQUEST_HEAD=' + head,flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
