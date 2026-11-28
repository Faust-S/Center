"""One-variable comparisons on a single pinned model; no raw output logging."""
import copy
import json
from native_tools import request, extract, evaluate

SCENARIOS = (
    ('DIRECT_STOCK', 'EXACT'), ('DIRECT_LIMIT', 'EXACT'), ('DIRECT_SUMMARY', 'EXACT'),
    ('DIRECT_FORMREF', 'EXACT'), ('DIRECT_PRODUCT512', 'EXACT'),
    ('DIRECT_TOOLS', 'EXACT'), ('DIRECT_TOOLS', 'READ'),
    ('WARM_STOCK', 'EXACT'), ('WARM_STOCK', 'READ'),
    ('WARM_PRODUCT512', 'EXACT'), ('WARM_PRODUCT512', 'READ'),
    ('WARM_PRODUCT4096', 'EXACT'), ('WARM_PRODUCT4096', 'READ'),
    ('COLD_STOCK', 'EXACT'), ('COLD_STOCK', 'READ'), ('COLD_PRODUCT', 'EXACT'),
)
ERRORS = {
    'basic_runtime_native_cli_argument_invalid': 'CLI_ARGUMENT',
    'basic_runtime_native_cli_input_unavailable': 'CLI_INPUT',
    'basic_runtime_native_model_load_failed': 'CLI_MODEL_LOAD',
    'basic_runtime_native_cli_exit_1': 'CLI_EXIT_1',
    'basic_runtime_native_cli_exit_2': 'CLI_EXIT_2',
    'basic_runtime_output_frame_invalid': 'CLI_FRAME',
    'basic_runtime_output_invalid': 'CLI_OUTPUT',
    'basic_runtime_output_empty': 'CLI_EMPTY',
    'basic_runtime_output_reasoning_invalid': 'REASONING_INVALID',
    'basic_runtime_output_reasoning_unfinished': 'REASONING_UNFINISHED',
    'basic_runtime_generation_failed': 'CLI_GENERATION',
    'basic_runtime_context_window_insufficient': 'CONTEXT',
    'basic_runtime_context_budget_too_large': 'CONTEXT',
    'basic_runtime_timeout': 'TIMEOUT',
    'basic_runtime_native_memory_unavailable': 'MEMORY',
    'basic_runtime_native_crash': 'CLI_CRASH',
    'warm_engine_output_truncated': 'TRUNCATED',
    'warm_engine_output_invalid': 'WARM_OUTPUT',
    'warm_engine_finish_reason_unverified': 'WARM_FINISH',
    'PORT_PROTOCOL_ERROR': 'PORT_PROTOCOL',
    'PORT_UNAVAILABLE': 'PORT_UNAVAILABLE',
}
RESULTS = frozenset(('PASS', 'NO_ACTION', 'NO_PROPOSAL', 'SHAPE', 'COUNT', 'OPERATION',
                     'BINDING', 'WRONG_UID', 'WRONG_VALUE', 'UNEXPECTED_ACTION',
                     'WRONG_ANSWER', 'INFERENCE_ERROR', 'TRUNCATED', *ERRORS.values()))


def error_outcome(exc):
    fallback = 'INFERENCE_ERROR'
    for _ in range(4):
        if exc is None:
            break
        for code in (getattr(exc, 'provider_error_code', None), getattr(exc, 'code', None), str(exc)):
            if isinstance(code, str) and code in ERRORS:
                if code not in ('PORT_UNAVAILABLE', 'PORT_PROTOCOL_ERROR'):
                    return ERRORS[code]
                fallback = ERRORS[code]
        exc = exc.__cause__
    return fallback


def contract(mode, tools, objective, page, literals, product):
    if mode == 'DIRECT_TOOLS':
        return request('TOOLS', tools, objective, page, literals)
    body = request('SCHEMA', tools, objective, page, literals)
    schema = body['response_format']['json_schema']['schema']
    system, prompt, product_schema = product
    if mode == 'DIRECT_LIMIT':
        schema['properties']['calls']['maxItems'] = 100
    elif mode == 'DIRECT_SUMMARY':
        schema['properties']['summary'] = {'type': 'string'}
        schema['required'].append('summary')
        body['messages'][0]['content'] += ' Also return summary: "answer for the user". Answer in the user language. Never claim a proposed action was executed.'
    elif mode == 'DIRECT_FORMREF':
        def name(row):
            return row['properties']['name']['const']
        variants = schema['properties']['calls']['items']['oneOf']
        source = product_schema['properties']['calls']['items']['oneOf']
        variants[:] = [copy.deepcopy(next(x for x in source if name(x) == 'fill_form')) if name(v) == 'fill_form' else v for v in variants]
        body['messages'][0]['content'] += ' The fill_form tool can also use value_ref.'
    elif mode in ('DIRECT_PRODUCT512', 'WARM_PRODUCT512', 'WARM_PRODUCT4096', 'COLD_PRODUCT'):
        body['messages'] = [{'role':'system','content':system}, {'role':'user','content':prompt}]
        body['response_format']['json_schema']['schema'] = product_schema
        if mode in ('WARM_PRODUCT4096', 'COLD_PRODUCT'):
            body['max_tokens'] = 4096
    return body


def assess(choice, mode, body, expected, registry, catalog, literals, w, normalize):
    native = mode == 'DIRECT_TOOLS'
    calls, error = extract(choice, 'TOOLS' if native else 'SCHEMA')
    if error:
        return error
    if not native:
        from jsonschema import Draft202012Validator
        schema = body['response_format']['json_schema']['schema']
        try:
            raw = json.loads(choice['message']['content'])
            if not Draft202012Validator(schema).is_valid(raw):
                return 'SHAPE'
        except (ValueError, TypeError, KeyError, RecursionError):
            return 'SHAPE'
    outcome = evaluate(calls, expected, registry, catalog, literals, w, normalize)
    if outcome != 'PASS' or expected is not None:
        return outcome
    if native:
        answer = choice['message'].get('content')
    elif 'summary' in schema['properties']:
        answer = raw.get('summary')
    else:
        return 'NO_ACTION'
    return 'PASS' if isinstance(answer, str) and 'order form' in answer.casefold() else 'WRONG_ANSWER'
