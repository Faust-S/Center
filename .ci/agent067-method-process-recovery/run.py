"""Bounded private original Agent crash-cut qualification; report counts only."""
import os,sys,subprocess,re,xml.etree.ElementTree as ET
from pathlib import Path
from admit import EXPECTED as P,admit
def require(ok):
    if not ok:raise ValueError('METHOD_PROCESS_EVIDENCE_MISSING')
def main():
    admit()
    require(os.name=='nt')
    agent=Path('exact-agent').resolve()
    work=Path(os.environ['RUNNER_TEMP'])/'agent067-method-process-recovery'
    work.mkdir()
    env=dict(os.environ)
    env.update({'PYTHONPATH':str(agent),'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'})
    def git(*args):return subprocess.check_output(['git',*args],cwd=agent,stderr=subprocess.DEVNULL,text=True).strip()
    require(git('rev-parse','HEAD')==P['agent'])
    require(git('rev-parse','HEAD^{tree}')==P['agentTree'])
    require(git('rev-parse','HEAD^')==P['installedAgent'])
    require(git('diff','--name-only','HEAD^','HEAD')=='tests/test_agent067_method_attempt_process_recovery.py')
    print('INSTALLED_AGENT_EXECUTABLE_SOURCE_EQUIVALENCE=PASS',flush=True)
    def run(label,args,timeout):
        with (work/(label+'.log')).open('wb') as log:
            result=subprocess.run(args,cwd=agent,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        print(label+'='+('PASS' if result.returncode==0 else 'FAIL'),flush=True)
        return result.returncode==0
    if not run('NATIVE_PYTHON_DEPENDENCIES',[sys.executable,'-m','pip','install','--disable-pip-version-check','-r','requirements.txt','pytest==9.0.2'],240):
        return 1
    report=work/'method-process.xml'
    ok=run('ACTUAL_SESSION_PROCESS_CUTS',[sys.executable,'-B','-m','pytest','-q','--junitxml='+str(report),
        'tests/test_agent067_method_attempt_process_recovery.py'],240)
    if report.is_file():
        suites=ET.parse(report).getroot()
        rows=suites.findall('.//testcase')
        failures=sum(1 for x in rows if x.find('failure') is not None or x.find('error') is not None)
        skipped=sum(1 for x in rows if x.find('skipped') is not None)
        print('METHOD_CRASH_CUTS='+str(len(rows)),flush=True)
        print('METHOD_CRASH_CUT_FAILURES='+str(failures),flush=True)
        print('METHOD_CRASH_CUT_SKIPS='+str(skipped),flush=True)
        allowed=('test_original_session_runtime_reservation_survives_process_exit','test_original_session_runtime_terminal_bundle_survives_process_exit')
        for x in rows:
            name=x.get('name','')
            if not any(name.startswith(prefix+'[') for prefix in allowed):return 1
            if not re.fullmatch(r'[A-Za-z0-9_\[\]-]+',name):return 1
            verdict='FAIL' if x.find('failure') is not None or x.find('error') is not None else 'SKIP' if x.find('skipped') is not None else 'PASS'
            print('METHOD_CUT_'+name+'='+verdict,flush=True)
        ok=ok and len(rows)==8 and failures==0 and skipped==0
    else:ok=False
    if not ok:return 1
    print('EXACT_NATIVE_REQUEST_PROCESS_RECOVERY=PASS',flush=True)
    print('PROTECTED_BUSINESS_WRITE=NOT_RUN',flush=True)
    print('INSTALLED_CORE_END_TO_END=NOT_RUN',flush=True)
    print('PRODUCT_ACCEPTED=false',flush=True)
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:
        print('NATIVE_METHOD_PROCESS_INTERNAL=FAIL')
        raise SystemExit(1)
