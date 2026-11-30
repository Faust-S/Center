import unittest
from gradle_retry import retry_delay, native_input_retry_delay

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

class NativeInputRetryTests(unittest.TestCase):
    READY = b'LLAMA_ADAPTER_APPLIED=' + b'a'*64 + b'\n'

    def test_exact_native_gradle_limit(self):
        for ready in (self.READY, self.READY.replace(b'\n', b'\r\n')):
            self.assertEqual(native_input_retry_delay(ready+BASE+b'Error: LLAMA_PREPARE_FAILED: ./gradlew\n'),180)
            self.assertEqual(native_input_retry_delay(ready+BASE+b'Retry-After: 240\n'),240)

    def test_requires_single_adapter_receipt(self):
        for prefix in (b'', self.READY*2, b'LLAMA_ADAPTER_APPLIED=bad\n', b'prefix '+self.READY):
            with self.subTest(prefix=prefix):self.assertIsNone(native_input_retry_delay(prefix+BASE))

    def test_native_failure_is_not_a_rate_limit(self):
        for failure in (b'CMake Error at CMakeLists.txt:42',b'ninja: build stopped',b'fatal error: missing header',
                        b'undefined reference to symbol',b'LLAMA_SOURCE_PIN_MISMATCH',b'LLAMA_PREPARE_FAILED: git',
                        b'LLAMA_PREPARE_FAILED: worktree',b'LLAMA_AAR_BUILT='+b'b'*64,b'\ne: Example.kt:12:5 unexpected'):
            with self.subTest(failure=failure):self.assertIsNone(native_input_retry_delay(self.READY+BASE+failure))

    def test_inherited_retry_boundaries(self):
        for failure in (b'Retry-After: 301',b'Retry-After: unknown',b'Checksum verification failed',b'Could not compile',
                        b'HTTP 403',b'HTTP 404',b'SSLHandshakeException'):
            with self.subTest(failure=failure):self.assertIsNone(native_input_retry_delay(self.READY+BASE+failure))
        self.assertIsNone(native_input_retry_delay(self.READY+b'Could not resolve dependency\nHTTP 500'))
        self.assertIsNone(native_input_retry_delay(self.READY+b'HTTP 429'))

if __name__=='__main__':unittest.main(verbosity=2)
