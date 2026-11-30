"""Pinned public balanced text model for host-only comparative diagnosis."""

PUBLIC = {
    'key': 'balanced',
    'repository': 'Qwen/Qwen2.5-1.5B-Instruct-GGUF',
    'revision': 'dd26da440ef0330c47919d1ecae0966d24022222',
    'file': 'qwen2.5-1.5b-instruct-q4_k_m.gguf',
    'bytes': 1117320736,
    'sha256': '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e',
    'license': 'Apache-2.0',
    'ramGiB': 6,
}
MODEL_ID = '10000000-0000-4000-8000-000000000002_' + PUBLIC['file']


def profile(catalog):
    if type(catalog) is not dict or type(catalog.get('schema')) is not int or catalog['schema'] != 1 or type(catalog.get('profiles')) is not list:
        raise ValueError('BALANCED_CATALOG')
    rows = [p for p in catalog['profiles'] if type(p) is dict and p.get('key') == PUBLIC['key']]
    if len(rows) != 1:
        raise ValueError('BALANCED_CATALOG')
    row = rows[0]
    if any(type(row.get(k)) is not type(v) or row[k] != v for k, v in PUBLIC.items()) or 'projector' in row:
        raise ValueError('BALANCED_PROFILE')
    if row.get('id') != MODEL_ID:
        raise ValueError('BALANCED_ID')
    return MODEL_ID


def download_args(path):
    url = 'https://huggingface.co/{repository}/resolve/{revision}/{file}'.format(**PUBLIC)
    return ['curl', '--disable', '--fail', '--silent', '--show-error', '--location',
            '--proto', '=https', '--proto-redir', '=https', '--connect-timeout', '30',
            '--max-time', '600', '--max-filesize', str(PUBLIC['bytes']),
            '--output', str(path), url]
