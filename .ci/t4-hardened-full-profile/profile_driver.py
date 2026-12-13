"""Bounded parent-Python CPU sample collector for an unchanged pytest selector.

No runtime edits, no arguments/locals/values, no external provider calls or
child-process instrumentation. Only hashes of tracked-style relative Python
source paths, function start lines and aggregate sample counts are emitted.
"""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sys
import time

def main():
    root=Path(sys.argv[1]).resolve(strict=True)
    output=Path(sys.argv[2]).resolve()
    if os.name!="posix" or Path.cwd().resolve()!=root or output.exists() or output.is_relative_to(root):
        return 2
    sys.path.insert(0,str(root))
    import pytest
    interval=0.025
    cache={}
    self_count=collections.Counter()
    all_count=collections.Counter()
    module_self=collections.Counter()
    module_all=collections.Counter()
    samples=0
    outside=0
    root_prefix=str(root)+os.sep
    allowed=re.compile(r"[A-Za-z0-9_./-]+\.py\Z")
    def coordinate(code):
        if code in cache:
            return cache[code]
        filename=code.co_filename
        value=None
        if filename.startswith(root_prefix):
            path=filename[len(root_prefix):].replace(os.sep,"/")
            if allowed.fullmatch(path) and code.co_firstlineno>0:
                value=(hashlib.sha256(path.encode()).hexdigest(),code.co_firstlineno)
        cache[code]=value
        return value
    def sample(_sig,frame):
        nonlocal samples,outside
        samples+=1
        leaf=coordinate(frame.f_code) if frame else None
        if leaf is None:
            outside+=1
        else:
            self_count[leaf]+=1
            module_self[leaf[0]]+=1
        stack=set()
        modules=set()
        while frame is not None:
            item=coordinate(frame.f_code)
            if item is not None:
                stack.add(item)
                modules.add(item[0])
            frame=frame.f_back
        all_count.update(stack)
        module_all.update(modules)
    previous=signal.signal(signal.SIGPROF,sample)
    started=time.process_time_ns()
    rc=2
    signal.setitimer(signal.ITIMER_PROF,interval,interval)
    try:
        rc=int(pytest.main(sys.argv[3:]))
    finally:
        signal.setitimer(signal.ITIMER_PROF,0)
        elapsed=(time.process_time_ns()-started)//1000000
        signal.signal(signal.SIGPROF,previous)
        # Sort by exclusive samples; include inclusive counts independently
        # because nested functions may overlap. No trace or object data.
        functions=sorted(all_count,key=lambda k:(-self_count[k],-all_count[k],k))[:80]
        modules=sorted(module_all,key=lambda k:(-module_self[k],-module_all[k],k))[:100]
        result={"schema":"IWXA_T4_PYTHON_CPU_SAMPLE_V1","interval_cpu_ms":25,
                "pytest_exit":rc,"samples":samples,"outside_source_leaf":outside,
                "python_process_cpu_ms":elapsed,
                "module_counts":[[k,module_self[k],module_all[k]] for k in modules],
                "hotspots":[[k[0],k[1],self_count[k],all_count[k]] for k in functions]}
        with output.open("x",encoding="utf-8") as stream:
            json.dump(result,stream,separators=(",",":"),sort_keys=True)
    return rc

if __name__=="__main__":
    sys.exit(main())
