import json
import tempfile
import unittest
from pathlib import Path
from native_open_gate import read_native_open_failure


class NativeOpenGate(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'observation.json'
        self.row = {'schema': 'IWXA_WEBVIEW_OPEN_FAILURE/1', 'stage': 'create',
                    'layer': 'webview2_hresult', 'hresult': 0x800700ce,
                    'profile_utf16_chars': 233, 'remaining_children': 0}

    def check(self, row=None, detail='OPEN_NATIVE_PROXY_CREATE', stage='OPEN'):
        if row is not None:
            self.path.write_text(json.dumps(row), encoding='utf-8')
        return read_native_open_failure(self.path, stage, detail)

    def test_exact_hresult(self):
        self.assertEqual(self.check(self.row), {'observed': 'CONFIRMED', 'stage': 'create',
                         'layer': 'webview2_hresult', 'hresult': '0x800700CE',
                         'profile_utf16_chars': 233, 'remaining_children': 0})
        self.assertEqual(self.check(self.row, 'OPEN_NATIVE_CREATE_UNCONFIRMED')['observed'], 'CONFIRMED')

    def test_hide_and_stage_binding(self):
        row = self.row | {'stage': 'hide', 'layer': 'runtime_dispatch', 'hresult': None}
        self.assertEqual(self.check(row, 'OPEN_NATIVE_PROXY_HIDE')['hresult'], 'NOT_AVAILABLE')
        self.assertEqual(self.check(row, 'OPEN_NATIVE_HIDE_UNCONFIRMED')['observed'], 'CONFIRMED')
        self.assertEqual(self.check(row)['observed'], 'NOT_CONFIRMED')
        self.assertEqual(self.check(self.row, 'OPEN_NATIVE_PROXY_HIDE')['observed'], 'NOT_CONFIRMED')

    def test_not_applicable(self):
        self.assertEqual(self.check(self.row, 'OK', 'CLEANUP'), {'observed': 'NOT_APPLICABLE'})
        self.assertEqual(self.check(self.row, 'OPEN_NATIVE_PROXY_BIND'), {'observed': 'NOT_APPLICABLE'})

    def test_bounded_and_strict_types(self):
        for change in ({'hresult': True}, {'hresult': -1}, {'hresult': 2**32},
                       {'hresult': '0x800700CE'}, {'hresult': None}, {'profile_utf16_chars': 0},
                       {'profile_utf16_chars': 32768}, {'profile_utf16_chars': True},
                       {'remaining_children': -1}, {'remaining_children': 13}, {'remaining_children': False},
                       {'layer': 'C:/private'}, {'layer': []}, {'schema': 'old'},
                       {'private_path': 'C:/private'}, {'layer': 'runtime_other'}):
            with self.subTest(change=change):
                self.assertEqual(self.check(self.row | change), {'observed': 'NOT_CONFIRMED'})
        for key in self.row:
            self.assertEqual(self.check({k: v for k, v in self.row.items() if k != key}),
                             {'observed': 'NOT_CONFIRMED'})

    def test_missing_partial_oversized_and_duplicate(self):
        self.assertEqual(self.check(), {'observed': 'NOT_CONFIRMED'})
        for raw in (b'{', b'\xff', b' '*1025, b'{"schema":1,"schema":2}',
                    json.dumps(self.row).replace('"hresult":', '"hresult": 0, "hresult":').encode()):
            self.path.write_bytes(raw)
            self.assertEqual(self.check(), {'observed': 'NOT_CONFIRMED'})

    def test_never_return_arbitrary_private_fields(self):
        self.assertEqual(self.check(self.row | {'layer': 'PRIVATE_MESSAGE'}), {'observed': 'NOT_CONFIRMED'})
        self.assertEqual(self.check(self.row | {'hresult': 'PRIVATE_MESSAGE'}), {'observed': 'NOT_CONFIRMED'})


if __name__ == '__main__':
    unittest.main()
