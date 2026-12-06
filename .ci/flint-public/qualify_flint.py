"""Execute the original public npm Flint server; synthetic data only."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

VERSION = '1.1.1'
PROTOCOL = '2025-11-25'
TOOLS = {'compile_chart', 'get_flint_skill', 'list_chart_types', 'list_interaction_presets', 'list_themes', 'render_chart', 'show', 'validate_board', 'validate_chart'}


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_content(result):
    return json.loads(result['content'][0]['text'])


def has_rows(value, rows):
    if isinstance(value, dict):
        return any(has_rows(v, rows) for v in value.values())
    if isinstance(value, list):
        return all(any(isinstance(v, dict) and all(k in v and v[k] == x for k, x in row.items()) for v in value) for row in rows) or any(has_rows(v, rows) for v in value)
    return False


def chart(kind, title, subtitle, x, y, rows, xtype):
    return {'backend': 'vegalite', 'data': {'values': rows},
            'semantic_types': {x: xtype, y: 'Quantity'},
            'chart_spec': {'chartType': kind, 'title': title, 'subtitle': subtitle,
                           'encodings': {'x': {'field': x}, 'y': {'field': y}},
                           'baseSize': {'width': 480, 'height': 320}}}


CASES = {
    'finance': chart('Bar Chart', '\u0412\u044b\u0440\u0443\u0447\u043a\u0430 \u043f\u043e \u043e\u0442\u0434\u0435\u043b\u0430\u043c', '\u0442\u044b\u0441. \u0440\u0443\u0431.', 'department', 'revenue',
                     [{'department': n, 'revenue': v} for n, v in [('A', 125), ('B', 90), ('C', 170)]], 'Category'),
    'project': chart('Line Chart', 'Remaining work', 'Hours by week', 'week', 'hours',
                     [{'week': n, 'hours': v} for n, v in [(1, 128), (2, 96), (3, 71), (4, 20)]], 'Quantity'),
    'science': chart('Scatter Plot', 'Measured response', 'Voltage and current', 'voltage', 'current',
                     [{'voltage': n, 'current': v} for n, v in [(1.0, .12), (2.0, .25), (3.0, .39), (4.0, .53)]], 'Quantity'),
}


def main(case_provider=None):
    root, out = map(Path, sys.argv[1:3])
    root, out = root.resolve(), out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    lock = json.loads((root/'package-lock.json').read_text(encoding='utf-8-sig'))
    package = lock['packages']['node_modules/flint-chart-mcp']
    require(package['version'] == VERSION and package['integrity'].startswith('sha512-'), 'PACKAGE_IDENTITY')
    (out/'package-lock.json').write_bytes((root/'package-lock.json').read_bytes())
    receipt = {'package': package, 'protocol': PROTOCOL, 'cases': {}, 'status': 'STARTED',
               'dependencies': len(lock['packages']) - 1,
               'installed_bytes': sum(p.stat().st_size for p in (root/'node_modules').rglob('*') if p.is_file())}
    with (out/'stderr.log').open('wb') as stderr:
        proc = subprocess.Popen(['node', str(root/'node_modules/flint-chart-mcp/dist/cli.js'), '--transport', 'stdio', '--disable-file-reference', '--backends', 'vegalite'],
                                cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr)
        seq = 0

        def send(method, params, notification=False):
            nonlocal seq
            seq += 1
            msg = {'jsonrpc': '2.0', 'method': method, 'params': params}
            if not notification:
                msg['id'] = seq
            proc.stdin.write(canonical(msg) + b'\n')
            proc.stdin.flush()
            if notification:
                return None
            while True:
                raw = proc.stdout.readline()
                require(raw, 'SERVER_EOF')
                require(len(raw) <= 8_000_000, 'RESPONSE_SIZE')
                reply = json.loads(raw)
                if 'id' not in reply and reply.get('method', '').startswith('notifications/'):
                    continue
                require(reply.get('id') == seq and 'result' in reply, 'RPC:' + str(reply)[:1000])
                return reply['result']

        def call(name, arguments, *, error=False):
            result = send('tools/call', {'name': name, 'arguments': arguments})
            require(bool(result.get('isError', False)) == error, name + ':' + str(result)[:1000])
            return result

        try:
            start = time.monotonic()
            info = send('initialize', {'protocolVersion': PROTOCOL, 'capabilities': {},
                                      'clientInfo': {'name': 'public-flint-qualification', 'version': '1'}})
            require(info['protocolVersion'] == PROTOCOL and info['serverInfo'].get('name') == 'flint-chart-mcp' and info['serverInfo'].get('version') == VERSION, 'NEGOTIATION')
            send('notifications/initialized', {}, True)
            tools, cursor = [], None
            while True:
                page = send('tools/list', {'cursor': cursor} if cursor else {})
                tools.extend(page['tools'])
                cursor = page.get('nextCursor')
                require(len(tools) <= 100, 'CATALOG_LIMIT')
                if not cursor:
                    break
            require({t['name'] for t in tools} == TOOLS and len(tools) == len(TOOLS), 'CATALOG')
            (out/'catalog.json').write_bytes(canonical(tools))
            receipt['catalog_sha256'] = digest(canonical(tools))
            receipt['catalog_count'] = len(tools)
            receipt['startup_seconds'] = round(time.monotonic()-start, 3)
            skill = call('get_flint_skill', {'skill': 'chart'})['content'][0]['text']
            require(len(skill) > 1000, 'SKILL')
            (out/'original-chart-skill.md').write_text(skill, encoding='utf-8')
            call('list_chart_types', {'backend': 'vegalite'})
            cases = CASES if case_provider is None else case_provider(call, out)
            require(bool(cases), 'NO_ACCEPTED_MODEL_CASES')
            for name, spec in cases.items():
                start = time.monotonic()
                validation = json_content(call('validate_chart', spec))
                require(validation.get('valid') is True, name + ':INVALID:' + str(validation)[:1000])
                compiled = json_content(call('compile_chart', spec))
                require(has_rows(compiled['spec'], spec['data']['values']), name + ':DATA_CHANGED')
                png = call('render_chart', {**spec, 'format': 'png'})['content'][0]
                require(png['type'] == 'image' and png['mimeType'] == 'image/png', name + ':PNG_TYPE')
                raw = base64.b64decode(png['data'], validate=True)
                require(raw[:8] == b'\x89PNG\r\n\x1a\n' and raw[12:16] == b'IHDR' and len(raw) > 500, name + ':PNG')
                width, height = struct.unpack('>II', raw[16:24])
                require(100 <= width <= 2000 and 100 <= height <= 2000, name + ':PNG_SIZE')
                svg = call('render_chart', {**spec, 'format': 'svg'})['content'][0]['text']
                require(ET.fromstring(svg).tag.endswith('svg') and len(svg) > 500, name + ':SVG')
                (out/(name+'.png')).write_bytes(raw)
                (out/(name+'.svg')).write_text(svg, encoding='utf-8')
                (out/(name+'.json')).write_bytes(canonical(compiled))
                receipt['cases'][name] = {'status': 'PASS', 'seconds': round(time.monotonic()-start, 3), 'png_bytes': len(raw), 'size': [width,height], 'data_rows': len(spec['data']['values']), 'png_sha256': digest(raw)}
            bad = {**CASES['finance'], 'chart_spec': {**CASES['finance']['chart_spec'], 'encodings': {'x': {'field': 'not_present'}, 'y': {'field': 'revenue'}}}}
            require(json_content(call('validate_chart', bad)).get('valid') is False, 'MISSING_FIELD_NOT_REJECTED')
            local = {**CASES['finance'], 'data': {'url': 'not_allowed.csv'}}
            call('render_chart', local, error=True)
            receipt['invalid_field'] = receipt['file_reference_disabled'] = 'PASS'
            receipt['status'] = 'PASS'
        finally:
            (out/'receipt.json').write_bytes(canonical(receipt))
            print(json.dumps(receipt, ensure_ascii=True), flush=True)
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == '__main__':
    main()
