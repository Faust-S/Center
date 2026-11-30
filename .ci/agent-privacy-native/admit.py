"""Public-only admission of a single exact privacy qualification request."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PIN = 'd5652f864d1b68631615ea3dfd4225f0309cbfa7'
TREE = 'd4106d997b53775c46840e520cd53929a41582b5'
WORKFLOW = 'agent-privacy-native'
PREFIX = 'refs/heads/ci/once/' + WORKFLOW + '/'
REQUEST = '.github/ci-requests/' + WORKFLOW + '.json'
PREPARED = '.ci/' + WORKFLOW + '/request.json'
EXPECTED = {'candidate': PIN, 'tree': TREE, 'scope': 'P03_NATIVE_FIXTURE_ONLY'}
SHA = re.compile(r'[0-9a-f]{40}\Z')


def require(condition):
    if not condition:
        raise ValueError('admission_denied')


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL).decode('utf-8').strip()


def read_json(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 2_000_000)
    def unique(pairs):
        row = {}
        for key, value in pairs:
            require(key not in row)
            row[key] = value
        return row
    return json.loads(p.read_text(encoding='utf-8'), object_pairs_hook=unique)


def admit(env, event):
    require(env.get('GITHUB_REPOSITORY') == 'Faust-S/Center' and env.get('GITHUB_EVENT_NAME') == 'push')
    require(all(event.get(k) is False for k in ('created', 'deleted', 'forced')))
    ref = env.get('GITHUB_REF', '')
    require(ref.startswith(PREFIX))
    parent, head = ref[len(PREFIX):], git('rev-parse', 'HEAD')
    require(SHA.fullmatch(parent) and SHA.fullmatch(head) and head == env.get('GITHUB_SHA'))
    require(event.get('ref') == ref and event.get('before') == parent and event.get('after') == head)
    require(git('rev-list', '--parents', '-n', '1', head).split() == [head, parent])
    require(git('diff-tree', '--no-commit-id', '--name-status', '-r', parent, head) == 'A\t' + REQUEST)
    require(git('ls-tree', head, '--', REQUEST).split(' ', 1)[0] == '100644')
    require(read_json(PREPARED) == EXPECTED and read_json(REQUEST) == EXPECTED | {'workflow': WORKFLOW, 'prepared_sha': parent})
    require((env.get('PRIVATE_PIN'), env.get('PRIVATE_TREE')) == (PIN, TREE))
    return head


if __name__ == '__main__':
    try:
        admit(os.environ, read_json(os.environ['GITHUB_EVENT_PATH']))
    except Exception:
        print('CI_REQUEST_ADMISSION=FAIL', flush=True)
        sys.exit(1)
    print('CI_REQUEST_ADMISSION=PASS', flush=True)
