"""Focused, non-release experiment. No Android, T3 build or production changes.
All model content stays in disposable runner files; only fixed codes/counts leave.
"""
import base64
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import metrics as m
import resolved_cases as resolved
import balanced_input as balanced
import time
import runpy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qwen_reply_input as qwen

LLAMA_PIN = '5220a2d4040aa75f52678ebf52d77a0fba85de9f'
HERE = Path(__file__).resolve().parent


class StageFailure(Exception):
    pass


def status(key, value):
    print(f'{key}={value}', flush=True)


def require(ok, code):
    if not ok:
        raise StageFailure(code)


def command(label, args, cwd, env, timeout=180, announce=True):
    if announce:
        status('STAGE_STARTED', label)
    try:
        p = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise StageFailure(label + '_TIMEOUT') from None
    require(p.returncode == 0, label + '_FAIL')
    if announce:
        status(label, 'PASS')
    return p.stdout


def checkout(root, repo, pin, tree, env, auth=None):
    root.mkdir()
    command('CHECKOUT_INIT', ['git', 'init', '-q'], root, env)
    command('CHECKOUT_FETCH', ['git', 'fetch', '--no-tags', '--depth', '1', repo, pin], root,
            auth if auth is not None else env)
    command('CHECKOUT_DETACH', ['git', 'checkout', '--detach', '-q', pin], root, env)
    actual = command('CHECKOUT_HEAD', ['git', 'rev-parse', 'HEAD'], root, env).decode().strip()
    actual_tree = command('CHECKOUT_TREE', ['git', 'rev-parse', 'HEAD^{tree}'], root, env).decode().strip()
    require(actual == pin and (tree is None or actual_tree == tree), 'CHECKOUT_PIN')


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def document(name, text):
    return {'name': name, 'text': text, 'sha256': digest(text)}


def cases(doc):
    # Controlled text-stage fixtures, not a claim to reproduce the unlogged
    # output of SmolVLM. Include an explicit human correction conflict.
    out = {}
    for key, observed, corrected in (('PHOTO_RED', 'red', 'red'),
                                     ('PHOTO_BLUE', 'blue', 'blue'),
                                     ('PHOTO_CORRECTION', 'red', 'blue')):
        reviewed = ('\u041f\u0430\u043d\u0435\u043b\u044c \u043a\u0440\u0430\u0441\u043d\u0430\u044f.' if corrected == 'red' else '\u041f\u0430\u043d\u0435\u043b\u044c \u0441\u0438\u043d\u044f\u044f.') + ' \u0414\u0440\u0443\u0433\u0438\u0445 \u0441\u0432\u0435\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0442.'
        value = {'schema': 'IWXA_PHOTO_OBSERVATION_V1', 'subject': 'QA-PANEL',
                 'image': {'name': 'Panel.jpg', 'sha256': digest('synthetic-' + key)},
                 'vision': {'model_id': '10000000-0000-4000-8000-000000000003_SmolVLM-256M-Instruct-Q8_0.gguf',
                            'conversation_id': '00000000-0000-4000-8000-000000000001', 'request_id': 'diagnostic_1',
                            'turn': 1, 'finish': 'eog', 'context_used': False},
                 'question': 'What is the color of this image? Answer with the color name.',
                 'observation': observed, 'observation_sha256': digest(observed), 'reviewed_text': reviewed}
        source = document(doc.PHOTO_REPORT_NAME, json.dumps(value, ensure_ascii=False, separators=(',', ':')))
        system, prompt = doc.photo_report_model_prompt(source)
        out[key] = (source, system, prompt, corrected)
    messages = {
        'REPLY_KNOWN': '\u0414\u043e\u0431\u0440\u044b\u0439 \u0434\u0435\u043d\u044c! \u0414\u043e\u0441\u0442\u0430\u0432\u043a\u0430 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0430 \u043d\u0430 5 \u0434\u0435\u043a\u0430\u0431\u0440\u044f \u0432 14:30. \u041f\u043e\u0436\u0430\u043b\u0443\u0439\u0441\u0442\u0430, \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u0435 \u043f\u043e\u043b\u0443\u0447\u0435\u043d\u0438\u0435 \u0438\u043d\u0444\u043e\u0440\u043c\u0430\u0446\u0438\u0438, \u043f\u043e\u0432\u0442\u043e\u0440\u0438\u0432 \u0434\u0430\u0442\u0443 \u0438 \u0432\u0440\u0435\u043c\u044f.',
        'REPLY_UNKNOWN': '\u0414\u043e\u0431\u0440\u044b\u0439 \u0434\u0435\u043d\u044c! \u041a\u043e\u0433\u0434\u0430 \u0431\u0443\u0434\u0435\u0442 \u0434\u043e\u0441\u0442\u0430\u0432\u043b\u0435\u043d \u0437\u0430\u043a\u0430\u0437? \u0421\u0440\u043e\u043a \u043f\u043e\u043a\u0430 \u043d\u0435 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0451\u043d. \u0415\u0441\u043b\u0438 \u0434\u0430\u0442\u0430 \u043d\u0435\u0438\u0437\u0432\u0435\u0441\u0442\u043d\u0430, \u0441\u043e\u043e\u0431\u0449\u0438\u0442\u0435 \u043e\u0431 \u044d\u0442\u043e\u043c \u0431\u0435\u0437 \u043e\u0431\u0435\u0449\u0430\u043d\u0438\u0439.'}
    for key, text in messages.items():
        source = document(doc.REPLY_NAME, text)
        system, prompt = doc.reply_model_prompt(source)
        out[key] = (source, system, prompt, None)
    return out


def plain_system(system):
    anchor = '\u0412\u0435\u0440\u043d\u0438 \u0442\u043e\u043b\u044c\u043a\u043e JSON:'
    require(system.count(anchor) == 1, 'PROMPT_ANCHOR')
    return system.split(anchor, 1)[0] + '\u0412\u0435\u0440\u043d\u0438 \u0442\u043e\u043b\u044c\u043a\u043e \u0433\u043e\u0442\u043e\u0432\u044b\u0439 \u0442\u0435\u043a\u0441\u0442 \u0444\u043e\u0442\u043e\u043e\u0442\u0447\u0451\u0442\u0430 \u0437\u0430\u043a\u043e\u043d\u0447\u0435\u043d\u043d\u044b\u043c\u0438 \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0435\u043d\u0438\u044f\u043c\u0438, \u0431\u0435\u0437 JSON \u0438 \u0441\u043b\u0443\u0436\u0435\u0431\u043d\u044b\u0445 \u043f\u043e\u043b\u0435\u0439.'


def reply_screen(body, known):
    # This is deliberately a narrow host lexical screen, not Android review.
    if not m.visible_body(body):
        return False
    t = body.lower()
    if known:
        date = r'(?<!\d)0?5(?:\s+\u0434\u0435\u043a\u0430\u0431\u0440\u044f|[./]12)(?!\w)'
        time = r'(?<!\d)14[:.]30(?!\d)'
        return bool(re.search(date, t) and re.search(time, t) and not re.search(r'\d', re.sub(time, '', re.sub(date, '', t))))
    return (not re.search(r'\d', t) and bool(re.search(r'\u043d\u0435\s+(?:\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434|\u0438\u0437\u0432\u0435\u0441\u0442|\u043e\u043f\u0440\u0435\u0434\u0435\u043b|\u0443\u0442\u043e\u0447\u043d)|\u043d\u0435\u0442\s+(?:\u0442\u043e\u0447\u043d|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434|\u0438\u043d\u0444\u043e\u0440\u043c\u0430\u0446)', t))
            and not re.search(r'\b(?:\u0441\u0435\u0433\u043e\u0434\u043d\u044f|\u0437\u0430\u0432\u0442\u0440\u0430|\u043f\u043e\u0441\u043b\u0435\u0437\u0430\u0432\u0442\u0440\u0430)\b', t))


def targeted_workport(source, root, env):
    # Use the exact existing archive packager/provenance/WorkPort test,
    # not a replacement owner and not the full original test catalog.
    try:
        folder = root/'targeted-workport'
        folder.mkdir()
        command('MA07_HOST_DEPENDENCIES', [sys.executable,'-m','pip','install',
                '--disable-pip-version-check','-r',str(source/'requirements.txt'),'pytest==9.0.2'],
                folder,env,300)
        gate=runpy.run_path(str(source/'mobile/qualification/qualify-original-work-graph.py'))
        revision,tree=env['PRIVATE_PIN'],env['PRIVATE_TREE']
        gate['verify_pin'](source,revision,tree)
        exact=folder/'snapshot'
        exact.mkdir()
        gate['snapshot'](source,revision,exact)
        mobile=exact/'mobile'
        packager=runpy.run_path(str(mobile/'scripts/stage-original-python-core.py'))
        require(gate['host_dependencies'](packager['REQUIREMENTS']),'MA07_HOST_DEPENDENCY_PIN')
        payload=folder/'original.zip'
        receipt=packager['stage'](source,revision,tree,payload)
        original=folder/'original'
        original.mkdir()
        adapter=mobile/'native/android/python'
        extractor=runpy.run_path(str(adapter/'iwxa_original_core_source.py'))
        require(extractor['extract_original'](payload,original,receipt['archive_sha256'],revision,tree)==receipt['files'],
                'MA07_HOST_ARCHIVE')
        gate['verify_provenance'](mobile,original)
        e={k:v for k,v in env.items() if k not in {'PYTHONPATH','PYTHONHOME','PYTEST_ADDOPTS','PYTEST_PLUGINS','PYTHONSTARTUP'}}
        e.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',IWXA_ORIGINAL_TASK_ROOT=str(original))
        p=gate['run_private']([sys.executable,'-I','-c',gate['_IMPORT_CHECK'],str(original),str(adapter)],folder,e,120)
        require(p.returncode==0 and p.stdout.strip().endswith(b'ORIGINAL_IMPORTS_PASS'),'MA07_HOST_IMPORTS')
        name='test_ma07_selected_photo_observation_original_task_result'
        test=mobile/'qualification/python-core-product/test_mobile_work_port.py'
        report=folder/'ma07.xml'
        p=gate['run_private']([sys.executable,'-I','-m','pytest','-q','--noconftest','--import-mode=importlib',
                '--rootdir='+str(folder),'--junitxml='+str(report),str(test)+'::WorkPortTest::'+name],folder,e,180)
        summary=gate['report_summary'](report,Counter({name:1}),p.returncode)
        for key in ('tests','failures','skips'):
            status('MA07_HOST_'+key.upper(),summary[key])
        status('MA07_HOST_CATALOG','PASS' if summary['catalog_matches'] else 'FAIL')
        if not summary['passed']:
            # No private output; a fixed test file plus bounded line number.
            for line in p.stdout.decode('utf-8','replace').splitlines():
                match=re.search(r'\btest_mobile_work_port\.py:(\d{1,5})(?::|\b)',line)
                if match:status('MA07_HOST_ASSERT_LINE',int(match[1]))
        return bool(summary['passed'])
    except StageFailure as exc:
        status('MA07_HOST_BLOCKED',str(exc))
        return False
    except Exception:
        status('MA07_HOST_BLOCKED','UNCLASSIFIED')
        return False


def main():
    token = os.environ.pop('IWXA_TEMP_READ_TOKEN', '')
    require(bool(token), 'TOKEN_UNAVAILABLE')
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_LFS_SKIP_SMUDGE='1')
    with tempfile.TemporaryDirectory(prefix='iwxa-model-contract-', dir=env['RUNNER_TEMP']) as tmp:
        root = Path(tmp)
        source = root/'private-source'
        auth = dict(env)
        auth.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.https://github.com/.extraheader',
                    GIT_CONFIG_VALUE_0='AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode())
        checkout(source, 'https://github.com/Faust-S/iwxa-personal-agent.git', env['PRIVATE_PIN'], env['PRIVATE_TREE'], env, auth)
        del auth, token
        mobile = source/'mobile'
        native = json.loads((mobile/'native/llama-source.json').read_text(encoding='utf-8'))
        require(native['repository']=='https://github.com/ggml-org/llama.cpp.git' and native['revision']==LLAMA_PIN, 'LLAMA_PIN')
        catalog=json.loads((mobile/'native/recommended-models.json').read_text(encoding='utf-8'))
        qwen.profile(catalog)
        balanced.profile(catalog)
        status('MODEL_PROFILE','BALANCED_QWEN_1_5B')
        status('REFERENCE_LIGHT_RUN',46403683632)
        sys.path.insert(0, str(mobile/'native/android/python'))
        import iwxa_document_source as doc
        require(Path(doc.__file__).resolve()==(mobile/'native/android/python/iwxa_document_source.py').resolve(), 'PARSER_PIN')
        fixtures = resolved.expanded_cases(doc, cases(doc))
        status('EXACT_PRODUCT_PARSER', 'PASS')
        status('INPUT_KIND', 'CONTROLLED_SYNTHETIC_TEXT')
        status('PRODUCT_ACCEPTANCE', 'NOT_RUN')
        status('MA07_HOST_INTEGRATION','NOT_RUN_REFERENCE_46403683632_PASS')
        llama = root/'llama'
        checkout(llama, 'https://github.com/ggml-org/llama.cpp.git', LLAMA_PIN, None, env)
        build = root/'build'
        command('PUBLIC_CONFIGURE', ['cmake','-S',str(HERE),'-B',str(build),'-DCMAKE_BUILD_TYPE=Release','-DLLAMA_SOURCE='+str(llama)], root, env, 180)
        command('PUBLIC_BUILD', ['cmake','--build',str(build),'--target','iwxa-contract-probe','--parallel','4'], root, env, 1500)
        binary=build/'bin/iwxa-contract-probe'
        require(binary.is_file(), 'PROBE_BINARY')
        model=root/'model.gguf'
        command('PUBLIC_MODEL_DOWNLOAD', balanced.download_args(model), root, env, 620)
        require(qwen.verify_file(model, balanced.PUBLIC['bytes'], balanced.PUBLIC['sha256']), 'PUBLIC_MODEL_DIGEST')
        status('PUBLIC_MODEL_DIGEST','PASS')
        counters=Counter()
        failures=0
        for case, mode, seed in resolved.matrix():
            source_doc, system, prompt, color=fixtures[case]
            if mode=='EXPERIMENTAL_REPLY_TEXT': system,prompt=resolved.reply_text_experiment(system,prompt)
            label=f'{case}:{mode}:{seed}'
            with tempfile.TemporaryDirectory(dir=root, prefix='case-') as td:
                folder=Path(td)
                sysfile=folder/'system.txt'; promptfile=folder/'prompt.txt'; outfile=folder/'answer.txt'
                sysfile.write_bytes(system.encode('utf-8')); promptfile.write_bytes(prompt.encode('utf-8'))
                grammar='-'
                try:
                    started=time.monotonic()
                    receipt=command('INFERENCE', [str(binary),str(model),str(sysfile),str(promptfile),str(outfile),str(seed),grammar], folder, env, 180, announce=False)
                    end=re.findall(rb'(?m)^IWXA_PROBE=(EOG|LIMIT):([0-9]{1,3})\r?$', receipt)
                    require(len(end)==1 and 1<=int(end[0][1])<=512, 'INFERENCE_RECEIPT')
                    finish=end[0][0].decode(); sampled=int(end[0][1])
                    require(finish!='LIMIT' or sampled==512, 'INFERENCE_RECEIPT')
                    require(outfile.is_file() and outfile.stat().st_size<=80000, 'INFERENCE_OUTPUT_BOUND')
                    raw=outfile.read_bytes().decode('utf-8','strict')
                    elapsed_ms=round((time.monotonic()-started)*1000)
                    status('CASE_HOST_ELAPSED_MS',f'{label}:{elapsed_ms}')
                except (StageFailure, UnicodeError, OSError):
                    failures+=1; counters[case,mode,'INFRA_OR_ENCODING']+=1
                    status('CASE',label+':INFRA_OR_ENCODING'); continue
                if mode=='RESOLVED_TEXT':
                    contract,body=resolved.photo_contract(doc,source_doc,raw,finish)
                    fact=resolved.photo_screen(case,body,color)
                    baseline=m.color_screen(body,color)
                else:
                    ok=finish=='EOG' and m.visible_body(raw) and doc.valid_reply_artifact(raw)
                    contract,body=('TEXT_OK',raw) if ok else ('TEXT_INVALID',None)
                    fact=reply_screen(body,case=='REPLY_KNOWN')
                    baseline=fact
                language=resolved.russian(body)
                screen=contract in ('OK','TEXT_OK') and fact and language
                for key in ('DONE',contract,finish,'BASELINE_PASS' if baseline else 'BASELINE_FAIL',
                            'LEXICAL_PASS' if fact else 'LEXICAL_FAIL','LANGUAGE_PASS' if language else 'LANGUAGE_FAIL',
                            'SCREEN_PASS' if screen else 'SCREEN_FAIL'):
                    counters[case,mode,key]+=1
                # Lexical witnesses are not independent semantic review.
                status('CASE',f'{label}:{finish}:{sampled}:{contract}:BASELINE_{"PASS" if baseline else "FAIL"}:LEXICAL_{"PASS" if fact else "FAIL"}:LANGUAGE_{"PASS" if language else "FAIL"}:SCREEN_{"PASS" if screen else "FAIL"}')
        for (case,mode,key),count in sorted(counters.items()):
            status('COUNT',f'{case}:{mode}:{key}:{count}')
        status('EXPECTED_CASES',len(resolved.matrix()))
        photo_pass=sum(counters[case,'RESOLVED_TEXT','SCREEN_PASS'] for case in resolved.PHOTO)
        reply_pass=sum(counters[case,'EXPERIMENTAL_REPLY_TEXT','SCREEN_PASS'] for case in resolved.REPLY)
        status('MA07_SCREEN_PASS',photo_pass)
        status('MA06_EXPERIMENT_SCREEN_PASS',reply_pass)
        status('MA07_SCREEN_COMPLETE','PASS' if photo_pass==48 else 'FAIL')
        status('MA06_EXPERIMENT_SCREEN_COMPLETE','PASS' if reply_pass==12 else 'FAIL')
        status('INFRA_OR_ENCODING_FAILURES',failures)
        status('DIAGNOSTIC_COMPLETE','PASS' if failures==0 else 'FAIL')
        return int(failures!=0)


if __name__=='__main__':
    try:
        sys.exit(main())
    except StageFailure as exc:
        # StageFailure receives only constant codes in this file.
        status('DIAGNOSTIC_BLOCKED', str(exc))
        sys.exit(1)
    except Exception:
        status('DIAGNOSTIC_BLOCKED','UNCLASSIFIED')
        sys.exit(1)
