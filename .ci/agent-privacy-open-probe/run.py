"""Build one pinned native example. No Setup, Core, models, private delivery or logs."""
import os,re,sys,tempfile
from pathlib import Path
from admit import admit,EXPECTED,PIN,TREE
from probe_gate import CASES,classify,reached_creation
from compile_gate import compile_locations
from observation_gate import observe
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status,git_blob

def check(label,ok):
    status(label,'PASS' if ok else 'FAIL')
    if not ok:raise ValueError('probe_failed')

def main():
    root=None;good=False;clean=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
        check('LONG_PATH_CONFIG',q.run('LONG_PATH_CONFIG',['git','config','--global','core.longpaths','true'],cwd=root,report=False)[0]==0)
        check('NEWLINE_CONFIG',q.run('NEWLINE_CONFIG',['git','config','--global','core.autocrlf','false'],cwd=root,report=False)[0]==0)
        check('EXACT_SOURCE',q.checkout(token,PIN,TREE))
        token=''
        native=q.src/'desktop/src-tauri'
        lock=native/'Cargo.lock'
        check('LOCK_IDENTITY',git_blob(lock.read_bytes())==EXPECTED['cargo_lock_blob'])
        # Tauri's unchanged generate_context needs frontendDist. The probe
        # never navigates there; create only an untracked local placeholder.
        dist=q.src/'desktop/dist'
        check('NO_REPLACE_FRONTEND',not dist.exists())
        dist.mkdir()
        (dist/'index.html').write_text('<!doctype html><title>Probe only</title>',encoding='ascii')
        code,log=q.run('OPEN_PROBE_BUILD',['cargo','build','--locked','--release','--features','privacy-qualification','--example','privacy_webview_open_probe'],cwd=native,timeout=1800,report=False)
        status('OPEN_PROBE_BUILD','PASS' if code==0 else 'FAIL')
        if code:
            q.diagnostics('OPEN_PROBE_BUILD',log)
            for module,row,col in compile_locations(log):
                status('OPEN_PROBE_BUILD_LOCATION',f'{module}:{row}:{col}')
            raise ValueError('build_failed')
        check('LOCK_UNCHANGED',git_blob(lock.read_bytes())==EXPECTED['cargo_lock_blob'])
        exe=Path(q.env['CARGO_TARGET_DIR'])/'release/examples/privacy_webview_open_probe.exe'
        check('EXAMPLE_BYTES',exe.is_file())
        matrix=root/'matrix';matrix.mkdir()
        script=Path(__file__).with_name('isolate.ps1')
        code,log=q.run('OPEN_PROBE_MATRIX',['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',script,
            '-Exe',exe,'-Python',sys.executable,'-Root',matrix],cwd=root,timeout=700,report=False)
        lines=log.splitlines()
        clean='IWXA_OPEN_PROBE_FIREWALL_CLEANUP=PASS' in lines
        isolation='IWXA_OPEN_PROBE_ISOLATION=READY' in lines
        status('OPEN_PROBE_FIREWALL_CLEANUP','PASS' if clean else 'NOT_CONFIRMED')
        status('OPEN_PROBE_ISOLATION','PASS' if isolation else 'FAIL')
        for line in lines:
            if re.fullmatch(r'IWXA_OPEN_PROBE_ISOLATION=(?:ENVIRONMENT|DESKTOP_SESSION|FIREWALL_PROFILES|RUNTIME_DISCOVERY|RUNTIME_PROCESSES|FIREWALL_ADMIN|FIREWALL_POLICY|FIREWALL_[A-Z_]+_IPV[46]|RUNNER)',line):
                status('OPEN_PROBE_FAILED_STAGE',line.split('=',1)[1])
        rows={}
        for case in CASES:
            row,observations=observe(matrix,case)
            rows[case]=row
            label=case.upper().replace('-','_')
            status(label+'_OBSERVATION','CONFIRMED' if row is not None else 'NOT_CONFIRMED')
            for key,value in observations.items():status(label+'_EVIDENCE_'+key.upper(),value)
            if row is not None:
                for key,value in row.items():status(label+'_'+key.upper(),value)
        result=classify(rows)
        status('OPEN_PROBE_MATRIX_RESULT',result)
        reached=reached_creation(rows)
        status('OPEN_PROBE_GUEST_CREATION_CASES',reached)
        status('OPEN_PROBE_RECEIPTS','PASS' if result!='NOT_CONFIRMED' else 'FAIL')
        good=code==0 and clean and isolation and reached==len(CASES) and result!='NOT_CONFIRMED'
    except Exception:status('OPEN_PROBE_INTERNAL','FAIL')
    finally:
        if root is not None:
            removed=cleanup_private(root)
            status('PRIVATE_CLEANUP','PASS' if removed else 'FAIL')
            good=good and removed
    status('INSTALLED_AGENT_REGRESSION','NOT_RUN')
    status('FULL_NETWORK_COVERAGE','NOT_RUN')
    status('PRODUCT_ACCEPTED','false')
    status('OPEN_PROBE_MEASURED','PASS' if good else 'FAIL')
    return 0 if good else 1

if __name__=='__main__':raise SystemExit(main())
