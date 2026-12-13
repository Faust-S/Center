"""Measure real owner call boundaries, not substitute their results.

Only fixed labels and aggregate counters leave this disposable run.
The unchanged original short-route pytest case supplies the synthetic data.
Wall and per-thread CPU timings include instrumentation overhead and do not
qualify performance. Inclusive counters overlap; exclusive counters subtract
only the nested *instrumented* boundaries, not arbitrary internal work.
"""
import collections
import tempfile
from contextvars import ContextVar
from functools import wraps
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from weakref import WeakKeyDictionary

SCHEMA_LABELS = ["typed-ref.schema.json","causal-binding.schema.json","agent-task.schema.json","task-state.schema.json","skill-descriptor.schema.json","source-manifest.schema.json","context-projection.schema.json","run-bundle.schema.json","agent-result.schema.json","action-candidate.schema.json","review-decision.schema.json","accepted-operator-artifact.schema.json","context-growth-proposal.schema.json","checkpoint.schema.json","automation-job.schema.json","other"]
AUTOMATION_ROUTES = ["task_readback_list","other_list","interactive_task_detail","interactive_other","interactive_submission","management_analysis_jobs","approved_action_for_plan","control_read","recovery","claim_scan","write","mutation_read","load_other","other"]
AUTOMATION_SCHEMA = "automation-job.schema.json"
# calls, outer exceptions, real validator calls, real validator exceptions,
# successful calls without a real validator, failed calls without one,
# total outer thread CPU ns, real validator thread CPU ns.
class SchemaObserver:
    def __init__(self, core):
        self.core = core
        self.rows = {name: [0]*8 for name in SCHEMA_LABELS}
        self.automation_paths = {origin+":"+scope: [0]*8 for origin in AUTOMATION_ROUTES
                                 for scope in ("memo", "no_memo")}
        self.automation_route_calls = {key: 0 for key in self.automation_paths}
        self.automation_origin = ContextVar("diagnostic_automation_origin", default="other")
        self.task_detail = ContextVar("diagnostic_automation_task_detail", default=False)
        self.task_readback = ContextVar("diagnostic_automation_task_readback", default=False)
        self.route_wrappers = []
        # Diagnostic-only identity observations, never read by the product.
        # One weak key per live original memo scope, no path or payload retained.
        self.list_scope_seen = WeakKeyDictionary()
        # attempts, verified, rejected, first, repeat, untracked (bounded)
        self.list_identity_counts = [0]*6
        self.max_list_scopes = 128
        self.max_list_identities = 2048
        self.local = threading.local()
        self.lock = threading.RLock()
        self.original = core.validate
        self.validator_class = core.Draft202012Validator
        self.original_validator = self.validator_class.validate

    def scope(self):
        return "memo" if self.core._READBACK_RECORD_SCHEMA_CHECKS.get() is not None else "no_memo"

    def observe_verified_list_job(self, fn):
        @wraps(fn)
        def observed(*args, **kwargs):
            memo = self.core._READBACK_RECORD_SCHEMA_CHECKS.get()
            if self.automation_origin.get() != "task_readback_list" or memo is None:
                return fn(*args, **kwargs)
            with self.lock:
                self.list_identity_counts[0] += 1
            try:
                result = fn(*args, **kwargs)
            except BaseException:
                with self.lock:
                    self.list_identity_counts[2] += 1
                raise
            # Original owner has validated schema and recomputed job_digest.
            # This is equality of verified record identities, not proof of
            # exact raw file bytes or availability in the actual memo budget.
            digest = result["job_digest"]
            with self.lock:
                self.list_identity_counts[1] += 1
                seen = self.list_scope_seen.get(memo)
                if seen is None and len(self.list_scope_seen) < self.max_list_scopes:
                    seen = set()
                    self.list_scope_seen[memo] = seen
                if seen is not None and digest in seen:
                    self.list_identity_counts[4] += 1
                elif seen is not None and len(seen) < self.max_list_identities:
                    seen.add(digest)
                    self.list_identity_counts[3] += 1
                else:
                    self.list_identity_counts[5] += 1
            return result
        return observed

    def install_routes(self, engine, automation):
        def add(owner, attr, wrapped):
            original = getattr(owner, attr)
            setattr(owner, attr, wrapped(original))
            self.route_wrappers.append((owner, attr, original))

        def host_wrapper(flag):
            def factory(fn):
                @wraps(fn)
                def wrapped(*args, **kwargs):
                    token = flag.set(True)
                    try:
                        return fn(*args, **kwargs)
                    finally:
                        flag.reset(token)
                return wrapped
            return factory

        add(engine.DailyDriverEngine, "task_detail", host_wrapper(self.task_detail))
        add(engine.DailyDriverEngine, "_task_readback", host_wrapper(self.task_readback))

        def route_wrapper(route):
            def factory(fn):
                @wraps(fn)
                def wrapped(*args, **kwargs):
                    parent = self.automation_origin.get()
                    if route == "load_other" and parent != "other":
                        return fn(*args, **kwargs)
                    selected = route
                    if route == "other_list" and self.task_readback.get():
                        selected = "task_readback_list"
                    if route == "interactive_other" and self.task_detail.get():
                        selected = "interactive_task_detail"
                    token = self.automation_origin.set(selected)
                    try:
                        with self.lock:
                            self.automation_route_calls[selected+":"+self.scope()] += 1
                        return fn(*args, **kwargs)
                    finally:
                        self.automation_origin.reset(token)
                return wrapped
            return factory

        owner = automation.DurableAutomation
        fixed = {"list":"other_list", "interactive_task_job":"interactive_other",
                 "interactive_submission":"interactive_submission", "management_analysis_jobs":"management_analysis_jobs",
                 "approved_action_for_plan":"approved_action_for_plan", "control_read":"control_read",
                 "_recover_expired":"recovery", "claim_due":"claim_scan", "_write":"write", "load":"load_other"}
        for attr in ("create", "complete", "fail", "pause", "request_running_stop",
                     "cancel", "resume", "update_task_prompt", "rebind_recovery"):
            fixed[attr] = "mutation_read"
        for attr, route in fixed.items():
            add(owner, attr, route_wrapper(route))
        add(owner, "_verify", self.observe_verified_list_job)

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
            automation_path = (observer.automation_origin.get()+":"+observer.scope()
                               if label == AUTOMATION_SCHEMA else None)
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
                        if automation_path is not None:
                            observer.automation_paths[automation_path][i] += v

        self.validator_class.validate = actual
        self.core.validate = measured

    def restore(self):
        for owner, attr, original in reversed(self.route_wrappers):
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
        from runtime.durable_automation import DurableAutomation
        with tempfile.TemporaryDirectory(prefix="diagnostic-automation-") as root:
            owner = DurableAutomation(root)
            submission = "0"*32
            jid = owner.interactive_job_id(submission)
            task_id = "TASK-CHAT-"+jid[len("JOB-CHAT-"):]
            payload = {"interactive":True,"submission_id":submission,"task_id":task_id}
            job = owner.create("task_prompt",payload)
            assert job["job_id"] == jid
            assert owner.list(500) == [job]
            assert owner.load(jid) == job
            assert owner.control_read(jid) == job
            assert owner.interactive_task_job(task_id) == job
            # Explicit synthetic host markers exercise both route selectors.
            with self.core.reuse_readback_record_schema_checks():
                token = self.task_readback.set(True)
                try:
                    assert owner.list(500) == [job]
                    assert owner.list(500) == [job]
                finally:
                    self.task_readback.reset(token)
                token = self.task_detail.set(True)
                try:
                    assert owner.interactive_task_job(task_id) == job
                finally:
                    self.task_detail.reset(token)
            path = owner._path(jid)
            original = path.read_bytes()
            # Distinct original memo scope must not inherit identity counts.
            with self.core.reuse_readback_record_schema_checks():
                token = self.task_readback.set(True)
                try:
                    assert owner.list(500) == [job]
                    path.write_text(json.dumps(dict(job,payload={"diagnostic":"changed"})),encoding="utf-8")
                    try:
                        owner.list(500)
                    except ValueError as exc:
                        assert str(exc) == "automation_job_digest_mismatch"
                    else:
                        raise AssertionError("bad list digest accepted")
                    path.write_bytes(original)
                    assert owner.list(500) == [job]
                finally:
                    self.task_readback.reset(token)
            # Bounded observation falls back to untracked without changing result.
            self.max_list_identities = 0
            with self.core.reuse_readback_record_schema_checks():
                token = self.task_readback.set(True)
                try:
                    assert owner.list(500) == [job]
                finally:
                    self.task_readback.reset(token)
            self.max_list_identities = 2048
            assert self.list_identity_counts == [6,5,1,2,2,1]
            changed = dict(job, payload={"diagnostic":"changed"})
            path.write_text(json.dumps(changed),encoding="utf-8")
            try:
                owner.control_read(jid)
            except ValueError as exc:
                assert str(exc) == "automation_job_digest_mismatch"
            else:
                raise AssertionError("bad digest accepted")
            changed = dict(job, schema_version="invalid")
            path.write_text(json.dumps(changed),encoding="utf-8")
            try:
                owner.control_read(jid)
            except ValidationError:
                pass
            else:
                raise AssertionError("bad schema accepted")
            path.write_bytes(original)
            assert len(owner.claim_due(limit=1)["claimed"]) == 1
        expected = {"write:no_memo":[2,0,2,0,0,0],
                    "other_list:no_memo":[1,0,1,0,0,0],
                    "load_other:no_memo":[1,0,1,0,0,0],
                    "control_read:no_memo":[3,1,3,1,0,0],
                    "interactive_other:no_memo":[1,0,1,0,0,0],
                    "task_readback_list:memo":[6,0,6,0,0,0],
                    "interactive_task_detail:memo":[1,0,1,0,0,0],
                    "recovery:no_memo":[1,0,1,0,0,0],
                    "claim_scan:no_memo":[1,0,1,0,0,0]}
        for key, counters in self.automation_paths.items():
            assert counters[:6] == expected.get(key,[0]*6)
        assert self.automation_origin.get() == "other" and not self.task_detail.get() and not self.task_readback.get()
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
    from runtime import durable_automation as automation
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
    observer.install_routes(engine, automation)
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
            record={"schema":"IWXA_T4_AUTOMATION_SCHEMA_ATTRIBUTION_V2","pytest_exit":rc,
                    "boundaries":counts,"cache_decisions":cache_decisions,
                    "schema_observations":observer.rows,
                    "automation_paths":observer.automation_paths,
                    "automation_route_calls":observer.automation_route_calls,
                    "automation_list_identity_counts":observer.list_identity_counts}
            with output.open("x",encoding="utf-8") as stream:
                json.dump(record,stream,sort_keys=True,separators=(",",":"))
    return rc

if __name__=="__main__":
    sys.exit(main())
