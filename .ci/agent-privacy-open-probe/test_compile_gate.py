import unittest
from compile_gate import compile_locations


class CompileGate(unittest.TestCase):
    def test_exact_relative_coordinates(self):
        log = ('error[E0689]: private message\n'
               '  --> examples\\privacy_webview_open_probe.rs:43:24\n'
               '  --> src/browser_native_open_diagnostic.rs:7:2\n'
               '  --> examples/privacy_webview_open_probe.rs:43:24\n')
        self.assertEqual(compile_locations(log), [('NATIVE_DIAGNOSTIC', 7, 2), ('PROBE', 43, 24)])

    def test_reject_unrecognized_or_unbounded(self):
        log = ('  --> C:\\private\\examples\\privacy_webview_open_probe.rs:1:1\n'
               '  --> ../examples/privacy_webview_open_probe.rs:1:1\n'
               '  --> src/private.rs:1:1\n'
               '  --> examples/privacy_webview_open_probe.rs:0:1\n'
               '  --> examples/privacy_webview_open_probe.rs:1:4097\n'
               '  --> examples/privacy_webview_open_probe.rs:100001:1\n'
               '  --> examples/privacy_webview_open_probe.rs:1:1 extra\n')
        self.assertEqual(compile_locations(log), [])

    def test_limit(self):
        log = '\n'.join(f' --> examples/privacy_webview_open_probe.rs:{i}:1' for i in range(1, 50))
        self.assertEqual(len(compile_locations(log)), 12)
