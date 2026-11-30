"""Output-shape diagnosis; never log source text or generated content."""
import json
import re
import unicodedata

SEEDS = (1, 7, 17, 41, 73, 101)
PHOTO_CASES = ('PHOTO_RED', 'PHOTO_BLUE', 'PHOTO_CORRECTION')
REPLY_CASES = ('REPLY_KNOWN', 'REPLY_UNKNOWN')
MODES = ('FREE_JSON', 'GRAMMAR_JSON', 'PLAIN_TEXT')


def matrix():
    return [(case, mode, seed) for case in (*PHOTO_CASES, *REPLY_CASES)
            for mode in MODES if mode != 'PLAIN_TEXT' or case in PHOTO_CASES
            for seed in SEEDS]


class Duplicate(ValueError):
    pass


class NonFinite(ValueError):
    pass


def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Duplicate()
        out[key] = value
    return out


def reject_constant(_):
    raise NonFinite()


def shape(raw, finish):
    """Classify independently; actual product parser is checked separately."""
    if type(raw) is not str:
        return 'NON_TEXT'
    text = raw.strip()
    if not text:
        return 'EMPTY'
    fence = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', text, re.I | re.S)
    if fence:
        text = fence.group(1).strip()
    if not text.startswith(('{', '[')):
        return 'NON_JSON_PREFIX'
    try:
        parsed = json.loads(text, object_pairs_hook=unique, parse_constant=reject_constant)
        json.dumps(parsed, ensure_ascii=False, allow_nan=False).encode('utf-8', 'strict')
    except Duplicate:
        return 'DUPLICATE_KEY'
    except NonFinite:
        return 'NON_FINITE'
    except UnicodeError:
        return 'INVALID_UNICODE'
    except json.JSONDecodeError as exc:
        if exc.msg == 'Extra data':
            return 'TRAILING_TEXT'
        return 'SYNTAX_AT_LIMIT' if finish == 'LIMIT' else 'JSON_SYNTAX'
    except (ValueError, RecursionError):
        return 'JSON_INVALID'
    return 'OBJECT' if type(parsed) is dict else 'NON_OBJECT'


def visible_body(text):
    if type(text) is not str:
        return False
    try:
        count = len(text.encode('utf-16-le', 'strict')) // 2
    except UnicodeError:
        return False
    visible = ''.join(c for c in text if not c.isspace() and unicodedata.category(c) != 'Cf')
    return (12 <= count <= 4000 and bool(visible) and visible.casefold() not in
            ('...', '\u2026', '\u0442\u0435\u043a\u0441\u0442\u043e\u0442\u0447\u0451\u0442\u0430', '\u0433\u043e\u0442\u043e\u0432\u044b\u0439\u0442\u0435\u043a\u0441\u0442\u043e\u0442\u0447\u0451\u0442\u0430') and
            not text.lstrip().startswith(('{', '[', '```')) and
            not re.search(r'draft_artifacts|action_candidates|evidence_refs|```', text, re.I) and
            all(c in '\t\r\n' or ord(c) >= 32 and ord(c) != 127 for c in text))


def color_screen(body, color):
    """Narrow lexical witness only, not semantic correctness or acceptance."""
    if not visible_body(body):
        return False
    red = bool(re.search(r'\b(?:red|\u043a\u0440\u0430\u0441\u043d\w*)\b', body, re.I))
    blue = bool(re.search(r'\b(?:blue|\u0441\u0438\u043d(?:\u0438\u0439|\u044f\u044f|\u0435\u0435|\u0435\u0433\u043e|\u0435\u0439|\u0438\u043c|\u044e\u044e|\u0438\u0435|\u0438\u0445|\u0438\u043c\u0438|\u0435\u043c)|\u0433\u043e\u043b\u0443\u0431\w*)\b', body, re.I))
    return (red and not blue) if color == 'red' else (blue and not red)


def report_contract(module, raw):
    try:
        out = module.photo_report_model_payload(raw, 20000)
    except ValueError as exc:
        code = str(exc)
        allowed = {'MOBILE_PHOTO_REPORT_FORMAT', 'MOBILE_PHOTO_REPORT_DRAFT_MISSING',
                   'MOBILE_PHOTO_REPORT_DRAFT_INVALID', 'MOBILE_PHOTO_REPORT_UNCERTAINTIES_INVALID'}
        return (code if code in allowed else 'PRODUCT_OTHER', None)
    return ('OK', out['summary'])


def reply_contract(module, raw):
    parsed = module.parse_reply_model_json(raw, 20000)
    if parsed is None:
        return ('MOBILE_REPLY_FORMAT', None)
    drafts = parsed.get('draft_artifacts')
    if type(drafts) is not list:
        return ('MOBILE_REPLY_DRAFT_MISSING', None)
    for item in drafts[:50]:
        if module.valid_reply_artifact(item):
            return ('OK', item.strip())
    return ('MOBILE_REPLY_DRAFT_MISSING', None)
