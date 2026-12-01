import json
import tempfile
import unittest
from pathlib import Path
from observation_gate import observe

CASE='short-direct'
def row(stage='closed'):
    return {'schema':'IWXA_WEBVIEW_OPEN_PROBE/1','case':CASE,'profile_utf16_chars':160,
            'stage':stage,'status':'PASS' if stage=='closed' else 'FAIL',
            'layer':'none','hresult':None,'remaining_children':0}

class ObservationGate(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/CASE).mkdir()
        (self.root/(CASE+'.exit')).write_bytes(b'0')
        (self.root/(CASE+'.idle')).write_bytes(b'PASS')
        self.receipt=self.root/CASE/'iwxa-open-probe.receipt'
        self.stdout=self.root/(CASE+'.stdout')
    def line(self,value):
        return b'IWXA_OPEN_PROBE '+json.dumps(value).encode()+b'\n'
    def test_native_file_independent_of_stdout(self):
        self.receipt.write_bytes(self.line(row()))
        self.assertEqual(observe(self.root,CASE)[0]['status'],'PASS')
        self.assertEqual(observe(self.root,CASE)[1]['receipt'],'NATIVE_FILE')
    def test_no_stdout_substitution_or_bad_exit(self):
        self.stdout.write_bytes(self.line(row()))
        self.assertIsNone(observe(self.root,CASE)[0])
        self.receipt.write_bytes(self.line(row()))
        (self.root/(CASE+'.exit')).write_bytes(b'')
        self.assertIsNone(observe(self.root,CASE)[0])
        self.assertEqual(observe(self.root,CASE)[1]['exit_code'],'UNAVAILABLE')
    def test_bounded_stages_and_no_raw_messages(self):
        (self.root/(CASE+'.stderr')).write_bytes(b'PRIVATE_PATH\nIWXA_OPEN_PROBE_STAGE SHELL_CREATED\nIWXA_OPEN_PROBE_ADMISSION_FAILED\n')
        actual=observe(self.root,CASE)[1]
        self.assertEqual(actual['last_stage'],'SHELL_CREATED')
        self.assertEqual(actual['admission_failed'],'YES')
        self.assertNotIn('PRIVATE_PATH',str(actual))
    def test_conflicting_valid_receipts(self):
        self.receipt.write_bytes(self.line(row()))
        self.stdout.write_bytes(self.line(row()|{'remaining_children':1}))
        result,info=observe(self.root,CASE)
        self.assertIsNone(result)
        self.assertEqual(info['receipt'],'CONFLICT')
