"""One admitted native source request. No private access until admission."""
import json
import os
from pathlib import Path
import re
import subprocess

WORKFLOW = 't7-native'
REQUEST = '.github/ci-requests/t7-native.json'
PINFILE = '.ci/t7-native/pins.json'

def require(ok):
    if not ok:
        raise ValueError('ADMISSION_DENIED')

def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL, text=True).strip()

def admit():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
    ref = os.environ['GITHUB_REF']
    prefix = 'refs/heads/ci/once/' + WORKFLOW + '/'
    require(os.environ['GITHUB_REPOSITORY'] == 'Faust-S/Center')
    require(os.environ['GITHUB_EVENT_NAME'] == 'push' and ref.startswith(prefix))
    require(all(event.get(k) is False for k in ('created', 'deleted', 'forced')))
    parent = ref[len(prefix):]
    head = git('rev-parse', 'HEAD')
    require(re.fullmatch('[a-f0-9]{40}', parent) and head == os.environ['GITHUB_SHA'])
    require(event.get('ref') == ref and event.get('before') == parent and event.get('after') == head)
    require(git('rev-list', '--parents', '-n', '1', head).split() == [head, parent])
    require(git('diff-tree', '--no-commit-id', '--name-status', '-r', parent, head) == 'A\t' + REQUEST)
    require(git('ls-tree', head, '--', REQUEST).split(' ', 1)[0] == '100644')
    expected = json.loads(Path(PINFILE).read_text(encoding='utf-8'))
    require(expected['workflow'] == WORKFLOW and expected['profile'] == 'NATIVE_SOURCE_ONLY')
    require(json.loads(Path(REQUEST).read_text(encoding='utf-8')) == {**expected, 'prepared_sha': parent})
    return expected['pins']

if __name__ == '__main__':
    try:
        admit()
    except Exception:
        print('T7_ADMISSION=FAIL', flush=True)
        raise SystemExit(1)
    print('T7_ADMISSION=PASS', flush=True)
