"""Run existing full source suites on a fresh admitted private checkout."""
import os,re,shutil,sys,tempfile
from pathlib import Path
from admit import admit,EXPECTED,PIN,TREE
from source_inventory import audit_sources,audit_assets
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'agent065-modeling'))
from qualify import Qualification,cleanup_private,status

def check(q,label,ok):
    q.results[label]=bool(ok)
    status(label,'PASS' if ok else 'FAIL')
    return bool(ok)

def main():
    root=None;good=False
    try:
        admit()
        root=Path(tempfile.mkdtemp(prefix='iwxa-agent065-',dir=os.environ['RUNNER_TEMP']))
        q=Qualification(root)
        token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
        for label,args in (
            ('CHECKOUT_LONG_PATHS',['git','config','--global','core.longpaths','true']),
            ('CHECKOUT_NEWLINES',['git','config','--global','core.autocrlf','false'])):
            if not check(q,label,q.run(label,args,cwd=root,report=False)[0]==0):raise ValueError('checkout')
        if not check(q,'EXACT_AUDIT_SOURCE',q.checkout(token,PIN,TREE)):raise ValueError('checkout')
        token=''
        check(q,'AUDIT_SOURCE_SYNTAX_AND_ROUTE_INVENTORY',audit_sources(q,status))
        # Existing full Python regression, with native modeling separated.
        # This does not install the desktop application.
        check(q,'AUDIT_PYTHON_GROUPS',q.python())
        node=shutil.which('node')
        npm=shutil.which('npm.cmd')
        if not node or not npm:raise ValueError('node_toolchain')
        desktop=q.src/'desktop'
        for label,args in (
            ('AUDIT_U04_SOURCE',[node,q.src/'scripts/prepare-public-modules.mjs','--only-u04','--fetch']),
            ('AUDIT_U04_STAGE',[node,q.src/'scripts/stage-u04-desktop.mjs',q.src/'build/u04-owner-sources',desktop/'public/u04']),
            ('AUDIT_ACTIVITY_SOURCE',[node,q.src/'scripts/prepare-public-modules.mjs','--only-activity','--fetch'])):
            if q.run(label,args,timeout=300)[0]:raise ValueError('source_staging')
        # Existing full Node regression and locked original modeling deps.
        # Do not rebuild the Tauri/Setup executable while diagnosing WebView2.
        q.desktop(build=False)
        npmcli=Path(npm).parent/'node_modules/npm/bin/npm-cli.js'
        built=q.run('AUDIT_FULL_DESKTOP_BUILD',[node,npmcli,'run','build'],cwd=desktop,timeout=1200)[0]==0
        if built:
            rows=audit_assets(q.src)
            for key in ('dist_files','dist_bytes','html','local_refs','missing','maps','compiled_html_comments'):
                status('AUDIT_ASSET_'+key.upper(),rows[key])
            check(q,'AUDIT_STATIC_ASSET_LINKS',rows['local_refs']>0 and rows['missing']==0)
            check(q,'AUDIT_COMPILED_HYGIENE',rows['dist_files']>0 and rows['maps']==0 and rows['compiled_html_comments']==0)
        else:
            q.block('AUDIT_STATIC_ASSET_LINKS','AUDIT_COMPILED_HYGIENE')
        good=all(q.results.values()) and built
    except Exception:status('AUDIT_INTERNAL','FAIL')
    finally:
        if root is not None:
            clean=cleanup_private(root)
            status('PRIVATE_CLEANUP','PASS' if clean else 'FAIL')
            good=good and clean
    status('RUST_NATIVE_REGRESSION','NOT_RUN_THIS_JOB')
    status('INSTALLED_GUI','NOT_RUN')
    status('LATEST_UNIFIED_T3_CANDIDATE2','NOT_ACCEPTED')
    status('PRODUCT_ACCEPTED','false')
    status('AGENT068_SOURCE_AUDIT','PASS' if good else 'FAIL')
    return 0 if good else 1

if __name__=='__main__':raise SystemExit(main())
