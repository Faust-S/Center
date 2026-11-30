"""Admit one exact T6 Agent source network pilot before any private source access."""
import json
import os
from pathlib import Path
import re
import subprocess

PIN = '7492e0dfcf91372f92b735c05ffaafa08b16f8ee'
TREE = '91e3c5956713ada489aed236b0b5f2fadbdd238f'
T5 = ('e77d59ef91abaa0f3437b6cf791decf42e13fd14', '2bf4849db242d62cac289d9da0a3b114adc87314')
T6 = ('32ba7f51b7706e9074152410acf251bff3f4c9ae', '97b7412710874e7f429651fdf7733eaf84e87314')
WORKFLOW = 't6-agent-network'
REQUEST = '.github/ci-requests/' + WORKFLOW + '.json'
EXPECTED = {'candidate': PIN, 'tree': TREE, 't5': list(T5), 't6': list(T6),
            'scope': 'T6_NATIVE_AGENT_NETWORK_SOURCE_PILOT', 'installed_gui': False, 'product_accepted': False}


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
        print('T6_NETWORK_ADMISSION=FAIL', flush=True)
        raise SystemExit(1)
    print('T6_NETWORK_ADMISSION=PASS', flush=True)
