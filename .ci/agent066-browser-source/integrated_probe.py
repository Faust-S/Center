"""Verify the product model port, cold CLI and opt-in warm schema transport.

No browser action is executed. This is not installed product acceptance.
"""
import secrets
import sys
from pathlib import Path
CASES = ('EXACT', 'REVIEW', 'RU_FILL', 'READ')
MODES = ('COLD', 'WARM')
RESULTS = frozenset(('PASS', 'NO_PROPOSAL', 'SHAPE', 'COUNT', 'OPERATION',
                     'WRONG_UID', 'WRONG_VALUE', 'UNEXPECTED_ACTION', 'WRONG_ANSWER', 'INFERENCE_ERROR',
                     'CLI_EMPTY', 'CLI_FRAME', 'TRUNCATED', 'LIFECYCLE', 'MODEL_CHANGED', 'PORT_UNAVAILABLE', 'PORT_PROTOCOL'))


def run(src, work):
    sys.path.insert(0, str(src))
    from runtime import browser_document_actions as w, browser_mcp_bundle as pin
    from runtime.browser_mcp_binding import browser_binding_context, browser_provider_profile, BROWSER_PROVIDER_ID, WRITE_TOOLS
    from runtime.mcp_input_schema import project_browser_input_schema
    from runtime.prompt_assembly import normalize_payload
    from runtime.browser_structured_output import generation_contract, result_payload, snapshot_text, read_contract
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
            '  uid=7_5 textbox "Order ID"\n  uid=7_6 textbox "Qualification value"\n  uid=7_4 button "Submit"')
    a = attachment(field('7_3','Contact name'), field('7_5','Order ID'), field('7_6','Qualification value'),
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
    cases = {
        'EXACT': ('Fill Order ID with the exact text "' + value + '".', {'uid':'7_5','value':value}),
        'REVIEW': ('Prepare to fill the textbox named Qualification value with the exact quoted text "' + value + '". Propose one action for my review. Do not submit or perform the action.', {'uid':'7_6','value':value}),
        'RU_FILL': ('Заполни поле Order ID точным текстом «' + value + '». Не отправляй форму.', {'uid':'7_5','value':value}),
        'READ': ('What is the form called? Do not change anything.', None),
    }
    print('MODEL_REAL_QWEN=READY', flush=True)
    for mode in MODES:
        warm.set_warm_enabled(mode == 'WARM', confirmed=True, settings_root=settings)
        try:
            for case in CASES:
                objective, expected = cases[case]
                literals = w.objective_value_literals(objective)
                print('MODEL_STAGE='+mode+'_'+case, flush=True)
                try:
                    system,prompt,schema = generation_contract(catalog,objective,snapshot_text(a['text']),literals)
                    with _authorized_local_model(ctx,model_pin):
                        response = cell.invoke(binding_ctx=ctx,system=system,prompt=prompt,
                            request_id=mode+'-'+case,local_model=model_pin,max_output_tokens=4096,
                            timeout_seconds=180,response_schema=schema)
                    raw = result_payload(response['text'],schema)
                    observed = warm.warm_inference_status(settings)
                    if mode == 'COLD' and (observed['running'] or observed['starting'] or observed['enabled'] or warm._ONE_SHOT_ROOT is not None):
                        print('MODEL_'+mode+'_'+case+'=LIFECYCLE', flush=True)
                        continue
                    if expected is None and not raw['action_candidates'] and not raw.get('uncertainties'):
                        read_system,read_prompt=read_contract(objective,snapshot_text(a['text']))
                        with _authorized_local_model(ctx,model_pin):
                            read=cell.invoke(binding_ctx=ctx,system=read_system,prompt=read_prompt,
                                request_id=mode+'-'+case+'-READ',local_model=model_pin,max_output_tokens=4096,
                                timeout_seconds=180)
                        if read.get('model') != response.get('model'):
                            print('MODEL_'+mode+'_'+case+'=MODEL_CHANGED', flush=True)
                            continue
                        raw={'summary':read['text'],'action_candidates':[]}
                    result = normalize_payload(w.bind_model_proposals(raw,registry,catalog,literals),set())
                    w.restrict_candidates(result,registry,catalog)
                    candidates = result['action_candidates']
                    if result['uncertainties']:
                        outcome = 'SHAPE'
                    elif expected is None:
                        outcome = 'UNEXPECTED_ACTION' if candidates else ('PASS' if 'order form' in result['summary'].casefold() else 'WRONG_ANSWER')
                    elif not candidates:
                        outcome = 'NO_PROPOSAL'
                    elif len(candidates) != 1:
                        outcome = 'COUNT'
                    elif candidates[0]['operation'] != 'browser.fill':
                        outcome = 'OPERATION'
                    elif candidates[0]['arguments'].get('uid') != expected['uid']:
                        outcome = 'WRONG_UID'
                    elif candidates[0]['arguments'].get('value') != expected['value']:
                        outcome = 'WRONG_VALUE'
                    else:
                        outcome = 'PASS'
                except Exception as exc:
                    outcome = {
                        'basic_runtime_output_empty':'CLI_EMPTY',
                        'basic_runtime_output_frame_invalid':'CLI_FRAME',
                        'warm_engine_output_truncated':'TRUNCATED',
                        'PORT_UNAVAILABLE':'PORT_UNAVAILABLE',
                        'PORT_PROTOCOL_ERROR':'PORT_PROTOCOL',
                    }.get(getattr(exc,'provider_error_code',None) or getattr(exc,'code',None) or str(exc),'INFERENCE_ERROR')
                print('MODEL_'+mode+'_'+case+'='+outcome, flush=True)
        finally:
            warm.set_warm_enabled(False, confirmed=True, settings_root=settings)
    binding_owner.require_for_inference(pin=model_pin)
    print('MODEL_DIAGNOSTIC_COMPLETE=PASS', flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve()))
    except Exception as exc:
        print('MODEL_DIAGNOSTIC_COMPLETE=FAIL', flush=True)
        sys.exit(1)
