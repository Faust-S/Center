import hashlib
import os
from pathlib import Path
import shutil
import sys

from preflight import require, current_head, verify_prebind_result

EVIDENCE_COMMIT = '6dcce0caae5a4564f4d764a5e130da32dd22a546'
NAMES = {'decision.json', 'evidence.json'}
DECISION_NAME = 'C3_T3_041_K036_CURRENT_OWNER_DECISION.json'


def read_bundle(directory):
    require({p.name for p in directory.iterdir() if p.name != '.git'} == NAMES,
            'D4_PRIVATE_INPUT_UNEXPECTED_FILES')
    payload = {}
    for name in sorted(NAMES):
        p = directory / name
        require(p.is_file() and not p.is_symlink() and 0 < p.stat().st_size < 16384,
                'D4_PRIVATE_INPUT_FILE_INVALID')
        data = p.read_bytes()
        from subprocess import check_output, DEVNULL
        expected = check_output(['git', '-C', str(directory), 'show', 'HEAD:'+name], stderr=DEVNULL)
        require(data == expected, 'D4_PRIVATE_INPUT_HASH_MISMATCH')
        payload[name] = data
    return payload


def prepare(bundle, core, output):
    from subprocess import check_output, run, DEVNULL
    require(current_head(bundle) == EVIDENCE_COMMIT, 'D4_PRIVATE_INPUT_REF_MISMATCH')
    payload = read_bundle(bundle)
    require(not output.exists() and not output.is_symlink(), 'D4_PRIVATE_OUTPUT_ALREADY_EXISTS')
    require(not (core/'docs'/DECISION_NAME).exists(), 'D4_CANONICAL_CHECKOUT_MUST_REMAIN_UNCHANGED')
    os.umask(0o077)
    output.mkdir(mode=0o700)
    verifier = output/'canonical'
    verifier.mkdir(mode=0o700)
    for part in ('scripts', 'src'):
        shutil.copytree(core/part, verifier/part)
    (verifier/'docs').mkdir(mode=0o700)
    (verifier/'docs'/DECISION_NAME).write_bytes(payload['decision.json'])
    (output/'evidence.json').write_bytes(payload['evidence.json'])
    with (output/'admission.private.log').open('xb') as log:
        result = run(['node', str(verifier/'scripts/run-c3-project-process-activation-binding-plan.mjs'),
                      '--prepare-d4', str(output/'evidence.json'), str(output/'stage.json')],
                     stdout=log, stderr=log, check=False)
    require(result.returncode == 0, 'D4_CANONICAL_ADMISSION_FAILED')
    verify_prebind_result(output/'stage.json')


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 4, 'D4_PRIVATE_INPUT_USAGE')
        prepare(*[Path(x).resolve() for x in sys.argv[1:]])
    except Exception as error:
        code = str(error)
        raise SystemExit(code if code.startswith('D4_') and code.isascii() and code.isupper()
                         and code.replace('_', '').isalnum() else 'D4_PRIVATE_INPUT_FAILED') from None
    print('D4_PRIVATE_INPUT_ADMITTED=PASS')
    print('D4_EXECUTION_NOT_STARTED')
