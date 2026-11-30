"""One exact private checkout; emit fixed labels, not private command output."""
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from admit import PIN, TREE
from windows_manifest import executable_has_common_controls

from python_gate import GROUPS, EXPECTED_COUNT, EXPECTED_COUNTS, KINDS

CASES = (('http', 'page'), ('socks5', 'page'), ('http', 'site_auth'), ('http', 'wrong_token'))
NATIVE_STAGES = ('UNKNOWN', 'ENVIRONMENT', 'INPUT', 'PROFILE', 'TAURI_RUN', 'WINDOW_CREATE',
                 'WEBVIEW_CREATE', 'WEBVIEW_DISPATCH', 'CORE_WEBVIEW', 'AUTH_INSTALL',
                 'NAVIGATE', 'OBSERVE')
NATIVE_FAILURES = ('NATIVE_EXIT', 'NATIVE_TIMEOUT', 'NATIVE_START', 'NATIVE_INPUT',
                   'RECEIPT_INVALID', 'AUTH_NOT_INSTALLED', 'AUTH_HANDLER_FAILED',
                   'SITE_CREDENTIAL_OBSERVED', 'PROXY_CHALLENGE_UNOBSERVED',
                   'WRONG_TOKEN_REACHED_ORIGIN', 'UPSTREAM_UNOBSERVED',
                   'PAGE_UNOBSERVED', 'SITE_DENIAL_UNOBSERVED', 'EVALUATION_FAILED',
                   'STARTUP_BLOCKED', 'STAGE_UNCONFIRMED', 'FIXTURE_CLOSE_FAILED',
                   'PROFILE_CLEANUP_FAILED', 'FIXTURE_SETUP_FAILED', 'FIXTURE_EXECUTION_FAILED',
                   'PRIOR_FIXTURE_FAILED')
CLEANUP_FAILURES = ('FIXTURE_CLOSE_FAILED', 'PROFILE_CLEANUP_FAILED', 'FIXTURE_SETUP_FAILED',
                    'FIXTURE_EXECUTION_FAILED')
DLL_PATHS = 'IWXA_FIXTURE_CARGO_DLL_PATHS'
STARTUP_REASONS = ('EXIT', 'RECEIPT', 'TIMEOUT', 'START', 'PATHS_INVALID', 'STARTUP_DIRECTORY_FAILED')


def status(label, passed):
    print(label + '=' + ('PASS' if passed else 'FAIL'), flush=True)
    return passed


def command(argv, cwd, *, env=None, timeout=120):
    return subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False)


def require(condition):
    if not condition:
        raise ValueError('qualification_failed')


def checkout(root, token):
    require(token and os.environ.get('PRIVATE_PIN') == PIN and os.environ.get('PRIVATE_TREE') == TREE)
    require(command(['git', 'init', '-q'], root).returncode == 0)
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_CONFIG_COUNT='1',
               GIT_CONFIG_KEY_0='http.https://github.com/.extraheader',
               GIT_CONFIG_VALUE_0='AUTHORIZATION: basic ' + base64.b64encode(('x-access-token:' + token).encode()).decode())
    try:
        require(command(['git', 'fetch', '--no-tags', '--depth=1', 'https://github.com/Faust-S/iwxa-personal-agent.git', PIN], root, env=env, timeout=360).returncode == 0)
    finally:
        env.clear()
    require(command(['git', 'checkout', '-q', '--detach', 'FETCH_HEAD'], root, timeout=120).returncode == 0)
    require(command(['git', 'rev-parse', 'HEAD'], root).stdout.decode().strip() == PIN)
    require(command(['git', 'rev-parse', 'HEAD^{tree}'], root).stdout.decode().strip() == TREE)
    return status('PRIVATE_PIN_TREE', True)


def node_browser_summary(result, expected=96):
    # Node TAP summary is fixed-count evidence. Never echo private test names,
    # source code, stack traces or stdout from the application checkout.
    counts = {}
    for line in result.stdout.splitlines():
        match = re.fullmatch(rb'# (tests|pass|fail|cancelled|skipped|todo) ([0-9]{1,7})', line.strip())
        if match:
            key = match[1].decode('ascii')
            if key in counts:
                return False
            counts[key] = int(match[2])
    if set(counts) != {'tests','pass','fail','cancelled','skipped','todo'}:
        return False
    print('NODE_BROWSER_TESTS=' + str(counts['tests']), flush=True)
    print('NODE_BROWSER_PASSED=' + str(counts['pass']), flush=True)
    print('NODE_BROWSER_FAILED=' + str(counts['fail']), flush=True)
    print('NODE_BROWSER_NOT_EXECUTED=' + str(counts['cancelled']+counts['skipped']+counts['todo']), flush=True)
    return (result.returncode == 0 and counts['tests'] == expected
            and counts['pass'] == expected and all(counts[k] == 0 for k in ('fail','cancelled','skipped','todo')))


def rust_result(result, label):
    # Only standard rustc E-numbers, never paths, source lines or arbitrary text.
    codes = set()
    for line in result.stdout.splitlines():
        try:
            row = json.loads(line)
            msg = row.get('message', {}) if isinstance(row, dict) else {}
            code = (msg.get('code') or {}).get('code') if isinstance(msg, dict) else None
            if isinstance(code, str) and re.fullmatch(r'E[0-9]{4}', code):
                codes.add(code)
        except (ValueError, TypeError, AttributeError):
            pass
    if codes:
        print(label + '_ERROR_CODES=' + ','.join(sorted(codes)[:20]), flush=True)
    return status(label, result.returncode == 0)


def cargo_runtime_paths(raw, target):
    # Cargo's documented runtime search paths: target/debug, deps and
    # build-script link paths inside target. Do not add external directories
    # or publish dependency paths to the public log.
    target = target.resolve(strict=True)
    paths = []
    def add(path):
        try:
            resolved = path.resolve(strict=True)
            if resolved.is_relative_to(target) and resolved.is_dir() and str(resolved) not in paths:
                paths.append(str(resolved))
        except (ValueError, OSError, RuntimeError):
            pass
    add(target/'debug')
    add(target/'debug'/'deps')
    for line in raw.splitlines():
        try:
            row = json.loads(line)
            if type(row) is not dict or row.get('reason') != 'build-script-executed':
                continue
            for item in row.get('linked_paths', []):
                if type(item) is not str:
                    continue
                kind, sep, value = item.partition('=')
                if sep and kind in ('dependency','crate','native','framework','all'):
                    item = value
                path = Path(item)
                if path.is_absolute():
                    add(path)
        except (ValueError, TypeError, AttributeError):
            continue
    require(1 <= len(paths) <= 128)
    return paths


def make_cert(root):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'service.example.test')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5))
            .not_valid_after(now+timedelta(hours=4)).add_extension(x509.SubjectAlternativeName([x509.DNSName('service.example.test')]), False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), True).sign(key, hashes.SHA256()))
    pem, private, der = root/'fixture.pem', root/'fixture-key.pem', root/'fixture.cer'
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    der.write_bytes(cert.public_bytes(serialization.Encoding.DER))
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return pem, private, der, cert.fingerprint(hashes.SHA1()).hex().upper()


PREP_FAILURES = ('ENVIRONMENT', 'DESKTOP_SESSION', 'FIREWALL_PROFILES', 'CERTIFICATE_ABSENT',
                 'RUNTIME_DISCOVERY', 'RUNTIME_PROCESSES', 'FIREWALL_ADMIN', 'FIREWALL_POLICY',
                 'FIREWALL_CREATE_IPV4', 'FIREWALL_CREATE_IPV6', 'FIREWALL_ACTIVE_IPV4', 'FIREWALL_ACTIVE_IPV6',
                 *(f'FIREWALL_{phase}_{family}' for phase in (
                     'APPLICATION_QUERY', 'APPLICATION_PATH', 'ADDRESS_QUERY', 'ADDRESS_SERIALIZE')
                   for family in ('IPV4', 'IPV6')),
                 *(f'FIREWALL_{side}_{phase}_{family}' for side in ('LOCAL', 'REMOTE')
                   for phase in ('SERIALIZE', 'VERIFY', 'FORMAT', 'COVERAGE', 'INPUT')
                   for family in ('IPV4', 'IPV6')),
                 'CERTIFICATE_LOAD', 'CERTIFICATE_STORE_OPEN', 'CERTIFICATE_STORE_ABSENT',
                 'CERTIFICATE_STORE_ADD', 'CERTIFICATE_STORE_READBACK',
                 'CERTIFICATE_USER_READBACK', 'RUNNER', 'RECEIPT', 'CLEANUP')


def preparation_summary(raw):
    # Never echo PowerShell output or exceptions. Emit only exact fixed codes.
    lines = raw.decode('utf-8', errors='replace').splitlines()
    results = [line.removeprefix('IWXA_PREP_RESULT=') for line in lines if line.startswith('IWXA_PREP_RESULT=')]
    cleanup = [line.removeprefix('IWXA_PREP_CLEANUP=') for line in lines if line.startswith('IWXA_PREP_CLEANUP=')]
    if len(results) != 1 or results[0] not in (*PREP_FAILURES, 'READY') or len(cleanup) != 1 or cleanup[0] not in ('PASS', 'FAIL'):
        print('WINDOWS_PREP_DIAGNOSTIC=FAIL', flush=True)
        return False
    if results[0] != 'READY':
        status('WINDOWS_PREP_' + results[0], False)
    status('WINDOWS_PREPARATION', results[0] == 'READY')
    status('WINDOWS_PREP_CLEANUP', cleanup[0] == 'PASS')
    return results[0] == 'READY' and cleanup[0] == 'PASS'


def last_stage(path):
    try:
        with path.open(encoding='utf-8') as source:
            stage = source.read(129)
        return stage if stage in PREP_FAILURES else 'UNKNOWN'
    except (OSError, ValueError, UnicodeError):
        return 'UNKNOWN'


def isolate_command(exe, source, certs, receipt, root, env, *, timeout=300):
    pem, key, der, thumb = certs
    isolate = Path(__file__).resolve().with_name('isolate.ps1')
    journal = root/'windows-stage.txt'
    require(not journal.exists())
    try:
        return command(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(isolate),
                        '-Exe', str(exe), '-Python', sys.executable, '-Source', str(source), '-Pem', str(pem), '-Key', str(key),
                        '-Der', str(der), '-Thumb', thumb, '-Receipt', str(receipt), '-StageFile', str(journal)],
                       root, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        print('WINDOWS_PREP_TIMEOUT_STAGE=' + last_stage(journal), flush=True)
        print('WINDOWS_PREP_CLEANUP=NOT_CONFIRMED', flush=True)
        raise


def environment_preflight():
    # Exercise the same Windows setup and cleanup before fetching any private
    # source or compiling Rust. Placeholder exe is never executed.
    if (os.name != 'nt' or not os.environ.get('RUNNER_TEMP') or os.environ.get('IWXA_TEMP_READ_TOKEN')
            or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'):
        status('WINDOWS_ENVIRONMENT_PREFLIGHT', False)
        return 1
    try:
        with tempfile.TemporaryDirectory(prefix='iwxa-public-preflight-', dir=os.environ['RUNNER_TEMP']) as directory:
            root = Path(directory)
            exe = root/'fixture-placeholder.exe'
            shutil.copyfile(sys.executable, exe)
            tools = root/'tools'; tools.mkdir()
            (tools/'qualify_browser_proxy_native.py').write_text('print(\'{"preflight":"ok"}\')\n', encoding='utf-8')
            receipt = root/'public-receipt.json'
            result = isolate_command(exe, root, make_cert(root), receipt, root, dict(os.environ), timeout=120)
            ready = preparation_summary(result.stdout)
            require(ready and result.returncode == 0 and receipt.is_file())
            require(json.loads(receipt.read_text(encoding='utf-8-sig')) == {'preflight': 'ok'})
        status('WINDOWS_ENVIRONMENT_PREFLIGHT', True)
        return 0
    except Exception:
        status('WINDOWS_ENVIRONMENT_PREFLIGHT', False)
        return 1


def valid_exit_code(code):
    return type(code) is str and (code == 'UNAVAILABLE' or re.fullmatch(r'[0-9A-F]{8}', code) is not None)


def validate_startup(row):
    require(type(row) is dict and set(row) == {'direct','cargo','selected'})
    direct, cargo = row['direct'], row['cargo']
    for label, item in (('direct',direct),('cargo',cargo)):
        require(type(item) is dict and set(item) == {'status','reason','exit_code'}
                and valid_exit_code(item['exit_code']))
        state, reason, code = item['status'], item['reason'], item['exit_code']
        if state == 'PASS':
            require(reason == 'OK' and code == '00000000')
        elif state == 'NOT_RUN':
            require(label == 'cargo' and reason == 'NOT_RUN' and code == 'UNAVAILABLE')
        else:
            require(state == 'FAIL' and reason in STARTUP_REASONS)
            require(reason != 'PATHS_INVALID' or label == 'cargo')
            if reason == 'EXIT':
                require(code not in ('00000000','UNAVAILABLE'))
            elif reason == 'RECEIPT':
                require(code == '00000000')
            else:
                require(code == 'UNAVAILABLE')
    selected = 'DIRECT' if direct['status'] == 'PASS' else 'CARGO' if cargo['status'] == 'PASS' else 'NONE'
    require(row['selected'] == selected)
    require(selected != 'DIRECT' or cargo['status'] == 'NOT_RUN')
    require(direct['reason'] != 'STARTUP_DIRECTORY_FAILED' or cargo['status'] == 'NOT_RUN')
    return selected


class NativeReceiptError(ValueError):
    def __init__(self, label):
        super().__init__('native_receipt_invalid')
        self.label = label


def validate_native_case(r, expected, blocked):
    require(type(r) is dict and (r.get('scheme'), r.get('mode')) == expected
            and r.get('status') in ('PASS', 'FAIL') and r.get('stage') in NATIVE_STAGES
            and valid_exit_code(r.get('exit_code')))
    if blocked is not None:
        require(r['status'] == 'FAIL' and r.get('reason') == blocked
                and r['stage'] == 'UNKNOWN' and r['exit_code'] == 'UNAVAILABLE')
    elif r['status'] == 'PASS':
        require(r['stage'] == 'OBSERVE' and 'reason' not in r and r['exit_code'] == '00000000')
    else:
        require(r.get('reason') in NATIVE_FAILURES
                and r['reason'] not in ('STARTUP_BLOCKED','PRIOR_FIXTURE_FAILED'))
        if r['reason'] in CLEANUP_FAILURES:
            return 'PRIOR_FIXTURE_FAILED'
    return blocked


def receipt_summary(raw):
    # Validate all records before publishing any qualification status.
    # Failure labels are constants, not arbitrary exception messages.
    if not raw.strip():
        raise NativeReceiptError('EMPTY')
    try:
        def unique(pairs):
            row = {}
            for key, value in pairs:
                if key in row:
                    raise ValueError('duplicate')
                row[key] = value
            return row
        row = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, TypeError, RecursionError):
        raise NativeReceiptError('JSON') from None
    if type(row) is not dict or row.get('qualification') != 'FIXTURE_ONLY_NOT_FULL_NETWORK_COVERAGE':
        raise NativeReceiptError('ENVELOPE')
    try:
        selected = validate_startup(row.get('startup'))
    except (ValueError, TypeError, KeyError):
        raise NativeReceiptError('STARTUP_SCHEMA') from None
    cases = row.get('cases')
    if type(cases) is not list or len(cases) != len(CASES):
        raise NativeReceiptError('CASE_COUNT')
    blocked = 'STARTUP_BLOCKED' if selected == 'NONE' else None
    for number, (r, expected) in enumerate(zip(cases, CASES), 1):
        try:
            blocked = validate_native_case(r, expected, blocked)
        except (ValueError, TypeError, KeyError):
            raise NativeReceiptError(f'CASE_{number:02d}_SCHEMA') from None
    print('NATIVE_STARTUP_SELECTED=' + selected, flush=True)
    for label in ('direct','cargo'):
        item = row['startup'][label]
        prefix = 'NATIVE_STARTUP_' + label.upper()
        print(prefix + '=' + item['status'], flush=True)
        print(prefix + '_REASON=' + item['reason'], flush=True)
        print(prefix + '_EXIT_CODE=' + item['exit_code'], flush=True)
    for r, (scheme, mode) in zip(cases, CASES):
        label = 'NATIVE_' + scheme.upper() + '_' + mode.upper()
        if r.get('reason') in ('STARTUP_BLOCKED','PRIOR_FIXTURE_FAILED'):
            print(label + '=NOT_RUN', flush=True)
        else:
            status(label, r['status'] == 'PASS')
        print(label + '_STAGE=' + r['stage'], flush=True)
        print(label + '_EXIT_CODE=' + r['exit_code'], flush=True)
        if r['status'] == 'FAIL':
            print(label + '_REASON=' + r['reason'], flush=True)
    return selected != 'NONE' and all(r['status'] == 'PASS' for r in cases)


def summarize_native_receipt(path):
    try:
        raw = path.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError):
        status('NATIVE_RECEIPT_READ', False)
        return False
    try:
        result = receipt_summary(raw)
    except NativeReceiptError as error:
        status('NATIVE_RECEIPT_' + error.label, False)
        return False
    status('NATIVE_RECEIPT_SCHEMA', True)
    return result


def python_summary(raw, returncode):
    row = json.loads(raw)
    require(type(row) is dict and set(row) == {'groups'})
    rows = row['groups']
    require(type(rows) is list and len(rows) == len(GROUPS))
    for group in rows:
        require(type(group) is dict and set(group) == {'count', 'issues'})
        require(type(group['count']) is int and 0 <= group['count'] <= 1000)
        require(type(group['issues']) is list and len(group['issues']) <= 1000)
        for issue in group['issues']:
            require(type(issue) is list and len(issue) == 2 and type(issue[0]) is int
                    and 0 <= issue[0] <= 1000 and issue[1] in KINDS)
    count = sum(group['count'] for group in rows)
    issues = sum(len(group['issues']) for group in rows)
    print(f'PYTHON_TESTS={count}', flush=True)
    print(f'PYTHON_ISSUES={issues}', flush=True)
    for n, group in enumerate(rows, 1):
        print(f'PYTHON_GROUP_{n:02d}_COUNT={group["count"]}', flush=True)
        status(f'PYTHON_GROUP_{n:02d}', group['count'] == EXPECTED_COUNTS[n-1] and not group['issues'])
        for ordinal, kind in group['issues']:
            print(f'PYTHON_GROUP_{n:02d}_CASE_{ordinal:03d}={kind}', flush=True)
    return returncode == 0 and tuple(group['count'] for group in rows) == EXPECTED_COUNTS and count == EXPECTED_COUNT and issues == 0


def main():
    token = os.environ.pop('IWXA_TEMP_READ_TOKEN', '')
    if (os.name != 'nt' or not token or not os.environ.get('RUNNER_TEMP')
            or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'):
        status('PREFLIGHT', False)
        return 1
    stage = 'PRIVATE_CHECKOUT'
    try:
        with tempfile.TemporaryDirectory(prefix='iwxa-privacy-ci-', dir=os.environ['RUNNER_TEMP']) as directory:
            root = Path(directory)
            src = root/'source'; src.mkdir()
            checkout(src, token); token = ''
            stage = 'PYTHON_REGRESSION'
            env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(src/'tests'), str(src))), PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
            result = command([sys.executable, str(Path(__file__).resolve().with_name('python_gate.py'))], src, env=env, timeout=240)
            python_passed = status(stage, python_summary(result.stdout, result.returncode))
            stage = 'NODE_BROWSER_REGRESSION'
            node = command(['node','--test','--test-reporter=tap',
                            'tests/browser-pane-model.test.mjs','tests/browser-policy.test.mjs',
                            'tests/browser-privacy-transition.test.mjs','tests/browser-pane-queue-race.test.mjs',
                            'tests/browser-privacy-controller.test.mjs','tests/browser-popup-bootstrap.test.mjs'],
                           src/'desktop', env=env, timeout=120)
            node_passed = status(stage, node_browser_summary(node))
            # This example never loads the product frontend. Supply a temporary
            # blank asset only in the disposable checkout to satisfy context generation.
            stage = 'FIXTURE_ASSETS'
            dist = src/'desktop'/'dist'
            require(not dist.exists())
            dist.mkdir(); (dist/'index.html').write_text('<!doctype html><title>Qualification fixture</title>', encoding='utf-8')
            native = src/'desktop'/'src-tauri'
            env.update(CARGO_TARGET_DIR=str(root/'target'), CARGO_TERM_COLOR='never', CARGO_INCREMENTAL='0')
            common = ['--locked', '--features', 'privacy-qualification', '--example', 'privacy_webview_qualification', '--message-format=json']
            stage = 'RUST_TEST'
            test = command(['cargo', 'test', *common], native, env=env, timeout=1800)
            require(rust_result(test, stage))
            require(re.search(rb'test result: ok\. 10 passed; 0 failed', test.stdout + test.stderr))
            print('RUST_TESTS=10', flush=True)
            stage = 'RUST_BUILD'
            build = command(['cargo', 'build', *common], native, env=env, timeout=1800)
            require(rust_result(build, stage))
            exe = root/'target'/'debug'/'examples'/'privacy_webview_qualification.exe'
            require(exe.is_file())
            stage = 'WINDOWS_EXE_MANIFEST'
            require(status(stage, executable_has_common_controls(exe)))
            stage = 'CARGO_RUNTIME_PATHS'
            env[DLL_PATHS] = json.dumps(cargo_runtime_paths(build.stdout, root/'target'))
            status(stage, True)
            # Rust compilation is independent diagnostic evidence. A failed
            # Python gate still blocks actual native execution and acceptance.
            if not python_passed:
                print('WINDOWS_FIXTURE=BLOCKED_BY_PYTHON', flush=True)
                stage = 'PYTHON_REGRESSION'
                require(False)
            if not node_passed:
                print('WINDOWS_FIXTURE=BLOCKED_BY_NODE', flush=True)
                stage = 'NODE_BROWSER_REGRESSION'
                require(False)
            stage = 'WINDOWS_FIXTURE'
            result_path = root/'fixture-result.json'
            result = isolate_command(exe, src, make_cert(root), result_path, root, env)
            ready = preparation_summary(result.stdout)
            if not result_path.is_file():
                require(status('WINDOWS_FIXTURE_PREPARATION', False))
            print('NATIVE_RUNNER_EXIT=' + ('ZERO' if result.returncode == 0 else 'NONZERO'), flush=True)
            passed = summarize_native_receipt(result_path)
            require(status(stage, ready and passed and result.returncode == 0))
            # Compile the original application target as a distinct diagnostic.
            # The dummy frontend is not a product build or installed GUI test.
            stage = 'RUST_APPLICATION_CHECK'
            require(rust_result(command(['cargo', 'check', '--locked', '--bin', 'iwxa-personal',
                                         '--message-format=json'], native, env=env, timeout=1800), stage))
            stage = 'RUST_APPLICATION_PROXY_CHECK'
            require(rust_result(command(['cargo', 'check', '--locked', '--features', 'privacy-qualification',
                                         '--bin', 'iwxa-personal', '--message-format=json'],
                                        native, env=env, timeout=1800), stage))
            stage = 'RUST_BROWSER_PANE_TEST'
            pane_test = command(['cargo', 'test', '--locked', '--features', 'privacy-qualification',
                                 '--bin', 'iwxa-personal', '--message-format=json', 'browser_pane::tests'],
                                native, env=env, timeout=1800)
            require(rust_result(pane_test, stage))
            require(re.search(rb'test result: ok\. 9 passed; 0 failed', pane_test.stdout + pane_test.stderr))
            print('RUST_BROWSER_PANE_TESTS=9', flush=True)
        status('PRIVATE_CLEANUP', True)
        print('FIXTURE_QUALIFICATION=PASS', flush=True)
        print('FULL_NETWORK_COVERAGE=NOT_RUN\nPRODUCT_ACCEPTED=false', flush=True)
        return 0
    except Exception:
        status(stage, False)
        print('FIXTURE_QUALIFICATION=FAIL\nPRODUCT_ACCEPTED=false', flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(environment_preflight() if sys.argv[1:] == ['--environment-preflight'] else main())
