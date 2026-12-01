"""Collect bounded diagnostics without relaxing the matrix receipt gate."""
from pathlib import Path
from probe_gate import read_case

STAGES = ('PROFILE_READY','SHELL_CREATED','SHELL_HTTP_SERVED','SHELL_NAVIGATION_FINISHED','SHELL_TITLE_CONFIRMED','SHELL_LOADED','GUEST_CREATE_BEGIN','GUEST_CREATED')

def bounded(path,limit):
    try:
        if path.is_symlink() or not path.is_file():return b''
        with path.open('rb') as stream:return stream.read(limit+1)
    except OSError:return b''

def observe(root,case):
    root=Path(root)
    native=bounded(root/case/'iwxa-open-probe.receipt',4096)
    stdout=bounded(root/(case+'.stdout'),4096)
    stderr=bounded(root/(case+'.stderr'),8192)
    try:
        exit_code=int(bounded(root/(case+'.exit'),20))
        if not -2147483648<=exit_code<=4294967295:exit_code=None
    except ValueError:exit_code=None
    idle=bounded(root/(case+'.idle'),8)==b'PASS'
    prefix=b'IWXA_OPEN_PROBE '
    native_row=read_case(native,case,exit_code,idle)
    stdout_row=read_case(stdout,case,exit_code,idle)
    if native_row is not None and stdout_row is not None and native_row!=stdout_row:
        native_row=None
        evidence='CONFLICT'
    elif native_row is not None:evidence='NATIVE_FILE'
    else:evidence='NOT_CONFIRMED'
    seen=stderr.splitlines()
    stages=[stage for stage in STAGES if b'IWXA_OPEN_PROBE_STAGE '+stage.encode('ascii') in seen]
    observations={
        'exit_code': exit_code if exit_code is not None else 'UNAVAILABLE',
        'idle': 'PASS' if idle else 'NOT_CONFIRMED',
        'receipt': evidence,
        'native_bytes':len(native),'stdout_bytes':len(stdout),
        'stdout_markers':sum(line.startswith(prefix) for line in stdout.splitlines()),
        'last_stage':stages[-1] if stages else 'UNOBSERVED',
        'http_served':'YES' if 'SHELL_HTTP_SERVED' in stages else 'NO',
        'title_confirmed':'YES' if 'SHELL_TITLE_CONFIRMED' in stages else 'NO',
        'navigation_finished':'YES' if 'SHELL_NAVIGATION_FINISHED' in stages else 'NO',
        'admission_failed':'YES' if b'IWXA_OPEN_PROBE_ADMISSION_FAILED' in seen else 'NO',
        'write_failed':'YES' if b'IWXA_OPEN_PROBE_WRITE_FAILED' in seen else 'NO',
    }
    return native_row,observations
