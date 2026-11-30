import unittest
from firewall_scope import IPV4, IPV6, verified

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

if __name__ == '__main__':
    unittest.main()
