import hashlib
import json
import unittest
from paired_admission import METRICS, REPOSITORY, ROUTING_DIGEST, SCOPE, SHA_KEYS, WORKFLOW, pin_valid, prior_run_valid, prior_witness_valid


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.pin = {**{key: f'{i+1:040x}' for i, key in enumerate(SHA_KEYS)},
                    'integrationRun': 1, 'pairedJob': 2, 'desktopJob': 3,
                    'publish': False, 'productAccepted': False, 'independentAccepted': False,
                    'routingDigest': ROUTING_DIGEST, 'scope': SCOPE}
        p = self.pin
        self.run = dict(id=1, head_sha=p['integrationRequest'], path=WORKFLOW, repository={'full_name': REPOSITORY},
                        event='push', status='completed', conclusion='success', run_attempt=1)
        self.jobs = {'total_count': 2, 'jobs': [dict(id=2, name='paired', status='completed', conclusion='success'),
                                                 dict(id=3, name='desktop', status='completed', conclusion='success')]}
        def side(commit, tree, seconds):
            return dict(commit=p[commit], tree=p[tree], elapsedSeconds=seconds, functional='PASS', performance='PASS',
                        passed=1, failed=0, skipped=0, witnessCount=48, witnesses={key: 1 for key in METRICS})
        self.w = {'schema': 'IWXA_AGENT0615_W052_OBSERVER_AND_PAIRED_RESULT/1',
                  'source': {'version': '0.6.15', 'subject': p['subject'], 'subjectTree': p['subjectTree'],
                             'preversionBenchmarkCommit': p['preversion'], 'otherExecutableSourceChanges': 0},
                  'paired': dict(repository=REPOSITORY, run=1, request=p['integrationRequest'], job=2, workflow=WORKFLOW,
                                 attempt=1, status='completed', conclusion='success', research=17, syntheses=24,
                                 coldObjects=58, limitSeconds=1800, originalNodeChecks={'counts': [75, 149], 'passed': 224},
                                 exactPair='PASS', bothAbsolute='PASS', comparative='PASS', cleanup='PASS',
                                 baseline=side('baseline', 'baselineTree', 1000), candidate=side('preversion', 'preversionTree', 990),
                                 deltaSeconds=-10, deltaPercent=-1),
                  'desktop': dict(job=3, source=p['preversion'], passed=194, failed=0, skipped=0, cancelled=0, todo=0,
                                  typescript='5.9.3', strict='PASS', coreVite='PASS', cleanup='PASS'),
                  'observer': {'repinned': dict(passed=12, failed=0, skipped=0, realInstalledReadback='NOT_RUN')},
                  'qualification': {'productAccepted': False}}

    def raw(self, repin=True):
        raw = json.dumps(self.w).encode()
        if repin:
            self.pin['priorWitnessBlob'] = hashlib.sha1(('blob ' + str(len(raw)) + '\0').encode() + raw).hexdigest()
        return raw

    def check(self):
        return prior_witness_valid(self.raw(), self.pin)

    def test_exact(self):
        self.assertTrue(pin_valid(self.pin))
        self.assertTrue(prior_run_valid(self.run, self.jobs, self.pin))
        self.assertTrue(self.check())
        self.assertEqual(len(METRICS), 48)

    def test_pin_schema(self):
        for key, value in [('publish', True), ('integrationRun', True), ('pairedJob', 3), ('scope', 'other'), ('agent', 'bad')]:
            with self.subTest(key=key):
                self.assertFalse(pin_valid({**self.pin, key: value}))
        self.assertFalse(pin_valid({**self.pin, 'extra': 1}))

    def test_run_identity(self):
        for key, value in [('id', 2), ('head_sha', 'other'), ('path', 'other'), ('event', 'workflow_dispatch'),
                           ('run_attempt', 2), ('status', 'in_progress'), ('conclusion', 'failure')]:
            with self.subTest(key=key):
                self.assertFalse(prior_run_valid({**self.run, key: value}, self.jobs, self.pin))

    def test_both_jobs(self):
        self.jobs['jobs'][0]['conclusion'] = 'failure'
        self.assertFalse(prior_run_valid(self.run, self.jobs, self.pin))
        self.jobs['jobs'][0]['conclusion'] = 'success'
        self.jobs['jobs'][1]['id'] = 2
        self.assertFalse(prior_run_valid(self.run, self.jobs, self.pin))

    def test_digest(self):
        self.raw()
        self.w['paired']['deltaSeconds'] = -11
        self.assertFalse(prior_witness_valid(self.raw(False), self.pin))

    def test_wrong_version_source(self):
        self.w['source']['subject'] = self.pin['preversion']
        self.assertFalse(self.check())

    def test_comparative_review_is_not_pass(self):
        self.w['paired']['comparative'] = 'REVIEW_REQUIRED'
        self.assertFalse(self.check())

    def test_slow_candidate(self):
        self.w['paired']['candidate']['elapsedSeconds'] = 1801
        self.assertFalse(self.check())

    def test_positive_delta(self):
        self.w['paired']['candidate']['elapsedSeconds'] = 1001
        self.w['paired']['deltaSeconds'], self.w['paired']['deltaPercent'] = 1, .1
        self.assertFalse(self.check())

    def test_incomplete_witnesses(self):
        del self.w['paired']['baseline']['witnesses']['COLD_58']
        self.assertFalse(self.check())

    def test_desktop_incomplete(self):
        self.w['desktop']['skipped'] = 1
        self.assertFalse(self.check())

    def test_no_product_acceptance(self):
        self.w['qualification']['productAccepted'] = True
        self.assertFalse(self.check())


if __name__ == '__main__':
    unittest.main()
