"""Exact private Agent source checks. Public output is restricted to bounded codes."""
import json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"cfc2c611bf0248ed51e5bd18a39a2125098b2027\",\"agentTree\":\"cadbe2d4bf348ffed26428cddfbb060e69702716\",\"scope\":\"ENGINEERING_CONTEXT_SNAPSHOT_OBSERVATION\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/agent069-engineering.json"
PREFIX="refs/heads/ci/once/agent069-engineering/"
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})
def report_route_metrics(q,out):
    # Only known numerical metrics, with exact scale and reopen identity.
    # Never forward arbitrary source output or test data to the public log.
    seen=set()
    emitted=[]
    try:
        for line in out.splitlines():
            if line.startswith("AGENT069_ROUTE_FAILURE "):
                reason=line.removeprefix("AGENT069_ROUTE_FAILURE ")
                if re.fullmatch(r"(WORKER_[A-Z_]{1,90}|DEMO_BINDING_REQUIRED|MEASUREMENT_FAILED|MEASUREMENT_RANGE_INVALID)",reason):
                    status("ENGINEERING_ROUTE_FAILURE",reason)
            if not line.startswith("AGENT069_ROUTE_METRICS "):
                continue
            row=json.loads(line.removeprefix("AGENT069_ROUTE_METRICS "))
            scale,reopen=row["fixture_tasks"],row["reopen"]
            assert type(scale) is int and scale in (0,100) and type(reopen) is int and reopen in (1,2)
            assert (scale,reopen) not in seen and row["active_tasks"]==min(10,scale)
            assert row["schema"]=="IWXA_AGENT069_CORE_ROUTE_MEASUREMENT/1" and row["platform"]=="linux"
            seen.add((scale,reopen))
            prefix=f"ROUTE_S{scale}_R{reopen}_"
            values={"IMPORT_MS":row["import_ms"],"CORE_INIT_MS":row["core_init_ms"],"PEAK_RSS_MIB":row["peak_rss_mib"],"SEED_MS":row["seed_ms"]}
            for name in ("ready","ticket","session","workspace","preferences","composer"):
                values["FIRST_"+name.upper()+"_MS"]=row["first"][name]["wall_ms"]
            for name in ("workspace","legacy_workspace","command_revision","full_status"):
                metric=row["routes"][name]
                assert metric["samples"]==7
                for key in ("median_ms","p95_ms","max_ms","cpu_median_ms","response_bytes_median"):
                    values[name.upper()+"_"+key.upper()]=metric[key]
                assert metric["median_ms"]<=metric["p95_ms"]<=metric["max_ms"]
            profile=row["revision_profile"]
            assert profile["samples"]==3
            owners=profile["owners"]
            labels=("tasks","goals","boards","automations","tool_plans","tool_approvals","tool_repairs","tool_receipts","memory_integrity","providers")
            labels=(*labels,"user_setup_snapshot","local_ai_setup","operational_control","user_instructions","node_topology","mcp_user_tools","runtime_adoption")
            assert set(owners)==set(labels)|{"software_lifecycle"}
            for label in (*labels,"software_lifecycle"):
                if label not in owners:continue
                metric=owners[label]
                assert set(metric)=={"calls","self_ms_per_revision","inclusive_ms_per_revision"}
                assert type(metric["calls"]) is int and (metric["calls"]>=3 or label=="software_lifecycle")
                assert 0<=metric["self_ms_per_revision"]<=metric["inclusive_ms_per_revision"]
                for key in ("calls","self_ms_per_revision","inclusive_ms_per_revision"):
                    values["PROFILE_"+label.upper()+"_"+key.upper()]=metric[key]
            layers=profile["layers"]
            layer_names=("lifecycle_revision","user_setup","exit_readiness","binding_evidence","mobile_projection","integration_control","graph_control","data_plane","lifecycle_projection","base_owners")
            assert set(layers)==set(layer_names)
            total=profile["revision_total_ms_per_revision"]
            values["PROFILE_REVISION_TOTAL_MS"]=total
            layer_total=0
            for label in layer_names:
                metric=layers[label]
                assert set(metric)=={"calls","inclusive_ms_per_revision","own_layer_ms_per_revision"}
                assert type(metric["calls"]) is int and metric["calls"]==3
                assert 0<=metric["own_layer_ms_per_revision"]<=metric["inclusive_ms_per_revision"]<=total
                layer_total+=metric["own_layer_ms_per_revision"]
                for key in ("own_layer_ms_per_revision","inclusive_ms_per_revision"):
                    values["LAYER_"+label.upper()+"_"+key.upper()]=metric[key]
            assert abs(layer_total-layers["lifecycle_revision"]["inclusive_ms_per_revision"])<=0.02
            for key,value in values.items():
                assert type(value) in (int,float) and math.isfinite(value) and 0<=value<1e10
                emitted.append((prefix+key,value))
        good=seen=={(s,r) for s in (0,100) for r in (1,2)}
    except (ValueError,TypeError,KeyError,AssertionError):
        good=False
    if good:
        for key,value in emitted:status(key,value)
    q.results["ENGINEERING_ROUTE_METRICS"]=good
    status("ENGINEERING_ROUTE_METRICS","PASS" if good else "FAIL")
def report_startup_bundle(q,desktop):
    # Report only numerical measurements, not module paths or generated code.
    try:
        row=json.loads((desktop/"dist-core-check"/"startup-bundle-report.json").read_text(encoding="utf-8"))
        assert row["schema"]=="IWXA_AGENT_STARTUP_BUNDLE/1"
        keys=("initial_js_chunks","initial_js_bytes","initial_js_gzip_bytes","all_js_chunks","all_js_bytes","optional_total","optional_deferred","optional_eager","optional_missing")
        assert all(type(row[key]) is int and 0<=row[key]<1e10 for key in keys)
        assert 0<row["initial_js_chunks"]<=row["all_js_chunks"]
        assert 0<row["initial_js_gzip_bytes"]<=row["initial_js_bytes"]<=row["all_js_bytes"]
        assert row["optional_total"]==22
        assert row["optional_deferred"]+row["optional_eager"]+row["optional_missing"]==22
        assert len(row["eager_modules"])==row["optional_eager"] and len(row["missing_modules"])==row["optional_missing"]
        for key in keys:status("STARTUP_"+key.upper(),row[key])
        good=row["optional_eager"]==row["optional_missing"]==0
    except (OSError,ValueError,TypeError,KeyError,AssertionError):
        good=False
    q.results["ENGINEERING_STARTUP_BUNDLE"]=good
    status("ENGINEERING_STARTUP_BUNDLE","PASS" if good else "FAIL")
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    desktop=q.src/"desktop"
    q.run("ENGINEERING_PYTHON_SYNTAX",[sys.executable,"-m","py_compile","runtime/provider_registry.py","providers/local_inference_registry.py","runtime/programs_install.py","runtime/storage_overview.py","runtime/setup_core_install_bridge.py","runtime/daily_driver_engine.py","runtime/personal_agent.py","runtime/session_runtime.py","cells/session.py","runtime/durable_automation.py","runtime/goal_runtime.py","runtime/work_board.py","runtime/structured_memory.py","runtime/tool_runtime.py","cells/tool_execution.py","tools/measure_agent069_core_routes.py","tools/build_explorer_package.py","surfaces/user_setup.py","surfaces/pc3_software_lifecycle.py","surfaces/public_programs.py","cells/interaction_surface.py"],timeout=90)
    code,_=q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)
    if code:q.block("ENGINEERING_NODE","ENGINEERING_TYPES","ENGINEERING_CORE_BUILD","ENGINEERING_STARTUP_BUNDLE")
    else:
        code,out=q.run("ENGINEERING_NODE",["node","--test","tests/storage-overview-model.test.mjs","tests/program-management-model.test.mjs","tests/interaction-response-deadline.test.mjs","tests/session-recovery.test.mjs","tests/owner-action-recovery.test.mjs","tests/interactive-task-completed-readback.test.mjs","tests/interactive-task-restart-observation.test.mjs","tests/interactive-task-terminal-reconcile.test.mjs","tests/interactive-terminal-result-reconciliation.test.mjs","tests/product-experience-startup.test.mjs","tests/workspace-navigation-integration.test.mjs","tests/files-navigation.test.mjs","scripts/startup-bundle-report.test.mjs","tests/skill-catalog-demand.test.mjs","tests/dialog-conversation.test.mjs","tests/task-plan-navigation.test.mjs","tests/pe04-program-dialog-keys.test.mjs","tests/home-dashboard-062.test.mjs","tests/home-dashboard-live-062.test.mjs","tests/meeting-followup-review.test.mjs","tests/task-review-file-candidate.test.mjs","tests/task-review-readback.test.mjs","tests/workbench-presentation-projections.test.mjs","tests/home-dashboard-render-isolation.test.mjs","tests/workbench-navigation-isolation.test.mjs","tests/agent-02-navigation.test.mjs","tests/agent06-sidebar-collapse.test.mjs","tests/agent062-v8-shell.test.mjs","tests/document-workflow-projections.test.mjs","tests/composer-model-state.test.mjs","tests/document-readback.test.mjs","tests/pe04-result-document-ux.test.mjs"],cwd=desktop,timeout=240)
        if code:q.node_locations(out)
        for line in out.splitlines():
            match=re.fullmatch(r"[ℹ#] (tests|pass|fail|skipped) ([0-9]{1,6})",line.strip())
            if match:status("NODE_TOTAL_"+match[1].upper(),match[2])
        code,out=q.run("ENGINEERING_TYPES",["npm","exec","--","tsc","--noEmit"],cwd=desktop,timeout=300)
        if code:
            for path,line,col,err in re.findall(r"(src/[^\s(]+)\(([0-9]+),([0-9]+)\): error (TS[0-9]+)",out):
                location=q.coordinate(path,int(line),int(col),cwd="desktop")
                if location:
                    status("ENGINEERING_TYPES_LOCATION",location)
                    status("ENGINEERING_TYPES_CODE",err)
            # Report bounded diagnostic categories, not private source or full diagnostic messages.
            for label,phrase in [("MISSING_PROPERTY","is missing in type"),("UNKNOWN_PROPERTY","does not exist on type"),("NOT_ASSIGNABLE","is not assignable to type"),("INVALID_JSX","cannot be used as a JSX component"),("REQUIRED_PROPERTY","is required in type"),("MODULE_NOT_FOUND","Cannot find module")]:
                if phrase in out:status("TYPES_CATEGORY",label)
        if code:q.block("ENGINEERING_CORE_BUILD","ENGINEERING_STARTUP_BUNDLE")
        else:
            code,_=q.run("ENGINEERING_CORE_BUILD",["npm","run","build:core"],cwd=desktop,timeout=300)
            if code:q.block("ENGINEERING_STARTUP_BUNDLE")
            else:report_startup_bundle(q,desktop)
    py=q.venv("engineeringqa",["requirements-ci.txt"])
    if py is None:q.block("ENGINEERING_STORAGE","ENGINEERING_OBSERVATIONS","ENGINEERING_PROVIDER_PROJECTION","ENGINEERING_PROFESSIONAL","ENGINEERING_TASK_HISTORY","ENGINEERING_COMMAND_HISTORY","ENGINEERING_GOAL_BOARD","ENGINEERING_MEASUREMENT_HELPERS","ENGINEERING_ROUTE_MEASUREMENT","ENGINEERING_ROUTE_METRICS","ENGINEERING_INTEGRATION_PROJECTION","ENGINEERING_CORE_HISTORY","ENGINEERING_SESSION_HISTORY")
    else:
        q.pytest("ENGINEERING_STORAGE",py,["tests/test_storage_overview.py","tests/test_setup_core_maintenance.py","tests/test_setup_core_install_bridge.py","tests/test_setup_core_release.py","tests/cells/test_interaction_surface.py::test_storage_overview_reads_effective_paths_without_global_revision","tests/cells/test_interaction_surface.py::test_storage_open_is_local_and_bound_to_the_current_path","tests/cells/test_interaction_surface.py::test_storage_maintenance_launch_uses_installed_owner_without_global_revision"],timeout=300)
        q.pytest("ENGINEERING_OBSERVATIONS",py,["tests/cells/test_interaction_surface.py::test_management_observation_keeps_owner_read_and_skips_global_revision","tests/cells/test_interaction_surface.py::test_knowledge_management_observation_preserves_owner_and_file_count","tests/cells/test_interaction_surface.py::test_interactive_progress_observation_uses_original_job_without_global_revision","tests/test_public_program_composition.py"],timeout=300)
        q.pytest("ENGINEERING_PROVIDER_PROJECTION",py,["tests/test_fc3_provider_registry.py","tests/test_provider_connection_usage.py","tests/cells/test_model_provider_routing.py","tests/cells/test_interaction_surface.py::test_user_setup_requests_only_compatible_provider_rows","tests/cells/test_interaction_surface.py::test_user_setup_reuses_verified_usage_binding_read"],timeout=300)
        q.pytest("ENGINEERING_TASK_HISTORY",py,["tests/test_agent069_task_history_projection.py","tests/test_agent069_link_memo.py","tests/test_agent069_context_snapshot_memo.py","tests/test_memory_context_integration.py","tests/test_k01_context_currentness.py","tests/test_interactive_task_list_status.py","tests/test_work_areas_interaction.py::test_area_tasks_filter_before_global_limit","tests/test_work_areas_interaction.py::test_two_areas_tasks_goal_edit_and_restart","tests/test_work_areas_interaction.py::test_exact_workspace_task_readback_restores_old_work_without_exposing_other_area","tests/test_work_areas_interaction.py::test_task_search_before_limit_uses_existing_task_reader"],timeout=300)
        q.pytest("ENGINEERING_COMMAND_HISTORY",py,["tests/test_durable_automation_retry_budget.py","tests/test_tool_execution_intent_claim_recovery.py","tests/test_structured_memory.py::test_create_requires_review_and_retrieval_persists_evidence","tests/test_structured_memory.py::test_reject_never_mutates_memory","tests/test_structured_memory.py::test_correct_preserves_metadata_by_default_and_retract_is_nonreactivating","tests/test_structured_memory.py::test_forget_erases_all_lineage_payloads_and_is_terminal","tests/test_structured_memory.py::test_recovery_applies_approved_review_after_crash","tests/test_structured_memory.py::test_forget_barrier_blocks_retrieval_until_recovery_completes","tests/test_structured_memory.py::test_head_tamper_fails_closed","tests/test_structured_memory.py::test_integrity_reuses_verified_proposal_and_payload_digests_only_within_read","tests/cells/test_task_goal_board_automation_session_skill.py::test_specific_automation_job_lookup_survives_restart_and_checks_identity","tests/cells/test_task_goal_board_automation_session_skill.py::test_automation_run_history_reopens_after_restart_without_reexecution","tests/cells/test_task_goal_board_automation_session_skill.py::test_scheduled_followup_preserves_accepted_task_lineage_after_restart_and_edit"],timeout=300)
        q.pytest("ENGINEERING_GOAL_BOARD",py,["tests/test_agent069_goal_board_projection.py","tests/test_work_board_state_transaction.py","tests/test_graph_goal_proof.py","tests/test_work_areas_interaction.py::test_goal_cell_projects_workspace_before_catalogue_limit","tests/test_work_areas_interaction.py::test_scoped_project_catalog_and_board_follow_original_owner","tests/test_work_areas_interaction.py::test_derived_goal_and_workboard_stay_in_source_work_area_after_switch","tests/cells/test_task_goal_board_automation_session_skill.py::test_goal_proof_order_survives_clock_rollback_and_reopen","tests/cells/test_task_goal_board_automation_session_skill.py::test_goal_proof_compares_instant_not_offset_spelling","tests/cells/test_task_goal_board_automation_session_skill.py::test_goal_readback_does_not_resurrect_rejected_step_proof","tests/cells/test_task_goal_board_automation_session_skill.py::test_task_readback_uses_scoped_goal_and_board_evidence_not_global_lists","tests/cells/test_task_goal_board_automation_session_skill.py::test_goal_system_evidence_never_self_certifies_completion","tests/cells/test_task_goal_board_automation_session_skill.py::test_verified_work_board_evidence_can_complete_goal_only_after_separate_human_review"],timeout=300)
        q.pytest("ENGINEERING_INTEGRATION_PROJECTION",py,["tests/test_agent069_integration_projection.py","tests/test_fc7_integration_control_m1.py","tests/test_fc7_real_instance_binding_m6.py","tests/test_fc7_binding_evidence_matrix_m7.py","tests/test_fc7_exit_readiness_m11.py","tests/test_fc7_remote_live_health_m12.py","tests/test_fc7_live_health_probe_guard.py"],timeout=300)
        q.pytest("ENGINEERING_CORE_HISTORY",py,["tests/test_personal_agent.py","tests/test_agent069_audit_scope.py","tests/test_agent069_audit_memo.py","tests/test_agent069_task_schema_memo.py","tests/test_agent069_diagnostic_ref_scope.py"],timeout=300)
        q.pytest("ENGINEERING_SESSION_HISTORY",py,["tests/test_session_runtime_state_transaction.py","tests/test_session_runtime_long_paths.py","tests/cells/test_task_goal_board_automation_session_skill.py::test_public_contracts_exposed_and_task_survives_restart_session_turnover","tests/cells/test_task_goal_board_automation_session_skill.py::test_session_steering_is_explicit_and_never_memory_admission","tests/cells/test_task_goal_board_automation_session_skill.py::test_work_chat_session_recycle_clear_and_search_do_not_mutate_memory"],timeout=300)
        q.pytest("ENGINEERING_MEASUREMENT_HELPERS",py,["tests/test_agent069_route_measurement.py"],timeout=120)
        _,metrics=q.run("ENGINEERING_ROUTE_MEASUREMENT",[py,"-B","tools/measure_agent069_core_routes.py","--scales","0","100","--samples","7","--reopens","2"],timeout=900)
        report_route_metrics(q,metrics)
        q.pytest("ENGINEERING_PROFESSIONAL",py,["tests/test_agent067_professional_install.py"],timeout=600)
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return all(q.results.values())
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():
            status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("SOURCE_QUALIFICATION_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("AGENT069_ENGINEERING_SOURCE","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
