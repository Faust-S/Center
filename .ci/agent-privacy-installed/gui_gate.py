"""Public validation of bounded installed GUI evidence; no private output."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
def make_cert(root):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'service.example.test')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5))
            .not_valid_after(now+timedelta(hours=4)).add_extension(x509.SubjectAlternativeName([x509.DNSName('service.example.test')]), False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), True).sign(key, hashes.SHA256()))
    pem, private, der = root/'fixture.pem', root/'fixture-key.pem', root/'fixture.cer'
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    der.write_bytes(cert.public_bytes(serialization.Encoding.DER))
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return pem, private, der, cert.fingerprint(hashes.SHA1()).hex().upper()

PREP_FAILURES = ('ENVIRONMENT', 'DESKTOP_SESSION', 'FIREWALL_PROFILES', 'CERTIFICATE_ABSENT',
                 'RUNTIME_DISCOVERY', 'RUNTIME_PROCESSES', 'FIREWALL_ADMIN', 'FIREWALL_POLICY',
                 'FIREWALL_CREATE_IPV4', 'FIREWALL_CREATE_IPV6', 'FIREWALL_ACTIVE_IPV4', 'FIREWALL_ACTIVE_IPV6',
                 *(f'FIREWALL_{phase}_{family}' for phase in (
                     'APPLICATION_QUERY', 'APPLICATION_PATH', 'ADDRESS_QUERY', 'ADDRESS_SERIALIZE')
                   for family in ('IPV4', 'IPV6')),
                 *(f'FIREWALL_{side}_{phase}_{family}' for side in ('LOCAL', 'REMOTE')
                   for phase in ('SERIALIZE', 'VERIFY', 'FORMAT', 'COVERAGE', 'INPUT')
                   for family in ('IPV4', 'IPV6')),
                 'CERTIFICATE_LOAD', 'CERTIFICATE_STORE_OPEN', 'CERTIFICATE_STORE_ABSENT',
                 'CERTIFICATE_STORE_ADD', 'CERTIFICATE_STORE_READBACK',
                 'CERTIFICATE_USER_READBACK', 'RUNNER', 'RECEIPT', 'CLEANUP')


PHASES=('configure','open','tabs','close','reopen')
STAGES=('ADMISSION','PROFILE','START','CORE_READY','MODE','CONFIGURE','OPEN',
        'TABS','CLOSE','REOPEN','EVIDENCE','APP_CLOSE','CORE_STOP','CLEANUP')
DETAILS=('PROXY_PROFILE','PROXY_PROFILE_SAVED','PROXY_SCHEME','PROXY_CREDENTIALS','PROXY_CREDENTIALS_SAVED',
         'PROXY_ROUTE','PROXY_FIRST_PAGE','PROXY_SECOND_TAB','PROXY_FIRST_TAB',
         'PROXY_CLOSE','PROXY_REOPEN','PREVIEW','FRESH_BROWSER','OPEN_CONTROL',
         'OPEN_NATIVE','NAVIGATION','PAGE_MARKER','PAGE_ADDRESS','ADDRESS_CONTROL',
         'ADDRESS_FOCUS','ADDRESS_INPUT','ADDRESS_READBACK','ADDRESS_GO','T3_SWITCH','T3_READBACK',
         'NOT_OBSERVED','UNKNOWN','OK','ADMISSION_ENVIRONMENT','ADMISSION_WEBVIEW_OVERRIDE',
         'ADMISSION_SANDBOX','ADMISSION_SETUP_REGISTRATION','ADMISSION_INSTALL_RECEIPT',
         'ADMISSION_RUNTIME','ADMISSION_COLD_PROFILE',
         'OPEN_NATIVE_PROXY_PEER','OPEN_NATIVE_PROXY_POLICY','OPEN_NATIVE_PROXY_PROFILE','OPEN_NATIVE_PROXY_BUNDLE','OPEN_NATIVE_PROXY_ENDPOINT','OPEN_NATIVE_PROXY_MCP','OPEN_NATIVE_PROXY_CORE','OPEN_NATIVE_PROXY_PREPARE','OPEN_NATIVE_PROXY_AUTH','OPEN_NATIVE_PROXY_BIND','OPEN_NATIVE_PROXY_BOOTSTRAP','OPEN_NATIVE_PROXY_CREATE','OPEN_NATIVE_PROXY_HIDE','OPEN_NATIVE_CREATE_UNCONFIRMED','OPEN_NATIVE_HIDE_UNCONFIRMED','OPEN_NATIVE_PROFILE','OPEN_NATIVE_ROUTE','OPEN_NATIVE_PROXY','OPEN_NATIVE_CLOSED','OPEN_NATIVE_CREATE','OPEN_NATIVE_SHELL','OPEN_NATIVE_LAYOUT','OPEN_NATIVE_STATE','OPEN_NATIVE_UNKNOWN')

def read_small(path):
    try:
        raw=Path(path).read_bytes()
        if len(raw)>32768:return None
        return json.loads(raw.decode('utf-8-sig'))
    except (OSError,UnicodeError,ValueError):return None

def verify_flow(result, expected_scheme):
    if (type(expected_scheme) is not str or expected_scheme not in ('http','socks5')
            or type(result) is not dict or set(result)!={'schema','scheme','status','stage','detail','phases','app_closed','core_stopped'}
            or result['schema']!='IWXA_INSTALLED_PROXY_GUI/2' or result['scheme']!=expected_scheme
            or result['status']!='PASS'
            or result['stage']!='CLEANUP' or result['detail']!='OK'
            or result['app_closed'] is not True or result['core_stopped'] is not True):return False
    rows=result['phases']
    if type(rows) is not dict or set(rows)!=set(PHASES):return False
    for row in rows.values():
        if (type(row) is not dict or set(row)!={'connects','a','b','credential_seen'} or row['credential_seen'] is not False
                or not all(type(row[k]) is int and 0<=row[k]<=10000 for k in ('connects','a','b'))
                or row['connects']<row['a']+row['b']):return False
    c,o,t,x,r=(rows[k] for k in PHASES)
    return (c['a']==c['b']==0 and o['a']>=1 and o['b']==0 and t['a']>o['a'] and t['b']>=1
            and x['a']==t['a'] and x['b']==t['b'] and r['a']>x['a'] and r['b']==x['b']
            and all(rows[y]['connects']>=rows[x]['connects'] for x,y in zip(PHASES,PHASES[1:])))

def isolation_result(path):
    try:
        raw=Path(path).read_bytes()
        if len(raw)>32768:return 'UNKNOWN','NOT_CONFIRMED'
        rows=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig').splitlines()
        prep=[line.removeprefix('IWXA_PREP_RESULT=') for line in rows if line.startswith('IWXA_PREP_RESULT=')]
        cleanup=[line.removeprefix('IWXA_PREP_CLEANUP=') for line in rows if line.startswith('IWXA_PREP_CLEANUP=')]
        return (prep[0] if len(prep)==1 and prep[0] in (*PREP_FAILURES,'READY') else 'UNKNOWN',
                cleanup[0] if len(cleanup)==1 and cleanup[0] in ('PASS','FAIL') else 'NOT_CONFIRMED')
    except (OSError,UnicodeError):return 'UNKNOWN','NOT_CONFIRMED'

def diagnostic(row):
    if type(row) is not dict:return 'NOT_RUN','UNKNOWN'
    return (row.get('stage') if row.get('stage') in STAGES else 'UNKNOWN',
            row.get('detail') if row.get('detail') in DETAILS else 'UNKNOWN')

OBSERVATION_FIELDS=('expected_profile_chars','before_processes','after_processes','guest_directories','endpoint_files')
def observation(value):
    if (type(value) is not dict or set(value)!={'schema',*OBSERVATION_FIELDS}
            or value['schema']!='IWXA_WEBVIEW_OBSERVATION/1'
            or any(type(value[k]) is not int or not 0<=value[k]<=32767 for k in OBSERVATION_FIELDS)
            or value['endpoint_files']>value['guest_directories']):
        return {'observation':'NOT_CONFIRMED'}
    return {k:value[k] for k in OBSERVATION_FIELDS}
