"""Admit one exact Agent source pilot before any private source access."""
import json
import os
from pathlib import Path
import re
import subprocess

PIN = '7492e0dfcf91372f92b735c05ffaafa08b16f8ee'
TREE = '91e3c5956713ada489aed236b0b5f2fadbdd238f'
WORKFLOW = 't5-agent-pilot'
REQUEST = '.github/ci-requests/' + WORKFLOW + '.json'
EXPECTED = {'candidate': PIN, 'tree': TREE, 'scope': 'T5_ORIGINAL_AGENT_SOURCE_PILOT',
            'installed_gui': False, 'product_accepted': False}


def require(ok):
    if not ok:
        raise ValueError('ADMISSION_DENIED')


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL).decode().strip()


def admit():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref = os.environ['GITHUB_REF']
    prefix = 'refs/heads/ci/once/' + WORKFLOW + '/'
    require(os.environ['GITHUB_REPOSITORY'] == 'Faust-S/Center' and os.environ['GITHUB_EVENT_NAME'] == 'push')
    require(ref.startswith(prefix) and all(event.get(k) is False for k in ('created', 'deleted', 'forced')))
    parent = ref[len(prefix):]
    head = git('rev-parse', 'HEAD')
    require(re.fullmatch('[0-9a-f]{40}', parent) and head == os.environ['GITHUB_SHA'])
    require(event.get('ref') == ref and event.get('before') == parent and event.get('after') == head)
    require(git('rev-list', '--parents', '-n', '1', head).split() == [head, parent])
    require(git('diff-tree', '--no-commit-id', '--name-status', '-r', parent, head) == 'A\t' + REQUEST)
    require(git('ls-tree', head, '--', REQUEST).split(' ', 1)[0] == '100644')
    require(json.loads(Path(REQUEST).read_text(encoding='utf-8')) == {**EXPECTED, 'prepared_sha': parent})


if __name__ == '__main__':
    try:
        admit()
    except Exception:
        print('T5_PILOT_ADMISSION=FAIL', flush=True)
        raise SystemExit(1)
    print('T5_PILOT_ADMISSION=PASS', flush=True)
