import json
import unittest
from probe_gate import CASES, read_case, classify, reached_creation

def row(case,fail=False):
    return {'schema':'IWXA_WEBVIEW_OPEN_PROBE/1','case':case,'profile_utf16_chars':233 if case.startswith('long') else 160,
            'stage':'create' if fail else 'closed','status':'FAIL' if fail else 'PASS',
            'layer':'webview2_hresult' if fail else 'none','hresult':0x80080005 if fail else None,
            'remaining_children':0}

def parse(case,fail=False,/,**changes):
    return read_case(b'IWXA_OPEN_PROBE '+json.dumps(row(case,fail)|changes).encode(),case,int(fail),True)

class ProbeGate(unittest.TestCase):
    def test_pass_fail(self):
        self.assertEqual(parse('short-proxy')['status'],'PASS')
        self.assertEqual(parse('long-proxy',True)['hresult'],'0x80080005')
    def test_no_private_or_bad_types(self):
        for change in ({'hresult':'C:/private'},{'hresult':True},{'layer':'private'},{'private':'data'},
                       {'remaining_children':2},{'profile_utf16_chars':160},{'stage':[]},{'case':'other'}):
            self.assertIsNone(parse('long-proxy',True,**change))
    def test_process_and_receipt_binding(self):
        raw=b'IWXA_OPEN_PROBE '+json.dumps(row('short-direct')).encode()
        for code,idle in ((1,True),(0,False),(False,True)):
            self.assertIsNone(read_case(raw,'short-direct',code,idle))
        self.assertIsNone(read_case(raw+b'\n'+raw,'short-direct',0,True))
        self.assertIsNone(read_case(raw+b' '*4097,'short-direct',0,True))
        self.assertIsNone(read_case(raw.replace(b'"case":',b'"case":"x","case":'),'short-direct',0,True))
    def test_matrix(self):
        self.assertEqual(classify({k:parse(k) for k in CASES}),'NOT_REPRODUCED')
        self.assertEqual(classify({k:parse(k,k.startswith('long')) for k in CASES}),'LENGTH_ASSOCIATED_IN_PROBE')
        self.assertEqual(classify({k:parse(k,k.endswith('proxy')) for k in CASES}),'PROXY_ARGUMENT_ASSOCIATED_IN_PROBE')
        self.assertEqual(classify({k:parse(k,True) for k in CASES}),'COMMON_CREATION_FAILURE_IN_PROBE')
        self.assertEqual(classify({k:parse(k,k=='long-proxy') for k in CASES}),'MIXED_OBSERVATIONS')
        self.assertEqual(classify({}),'NOT_CONFIRMED')

    def test_shell_or_dispatch_failure_is_not_a_measured_creation_case(self):
        shell={k:parse(k,True,stage='shell_load',layer='none',hresult=None) for k in CASES}
        self.assertEqual(reached_creation(shell),0)
        self.assertEqual(classify(shell),'SHELL_OR_DISPATCH_PREREQUISITE_FAILED')
        shell['short-direct']=parse('short-direct')
        self.assertEqual(reached_creation(shell),1)
        self.assertEqual(classify(shell),'INCOMPLETE_CREATION_MATRIX')
