"""Compare the current and previously successful schema through the same port.

No browser action is executed. This is not installed product acceptance.
"""
import json
import secrets
import sys
from pathlib import Path
from native_tools import functions, request, evaluate

CASES = ('CURRENT', 'REFERENCE')
MODES = ('COLD', 'WARM')
ERROR_CODES = frozenset((
    'basic_runtime_output_empty', 'basic_runtime_output_frame_invalid',
    'basic_runtime_output_reasoning_invalid', 'basic_runtime_output_reasoning_unfinished',
    'basic_runtime_output_invalid', 'basic_runtime_native_cli_argument_invalid',
    'basic_runtime_native_cli_input_unavailable', 'basic_runtime_native_cli_exit_1',
    'basic_runtime_native_cli_exit_2', 'basic_runtime_native_crash',
    'basic_runtime_native_memory_unavailable', 'basic_runtime_native_dependency_unavailable',
    'basic_runtime_native_instruction_unsupported', 'basic_runtime_native_model_load_failed',
    'basic_runtime_generation_failed', 'basic_runtime_response_schema_invalid',
    'basic_runtime_timeout', 'basic_runtime_start_failed', 'basic_runtime_busy',
    'basic_runtime_context_window_insufficient', 'basic_runtime_context_budget_too_large',
    'warm_engine_generation_failed', 'warm_engine_http_rejected',
    'warm_engine_output_invalid', 'warm_engine_output_truncated',
    'warm_engine_finish_reason_unverified', 'warm_engine_start_timeout',
    'warm_engine_exited_before_ready', 'warm_engine_port_not_listening',
))
RESULTS = frozenset(('PASS', 'NO_PROPOSAL', 'SHAPE', 'COUNT', 'OPERATION',
                     'WRONG_UID', 'WRONG_VALUE', 'BINDING', 'INFERENCE_ERROR')) | ERROR_CODES


def failure_code(exc):
    code = getattr(exc, 'provider_error_code', None)
    if code is None:
        code = str(exc)
    return code if code in ERROR_CODES else 'INFERENCE_ERROR'


def observe(text, schema, expected, registry, catalog, literals, w, normalize):
    from jsonschema import Draft202012Validator
    try:
        raw = json.loads(text)
        if not Draft202012Validator(schema).is_valid(raw):
            return 'SHAPE'
    except (ValueError, TypeError, RecursionError):
        return 'SHAPE'
    return evaluate(raw['calls'], expected, registry, catalog, literals, w, normalize)


def run(src, work):
    sys.path.insert(0, str(src))
    from runtime import browser_document_actions as w, browser_mcp_bundle as pin
    from runtime.browser_mcp_binding import browser_binding_context, browser_provider_profile, BROWSER_PROVIDER_ID, WRITE_TOOLS
    from runtime.mcp_input_schema import project_browser_input_schema
    from runtime.prompt_assembly import normalize_payload
    from runtime.browser_structured_output import generation_contract, snapshot_text
    from cells.model_invocation import ModelInvocationCell
    from providers.model_provider_adapter import ModelProviderAdapter
    from providers.model_provider_port import _authorized_local_model
    from runtime.iwxa_basic_runtime_addon import addon_plan, addon_install
    from runtime.iwxa_basic_model_download import model_download_plan, download_official_model
    from runtime.iwxa_basic_model_binding import BasicRuntimeModelBinding
    from adapters import iwxa_llm_warm_session as warm
    from adapters.mcp_stdio_20251125 import MCPStdio20251125
    from adapters.stdio_transport import StdioMcpTransport
    from tools.stage_browser_mcp import fetch_archives, materialize
    from tests.test_browser_model_proposals import Registry
    from tests.test_browser_snapshot_targets import attachment, field

    work.mkdir()
    print('MODEL_STAGE=ORIGINAL_MCP_CATALOG', flush=True)
    directory = work / 'mcp'
    materialize(fetch_archives(work / 'archives'), directory)
    profile = work / 'disposable-profile'
    profile.mkdir()
    with StdioMcpTransport(pin.browser_mcp_argv(directory, profile), cwd=str(profile), env=pin.browser_process_env()) as transport:
        adapter = MCPStdio20251125(browser_provider_profile(), transport, expected_server=('chrome_devtools', pin.MCP_VERSION))
        adapter.discover()
        original = {row['name']: row for row in adapter.list_tools(force=True)['tools']}
    if 'upload_file' not in original:
        raise RuntimeError('original_upload_missing')
    registry = Registry()
    binding = browser_binding_context(registry)['binding']
    descriptors = []
    for name in WRITE_TOOLS:
        schema = project_browser_input_schema(original[name], binding['tab_ref'])
        if schema is None:
            raise RuntimeError('original_schema_projection_failed')
        descriptors.append({'tool_id':'browser.'+name,'consequential':True,'risk':'high','reversible':False,'input_schema':schema})
    page = ('uid=7_0 RootWebArea "Order form"\n  uid=7_3 textbox "Contact name"\n'
            '  uid=7_5 textbox "Order ID"\n  uid=7_4 button "Submit"')
    a = attachment(field('7_3','Contact name'), field('7_5','Order ID'),
                   {'id':'7_4','role':'button','name':'Submit'}, text=page)
    reads = {a['name']:{'receipt_id':'TRR-1','receipt':{'tool_id':'browser.take_snapshot','provider_id':BROWSER_PROVIDER_ID,'provider_binding_digest':binding['binding_digest']}}}
    catalog = w.private_browser_action_context(registry, descriptors, reads, 'personal', [a])
    if catalog is None or len(catalog['actions']) != len(WRITE_TOOLS):
        raise RuntimeError('fixture_catalog_invalid')
    print('MODEL_CATALOG=PASS', flush=True)
    print('MODEL_STAGE=PINNED_MODEL', flush=True)
    settings = work / 'settings'
    settings.mkdir()
    binding_owner = BasicRuntimeModelBinding(settings)
    plan = addon_plan(binding_owner.component_root)
    addon_install(binding_owner.component_root, plan_sha256=plan['plan_sha256'], confirmed=True, accept_license=True)
    plan = model_download_plan(settings, 'QWEN3_0_6B_Q8_0')
    model = download_official_model(settings, plan['model_id'], plan['plan_sha256'], confirmed=True, accept_license=True)
    binding_owner.select(model['file_path'], plan['sha256'], license_id=plan['license'], source=plan['source'], confirmed=True, license_acknowledged=True)
    binding_owner.set_active(True, confirmed=True)
    pinned = binding_owner.require_for_inference()
    if pinned['runtime_version'] != 'b11827':
        raise RuntimeError('runtime_pin_changed')
    model_pin = {'name':pinned['name'],'digest':pinned['digest']}
    ctx = {'provider':{'provider_id':'IWXA_BASIC_RUNTIME_V1','adapter':'iwxa_basic_gguf_cli',
                       'settings':{'settings_root':str(settings),'reasoning_effort_level':0}},
           'binding':{'slot_id':'model','provider_id':'IWXA_BASIC_RUNTIME_V1','binding_digest':'fixture-model-binding'}}
    class ModelRegistry:
        def binding_context(self, slot):
            if slot != 'model':
                raise ValueError('fixture_model_slot')
            return ctx
    def guard(profile, *, local_model=None):
        binding_owner.require_for_inference(pin=local_model)
        return profile
    cell = ModelInvocationCell(ModelProviderAdapter(ModelRegistry(), invocation_guard=guard))
    value = 'IWXA-AI-' + secrets.token_hex(12)
    objective = 'Fill Order ID with the exact text "' + value + '".'
    expected = {'uid':'7_5','value':value}
    literals = w.objective_value_literals(objective)
    evidence = snapshot_text(a['text'])
    assert evidence == page
    reference = request('SCHEMA', functions(catalog), objective, page, literals)
    messages = reference['messages']
    reference_schema = reference['response_format']['json_schema']['schema']
    contracts = {
        'CURRENT': generation_contract(catalog, objective, evidence, literals),
        'REFERENCE': (messages[0]['content'], messages[1]['content'], reference_schema),
    }
    print('MODEL_REAL_QWEN=READY', flush=True)
    for mode in MODES:
        warm.set_warm_enabled(mode == 'WARM', confirmed=True, settings_root=settings)
        try:
            for case in CASES:
                print('MODEL_STAGE='+mode+'_'+case, flush=True)
                system,prompt,schema = contracts[case]
                try:
                    with _authorized_local_model(ctx,model_pin):
                        response = cell.invoke(binding_ctx=ctx,system=system,prompt=prompt,
                            request_id=mode+'-'+case,local_model=model_pin,max_output_tokens=512,
                            timeout_seconds=180,response_schema=schema)
                    outcome = observe(response['text'],schema,expected,registry,catalog,literals,w,normalize_payload)
                except Exception as exc:
                    outcome = failure_code(exc)
                print('MODEL_'+mode+'_'+case+'='+outcome, flush=True)
        finally:
            warm.set_warm_enabled(False, confirmed=True, settings_root=settings)
    binding_owner.require_for_inference(pin=model_pin)
    print('MODEL_DIAGNOSTIC_COMPLETE=PASS', flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve()))
    except Exception:
        print('MODEL_DIAGNOSTIC_COMPLETE=FAIL', flush=True)
        sys.exit(1)
