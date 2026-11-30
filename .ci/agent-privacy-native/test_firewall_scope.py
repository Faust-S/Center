import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from firewall_scope import IPV4, IPV6, verified, check_input

class ScopeTests(unittest.TestCase):
    def test_exact_ipv4(self):
        self.assertTrue(verified('IPV4', list(IPV4)))
    def test_exact_ipv6(self):
        self.assertTrue(verified('IPV6', list(IPV6)))
    def test_normalized_ranges_and_masks(self):
        self.assertTrue(verified('IPV4', ['0.0.0.0-126.255.255.255','128.0.0.0/128.0.0.0']))
        self.assertTrue(verified('IPV6', ['::/0']))
    def test_missing_and_extra_addresses_rejected(self):
        for family, values in [('IPV4', list(IPV4[:-1])), ('IPV4', list(IPV4)+['127.0.0.0/8']), ('IPV6', ['::/1']), ('IPV6', list(IPV6)+['127.0.0.1'])]:
            with self.subTest(family=family, values=values):
                self.assertFalse(verified(family, values))
    def test_ambiguous_and_wrong_family_rejected(self):
        for values in ([], ['Any'], ['Internet'], ['1.0.0.1/8'], ['1.2.3.4-::1'], ['10.0.0.2-10.0.0.1'], ['fe80::1%12'], [None], '0.0.0.0/0'):
            with self.subTest(values=values):
                self.assertFalse(verified('IPV4', values))
        self.assertFalse(verified('OTHER', list(IPV4)))
    def test_order_independence(self):
        self.assertTrue(verified('IPV4', list(reversed(IPV4))+[IPV4[0]]))

    def test_diagnostic_classes(self):
        self.assertEqual(check_input('IPV4', json.dumps(list(IPV4))), 0)
        self.assertEqual(check_input('IPV4', json.dumps(['Any'])), 2)
        self.assertEqual(check_input('IPV4', json.dumps(list(IPV4[:-1]))), 3)
        self.assertEqual(check_input('IPV4', 'not-json'), 4)
        self.assertEqual(check_input('IPV4', ' '*32769), 4)

    def test_local_any_is_valid_only_alone(self):
        for family in ('LOCAL_IPV4', 'LOCAL_IPV6'):
            self.assertTrue(verified(family, ['Any']))
            self.assertTrue(verified(family, ['any']))
            self.assertFalse(verified(family, 'Any'))
            self.assertFalse(verified(family, ['Any', '127.0.0.1']))
            self.assertFalse(verified(family, ['LocalSubnet']))
            self.assertFalse(verified(family, []))

    def test_local_numeric_full_coverage(self):
        for family, values in (
                ('LOCAL_IPV4', ['0.0.0.0/0']),
                ('LOCAL_IPV4', ['0.0.0.0-255.255.255.255']),
                ('LOCAL_IPV4', ['0.0.0.0/1', '128.0.0.0/1']),
                ('LOCAL_IPV6', ['::/0']),
                ('LOCAL_IPV6', ['::/1', '8000::/1']),
                ('LOCAL_IPV6', ['::/0', '0.0.0.0/0'])):
            with self.subTest(family=family, values=values):
                self.assertTrue(verified(family, values))

    def test_local_narrow_or_wrong_family_rejected(self):
        for family, values in (
                ('LOCAL_IPV4', ['127.0.0.0/8']),
                ('LOCAL_IPV4', ['::/0']),
                ('LOCAL_IPV4', ['0.0.0.0/1']),
                ('LOCAL_IPV6', ['::1']),
                ('LOCAL_IPV6', ['0.0.0.0/0']),
                ('LOCAL_IPV6', ['::/1']),
                ('LOCAL_IPV4', ['0.0.0.0/0', '::1'])):
            with self.subTest(family=family, values=values):
                self.assertEqual(check_input(family, json.dumps(values)), 3)
        self.assertEqual(check_input('LOCAL_IPV4', json.dumps(['Any', '127.0.0.1'])), 2)
        # The unrestricted token must never validate as a remote block scope.
        self.assertFalse(verified('IPV4', ['Any']))
        self.assertFalse(verified('IPV6', ['Any']))

    def test_file_transport_with_spaces_and_bom(self):
        script = Path(__file__).with_name('firewall_scope.py')
        with tempfile.TemporaryDirectory(prefix='scope test ') as d:
            path = Path(d)/'filter data.json'
            for text, code in ((json.dumps(list(IPV4)), 0), (json.dumps(['Any']), 2),
                               (json.dumps(list(IPV4[:-1])), 3), ('bad', 4)):
                path.write_text(text, encoding='utf-8-sig')
                result = subprocess.run([sys.executable, str(script), 'IPV4', '--file', str(path)],
                                        capture_output=True, check=False)
                self.assertEqual(result.returncode, code)
                self.assertEqual(result.stdout, b'')
                self.assertEqual(result.stderr, b'')

if __name__ == '__main__':
    unittest.main()
