"""Focused source tests in the complete pinned checkout, not a partial copied fixture."""
import os,shutil,sys,tempfile
from pathlib import Path
from admit import admit,CANDIDATE_PIN as PIN,CANDIDATE_TREE as TREE
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status

def check(q):
    q.run('OWNER_MODE_PYTHON_SYNTAX',[sys.executable,'-m','py_compile',
        'runtime/daily_driver_engine.py','runtime/daily_driver_composition.py',
        'runtime/tool_runtime.py','cells/approval.py','cells/interaction_surface.py',
        'tests/test_owner_approval_mode.py'],timeout=90)
    py=q.venv('ownerqa',['requirements-ci.txt'])
    if py is not None:
        q.pytest('OWNER_MODE_CORE',py,['tests/test_owner_approval_mode.py',
            'tests/test_approval_admission_serialization.py',
            'tests/cells/test_approval_execution_reconciliation.py'],timeout=300)
    else:
        q.block('OWNER_MODE_CORE')
    node=shutil.which('node');npm=shutil.which('npm.cmd')
    if not node or not npm:
        q.block('OWNER_MODE_NPM','OWNER_MODE_TYPECHECK','SINGLE_DECISION_TESTS')
        return False
    npmcli=Path(npm).parent/'node_modules/npm/bin/npm-cli.js'
    desktop=q.src/'desktop'
    if q.run('OWNER_MODE_NPM',[node,npmcli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=desktop,timeout=600)[0]:
        q.block('OWNER_MODE_TYPECHECK','SINGLE_DECISION_TESTS')
        return False
    q.run('OWNER_MODE_TYPECHECK',[node,'node_modules/typescript/bin/tsc','--noEmit'],cwd=desktop,timeout=300)
    q.run('SINGLE_DECISION_TESTS',[node,'--test','tests/single-action-decision.test.mjs'],cwd=desktop,timeout=120)
    return bool(q.results) and all(q.results.values())

def main():
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','');root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-owner-mode-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        checked=q.checkout(token,PIN,TREE);token=''
        if checked:good=check(q)
    except Exception:
        status('OWNER_MODE_INTERNAL','FAIL')
    finally:
        token=''
        if root is not None:
            clean=cleanup_private(root);status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL');good=good and clean
    status('PRODUCT_ACCEPTED','false');status('INSTALLED_GUI','NOT_RUN');status('OWNER_MODE_SOURCE','PASS' if good else 'FAIL')
    return 0 if good else 1
if __name__=='__main__':raise SystemExit(main())
