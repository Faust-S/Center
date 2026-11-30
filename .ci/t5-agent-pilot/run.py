"""One read-only private Agent source checkout, no plaintext exports."""
import os
from pathlib import Path
import sys
import tempfile

from admit import admit, PIN, TREE
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'agent065-modeling'))
from qualify import Qualification, cleanup_private, status


def main():
    admit()
    token = os.environ.pop('IWXA_TEMP_READ_TOKEN', '')
    root = Path(tempfile.mkdtemp(prefix='iwxa-agent065-t5-'))
    good = False
    try:
        q = Qualification(root)
        if q.checkout(token, PIN, TREE):
            token = ''
            python = q.venv('t5qa', ['requirements-ci.txt'])
            if python is not None:
                code, _ = q.run('T5_NATIVE_DEPS', [python, '-m', 'pip', 'install',
                    '--disable-pip-version-check', '--no-cache-dir', 'ortools==9.14.6206',
                    'simpy==4.1.2'], timeout=600, report=False)
                status('T5_NATIVE_DEPS', 'PASS' if code == 0 else 'FAIL')
                if code == 0:
                    q.env['IWXA_T5_NATIVE_PILOT'] = '1'
                    good = q.pytest('T5_ORIGINAL_AGENT_PILOT', python,
                        ['tests/test_t5_professional_pilot.py'], native=True, timeout=600)
    except Exception:
        status('T5_PILOT_INTERNAL', 'FAIL')
    finally:
        token = ''
        clean = cleanup_private(root)
        status('PRIVATE_CLEANUP', 'PASS' if clean else 'FAIL')
    status('T5_SOURCE_PILOT', 'PASS' if good and clean else 'HOLD')
    status('INSTALLED_GUI', 'NOT_RUN')
    status('CORPORATE_TASK', 'NOT_RUN')
    return 0 if good and clean else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        status('T5_SOURCE_PILOT', 'HOLD')
        raise SystemExit(1)
