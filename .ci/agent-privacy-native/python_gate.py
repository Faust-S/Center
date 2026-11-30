"""Private subprocess reports only ordinal test results and fixed error classes."""
import contextlib
import io
import json
import sys
import unittest

GROUPS = ('test_privacy_proxy_transport', 'test_privacy_proxy_connection', 'test_privacy_desktop_commands',
          'test_privacy_proxy_forget', 'test_privacy_proxy_probe', 'test_privacy_probe_commands',
          'test_browser_proxy_gateway', 'test_browser_proxy_lease', 'test_browser_proxy_host_lifecycle',
          'test_native_proxy_qualification_fixture', 'test_browser_native_proxy_contract',
          'test_browser_privacy_partition', 'test_browser_partition_transport', 'test_browser_helper_lifetime')
EXPECTED_COUNTS = (17, 13, 6, 4, 9, 2, 15, 9, 19, 26, 12, 12, 4, 4)
EXPECTED_COUNT = sum(EXPECTED_COUNTS)
KINDS = ('ASSERTION', 'IMPORT', 'TLS', 'TIMEOUT', 'RESET', 'REFUSED', 'PERMISSION', 'OS', 'VALUE', 'OTHER', 'SKIP')


def category(error):
    import ssl
    exc = error[1]
    for cls, kind in ((AssertionError, 'ASSERTION'), (ImportError, 'IMPORT'),
                      (ssl.SSLError, 'TLS'), (TimeoutError, 'TIMEOUT'),
                      (ConnectionResetError, 'RESET'), (ConnectionRefusedError, 'REFUSED'),
                      (PermissionError, 'PERMISSION'), (OSError, 'OS'), (ValueError, 'VALUE')):
        if isinstance(exc, cls):
            return kind
    return 'OTHER'


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


class Results(unittest.TestResult):
    def __init__(self, suite):
        super().__init__()
        self.ordinals = {id(case): n for n, case in enumerate(flatten(suite), 1)}
        self.issues = []

    def record(self, test, kind):
        # A setUpClass/tearDownClass error is ordinal zero; never print a name.
        self.issues.append([self.ordinals.get(id(test), 0), kind])

    def addError(self, test, err):
        super().addError(test, err)
        self.record(test, category(err))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.record(test, category(err))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.record(test, 'SKIP')

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.record(test, 'OTHER')

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.record(test, 'OTHER')

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.record(test, category(err))


def execute(groups=GROUPS):
    rows = []
    # No private output reaches the receipt. Keep the output discarded, not
    # appended to a public log. The parent also captures subprocess stderr.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        for group in groups:
            suite = unittest.TestLoader().loadTestsFromName(group)
            result = Results(suite)
            suite.run(result)
            rows.append({'count': result.testsRun, 'issues': result.issues})
    return rows


def main():
    try:
        rows = execute()
        print(json.dumps({'groups': rows}, separators=(',', ':')))
        return 0 if tuple(r['count'] for r in rows) == EXPECTED_COUNTS and not any(r['issues'] for r in rows) else 1
    except Exception:
        # No exception text even on runner failure.
        print('{"runner_error":true}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
