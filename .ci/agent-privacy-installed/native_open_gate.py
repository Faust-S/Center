"""Bounded first-open failure evidence. It never decides GUI acceptance."""
import json
from pathlib import Path

SCHEMA = 'IWXA_WEBVIEW_OPEN_FAILURE/1'
FIELDS = {'schema', 'stage', 'layer', 'hresult', 'profile_utf16_chars', 'remaining_children'}
LAYERS = frozenset(('webview2_hresult', 'webview2_other', 'wry_io', 'wry_other',
                    'runtime_create_other', 'runtime_not_installed', 'runtime_dispatch',
                    'runtime_other', 'tauri_duplicate_label', 'tauri_other'))
OPEN_DETAILS = {'OPEN_NATIVE_PROXY_CREATE': 'create', 'OPEN_NATIVE_CREATE_UNCONFIRMED': 'create',
                'OPEN_NATIVE_PROXY_HIDE': 'hide', 'OPEN_NATIVE_HIDE_UNCONFIRMED': 'hide'}
MAX_BYTES = 1024


def read_native_open_failure(path, stage, detail):
    if stage != 'OPEN' or detail not in OPEN_DETAILS:
        return {'observed': 'NOT_APPLICABLE'}
    try:
        path = Path(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return {'observed': 'NOT_CONFIRMED'}
        with path.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return {'observed': 'NOT_CONFIRMED'}
        # Reject duplicate keys rather than silently adopting the last one.
        def unique(pairs):
            row = {}
            for key, value in pairs:
                if key in row:
                    raise ValueError('duplicate')
                row[key] = value
            return row
        row = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    except (OSError, UnicodeError, ValueError):
        return {'observed': 'NOT_CONFIRMED'}
    if (type(row) is not dict or set(row) != FIELDS or row['schema'] != SCHEMA
            or row['stage'] != OPEN_DETAILS[detail] or type(row['layer']) is not str
            or row['layer'] not in LAYERS or type(row['profile_utf16_chars']) is not int
            or not 1 <= row['profile_utf16_chars'] <= 32767
            or type(row['remaining_children']) is not int or not 0 <= row['remaining_children'] <= 12):
        return {'observed': 'NOT_CONFIRMED'}
    code = row['hresult']
    if row['layer'] == 'webview2_hresult':
        if type(code) is not int or not 0 <= code <= 0xffffffff:
            return {'observed': 'NOT_CONFIRMED'}
        formatted = f'0x{code:08X}'
    else:
        if code is not None:
            return {'observed': 'NOT_CONFIRMED'}
        formatted = 'NOT_AVAILABLE'
    return {'observed': 'CONFIRMED', 'stage': row['stage'], 'layer': row['layer'],
            'hresult': formatted, 'profile_utf16_chars': row['profile_utf16_chars'],
            'remaining_children': row['remaining_children']}
