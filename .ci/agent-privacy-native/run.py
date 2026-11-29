"""One exact private checkout; emit fixed labels, not private command output."""
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from admit import PIN, TREE

TESTS = ('test_privacy_proxy_transport', 'test_privacy_proxy_connection', 'test_privacy_desktop_commands',
         'test_privacy_proxy_forget', 'test_privacy_proxy_probe', 'test_privacy_probe_commands',
         'test_browser_proxy_gateway', 'test_browser_proxy_lease', 'test_browser_proxy_host_lifecycle',
         'test_native_proxy_qualification_fixture')
CASES = (('http', 'page'), ('socks5', 'page'), ('http', 'site_auth'), ('http', 'wrong_token'))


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


def receipt_summary(raw):
    # Powershell redirects child output to a private file. Only strict case
    # identifiers and PASS/FAIL enter the public log.
    row = json.loads(raw)
    require(type(row) is dict and row.get('qualification') == 'FIXTURE_ONLY_NOT_FULL_NETWORK_COVERAGE')
    cases = row.get('cases')
    require(type(cases) is list and len(cases) == len(CASES))
    require(all(type(r) is dict and (r.get('scheme'), r.get('mode')) == expected and r.get('status') in ('PASS', 'FAIL') for r, expected in zip(cases, CASES)))
    for r, (scheme, mode) in zip(cases, CASES):
        status('NATIVE_' + scheme.upper() + '_' + mode.upper(), r['status'] == 'PASS')
    return all(r['status'] == 'PASS' for r in cases)


def main():
    token = os.environ.pop('IWXA_TEMP_READ_TOKEN', '')
    if os.name != 'nt' or not token or not os.environ.get('RUNNER_TEMP'):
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
            result = command([sys.executable, '-m', 'unittest', '-q', *TESTS], src, env=env, timeout=240)
            match = re.search(rb'Ran (\d+) tests?', result.stderr + result.stdout)
            require(status(stage, result.returncode == 0 and match is not None and int(match[1]) == 93))
            print('PYTHON_TESTS=93', flush=True)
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
            require(re.search(rb'test result: ok\. 2 passed; 0 failed', test.stdout + test.stderr))
            print('RUST_TESTS=2', flush=True)
            stage = 'RUST_BUILD'
            require(rust_result(command(['cargo', 'build', *common], native, env=env, timeout=1800), stage))
            exe = root/'target'/'debug'/'examples'/'privacy_webview_qualification.exe'
            require(exe.is_file())
            stage = 'WINDOWS_FIXTURE'
            pem, key, der, thumb = make_cert(root)
            result_path = root/'fixture-result.json'
            isolate = Path(__file__).resolve().with_name('isolate.ps1')
            result = command(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(isolate),
                              '-Exe', str(exe), '-Python', sys.executable, '-Source', str(src), '-Pem', str(pem), '-Key', str(key),
                              '-Der', str(der), '-Thumb', thumb, '-Receipt', str(result_path)], root, env=env, timeout=300)
            if not result_path.is_file():
                require(status('WINDOWS_FIXTURE_PREPARATION', False))
            passed = receipt_summary(result_path.read_text(encoding='utf-8-sig'))
            require(status(stage, passed and result.returncode == 0))
        status('PRIVATE_CLEANUP', True)
        print('FIXTURE_QUALIFICATION=PASS', flush=True)
        print('FULL_NETWORK_COVERAGE=NOT_RUN\nPRODUCT_ACCEPTED=false', flush=True)
        return 0
    except Exception:
        status(stage, False)
        print('FIXTURE_QUALIFICATION=FAIL\nPRODUCT_ACCEPTED=false', flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
