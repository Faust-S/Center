"""Compare stock tool calling and schema output using one pinned real model.

No browser action is executed. This is not installed product acceptance.
"""
import secrets
import sys
from pathlib import Path
from native_tools import CASES, MODES, RESULTS, functions, request, extract, evaluate


def run(src, work):
    sys.path.insert(0, str(src))
    from runtime import browser_document_actions as w, browser_mcp_bundle as pin
    from runtime.browser_mcp_binding import browser_binding_context, browser_provider_profile, BROWSER_PROVIDER_ID, WRITE_TOOLS
    from runtime.mcp_input_schema import project_browser_input_schema
    from runtime.prompt_assembly import normalize_payload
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
    tools = functions(catalog)
    value = 'IWXA-AI-' + secrets.token_hex(12)
    cases = {
        'SHORT': ('Fill Contact name with "Alice".', {'uid':'7_3','value':'Alice'}),
        'EXACT': ('Fill Order ID with the exact text "' + value + '".', {'uid':'7_5','value':value}),
        'READ': ('What is the form called? Do not change anything.', None),
    }
    session = None
    warm.set_warm_enabled(True, confirmed=True, settings_root=settings)
    try:
        with warm._LOCK:
            epoch = warm._EPOCH
        session = warm._start(pinned, settings, epoch, context_size=8192)
        print('MODEL_REAL_QWEN=READY', flush=True)
        for mode in MODES:
            for case in CASES:
                objective, expected = cases[case]
                literals = w.objective_value_literals(objective)
                print('MODEL_STAGE='+mode+'_'+case, flush=True)
                try:
                    if not warm.check_owned_listener(session['port'],session['proc']):
                        raise RuntimeError('owned_listener_unavailable')
                    response = warm._request(session,'POST','/v1/chat/completions',
                                             request(mode,tools,objective,page,literals),timeout=180)
                    calls, error = extract(response['choices'][0],mode)
                    outcome = error or evaluate(calls,expected,registry,catalog,literals,w,normalize_payload)
                except Exception:
                    outcome = 'INFERENCE_ERROR'
                print('MODEL_'+mode+'_'+case+'='+outcome, flush=True)
        binding_owner.require_for_inference(pin={'name':pinned['name'],'digest':pinned['digest']})
    finally:
        try:
            if session is not None:
                warm._terminate(session)
        finally:
            warm.set_warm_enabled(False, confirmed=True, settings_root=settings)
    print('MODEL_DIAGNOSTIC_COMPLETE=PASS', flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve()))
    except Exception as exc:
        print('MODEL_DIAGNOSTIC_COMPLETE=FAIL', flush=True)
        sys.exit(1)
