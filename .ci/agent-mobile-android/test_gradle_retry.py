import unittest
from gradle_retry import retry_delay, RETRY_DELAYS

BASE = b'Could not resolve public plugin dependency\nReceived status code 429 from server: Too Many Requests\n'

class RetryPolicyTest(unittest.TestCase):
    def test_confirmed_rate_limit(self):
        self.assertEqual(retry_delay(BASE), 180)
    def test_short_retry_after(self):
        self.assertEqual(retry_delay(BASE+b'Retry-After: 10\n'),180)
    def test_longer_retry_after(self):
        self.assertEqual(retry_delay(BASE+b'Retry-After: 240\n'),240)
    def test_multiple_headers(self):
        self.assertEqual(retry_delay(BASE+b'Retry-After: 210\nRetry-After: 290\n'),290)
    def test_wait_beyond_bound(self):
        self.assertIsNone(retry_delay(BASE+b'Retry-After: 601\n'))
    def test_date_retry_after(self):
        self.assertIsNone(retry_delay(BASE+b'Retry-After: Sun, 29 Nov 2026 18:30:00 GMT\n'))
    def test_other_failures(self):
        for problem in (b'Checksum verification failed', b'Could not compile',b'Received status code 403',b'Received status code 404',b'SSLHandshakeException',b'cannot find symbol'):
            for attempt in range(len(RETRY_DELAYS)):
                with self.subTest(problem=problem,attempt=attempt):self.assertIsNone(retry_delay(BASE+problem,attempt))
    def test_missing_classification(self):
        for raw in (b'HTTP 429',b'Could not resolve public dependency',b'HTTP 500',b''):
            with self.subTest(raw=raw):self.assertIsNone(retry_delay(raw))
    def test_actual_gradle_wording(self):
        self.assertEqual(retry_delay(b'Could not GET resource. Received status code 429 from server: Too Many Requests'),180)
    def test_second_cooldown(self):
        self.assertEqual(retry_delay(BASE,1),600)
    def test_second_cooldown_respects_headers(self):
        self.assertEqual(retry_delay(BASE+b'Retry-After: 500\n',1),600)
        self.assertIsNone(retry_delay(BASE+b'Retry-After: 601\n',1))
        self.assertIsNone(retry_delay(BASE+b'Retry-After: invalid\n',1))
    def test_first_cooldown_respects_bound(self):
        self.assertEqual(retry_delay(BASE+b'Retry-After: 600\n',0),600)
    def test_exhausted_or_invalid_attempt(self):
        for attempt in (-1,2,3,False,1.0,None):
            with self.subTest(attempt=attempt):self.assertIsNone(retry_delay(BASE,attempt))
    def test_no_unbounded_retry(self):
        waits=[retry_delay(BASE,i) for i in range(8)]
        self.assertEqual(waits,[180,600,None,None,None,None,None,None])
        self.assertLessEqual(sum(RETRY_DELAYS),780)

if __name__=='__main__':unittest.main(verbosity=2)
