"""Public-only Qwen3 -> original Flint experiment; no Agent sources or data."""
import hashlib
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.request

import qualify_flint as flint

CASES = [
    {
        'id': 'finance',
        'source': 'From the weekly sales note: North received 125 thousand rubles, South 90.5 thousand and East 170 thousand. The reported amounts are revenues, not profit. Compare revenue across departments.',
        'fields': {'department': 'string', 'revenue': 'number'},
        'expected': [{'department': 'North', 'revenue': 125}, {'department': 'South', 'revenue': 90.5}, {'department': 'East', 'revenue': 170}],
        'kind': 'Bar Chart', 'semantic': {'department': 'Category', 'revenue': 'Quantity'},
        'units': 'thousand RUB',
    },
    {
        'id': 'project_ru',
        'source': '\u0417\u0430\u043f\u0438\u0441\u043a\u0430 \u043f\u0440\u043e\u0435\u043a\u0442\u0430: \u043d\u0430 \u043f\u0435\u0440\u0432\u043e\u0439 \u043d\u0435\u0434\u0435\u043b\u0435 \u043e\u0441\u0442\u0430\u043b\u043e\u0441\u044c 128 \u0447\u0430\u0441\u043e\u0432 \u0440\u0430\u0431\u043e\u0442, \u043d\u0430 2-\u0439 \u2014 96, \u043d\u0430 3-\u0439 \u2014 71, \u043d\u0430 4-\u0439 \u2014 20. \u041f\u043e\u043a\u0430\u0436\u0438 \u0434\u0438\u043d\u0430\u043c\u0438\u043a\u0443 \u043e\u0441\u0442\u0430\u0442\u043a\u0430 \u0440\u0430\u0431\u043e\u0442.',
        'fields': {'week': 'integer', 'hours': 'number'},
        'expected': [{'week': 1, 'hours': 128}, {'week': 2, 'hours': 96}, {'week': 3, 'hours': 71}, {'week': 4, 'hours': 20}],
        'kind': 'Line Chart', 'semantic': {'week': 'Quantity', 'hours': 'Quantity'},
        'units': 'hours',
    },
    {
        'id': 'science',
        'source': 'Lab notebook: the instrument read 0.12 A at 1 V, 0.25 A at 2 V, 0.39 A at 3 V and 0.53 A at 4 V. Explore the relationship between voltage and measured current, showing individual measured pairs.',
        'fields': {'voltage': 'number', 'current': 'number'},
        'expected': [{'voltage': 1, 'current': .12}, {'voltage': 2, 'current': .25}, {'voltage': 3, 'current': .39}, {'voltage': 4, 'current': .53}],
        'kind': 'Scatter Plot', 'semantic': {'voltage': 'Quantity', 'current': 'Quantity'},
        'units': 'V and A',
    },
]
KINDS = ['Bar Chart', 'Line Chart', 'Scatter Plot']


def obj(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties), 'additionalProperties': False}


def schema_rows(fields):
    return obj({'rows': {'type': 'array', 'items': obj({k: {'type': t} for k, t in fields.items()}), 'minItems': 1, 'maxItems': 12}})


def schema_chart(fields):
    axis = obj({'field': {'type': 'string', 'enum': list(fields)}})
    return obj({'chart_spec': obj({'chartType': {'type': 'string', 'enum': KINDS},
        'title': {'type': 'string'}, 'subtitle': {'type': 'string'},
        'encodings': obj({'x': axis, 'y': axis})}),
        'semantic_types': obj({k: {'type': 'string', 'enum': ['Category', 'Quantity']} for k in fields})})


def same_rows(rows, case):
    fields = case['fields']
    if not isinstance(rows, list) or len(rows) != len(case['expected']):
        return False
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(fields):
            return False
        for k, kind in fields.items():
            v = row[k]
            if kind == 'string' and type(v) is not str:
                return False
            if kind == 'integer' and type(v) is not int:
                return False
            if kind == 'number' and (type(v) not in (int, float) or not math.isfinite(v)):
                return False
    first = next(iter(fields))
    return sorted(rows, key=lambda r: r[first]) == sorted(case['expected'], key=lambda r: r[first])


def correct_chart(authored, case):
    spec = authored['chart_spec']
    fields = list(case['fields'])
    return (spec['chartType'] == case['kind']
            and spec['encodings'] == {'x': {'field': fields[0]}, 'y': {'field': fields[1]}}
            and authored['semantic_types'] == case['semantic']
            and bool(spec['title'].strip()) and bool(spec['subtitle'].strip()))


def request_json(url, value=None, timeout=120):
    data = None if value is None else json.dumps(value, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def generation(endpoint, messages, schema, evidence):
    start = time.monotonic()
    reply = request_json(endpoint + '/v1/chat/completions', {
        'model': 'qwen3-0.6b', 'messages': messages, 'temperature': 0, 'seed': 42,
        'max_tokens': 600, 'chat_template_kwargs': {'enable_thinking': False},
        'response_format': {'type': 'json_object', 'schema': schema},
    })
    choice = reply['choices'][0]
    evidence.update({'seconds': round(time.monotonic()-start, 3), 'finish_reason': choice['finish_reason'],
                     'usage': reply.get('usage'), 'raw': choice['message'].get('content')})
    if choice['finish_reason'] == 'length':
        raise ValueError('MODEL_OUTPUT_TRUNCATED')
    return json.loads(evidence['raw'])


def model_cases(call, out):
    # The original skill supplies chart-selection instructions. The model
    # receives the table schema and task intent, not the expected answers.
    skill = call('get_flint_skill', {'skill': 'chart', 'section': 'Choose the chart type'})['content'][0]['text']
    flint.require('Choose the chart type' in skill, 'ORIGINAL_SKILL_SECTION')
    (out/'original-selection-skill.md').write_text(skill, encoding='utf-8')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    endpoint = f'http://127.0.0.1:{port}'
    cases = {}
    results = {}
    with (out/'llama-server.log').open('wb') as log:
        proc = subprocess.Popen([os.environ['IWXA_LLAMA_SERVER'], '-m', os.environ['IWXA_QWEN_MODEL'],
            '--host', '127.0.0.1', '--port', str(port), '--alias', 'qwen3-0.6b',
            '-c', '4096', '-t', '4', '-ngl', '0', '--parallel', '1'], stdout=log, stderr=log)
        try:
            deadline = time.monotonic()+120
            while True:
                flint.require(proc.poll() is None, 'LLAMA_SERVER_EXIT')
                try:
                    if request_json(endpoint+'/health', timeout=2).get('status') == 'ok':
                        break
                except OSError:
                    pass
                flint.require(time.monotonic() < deadline, 'LLAMA_START_TIMEOUT')
                time.sleep(.5)
            for case in CASES:
                name = case['id']
                evidence = {'source': case['source'], 'source_sha256': hashlib.sha256(case['source'].encode()).hexdigest(),
                            'extract': {}, 'author': {}, 'status': 'STARTED'}
                results[name] = evidence
                try:
                    extracted = generation(endpoint, [
                        {'role':'system','content':'Extract only the actual measured or reported values from the supplied text. Do not infer, round, calculate, or invent a row. Return rows using the requested columns. Keep numeric values and units as given.'},
                        {'role':'user','content':case['source']+'\nColumns: '+json.dumps(case['fields'])+'\nUnits: '+case['units']},
                    ], schema_rows(case['fields']), evidence['extract'])
                    rows = extracted['rows']
                    evidence['extracted_rows'] = rows
                    evidence['data_exact'] = same_rows(rows, case)
                    if not evidence['data_exact']:
                        evidence['status'] = 'EXTRACTION_MISMATCH'
                        continue
                    authored = generation(endpoint, [
                        {'role':'system','content':'Choose a useful Flint visualization for the task and its prepared columns. Use one of Bar Chart, Line Chart or Scatter Plot. The data rows are already prepared and will be supplied by the host. Write only the chart_spec and semantic_types. Use a nonempty title and subtitle with units. Category = labels; Quantity = numeric measurements or ordered numeric time. Use actual field names. Original Flint guidance:\n'+skill},
                        {'role':'user','content':case['source']+'\nPrepared column names and types: '+json.dumps(case['fields'])+'\nUnits: '+case['units']},
                    ], schema_chart(case['fields']), evidence['author'])
                    evidence['authored'] = authored
                    evidence['chart_expected'] = correct_chart(authored, case)
                    if not evidence['chart_expected']:
                        evidence['status'] = 'PRESENTATION_MISMATCH'
                        continue
                    # Preserve actual generated rows. No replacement with expected
                    # test values, chart types or field mappings.
                    cases[name] = {'backend':'vegalite', 'data':{'values':rows}, **authored}
                    evidence['status'] = 'MODEL_PASS'
                except Exception as exc:
                    evidence['status'] = 'MODEL_ERROR'
                    evidence['error'] = type(exc).__name__ + ': ' + str(exc)[:500]
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            (out/'model-evidence.json').write_bytes(flint.canonical(results))
            print('QWEN_MODEL_EVIDENCE='+json.dumps({k:{'status':v['status'], 'data_exact':v.get('data_exact'), 'chart_expected':v.get('chart_expected'), 'extract_seconds':v['extract'].get('seconds'), 'author_seconds':v['author'].get('seconds')} for k,v in results.items()}, ensure_ascii=True), flush=True)
    return cases


if __name__ == '__main__':
    flint.main(case_provider=model_cases)
    import sys
    out = Path(sys.argv[2])
    receipt = json.loads((out/'receipt.json').read_text(encoding='utf-8'))
    if set(receipt['cases']) != {case['id'] for case in CASES}:
        raise SystemExit('PARTIAL_QWEN_FLINT_ROUTE')
