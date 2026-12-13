"""Measure real owner call boundaries, not substitute their results.

Only fixed labels and aggregate counters leave this disposable run.
The unchanged original short-route pytest case supplies the synthetic data.
Wall and per-thread CPU timings include instrumentation overhead and do not
qualify performance. Inclusive counters overlap; exclusive counters subtract
only the nested *instrumented* boundaries, not arbitrary internal work.
"""
import collections
from contextvars import ContextVar
from functools import wraps
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

def main():
    root=Path(sys.argv[1]).resolve(strict=True)
    output=Path(sys.argv[2]).resolve()
    if Path.cwd().resolve()!=root or output.exists() or output.is_relative_to(root):
        return 2
    labels=json.loads(sys.argv[3])
    sys.path.insert(0,str(root))
    import pytest
    from runtime import personal_agent as core
    from runtime import daily_driver_engine as engine
    from runtime import t4_quantities_tool as quantity
    from runtime import t4_synthesis_bridge as bridge
    from runtime import durable_automation as automation
    owners={
        "core.validate":(core,"validate"),
        "core.require_ref":(core,"require_ref"),
        "core._read_schema_record":(core,"_read_schema_record"),
        "core._verify_state_chain":(core,"_verify_state_chain"),
        "core.verify_bundle_dir":(core,"verify_bundle_dir"),
        "core.causal_digest":(core,"causal_digest"),
        "core.safe_source":(core,"safe_source"),
        "core.sha_file":(core,"sha_file"),
        "core._audit_preflight":(core,"_audit_preflight"),
        "core.TaskStateSchemaMemo.read":(core.TaskStateSchemaMemo,"read"),
        "core._BoundedRecordSchemaChecks.read":(core._BoundedRecordSchemaChecks,"read"),
        "core._BoundedRecordSchemaChecks.check_causal":(core._BoundedRecordSchemaChecks,"check_causal"),
        "core._PackedAuditObservation.restore":(core._PackedAuditObservation,"restore"),
        "core.AuditPreflightMemo._pack":(core.AuditPreflightMemo,"_pack"),
        "host.task_detail":(engine.DailyDriverEngine,"task_detail"),
        "bridge._chain":(bridge,"_chain"),
        "bridge.prepare_for_result":(bridge,"prepare_for_result"),
        "quantity._invoke_packet":(quantity,"_invoke_packet"),
        "quantity._readback_key":(quantity,"_readback_key"),
    }
    if set(labels)!=set(owners)|{"quantity.node_launch"} or len(labels)!=len(set(labels)):
        return 2
    # count, exceptions, inclusive wall ns, inclusive CPU ns,
    # exclusive wall ns, exclusive CPU ns (among instrumented boundaries).
    counts={name:[0]*6 for name in labels}
    cache_decisions=[0,0,0] # bypass, exact-key hit, exact-key miss
    lock=threading.RLock()
    stack=threading.local()
    packet_depth=ContextVar("diagnostic_packet_depth",default=0)
    originals=[]
    readback=ContextVar("diagnostic_task_readback",default=False)
    list_scope=ContextVar("diagnostic_automation_list_scope",default=None)
    # target list entries, successful verified jobs, rejected verification,
    # schema calls, schema failures. The same observer wraps both variants.
    target_counts={scope:[0]*5 for scope in ("memo","no_memo")}
    def add_wrapper(owner,attr,factory):
        original=getattr(owner,attr)
        originals.append((owner,attr,original))
        setattr(owner,attr,factory(original))
    def host_wrapper(original):
        @wraps(original)
        def call(*args,**kwargs):
            token=readback.set(True)
            try:return original(*args,**kwargs)
            finally:readback.reset(token)
        return call
    def list_wrapper(original):
        @wraps(original)
        def call(*args,**kwargs):
            if not readback.get() or list_scope.get() is not None:
                return original(*args,**kwargs)
            scope="memo" if core._READBACK_RECORD_SCHEMA_CHECKS.get() is not None else "no_memo"
            token=list_scope.set(scope)
            with lock:target_counts[scope][0]+=1
            try:return original(*args,**kwargs)
            finally:list_scope.reset(token)
        return call
    def verified_wrapper(original):
        @wraps(original)
        def call(*args,**kwargs):
            scope=list_scope.get()
            if scope is None:return original(*args,**kwargs)
            failed=True
            try:
                result=original(*args,**kwargs)
                failed=False
                return result
            finally:
                with lock:target_counts[scope][2 if failed else 1]+=1
        return call
    add_wrapper(engine.DailyDriverEngine,"_task_readback",host_wrapper)
    owner=automation.DurableAutomation
    add_wrapper(owner,"list",list_wrapper)
    if hasattr(owner,"list_for_task_readback"):
        add_wrapper(owner,"list_for_task_readback",list_wrapper)
    add_wrapper(owner,"_verify_digest" if hasattr(owner,"_verify_digest") else "_verify",verified_wrapper)
    def wrap(name,original):
        @wraps(original)
        def call(*args,**kwargs):
            parent=getattr(stack,"frame",None)
            frame=[0,0]
            stack.frame=frame
            token=None
            if name=="quantity._invoke_packet":
                token=packet_depth.set(packet_depth.get()+1)
            before_wall=time.perf_counter_ns()
            before_cpu=time.thread_time_ns()
            failed=False
            try:
                result=original(*args,**kwargs)
                if name=="quantity._readback_key":
                    decision=0 if result is None else (1 if result in quantity._READBACK_CACHE.get()["entries"] else 2)
                    with lock:
                        cache_decisions[decision]+=1
                return result
            except BaseException:
                failed=True
                raise
            finally:
                wall=time.perf_counter_ns()-before_wall
                cpu=time.thread_time_ns()-before_cpu
                if token is not None:
                    packet_depth.reset(token)
                stack.frame=parent
                if parent is not None:
                    parent[0]+=wall
                    parent[1]+=cpu
                with lock:
                    scope=list_scope.get()
                    if name=="core.validate" and scope is not None and args and args[0]=="automation-job.schema.json":
                        target_counts[scope][3]+=1
                        target_counts[scope][4]+=int(failed)
                    values=counts[name]
                    for i,v in enumerate((1,int(failed),wall,cpu,max(0,wall-frame[0]),max(0,cpu-frame[1]))):
                        values[i]+=v
        return call
    for name,(owner,attr) in owners.items():
        original=getattr(owner,attr)
        originals.append((owner,attr,original))
        setattr(owner,attr,wrap(name,original))
    original_run=subprocess.run
    measured_run=wrap("quantity.node_launch",original_run)
    @wraps(original_run)
    def node_run(*args,**kwargs):
        # Select only the original invocation inside the instrumented packet
        # boundary. No command, path, input or child output is recorded.
        command=args[0] if args else kwargs.get("args")
        if (packet_depth.get()>0 and isinstance(command,(list,tuple))
                and len(command)==3 and str(command[1])=="--max-old-space-size=128"
                and Path(command[2]).name=="t4_quantity_entry.mjs"):
            return measured_run(*args,**kwargs)
        return original_run(*args,**kwargs)
    subprocess.run=node_run
    rc=2
    try:
        rc=int(pytest.main(sys.argv[4:]))
    finally:
        subprocess.run=original_run
        for owner,attr,original in reversed(originals):
            setattr(owner,attr,original)
        with lock:
            record={"schema":"IWXA_T4_AUTOMATION_READBACK_PAIR_V1","pytest_exit":rc,
                    "boundaries":counts,"cache_decisions":cache_decisions,"automation_task_list":target_counts}
            with output.open("x",encoding="utf-8") as stream:
                json.dump(record,stream,sort_keys=True,separators=(",",":"))
    return rc

if __name__=="__main__":
    sys.exit(main())
