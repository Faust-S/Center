import unittest
from gradle_retry import retry_delay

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
        self.assertIsNone(retry_delay(BASE+b'Retry-After: 600\n'))
    def test_date_retry_after(self):
        self.assertIsNone(retry_delay(BASE+b'Retry-After: Sun, 29 Nov 2026 18:30:00 GMT\n'))
    def test_other_failures(self):
        for problem in (b'Checksum verification failed', b'Could not compile',b'Received status code 403',b'Received status code 404',b'SSLHandshakeException',b'cannot find symbol'):
            with self.subTest(problem=problem):self.assertIsNone(retry_delay(BASE+problem))
    def test_missing_classification(self):
        for raw in (b'HTTP 429',b'Could not resolve public dependency',b'HTTP 500',b''):
            with self.subTest(raw=raw):self.assertIsNone(retry_delay(raw))
    def test_actual_gradle_wording(self):
        self.assertEqual(retry_delay(b'Could not GET resource. Received status code 429 from server: Too Many Requests'),180)

if __name__=='__main__':unittest.main(verbosity=2)
