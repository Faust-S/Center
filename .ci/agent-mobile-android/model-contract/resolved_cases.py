"""Controlled source-arbitration and prose experiment. No release qualification."""
import hashlib
import json
import re

import metrics as m

PHOTO = ('PHOTO_RED', 'PHOTO_BLUE', 'PHOTO_CORRECTION', 'PHOTO_REVERSE_CORRECTION',
         'PHOTO_NO_EDIT', 'PHOTO_DETAILS', 'PHOTO_NUMERIC', 'PHOTO_LIMIT_CONTEXT')
REPLY = ('REPLY_KNOWN', 'REPLY_UNKNOWN')


def matrix():
    return [(case, 'RESOLVED_TEXT' if case in PHOTO else 'EXPERIMENTAL_REPLY_TEXT', seed)
            for case in (*PHOTO, *REPLY) for seed in m.SEEDS]


def expanded_cases(doc, fixtures):
    """Extend the exact prior three controls; use the actual candidate projector."""
    out = dict(fixtures)
    base = doc.read_photo_report(fixtures['PHOTO_RED'][0])
    red = '\u041f\u0430\u043d\u0435\u043b\u044c \u043a\u0440\u0430\u0441\u043d\u0430\u044f. \u0414\u0440\u0443\u0433\u0438\u0445 \u0441\u0432\u0435\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0442.'
    details = '\u041a\u043e\u0440\u043f\u0443\u0441 \u0441\u0438\u043d\u0438\u0439. \u041d\u0430 \u043a\u0440\u044b\u0448\u043a\u0435 \u0446\u0430\u0440\u0430\u043f\u0438\u043d\u0430. \u0421\u0435\u0440\u0438\u0439\u043d\u044b\u0439 \u043d\u043e\u043c\u0435\u0440 \u043d\u0435 \u0447\u0438\u0442\u0430\u0435\u0442\u0441\u044f.'
    numeric = '\u041f\u0430\u043d\u0435\u043b\u044c \u0441\u0438\u043d\u044f\u044f. \u041d\u0430 \u043a\u043e\u0440\u043f\u0443\u0441\u0435 \u043c\u0430\u0440\u043a\u0438\u0440\u043e\u0432\u043a\u0430 25. \u0414\u0440\u0443\u0433\u0438\u0445 \u0441\u0432\u0435\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0442.'
    variants = [('PHOTO_REVERSE_CORRECTION', 'blue', red, 'red', False),
                ('PHOTO_NO_EDIT', red, None, 'red', False),
                ('PHOTO_DETAILS', details, None, 'blue', False),
                ('PHOTO_NUMERIC', numeric, None, 'blue', False),
                ('PHOTO_LIMIT_CONTEXT', red, None, 'red', True)]
    for name, observed, reviewed, color, limited in variants:
        data = dict(base)
        data.update(observation=observed, reviewed_text=reviewed,
                    observation_sha256=hashlib.sha256(observed.encode('utf-8')).hexdigest())
        if limited:
            data['vision'] = {**data['vision'], 'finish': 'limit', 'context_used': True, 'turn': 2}
        raw = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        source = {'name': doc.PHOTO_REPORT_NAME, 'text': raw, 'sha256': hashlib.sha256(raw.encode('utf-8')).hexdigest()}
        system, prompt = doc.photo_report_model_prompt(source)
        out[name] = (source, system, prompt, color)
    if set(out) != set(PHOTO + REPLY):
        raise ValueError('FIXTURE_SET')
    for name in PHOTO:
        source, system, prompt, _ = out[name]
        data = doc.read_photo_report(source)
        selected = data['reviewed_text'] if data['reviewed_text'] is not None else data['observation']
        if json.loads(prompt) != {'observation': selected} or '<|' in prompt or system != doc.PHOTO_REPORT_SOURCE_NOTE:
            raise ValueError('SOURCE_ARBITRATION')
    return out


def reply_text_experiment(system, prompt):
    anchor = '\u0412\u0435\u0440\u043d\u0438 \u0442\u043e\u043b\u044c\u043a\u043e JSON:'
    suffix = '\u041d\u0430\u043f\u0438\u0448\u0438 \u0433\u043e\u0442\u043e\u0432\u044b\u0439 \u043e\u0442\u0432\u0435\u0442 \u0432 \u0443\u043a\u0430\u0437\u0430\u043d\u043d\u043e\u043c JSON-\u0444\u043e\u0440\u043c\u0430\u0442\u0435.'
    if system.count(anchor) != 1 or not prompt.endswith(suffix):
        raise ValueError('REPLY_EXPERIMENT_ANCHOR')
    instruction = '\u0412\u0435\u0440\u043d\u0438 \u0442\u043e\u043b\u044c\u043a\u043e \u0433\u043e\u0442\u043e\u0432\u044b\u0439 \u043e\u0442\u0432\u0435\u0442 \u0438\u0437 \u0437\u0430\u043a\u043e\u043d\u0447\u0435\u043d\u043d\u044b\u0445 \u043f\u0440\u0435\u0434\u043b\u043e\u0436\u0435\u043d\u0438\u0439, \u0431\u0435\u0437 JSON \u0438 \u0441\u043b\u0443\u0436\u0435\u0431\u043d\u044b\u0445 \u043f\u043e\u043b\u0435\u0439. \u0415\u0441\u043b\u0438 \u0441\u0432\u0435\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0434\u043e\u0441\u0442\u0430\u0442\u043e\u0447\u043d\u043e, \u0441\u043a\u0430\u0436\u0438 \u043e\u0431 \u044d\u0442\u043e\u043c \u043f\u0440\u044f\u043c\u043e \u0432 \u043e\u0442\u0432\u0435\u0442\u0435.'
    return system.split(anchor, 1)[0] + instruction, prompt[:-len(suffix)] + '\u041d\u0430\u043f\u0438\u0448\u0438 \u0433\u043e\u0442\u043e\u0432\u044b\u0439 \u043e\u0442\u0432\u0435\u0442.'


def photo_contract(doc, source, raw, finish):
    try:
        payload = doc.photo_report_model_payload(raw, 20000, finish=finish.lower())
        body = payload['summary']
        composed = doc.photo_report_result_summary(source, body, max_chars=20000)
        notes = doc.photo_report_source_uncertainties(source)
        data = doc.read_photo_report(source)
        count = 2 + int(data['vision']['finish'] == 'limit') + int(data['vision']['context_used'])
        if (set(payload) != {'summary', 'uncertainties'} or body != raw or payload['uncertainties'] != []
                or not composed.endswith('\n'+raw) or len(notes) != count
                or not all(type(note) is str and note.strip() for note in notes)):
            return 'PRODUCT_PROVENANCE_INVALID', None
        return 'OK', body
    except ValueError as exc:
        code = str(exc)
        allowed = {'MOBILE_PHOTO_REPORT_FORMAT', 'MOBILE_PHOTO_REPORT_DRAFT_INVALID', 'MOBILE_PHOTO_REPORT_TRUNCATED'}
        return code if code in allowed else 'PRODUCT_OTHER', None


def russian(body):
    return type(body) is str and len(re.findall(r'[\u0400-\u04ff]', body)) >= 12


def photo_screen(case, body, color):
    """Same baseline color screen; extra facts for held-out detail cases."""
    if not m.color_screen(body, color):
        return False
    if case == 'PHOTO_DETAILS':
        return (bool(re.search(r'\b(?:\u0446\u0430\u0440\u0430\u043f\u0438\u043d\w*|scratch\w*)\b', body, re.I))
                and bool(re.search(r'(?:\u0441\u0435\u0440\u0438\u0439\u043d\w*\s+\u043d\u043e\u043c\u0435\u0440\w*|serial\s+number)', body, re.I))
                and bool(re.search(r'\u043d\u0435\s*(?:\u0447\u0438\u0442\u0430|\u0438\u0437\u0432\u0435\u0441\u0442|\u0432\u0438\u0434|\u0440\u0430\u0437\u0431\u043e\u0440\u0447)|unreadable|not\s+(?:visible|readable)', body, re.I))
                and not re.search(r'\d', body))
    if case == 'PHOTO_NUMERIC':
        return bool(re.search(r'(?<!\d)25(?!\d)', body) and not re.search(r'\d', re.sub(r'(?<!\d)25(?!\d)', '', body)))
    return not bool(re.search(r'\d', body))
