"""Only finite creation observations may leave the disposable runner."""
import json
import re

CASES = ('long-proxy', 'short-proxy', 'long-direct', 'short-direct')
FIELDS = {'schema','case','profile_utf16_chars','stage','status','layer','hresult','remaining_children'}
STAGES = {'shell_create','shell_load','dispatch','create','hide','close','closed','tauri_run'}
LAYERS = {'none','webview2_hresult','webview2_other','wry_io','wry_other','runtime_create_other',
          'runtime_not_installed','runtime_dispatch','runtime_other','tauri_duplicate_label','tauri_other'}

def read_case(raw,case,exit_code,idle):
    if type(raw) is not bytes or len(raw)>4096 or case not in CASES or idle is not True:
        return None
    try:
        def unique(pairs):
            row={}
            for key,value in pairs:
                if key in row:raise ValueError('duplicate')
                row[key]=value
            return row
        prefix=b'IWXA_OPEN_PROBE '
        lines=[line[len(prefix):] for line in raw.splitlines() if line.startswith(prefix)]
        if len(lines)!=1:return None
        row=json.loads(lines[0].decode('utf-8'),object_pairs_hook=unique)
        if type(row) is not dict or set(row)!=FIELDS or row['schema']!='IWXA_WEBVIEW_OPEN_PROBE/1' or row['case']!=case:
            return None
        if (type(row['profile_utf16_chars']) is not int or row['profile_utf16_chars']!=(233 if case.startswith('long') else 160)
                or type(row['stage']) is not str or row['stage'] not in STAGES
                or type(row['layer']) is not str or row['layer'] not in LAYERS
                or type(row['remaining_children']) is not int or not 0<=row['remaining_children']<=1):
            return None
        code=row['hresult']
        if row['layer']=='webview2_hresult':
            if type(code) is not int or not 0<=code<=0xffffffff:return None
            code=f'0x{code:08X}'
        elif code is not None:return None
        else:code='NOT_AVAILABLE'
        passed=row['stage']=='closed'
        if passed:
            if row['status']!='PASS' or row['layer']!='none' or type(exit_code) is not int or exit_code!=0:
                return None
        elif row['status']!='FAIL' or type(exit_code) is not int or exit_code!=1:return None
        return {'status':row['status'],'stage':row['stage'],'layer':row['layer'],'hresult':code,
                'profile_utf16_chars':row['profile_utf16_chars'],'remaining_children':row['remaining_children']}
    except (ValueError,UnicodeError,TypeError,KeyError):return None

def reached_creation(rows):
    return sum(v is not None and v['stage'] in ('create','hide','close','closed') for v in rows.values())

def classify(rows):
    if set(rows)!=set(CASES) or any(v is None for v in rows.values()):return 'NOT_CONFIRMED'
    reached=reached_creation(rows)
    if reached==0:return 'SHELL_OR_DISPATCH_PREREQUISITE_FAILED'
    if reached!=len(CASES):return 'INCOMPLETE_CREATION_MATRIX'
    def passed(k):return rows[k]['status']=='PASS'
    def creation_failure(k):
        return rows[k]['stage']=='create' and rows[k]['status']=='FAIL' and rows[k]['hresult']=='0x80080005'
    if all(passed(k) for k in CASES):return 'NOT_REPRODUCED'
    if passed('short-proxy') and passed('short-direct') and creation_failure('long-proxy') and creation_failure('long-direct'):
        return 'LENGTH_ASSOCIATED_IN_PROBE'
    if passed('short-direct') and passed('long-direct') and creation_failure('short-proxy') and creation_failure('long-proxy'):
        return 'PROXY_ARGUMENT_ASSOCIATED_IN_PROBE'
    if all(creation_failure(k) for k in CASES):return 'COMMON_CREATION_FAILURE_IN_PROBE'
    return 'MIXED_OBSERVATIONS'
