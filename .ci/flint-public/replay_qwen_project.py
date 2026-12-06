"""Replay a previously observed public Qwen result, without another inference."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import qualify_flint as flint

# Exact canonical request reconstructed from the published model-evidence.json
# in Center 47643831246, artifact 15985421475. Only synthetic project data.
REQUEST = {
    'backend': 'vegalite',
    'chart_spec': {
        'chartType': 'Line Chart',
        'encodings': {'x': {'field': 'week'}, 'y': {'field': 'hours'}},
        'subtitle': '\u0414\u0438\u043d\u0430\u043c\u0438\u043a\u0430 \u043e\u0441\u0442\u0430\u0442\u043a\u0430 \u0440\u0430\u0431\u043e\u0442',
        'title': '\u041e\u0441\u0442\u0430\u0442\u043e\u043a \u0440\u0430\u0431\u043e\u0442 \u043d\u0430 \u043d\u0435\u0434\u0435\u043b\u0435',
    },
    'data': {'values': [{'hours':128,'week':1},{'hours':96,'week':2},{'hours':71,'week':3},{'hours':20,'week':4}]},
    'semantic_types': {'hours':'Quantity','week':'Category'},
}
REQUEST_SHA = 'a847905de3c938018b2f08b5f7a4923cf92d62c7f115256c230e83326d2759ce'
LABELS = {'week': '\u041d\u0435\u0434\u0435\u043b\u044f', 'hours': '\u041e\u0441\u0442\u0430\u0442\u043e\u043a \u0440\u0430\u0431\u043e\u0442, \u0447'}


def cases(call, out):
    flint.require(hashlib.sha256(flint.canonical(REQUEST)).hexdigest()==REQUEST_SHA, 'EXACT_QWEN_REQUEST')
    (out/'exact-qwen-request.json').write_bytes(flint.canonical(REQUEST))
    localized = copy.deepcopy(REQUEST)
    localized['field_display_names'] = LABELS
    return {'project_original': copy.deepcopy(REQUEST), 'project_localized': localized}


if __name__ == '__main__':
    flint.main(case_provider=cases)
    out = Path(sys.argv[2])
    original = json.loads((out/'project_original.json').read_text(encoding='utf-8'))
    localized = json.loads((out/'project_localized.json').read_text(encoding='utf-8'))
    original_enc = original['spec'].get('encoding', {})
    localized_enc = localized['spec'].get('encoding', {})
    flint.require(original_enc.get('x',{}).get('type') in ('nominal','ordinal'), 'DISCRETE_WEEK')
    flint.require(localized_enc.get('x',{}).get('type') == original_enc['x']['type'], 'LOCALIZED_WEEK_CHANGED')
    flint.require(original_enc['x']['field']=='week' and original_enc['y']['field']=='hours', 'ORIGINAL_FIELD_CHANGED')
    flint.require(localized_enc['x']['field']=='week' and localized_enc['y']['field']=='hours', 'LOCALIZED_FIELD_CHANGED')
    svg = (out/'project_localized.svg').read_text(encoding='utf-8')
    flint.require(all(label in svg for label in LABELS.values()), 'LOCALIZED_LABEL_NOT_RENDERED')
    print('REPLAY_EVIDENCE='+json.dumps({'request_sha256':REQUEST_SHA,'discrete_week':original_enc['x']['type'],'source_data_unchanged':True,'localized_labels_rendered':True,'model_calls':0},ensure_ascii=True),flush=True)
