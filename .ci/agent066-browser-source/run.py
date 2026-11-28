"""Verify the exact candidate's addressed tests and real model; no installer or release."""
import os
from pathlib import Path
import sys
import tempfile

from admit import CANDIDATE_PIN, CANDIDATE_TREE, SCOPE, GROUPS
from integrated_probe import RESULTS, CASES, MODES
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agent065-modeling'))
from qualify import Qualification, cleanup_private, status


def main():
    token = os.environ.pop('IWXA_TEMP_READ_TOKEN', '')
    root = None
    complete = False
    try:
        if (SCOPE != 'B066_MODEL_CONTRACT_EXPERIMENT' or GROUPS != ('model',)
                or os.environ.get('QUALIFICATION_GROUP') != 'model'
                or (os.environ.get('PRIVATE_PIN'), os.environ.get('PRIVATE_TREE')) != (CANDIDATE_PIN, CANDIDATE_TREE)):
            return 1
        root = Path(tempfile.mkdtemp(prefix='iwxa-agent065-agent066-model-', dir=os.environ['RUNNER_TEMP']))
        q = Qualification(root)
        if q.checkout(token, CANDIDATE_PIN, CANDIDATE_TREE):
            token = ''
            python = q.venv('coreqa',['requirements-ci.txt'])
            if python is None:
                return 1
            source_ok = q.pytest('B066_STRUCTURED_INTEGRATION',python,[
                'tests/test_browser_structured_output.py',
                'tests/test_browser_structured_transport.py',
                'tests/test_agent066_browser_core_integration.py',
                'tests/test_iwxa_llm_warm_session.py'],timeout=600)
            code, data = q.run('B066_MODEL_PROBE', [python, Path(__file__).with_name('integrated_probe.py'), q.src, root/'experiment'],
                               report=False, timeout=1800)
            allowed = {'MODEL_CATALOG=PASS', 'MODEL_REAL_QWEN=READY', 'MODEL_DIAGNOSTIC_COMPLETE=PASS', 'MODEL_DIAGNOSTIC_COMPLETE=FAIL'}
            names = tuple(mode+'_'+case for mode in MODES for case in CASES)
            allowed.update('MODEL_STAGE='+s for s in ('ORIGINAL_MCP_CATALOG','PINNED_MODEL',*names))
            allowed.update('MODEL_'+name+'='+result for name in names for result in RESULTS)
            rows = [line for line in data.splitlines() if line in allowed]
            for line in rows:
                print(line, flush=True)
            complete = (code == 0 and rows[-1:] == ['MODEL_DIAGNOSTIC_COMPLETE=PASS']
                        and rows.count('MODEL_CATALOG=PASS') == 1 and rows.count('MODEL_REAL_QWEN=READY') == 1
                        and all(sum(line.startswith('MODEL_'+name+'=') for line in rows)==1 for name in names))
            for mode in MODES:
                status('MODEL_'+mode, 'PASS' if complete and all('MODEL_'+mode+'_'+case+'=PASS' in rows for case in CASES) else 'FAIL')
            complete = complete and source_ok and all('MODEL_'+name+'=PASS' in rows for name in names)
    except Exception:
        status('MODEL_INTERNAL', 'FAIL')
    finally:
        token = ''
        if root is not None:
            clean = cleanup_private(root)
            status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL')
            complete = complete and clean
    status('SOURCE_MODEL_EXPERIMENT','COMPLETE' if complete else 'FAIL')
    status('INSTALLED_BROWSER','NOT_RUN')
    status('PRODUCT_ACCEPTED','false')
    return 0 if complete else 1


if __name__ == '__main__':
    sys.exit(main())
