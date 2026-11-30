"""Disposable exact-source qualification. Public output is status/counts only."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from admit import admit

def status(label, value):
    print(label + '=' + value, flush=True)

def execute(args, cwd, env, timeout=240):
    return subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding='utf-8',
                          errors='replace', timeout=timeout, check=False)

def checkout(pin, path, token, env):
    path.mkdir()
    auth = dict(env)
    if pin['private']:
        if not token:
            return False
        header = base64.b64encode(('x-access-token:' + token).encode()).decode()
        auth.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.https://github.com/.extraheader',
                    GIT_CONFIG_VALUE_0='AUTHORIZATION: basic ' + header)
    # Never publish command output, URLs with credentials, private paths or logs.
    url = 'https://github.com/' + pin['repo'] + '.git'
    if execute(['git','init','-q'], path, env).returncode:
        return False
    if execute(['git','fetch','--no-tags','--depth=1',url,pin['commit']], path, auth).returncode:
        return False
    if execute(['git','checkout','--detach','-q','FETCH_HEAD'],path,env).returncode:
        return False
    h=execute(['git','rev-parse','HEAD'],path,env)
    t=execute(['git','rev-parse','HEAD^{tree}'],path,env)
    clean=execute(['git','status','--porcelain','--untracked-files=all'],path,env)
    return not any(r.returncode for r in (h,t,clean)) and h.stdout.strip()==pin['commit'] and t.stdout.strip()==pin['tree'] and clean.stdout.strip()==''

def tap(label, args, cwd, env, expected):
    try:
        r=execute(args,cwd,env,timeout=300)
        counts={}
        for field in ('tests','pass','fail','cancelled','skipped','todo'):
            m=re.findall(r'^# '+field+r' (\d+)\s*$',r.stdout,re.M)
            if len(m)==1: counts[field]=int(m[0])
        good=(r.returncode==0 and counts.get('tests')==expected and counts.get('pass')==expected
              and counts.get('fail')==0 and all(counts.get(k)==0 for k in ('cancelled','skipped','todo')))
        status(label, 'PASS' if good else 'FAIL')
        for k,v in counts.items():
            status(label+'_'+k.upper(),str(v))
        for idx in re.findall(r'^not ok (\d+)\b',r.stdout,re.M)[:20]:
            status(label+'_FAILED_ORDINAL',idx)
        return good
    except Exception:
        status(label,'HOLD')
        return False

def result(label,args,cwd,env,expected_status,expected_counts):
    try:
        r=execute(args,cwd,env,timeout=300)
        if r.returncode!=0:
            status(label,'FAIL')
            return False
        x=json.loads(r.stdout)
        good=x.get('status')==expected_status
        for name,path,expected in expected_counts:
            v=x
            for part in path.split('.'):
                v=v[part]
            good=good and type(v) is int and v==expected
            if type(v) is int and 0<=v<=100000:
                status(label+'_'+name,str(v))
        status(label,'PASS' if good else 'FAIL')
        return good
    except Exception:
        status(label,'HOLD')
        return False

def main():
    pins=admit()
    token=os.environ.pop('IWXA_TEMP_READ_TOKEN','')
    root=Path(tempfile.mkdtemp(prefix='iwxa-t7-native-'))
    # Allow only runtime environment needed by tools. No Actions tokens,
    # GitHub outputs/env, secret, credential helper, or private artifacts.
    env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','SYSTEMROOT','WINDIR') if k in os.environ}
    home=root/'home'
    home.mkdir()
    env.update(HOME=str(home),TMPDIR=str(root),GIT_CONFIG_NOSYSTEM='1',
               GIT_TERMINAL_PROMPT='0',GIT_LFS_SKIP_SMUDGE='1',LC_ALL='C.UTF-8',CI='true')
    available={}
    good=False
    try:
        version=execute(['node','--version'],root,env)
        if version.returncode or version.stdout.strip()!='v22.16.0':
            status('NODE_VERSION','HOLD')
            return 1
        status('NODE_VERSION','22.16.0')
        for name,pin in pins.items():
            dest=root/name
            try:
                ok=checkout(pin,dest,token,env)
            except Exception:
                ok=False
            status('CHECKOUT_'+name,'PASS' if ok else 'HOLD')
            if ok:
                available[name]=dest
        token=''
        checks=[]
        if 'T7' in available:
            t7=available['T7']
            testfiles=sorted(str(p.relative_to(t7)) for p in (t7/'tests').glob('*.test.mjs'))
            checks.append(tap('T7_NATIVE_REGRESSION',['node','--test','--test-reporter=tap',*testfiles],t7,env,119))
        else:
            status('T7_NATIVE_REGRESSION','NOT_RUN')
            checks.append(False)
        if {'T7','T6','ONE_CORE'}<=available.keys():
            checks.append(result('T7_NATIVE_ORIGINAL_D1',['node','scripts/qualify_group_contributions.mjs',
                str(available['T6']),str(available['ONE_CORE'])],t7,env,
                'PASS_ORIGINAL_D1_AND_T6_READERS_REFERENCE_PRODUCT_OWNERS_ONLY',
                [('PASS_COUNT','pass',38),('FAIL_COUNT','fail',0),('PREVIOUS_PASS','previous.pass',40),('PREVIOUS_FAIL','previous.fail',0)]))
        else:
            status('T7_NATIVE_ORIGINAL_D1','NOT_RUN')
            checks.append(False)
        if {'T7','T6','ARTBAZY','D11'}<=available.keys():
            checks.append(result('T7_NATIVE_DOMAIN_FUNCTIONS',['node','scripts/qualify_fund_continuity.mjs',
                str(available['ARTBAZY']),str(available['D11']),str(available['T6'])],t7,env,
                'PASS_ORIGINAL_SUBJECT_AND_T6_FUNCTIONS_MODEL_ONLY',
                [('PASS_COUNT','pass',36),('FAIL_COUNT','fail',0),('PRIOR_PASS','priorRegression.pass',26),('PRIOR_FAIL','priorRegression.fail',0)]))
        else:
            status('T7_NATIVE_DOMAIN_FUNCTIONS','NOT_RUN')
            checks.append(False)
        if {'T7','T6','T3'}<=available.keys():
            checks.append(result('T7_NATIVE_SIGNED_SOURCE_PILOT',['node','scripts/qualify_original_corporate_sources.mjs',
                str(available['T3']),str(available['T6'])],t7,env,
                'PASS_ORIGINAL_T3_SIGNED_CORPORATE_SOURCE_BOUNDARY_ONLY',
                [('PASS_COUNT','pass',18),('FAIL_COUNT','fail',0),('OWNERS','originalOwners',3),
                 ('TASKS','signedTasks',3),('RESULTS','signedResults',3),('DECISIONS','originalCorporateDecisions',3),('COLD_READ_PASSES','coldReadPasses',2)]))
        else:
            status('T7_NATIVE_SIGNED_SOURCE_PILOT','NOT_RUN')
            checks.append(False)
        good=all(checks)
    except Exception:
        status('T7_NATIVE_INTERNAL','HOLD')
    finally:
        token=''
        try:
            shutil.rmtree(root)
            clean=not root.exists()
        except Exception:
            clean=False
        status('PRIVATE_CLEANUP','PASS' if clean else 'HOLD')
    status('T7_NATIVE_SOURCE','PASS' if good and clean else 'HOLD')
    status('INSTALLED_PRODUCTS','NOT_RUN')
    status('ORIGINAL_GROUP_AUTHORITY','NOT_CONNECTED')
    return 0 if good and clean else 1

if __name__=='__main__':
    try:
        raise SystemExit(main())
    except Exception:
        status('T7_NATIVE_SOURCE','HOLD')
        raise SystemExit(1)
