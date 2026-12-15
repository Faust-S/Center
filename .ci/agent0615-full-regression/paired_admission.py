"""Read-only admission of the exact completed pre-version pair; no product acceptance."""
import hashlib
import json
import math
import os
import re
import urllib.request

SCOPE = 'AGENT0615_COMPLETE_SOURCE_NATIVE_COMPONENT_REGRESSION_ONLY'
WORKFLOW = '.github/workflows/agent0615-t4-paired.yml'
REPOSITORY = 'Faust-S/Center'
WITNESS = 'qualification/agent0615/w052-qualification-witness.json'
ROUTING_DIGEST = 'c449d33afa24aeb625a59f0bd2bdedfd7d4a6563190347e888c04f2165bf762a'
SHA_KEYS = ('agent', 'agentTree', 'subject', 'subjectTree', 'catalogueBlob', 'priorWitnessBlob',
            'integrationRequest', 'baseline', 'baselineTree', 'preversion', 'preversionTree')
ID_KEYS = ('integrationRun', 'pairedJob', 'desktopJob')
FALSE_KEYS = ('publish', 'productAccepted', 'independentAccepted')
METRICS = {*('SOURCE_' + str(i) for i in range(3, 18)), *('BATCH_' + str(i) for i in range(1, 25)),
           'CATALOG_24', 'PREVIEW_24', 'ASSESSMENT_24', 'COLD_CATALOG_24', 'COLD_PREVIEW_24',
           'COLD_ASSESSMENT_24', 'COLD_PYTHON_RSS_KIB_1', 'COLD_CHILD_RSS_KIB_1', 'COLD_58'}


def pin_valid(pin):
    return (type(pin) is dict and set(pin) == {*SHA_KEYS, *ID_KEYS, *FALSE_KEYS, 'routingDigest', 'scope'}
            and all(type(pin[k]) is str and re.fullmatch(r'[0-9a-f]{40}', pin[k]) for k in SHA_KEYS)
            and all(type(pin[k]) is int and pin[k] > 0 for k in ID_KEYS)
            and pin['pairedJob'] != pin['desktopJob']
            and pin['routingDigest'] == ROUTING_DIGEST and pin['scope'] == SCOPE
            and all(pin[k] is False for k in FALSE_KEYS))


def prior_run_valid(run, jobs, pin):
    try:
        if not pin_valid(pin) or not (run['id'] == pin['integrationRun']
                and run['head_sha'] == pin['integrationRequest'] and run['path'] == WORKFLOW
                and run['repository']['full_name'] == REPOSITORY and run['event'] == 'push'
                and run['status'] == 'completed' and run['conclusion'] == 'success' and run['run_attempt'] == 1
                and jobs['total_count'] == 2 and len(jobs['jobs']) == 2):
            return False
        expected = {pin['pairedJob']: 'paired', pin['desktopJob']: 'desktop'}
        return ({j['id']: j['name'] for j in jobs['jobs']} == expected
                and all(j['status'] == 'completed' and j['conclusion'] == 'success' for j in jobs['jobs']))
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def prior_pass(pin):
    token = os.environ.get('QUALIFICATION_READ_TOKEN', '')
    if not token or not pin_valid(pin):
        return False
    endpoint = 'https://api.github.com/repos/Faust-S/Center/actions/runs/' + str(pin['integrationRun'])
    def read(url):
        request = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token,
                                                       'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    return prior_run_valid(read(endpoint), read(endpoint + '/jobs?per_page=100'), pin)


def prior_witness_valid(raw, pin):
    try:
        if not pin_valid(pin) or type(raw) is not bytes or not 0 < len(raw) <= 1_000_000:
            return False
        if hashlib.sha1(('blob ' + str(len(raw)) + '\0').encode('ascii') + raw).hexdigest() != pin['priorWitnessBlob']:
            return False
        w = json.loads(raw)
        p, d, s, o = w['paired'], w['desktop'], w['source'], w['observer']['repinned']
        if not (w['schema'] == 'IWXA_AGENT0615_W052_OBSERVER_AND_PAIRED_RESULT/1'
                and s['version'] == '0.6.15' and s['subject'] == pin['subject'] and s['subjectTree'] == pin['subjectTree']
                and s['preversionBenchmarkCommit'] == pin['preversion'] and s['otherExecutableSourceChanges'] == 0
                and p['repository'] == REPOSITORY and p['run'] == pin['integrationRun']
                and p['request'] == pin['integrationRequest'] and p['job'] == pin['pairedJob']
                and p['workflow'] == WORKFLOW and p['attempt'] == 1 and p['status'] == 'completed' and p['conclusion'] == 'success'
                and (p['research'], p['syntheses'], p['coldObjects'], p['limitSeconds']) == (17, 24, 58, 1800)
                and p['originalNodeChecks']['counts'] == [75, 149] and p['originalNodeChecks']['passed'] == 224
                and all(p[k] == 'PASS' for k in ('exactPair', 'bothAbsolute', 'comparative', 'cleanup'))):
            return False
        for name, commit, tree in (('baseline', 'baseline', 'baselineTree'), ('candidate', 'preversion', 'preversionTree')):
            side = p[name]
            seconds = side['elapsedSeconds']
            if not (side['commit'] == pin[commit] and side['tree'] == pin[tree]
                    and type(seconds) in (int, float) and math.isfinite(seconds) and 0 < seconds <= 1800
                    and side['functional'] == side['performance'] == 'PASS'
                    and (side['passed'], side['failed'], side['skipped'], side['witnessCount']) == (1, 0, 0, 48)
                    and set(side['witnesses']) == METRICS
                    and all(type(v) is int and v >= 0 for v in side['witnesses'].values())):
                return False
        a, b = p['baseline']['elapsedSeconds'], p['candidate']['elapsedSeconds']
        return (b <= a and p['deltaSeconds'] == round(b - a, 3) and p['deltaPercent'] == round((b/a - 1)*100, 3)
                and d['job'] == pin['desktopJob'] and d['source'] == pin['preversion']
                and (d['passed'], d['failed'], d['skipped'], d['cancelled'], d['todo']) == (194, 0, 0, 0, 0)
                and d['typescript'] == '5.9.3' and d['strict'] == d['coreVite'] == d['cleanup'] == 'PASS'
                and (o['passed'], o['failed'], o['skipped']) == (12, 0, 0)
                and o['realInstalledReadback'] == 'NOT_RUN'
                and w['qualification']['productAccepted'] is False)
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        return False


def prior_witness(root, pin):
    return prior_witness_valid((root / WITNESS).read_bytes(), pin)
