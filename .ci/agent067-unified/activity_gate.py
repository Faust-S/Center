"""Qualification-only original Activity source and real local model gate.
All generated source and raw test output stay in the disposable private runner."""
import json,re,xml.etree.ElementTree as ET
from qualify import status
ACTIVITY='173002a585438615a2695e9beb4ada54fe4c83f2'
ACTIVITY_TREE='856d5723025a98e5592c266021af0b1097f6b71e'
ACTIVITY_FILES=(
    'tests/test_activity_routine_source.py',
    'tests/test_activity_personal_extraction.py',
    'tests/test_activity_d05_extraction.py',
    'tests/test_activity_d05_compact.py',
)
REAL_TEST='tests/test_activity_d05_real_local_model.py'


def activity_source_checks(q,py):
    if not all(name in q.files for name in (*ACTIVITY_FILES,REAL_TEST,
            'qualification/activity/owner-review-bridge.mjs')):
        status('ACTIVITY_SOURCE_CATALOGUE','FAIL');return False
    owner=q.root/'activity-owner';owner.mkdir()
    for label,args in (
        ('ACTIVITY_INIT',['git','init','-q']),
        ('ACTIVITY_FETCH',['git','fetch','--no-tags','--depth','1','https://github.com/Faust-S/knowledge.git',ACTIVITY]),
        ('ACTIVITY_CHECKOUT',['git','checkout','--detach','-q',ACTIVITY])):
        if q.run(label,args,cwd=owner,timeout=480)[0]:return False
    checks=(('HEAD',ACTIVITY),('HEAD^{tree}',ACTIVITY_TREE))
    for revision,expected in checks:
        code,value=q.run('ACTIVITY_PIN_READ',['git','rev-parse',revision],cwd=owner,report=False)
        if code or value.strip()!=expected:
            status('ACTIVITY_PIN','FAIL');return False
    lock=json.loads((q.src/'config/public-module-sources.json').read_text(encoding='utf-8'))
    entries=[entry for entry in lock['modules'] if entry['id']=='activity']
    if len(entries)!=1 or entries[0]['revision']!=ACTIVITY or entries[0]['repository']!='Faust-S/knowledge' or len(entries[0]['paths'])!=12:
        status('ACTIVITY_SOURCE_LOCK','FAIL');return False
    status('ACTIVITY_PIN','PASS')
    stage_env=dict(q.env)
    stage_env['IWXA_PUBLIC_CHECKOUTS']=json.dumps({'activity':str(owner)})
    if q.run('ACTIVITY_ORIGINAL_STAGE',['node','scripts/prepare-public-modules.mjs','--only-activity'],
            env=stage_env,timeout=240)[0]:return False
    if q.run('ACTIVITY_ORIGINAL_STAGE_CHECK',['node','scripts/prepare-public-modules.mjs','--only-activity','--check'],
            env=stage_env,timeout=120)[0]:return False
    q.env['IWXA_ACTIVITY_PUBLIC_ROOT']=str(owner)
    q.env['IWXA_ACTIVITY_OWNER_BRIDGE']='1'
    q.env['IWXA_PUBLIC_CHECKOUTS']=stage_env['IWXA_PUBLIC_CHECKOUTS']
    if q.run('ACTIVITY_PYTHON_SYNTAX',[py,'-m','py_compile','runtime/activity_personal_extraction.py',
        'runtime/activity_d05_compact.py','runtime/activity_d05_extraction.py','runtime/activity_contextual_request.py',
        *ACTIVITY_FILES,REAL_TEST],timeout=120)[0]:return False
    return q.pytest('ACTIVITY_ORIGINAL_TASK_CYCLE',py,list(ACTIVITY_FILES),native=True,timeout=1200)


def genuine_local_model(q,py):
    env=dict(q.env)
    env['IWXA_ACTIVITY_REAL_LOCAL_MODEL']='1'
    report=q.logs/'activity-real-local-model.xml'
    code,data=q.run('ACTIVITY_REAL_LOCAL_MODEL',[py,'-m','pytest','-q','-s','--tb=short',
        '-p','no:cacheprovider','--basetemp',q.root/'activity-real-scratch',REAL_TEST,
        '-o','junit_family=xunit1','--junitxml='+str(report)],env=env,timeout=2400,report=False)
    stages={'START','EXACT_SOURCE_READY','PINNED_RUNTIME_READY','PINNED_MODEL_ACTIVE','SMOKE_PASS',
        'TASK_REQUEST_READY','REAL_ORIGINAL_RESULT_SAVED','STRUCTURED_MODEL_RESULT',
        'PUBLIC_VALIDATION_COMPLETE','ORIGINAL_COLD_READBACK_PASS','STRUCTURAL_PRODUCT_PASS'}
    observed=[]
    schemas=[]
    numbers={'ELAPSED_MS','FIELD_COUNT','DIRECT_FIELD_COUNT','MODEL_FIELD_COUNT','NONMISSING_COUNT',
        'SOURCE_SUPPORTED_COUNT','DIRECTLY_DECLARED_COUNT','DIRECTLY_DECLARED_NONMISSING_COUNT',
        'DIRECT_REFERENCE_COUNT','PROPOSED_COUNT','MISSING_COUNT','RECORDED_REPORT_COUNT','RECORDED_LESSON_REF_COUNT'}
    for line in data.splitlines():
        line=line.strip()
        m=re.fullmatch(r'ACTIVITY_LOCAL_MODEL_STAGE=([A-Z_]+)',line)
        if m and m[1] in stages:
            observed.append(m[1]);status('ACTIVITY_LOCAL_MODEL_STAGE',m[1])
        if line=='ACTIVITY_LOCAL_MODEL_SCHEMA=PASS':
            schemas.append(True);status('ACTIVITY_LOCAL_MODEL_SCHEMA','PASS')
        m=re.fullmatch(r'ACTIVITY_LOCAL_MODEL_([A-Z_]+)=([0-9]{1,10})',line)
        if m and m[1] in numbers:status('ACTIVITY_LOCAL_MODEL_'+m[1],int(m[2]))
        m=re.fullmatch(r'ACTIVITY_LOCAL_MODEL_(PRODUCT_CONSTRUCTED|TECHNICAL_CONTROLS_PRESERVED)=(YES|NO)',line)
        if m:status('ACTIVITY_LOCAL_MODEL_'+m[1],m[2])
        m=re.fullmatch(r'ACTIVITY_LOCAL_MODEL_FIELD=(title|purpose|inputs|outputs|applicability|adaptation_guidance|local_context_guidance):(SOURCE_SUPPORTED|PROPOSED|MISSING):([0-8])',line)
        if m:status('ACTIVITY_LOCAL_MODEL_FIELD',':'.join(m.groups()))
    try:
        cases=list(ET.parse(report).iter('testcase'))
        good=(code==0 and len(cases)==1 and not any(c.find(tag) is not None for c in cases
            for tag in ('failure','error','skipped')) and set(observed)==stages and len(observed)==len(stages)
            and schemas==[True])
    except (OSError,ValueError,ET.ParseError):
        good=False
    q.results['ACTIVITY_REAL_LOCAL_MODEL']=good
    status('ACTIVITY_REAL_LOCAL_MODEL','PASS' if good else 'FAIL')
    if not good:
        q.diagnostics('ACTIVITY_REAL_LOCAL_MODEL',data)
        for marker in ('activity_d05_real_compact_coverage','activity_d05_real_model_pin_changed',
            'activity_d05_real_runtime_unverified','activity_d05_real_model_unverified',
            'activity_d05_real_public_evaluation_failed','activity_d05_real_product_incomplete',
            'activity_d05_real_known_facts_missing','activity_d05_real_direct_grounding_incomplete',
            'activity_d05_real_recorded_lesson_missing','activity_d05_compact_field_coverage',
            'activity_d05_compact_reference_invalid','activity_d05_compact_field_invalid',
            'activity_d05_compact_field_invalid:ARRAY','activity_d05_compact_field_invalid:VARIANT',
            'activity_d05_compact_field_invalid:MISSING_REASON','activity_d05_compact_field_invalid:VALUE',
            'activity_d05_compact_field_invalid:PROPOSED_REASON','activity_d05_compact_generation_binding',
            'activity_d05_compact_schema_limit','activity_d05_real_native_schema_missing',
            'activity_d05_real_native_schema_invalid','warm_engine_start_failed','warm_engine_response_invalid',
            'basic_runtime_response_schema_invalid'):
            if marker in data:status('ACTIVITY_REAL_LOCAL_MODEL_CODE',marker)
    return good
