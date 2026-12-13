"""Measure real owner call boundaries, not substitute their results.

Only fixed labels and aggregate counters leave this disposable run.
The unchanged original short-route pytest case supplies the synthetic data.
Wall and per-thread CPU timings include instrumentation overhead and do not
qualify performance. Inclusive counters overlap; exclusive counters subtract
only the nested *instrumented* boundaries, not arbitrary internal work.
"""
import collections
import hashlib
from contextvars import ContextVar
from functools import wraps
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

SCHEMA_LABELS = ["typed-ref.schema.json","causal-binding.schema.json","agent-task.schema.json","task-state.schema.json","skill-descriptor.schema.json","source-manifest.schema.json","context-projection.schema.json","run-bundle.schema.json","agent-result.schema.json","action-candidate.schema.json","review-decision.schema.json","accepted-operator-artifact.schema.json","context-growth-proposal.schema.json","checkpoint.schema.json","other"]
ORIGINS = ("bound_projection", "latest_projection", "snapshot_status", "compile_context", "other")
PROJECTION_LABEL = "context-projection.schema.json"

def schema_labels(core):
    names = sorted(p.name for p in core.SCHEMAS.glob("*.schema.json") if p.is_file())
    if not 14 <= len(names) <= 256 or len(set(names)) != len(names):
        raise RuntimeError("schema inventory invalid")
    return {name: hashlib.sha256(name.encode("utf-8")).hexdigest() for name in names}

# calls, outer exceptions, real validator calls, real validator exceptions,
# successful calls without a real validator, failed calls without one,
# total outer thread CPU ns, real validator thread CPU ns.
class SchemaObserver:
    def __init__(self, core):
        self.core = core
        self.rows = {name: [0]*8 for name in SCHEMA_LABELS}
        self.inventory = schema_labels(core)
        self.by_schema = {label: [0]*8 for label in self.inventory.values()}
        self.by_schema["unknown"] = [0]*8
        self.projection_paths = {f"{origin}:{scope}": [0]*8
                                 for origin in ORIGINS for scope in ("memo", "no_memo")}
        self.origin = ContextVar("diagnostic_projection_origin", default="other")
        self.origin_wrappers = []
        self.local = threading.local()
        self.lock = threading.RLock()
        self.original = core.validate
        self.validator_class = core.Draft202012Validator
        self.original_validator = self.validator_class.validate

    def install_origins(self, engine):
        owners = ((self.core, "_bound_projection_bundle", "bound_projection"),
                  (self.core, "latest_projection", "latest_projection"),
                  (engine.DailyDriverEngine, "context_snapshot_status", "snapshot_status"),
                  (self.core, "compile_context", "compile_context"))
        for owner, attr, label in owners:
            original = getattr(owner, attr)
            def make_wrapper(fn, origin):
                @wraps(fn)
                def wrapped(*args, **kwargs):
                    token = self.origin.set(origin)
                    try:
                        return fn(*args, **kwargs)
                    finally:
                        self.origin.reset(token)
                return wrapped
            setattr(owner, attr, make_wrapper(original, label))
            self.origin_wrappers.append((owner, attr, original))

    def install(self):
        observer = self
        @wraps(self.original_validator)
        def actual(validator, *args, **kwargs):
            frame = getattr(observer.local, "frame", None)
            if frame is None:
                return observer.original_validator(validator, *args, **kwargs)
            frame[0] += 1
            start = time.thread_time_ns()
            try:
                return observer.original_validator(validator, *args, **kwargs)
            except BaseException:
                frame[1] += 1
                raise
            finally:
                frame[2] += time.thread_time_ns() - start

        @wraps(self.original)
        def measured(name, obj):
            label = name if type(name) is str and name in observer.rows else "other"
            identity = observer.inventory.get(name, "unknown") if type(name) is str else "unknown"
            projection = None
            if type(name) is str and name == PROJECTION_LABEL:
                scope = "memo" if observer.core._READBACK_RECORD_SCHEMA_CHECKS.get() is not None else "no_memo"
                projection = observer.origin.get() + ":" + scope
            parent = getattr(observer.local, "frame", None)
            frame = [0, 0, 0]
            observer.local.frame = frame
            start = time.thread_time_ns()
            failed = False
            try:
                return observer.original(name, obj)
            except BaseException:
                failed = True
                raise
            finally:
                cpu = time.thread_time_ns() - start
                observer.local.frame = parent
                values = (1, int(failed), frame[0], frame[1],
                          int(frame[0] == 0 and not failed),
                          int(frame[0] == 0 and failed), cpu, frame[2])
                with observer.lock:
                    for i, v in enumerate(values):
                        observer.rows[label][i] += v
                        observer.by_schema[identity][i] += v
                        if projection is not None:
                            observer.projection_paths[projection][i] += v

        self.validator_class.validate = actual
        self.core.validate = measured

    def restore(self):
        for owner, attr, original in reversed(self.origin_wrappers):
            setattr(owner, attr, original)
        self.core.validate = self.original
        self.validator_class.validate = self.original_validator

    def self_test(self):
        from jsonschema.exceptions import ValidationError
        valid = {"schema_version":"0.5","ref_kind":"task","ref_id":"diagnostic-only"}
        with self.core.reuse_typed_ref_schema_checks():
            assert self.core.validate("typed-ref.schema.json", valid) is valid
            assert self.core.validate("typed-ref.schema.json", dict(valid)) == valid
            try:
                self.core.validate("typed-ref.schema.json", {})
            except ValidationError:
                pass
            else:
                raise AssertionError("invalid reference accepted")
        assert self.core.validate("typed-ref.schema.json", valid) is valid
        assert self.rows["typed-ref.schema.json"][:6] == [4,1,3,1,1,0]
        try:
            self.core.validate("agent-task.schema.json", {})
        except ValidationError:
            pass
        else:
            raise AssertionError("invalid task accepted")
        assert self.rows["agent-task.schema.json"][:6] == [1,1,1,1,0,0]
        assert self.by_schema[self.inventory["typed-ref.schema.json"]][:6] == [4,1,3,1,1,0]
        assert self.by_schema[self.inventory["agent-task.schema.json"]][:6] == [1,1,1,1,0,0]
        from contextlib import nullcontext
        for scope in ("no_memo", "memo"):
            with (self.core.reuse_readback_record_schema_checks() if scope == "memo" else nullcontext()):
                try:
                    self.core.validate(PROJECTION_LABEL, {})
                except ValidationError:
                    pass
                else:
                    raise AssertionError("invalid projection accepted")
            assert self.projection_paths["other:"+scope][:6] == [1,1,1,1,0,0]
        assert self.by_schema[self.inventory[PROJECTION_LABEL]][:6] == [2,2,2,2,0,0]
        return 0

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
    observer=SchemaObserver(core)
    observer.install_origins(engine)
    observer.install()
    rc=2
    try:
        rc=(observer.self_test() if sys.argv[4:]==["--schema-self-test"]
            else int(pytest.main(sys.argv[4:])))
    finally:
        observer.restore()
        subprocess.run=original_run
        for owner,attr,original in reversed(originals):
            setattr(owner,attr,original)
        with lock:
            record={"schema":"IWXA_T4_SCHEMA_ATTRIBUTION_V1","pytest_exit":rc,
                    "boundaries":counts,"cache_decisions":cache_decisions,
                    "schema_observations":observer.rows,
                    "schema_inventory_size":len(observer.inventory),
                    "schema_detail":observer.by_schema,
                    "projection_paths":observer.projection_paths}
            with output.open("x",encoding="utf-8") as stream:
                json.dump(record,stream,sort_keys=True,separators=(",",":"))
    return rc

if __name__=="__main__":
    sys.exit(main())
