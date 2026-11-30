"""Private source regression only. No native owner or installer acceptance."""
import os,re,sys,tempfile,shutil
from pathlib import Path
from admit import admit,EXPECTED
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status
def main():
    admit()
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-personal-route-')).resolve()
    q=Qualification(root)
    try:
        if not q.checkout(token,EXPECTED['candidate'],EXPECTED['tree']):return False
        token=''
        q.run('WORKER_SYNTAX',['node','--check','runtime/t3_original_employee_worker.mjs'],timeout=90)
        q.run('WORKFLOW_CALLBACK_SYNTAX',['node','--check','runtime/t3_original_personal_workflow_port.mjs'],timeout=90)
        q.run('CORE_SYNTAX',[sys.executable,'-m','py_compile','runtime/daily_driver_engine.py','cells/interaction_surface.py','runtime/daily_driver_server.py','runtime/t3_personal_workflow_composer.py'],timeout=90)
        py=q.venv('personalqa',['requirements-ci.txt'])
        files=['tests/test_work_areas_interaction.py','tests/test_agent06_corporate_t3_employee.py','tests/test_workspace_composer_integration.py','tests/test_original_personal_workflow_task_owner.py','tests/test_agent06_original_t3_reentrant_ipc.py']
        if py is not None and all(f in q.files for f in files):
            q.pytest('PERSONAL_ROUTE_CORE',py,files,timeout=900)
        else:q.block('PERSONAL_ROUTE_CORE')
        npm=shutil.which('npm.cmd')
        desktop=q.src/'desktop'
        if npm:
            cli=Path(npm).parent/'node_modules'/'npm'/'bin'/'npm-cli.js'
            if q.run('DESKTOP_DEPS',['node',cli,'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=desktop,timeout=600)[0]==0:
                code,out=q.run('PERSONAL_ROUTE_DESKTOP',['node','--test','--test-reporter=tap','tests/work-area-flow.test.mjs','tests/corporate-work-flow.test.mjs','tests/workspace-navigation-integration.test.mjs','tests/task-composer-workspace.test.mjs'],cwd=desktop,timeout=300,report=False)
                counts={k:int(v) for k,v in re.findall(r'(?m)^# (pass|fail|skipped) ([0-9]+)$',out)}
                good=code==0 and counts.get('pass',0)>0 and counts.get('fail')==counts.get('skipped')==0
                for k in ('pass','fail','skipped'):status('PERSONAL_ROUTE_DESKTOP_'+k.upper(),counts.get(k,-1))
                status('PERSONAL_ROUTE_DESKTOP','PASS' if good else 'FAIL')
                q.results['PERSONAL_ROUTE_DESKTOP']=good
                if not good:q.diagnostics('PERSONAL_ROUTE_DESKTOP',out);q.node_locations(out)
                q.run('CORE_ONLY_DESKTOP_BUILD',['node',cli,'run','build:core'],cwd=desktop,timeout=600)
            else:q.block('PERSONAL_ROUTE_DESKTOP','CORE_ONLY_DESKTOP_BUILD')
        else:q.block('DESKTOP_DEPS','PERSONAL_ROUTE_DESKTOP','CORE_ONLY_DESKTOP_BUILD')
        ok=bool(q.results) and all(q.results.values())
        status('PERSONAL_ROUTE_SOURCE','PASS' if ok else 'FAIL')
        return ok
    finally:
        status('PRIVATE_CLEANUP','PASS' if cleanup_private(root) else 'FAIL')
if __name__=='__main__':
    try: result=main()
    except Exception:
        status('PERSONAL_ROUTE_SOURCE','FAIL_INTERNAL');result=False
    raise SystemExit(0 if result else 1)
