"""Exact, read-only Agent/T5/T6 source pilot. Only status leaves the runner."""
import base64
import os
from pathlib import Path
import sys
import tempfile

from admit import admit, PIN, TREE, T5, T6
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'agent065-modeling'))
from qualify import Qualification, cleanup_private, status


def checkout(q, token, name, pin):
    directory = q.root / name.lower()
    directory.mkdir()
    auth = dict(q.env)
    auth.update({'GIT_CONFIG_COUNT': '1',
                 'GIT_CONFIG_KEY_0': 'http.https://github.com/.extraheader',
                 'GIT_CONFIG_VALUE_0': 'AUTHORIZATION: basic ' +
                    base64.b64encode(('x-access-token:' + token).encode()).decode()})
    def git(label, args, env=None):
        return q.run(name + '_' + label, ['git', *args], cwd=directory,
                     env=env, timeout=300, report=False)
    try:
        if git('INIT', ['init', '-q'])[0] or git('CONFIG', ['config', 'core.autocrlf', 'false'])[0]:
            return False
        if git('FETCH', ['fetch', '--no-tags', '--depth', '1',
                         'https://github.com/Faust-S/' + name + '.git', pin[0]], auth)[0]:
            return False
        if git('CHECKOUT', ['checkout', '--detach', '-q', pin[0]])[0]:
            return False
        code, head = git('HEAD', ['rev-parse', 'HEAD'])
        if code or head.strip() != pin[0]:
            return False
        code, tree = git('TREE', ['rev-parse', 'HEAD^{tree}'])
        return code == 0 and tree.strip() == pin[1]
    finally:
        auth.clear()


def main():
    admit()
    token = os.environ.pop('IWXA_TEMP_READ_TOKEN', '')
    root = Path(tempfile.mkdtemp(prefix='iwxa-agent065-t6-'))
    good = False
    try:
        q = Qualification(root)
        a = q.checkout(token, PIN, TREE)
        t5 = bool(token) and checkout(q, token, 'T5', T5)
        t6 = bool(token) and checkout(q, token, 'T6', T6)
        token = ''
        status('T5_PRIVATE_READ', 'PASS' if t5 else 'HOLD')
        status('T6_PRIVATE_READ', 'PASS' if t6 else 'HOLD')
        if a and t5 and t6:
            python = q.venv('t6qa', ['requirements-ci.txt'])
            if python is not None:
                code, _ = q.run('NATIVE_DEPS', [python, '-m', 'pip', 'install',
                    '--disable-pip-version-check', '--no-cache-dir',
                    'ortools==9.14.6206', 'simpy==4.1.2'], timeout=600, report=False)
                status('NATIVE_DEPS', 'PASS' if code == 0 else 'FAIL')
                if code == 0:
                    q.env.update({'IWXA_T6_NATIVE_PILOT': '1', 'IWXA_AGENT_SOURCE': str(q.src),
                                  'IWXA_T5_SOURCE': str(root / 't5')})
                    case = root / 't6' / 'qualification/2026-12-01/test_original_agent_network_pilot.py'
                    good = q.pytest('T6_NATIVE_NETWORK', python, [str(case)], native=True, timeout=900)
    except Exception:
        status('T6_NETWORK_INTERNAL', 'FAIL')
    finally:
        token = ''
        clean = cleanup_private(root)
        status('PRIVATE_CLEANUP', 'PASS' if clean else 'FAIL')
    status('T6_SOURCE_NETWORK', 'PASS' if good and clean else 'HOLD')
    status('INSTALLED_GUI', 'NOT_RUN')
    status('CORPORATE_TASK', 'NOT_RUN')
    status('SECOND_PHYSICAL_HOST', 'NOT_RUN')
    return 0 if good and clean else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        status('T6_SOURCE_NETWORK', 'HOLD')
        raise SystemExit(1)
