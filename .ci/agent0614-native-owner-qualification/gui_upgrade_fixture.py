"""Public Setup Core GUI test on generated packages only. Not Agent acceptance."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import winreg

from pywinauto import Desktop

OWNER = '029c43c203cb2198e5ede8d482a3ffcdd9256c33'
TREE = 'b41aa615f660acf319efe764197b9fa9197a266d'
BRANCH = 'refs/heads/prep/agent0614-native-gui-fixture-20261214'

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def wait_for(fn, code, seconds=120):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            value = fn()
            if value is not None and value is not False:
                return value
        except (RuntimeError, OSError):
            pass
        time.sleep(.5)
    raise RuntimeError(code)

def main():
    need(os.name == 'nt' and os.environ.get('GITHUB_ACTIONS') == 'true'
         and os.environ.get('GITHUB_REPOSITORY') == 'Faust-S/Center'
         and os.environ.get('GITHUB_REF') == BRANCH
         and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'
         and os.environ.get('GITHUB_RUN_ATTEMPT') == '1', 'RUNNER_NOT_ADMITTED')
    owner = Path(sys.argv[1]).resolve(strict=True)
    need(subprocess.check_output(['git', '-C', str(owner), 'rev-parse', 'HEAD'], text=True).strip() == OWNER
         and subprocess.check_output(['git', '-C', str(owner), 'rev-parse', 'HEAD^{tree}'], text=True).strip() == TREE
         and not subprocess.check_output(['git', '-C', str(owner), 'status', '--porcelain'], text=True).strip(),
         'OWNER_IDENTITY')
    root = Path(os.environ['RUNNER_TEMP']) / ('setup-gui-' + uuid.uuid4().hex[:10])
    root.mkdir()
    product = 'iwxa.fixture.gui.' + uuid.uuid4().hex[:10]
    name = 'IWXA GUI Fixture ' + product.rsplit('.', 1)[1]
    program = root / 'installed'
    backup = Path(str(program) + '.iwxa-previous')
    stores = {k: root / k for k in ('data', 'software', 'models', 'cache')}
    reg = 'Software\\IWXA\\SetupCore\\Products\\' + product
    def registered():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg):
                return True
        except FileNotFoundError:
            return False
    need(not registered() and not program.exists(), 'EXISTING_INSTALL')
    stub = root / 'stub.exe'
    # Do not inherit PowerShell 7 module paths into Windows PowerShell 5.1.
    native_env = {k:v for k,v in os.environ.items() if k.lower() != 'psmodulepath'}
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                    '-File', str(owner / 'installer/windows/build-stub.ps1'), '-Output', str(stub)],
                   cwd=owner, env=native_env, check=True, timeout=120)
    print('PUBLIC_NATIVE_STUB=PASS', flush=True)
    csc = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    src = root / 'fixture.cs'
    src.write_text('class Fixture { static int Main(string[] a) { return a.Length==1 && a[0]=="--probe" ? 0 : 1; } }', encoding='ascii')
    bundles = {}
    for version in ('0.6.13', '0.6.14'):
        folder = root / version
        payload = folder / 'payload'
        payload.mkdir(parents=True)
        subprocess.run([str(csc), '/nologo', '/target:winexe', '/out:' + str(payload / 'fixture.exe'), str(src)], check=True, timeout=60)
        (payload / 'version.txt').write_text(version, encoding='ascii')
        profile = folder / 'product.json'
        profile.write_text(json.dumps(dict(schema='IWXA_SETUP_PRODUCT/1', id=product,
             display_name=name, publisher='IWXA', version=version, architecture='windows-x64',
             install_dir=name, entrypoint='fixture.exe', data_namespace=product, requirements=[])), encoding='utf-8')
        bundle = folder / 'setup.exe'
        subprocess.run([sys.executable, '-m', 'installer.build_bundle', 'build-resource', '--product', str(profile),
             '--payload', str(payload), '--stub', str(stub), '--output', str(bundle),
             '--source-commit', OWNER, '--source-tree', TREE], cwd=owner, check=True, timeout=120)
        bundles[version] = bundle
    old, new = bundles['0.6.13'], bundles['0.6.14']
    need(sha(old) != sha(new), 'SAME_BUNDLE')
    def cli(bundle, command, *extra):
        receipt = root / (uuid.uuid4().hex + '.json')
        result = subprocess.run([str(bundle), command, *map(str, extra), str(receipt)], timeout=120)
        need(result.returncode == 0 and receipt.is_file(), 'NATIVE_CLI_' + command)
        value = json.loads(receipt.read_text(encoding='utf-8-sig'))
        # Locations are a product-neutral response from the exact bundle.
        # Verify its full contract below and keep identity checks for all other receipts.
        if command == '--locations-file':
            need(set(value) == {'status', 'programRoot', 'dataRoot', 'softwareRoot',
                               'modelsRoot', 'cacheRoot', 'startWithWindows'}, 'CLI_LOCATIONS_SCHEMA')
        else:
            need(value.get('product') == product, 'CLI_PRODUCT_' + command)
        return value
    def plan(state, version):
        value = cli(new, '--upgrade-plan-file')
        need(value.get('status') == state and value.get('installedVersion') == version
             and value.get('candidateVersion') == '0.6.14'
             and value.get('installRoot') == str(program), 'PLAN_' + state)
    def installed(version):
        result = cli(bundles[version], '--verify-installed-file')
        need(result.get('status') == 'OWNED_FILES_VERIFIED' and result.get('version') == version, 'OWNED_FILES')
        need((program / 'version.txt').read_text(encoding='ascii') == version, 'PAYLOAD_VERSION')
        locations = cli(bundles[version], '--locations-file')
        need(locations.get('status') == 'LOCATIONS_VERIFIED' and locations.get('programRoot') == str(program)
             and all(locations.get(k+'Root') == str(v) for k,v in stores.items())
             and locations.get('startWithWindows') is False, 'LOCATIONS')
        need(subprocess.run([str(program/'fixture.exe'), '--probe'], timeout=30).returncode == 0, 'LAUNCH_PROBE')
    location = root/'locations.json'
    location.write_text(json.dumps(dict(schema='IWXA_SETUP_LOCATIONS/1', programRoot=str(program),
           startWithWindows=False, **{k+'Root':str(v) for k,v in stores.items()})), encoding='utf-8')
    need(cli(old, '--install-locations-file', location).get('status') == 'INSTALLED_NOT_LAUNCHED', 'FIRST_INSTALL')
    installed('0.6.13')
    old_exe_sha = sha(program / 'fixture.exe')
    print('PUBLIC_FIXTURE_FIRST_INSTALL_READBACK=PASS', flush=True)
    markers = {}
    for key, folder in stores.items():
        folder.mkdir(exist_ok=True)
        path = folder/'preserved.fixture'
        path.write_bytes(os.urandom(32))
        markers[path] = sha(path)
    shortcut = Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs'/(name+'.lnk')
    need(shortcut.is_file(), 'SHORTCUT_MISSING')
    markers[shortcut] = sha(shortcut)
    def preserved(include_shortcut=True):
        need(all(p.is_file() and sha(p)==digest for p,digest in markers.items()
                 if include_shortcut or p!=shortcut), 'PROTECTED_DATA_CHANGED')
    def gui():
        return subprocess.Popen([str(new)])
    def close(proc):
        # Graceful close only when the operation has been verified complete.
        try:
            window = wait_for(lambda: main_window(proc), 'GUI_WINDOW_MISSING', 10)
            window.close()
            proc.wait(timeout=20)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=20)
    def main_window(proc):
        need(proc.poll() is None, 'GUI_EXITED')
        # The original unified layout replaces the constructor caption.
        # Match the verified fixture identity and both original locales.
        titles = (name + ' - Install and maintain', name + ' - Установка и обслуживание')
        windows = [w for w in Desktop(backend='uia').windows(process=proc.pid)
                   if w.window_text() in titles and w.is_visible()]
        return windows[0] if len(windows)==1 else None
    def button(proc, labels):
        def find():
            window = main_window(proc)
            if window is None:
                return None
            options = [b for b in window.descendants(control_type='Button')
                       if b.window_text() in labels and b.is_visible() and b.is_enabled()]
            return options[0] if len(options)==1 else None
        try:
            return wait_for(find, 'GUI_BUTTON_' + labels[0])
        except RuntimeError:
            print('GUI_PROCESS_EXIT=' + str(proc.poll()), flush=True)
            for backend in ('win32', 'uia'):
                try:
                    for w in Desktop(backend=backend).windows(process=proc.pid):
                        print('GUI_WINDOW_DIAGNOSTIC', backend, repr(w.window_text()),
                              w.is_visible(), flush=True)
                        if backend == 'uia':
                            for b in w.descendants(control_type='Button'):
                                print('GUI_BUTTON_DIAGNOSTIC', repr(b.window_text()),
                                      b.is_visible(), b.is_enabled(), flush=True)
                except Exception as error:
                    print('GUI_DIAGNOSTIC_ERROR', backend, type(error).__name__, flush=True)
            raise
    def click(proc, labels):
        b = button(proc, labels)
        b.click_input()
    update = ('Update', 'Обновить')
    confirm = ('Confirm', 'Подтвердить')
    rollback = ('Roll back', 'Вернуть прежнюю')
    def pending(proc):
        button(proc, confirm)
        button(proc, rollback)
        plan('UPGRADE_PENDING_CONFIRMATION', '0.6.14')
        need(backup.is_dir(), 'PENDING_BACKUP')
        need((backup / 'version.txt').is_file() and
             (backup / 'version.txt').read_text(encoding='ascii') == '0.6.13' and
             sha(backup / 'fixture.exe') == old_exe_sha, 'PENDING_BACKUP_CONTENT')
        installed('0.6.14')
        preserved()
    def answer(proc, control):
        def dialog():
            matches = [w for w in Desktop(backend='win32').windows(process=proc.pid)
                       if w.class_name()=='#32770' and w.window_text() in ('Confirm upgrade','Подтверждение обновления')]
            return matches[0] if len(matches)==1 else None
        d = wait_for(dialog, 'CONFIRM_DIALOG_MISSING')
        choices = [b for b in d.children() if b.class_name() == 'Button' and b.control_id() == control
                   and b.is_visible() and b.is_enabled()]
        need(len(choices) == 1, 'CONFIRM_DIALOG_BUTTON_MISSING')
        choices[0].click_input()
        wait_for(lambda: dialog() is None, 'CONFIRM_DIALOG_NOT_CLOSED')
    plan('UPGRADE_CANDIDATE_NOT_ACTIVATED', '0.6.13')
    print('PUBLIC_FIXTURE_INITIAL_UPGRADE_PLAN=PASS', flush=True)
    proc = gui()
    try:
        click(proc, update)
        pending(proc)
        print('GUI_UPDATE_PENDING=PASS', flush=True)
        click(proc, confirm)
        answer(proc, 7)  # IDNO, real native MessageBox.
        pending(proc)
        print('GUI_CONFIRM_CANCEL_PRESERVES_BACKUP=PASS', flush=True)
    finally:
        active_error = sys.exc_info()[0] is not None
        try:
            close(proc)
        except Exception as error:
            if not active_error:
                raise
            print('GUI_CLEANUP_ERROR', type(error).__name__, str(error), flush=True)
    proc = gui()
    try:
        pending(proc)
        print('GUI_REOPEN_PENDING=PASS', flush=True)
        click(proc, rollback)
        button(proc, update)
        plan('UPGRADE_CANDIDATE_NOT_ACTIVATED', '0.6.13')
        need(not backup.exists(), 'ROLLBACK_BACKUP_REMAINS')
        installed('0.6.13')
        preserved()
        print('GUI_ROLLBACK=PASS', flush=True)
        click(proc, update)
        pending(proc)
        print('GUI_REUPGRADE=PASS', flush=True)
        click(proc, confirm)
        answer(proc, 6)  # IDYES; prior launch/readback and preservation already checked.
        def finalized():
            window = main_window(proc)
            if window is None:
                return False
            return any(e.window_text() in ('Upgrade finalized','Обновление завершено')
                       and e.is_visible() for e in window.descendants())
        wait_for(finalized, 'GUI_FINALIZED_STATUS')
        plan('REPAIR_CANDIDATE_NOT_ACTIVATED', '0.6.14')
        need(not backup.exists(), 'CONFIRM_BACKUP_REMAINS')
        installed('0.6.14')
        preserved()
        print('GUI_CONFIRM_FINALIZED=PASS', flush=True)
    finally:
        active_error = sys.exc_info()[0] is not None
        try:
            close(proc)
        except Exception as error:
            if not active_error:
                raise
            print('GUI_CLEANUP_ERROR', type(error).__name__, str(error), flush=True)
    need(cli(new, '--uninstall-file').get('status') == 'UNINSTALLED_USER_DATA_PRESERVED', 'UNINSTALL')
    need(not registered() and not program.exists() and not shortcut.exists(), 'UNINSTALL_READBACK')
    preserved(False)
    print('GUI_FIXTURE_USER_DATA_PRESERVED=PASS')
    print('PUBLIC_SYNTHETIC_FIXTURE_ONLY=true')
    print('HISTORICAL_BINARY_UPGRADE=NOT_RUN')
    print('PRODUCT_ACCEPTED=false')

if __name__ == '__main__':
    main()
