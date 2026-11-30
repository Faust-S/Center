import os
from pathlib import Path
import unittest
from unittest.mock import patch

import windows_manifest as manifest

VALID = ('<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">'
         '<dependency><dependentAssembly><assemblyIdentity type="win32" '
         'name="Microsoft.Windows.Common-Controls" version="6.0.0.0" '
         'processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/>'
         '</dependentAssembly></dependency></assembly>')


class ManifestTests(unittest.TestCase):
    def test_exact_dependency_in_utf8_and_utf16(self):
        for data in (VALID.encode(), VALID.encode('utf-8-sig'), VALID.encode('utf-16'),
                     VALID.encode()+b'\0'):
            with self.subTest(data=data[:8]):
                self.assertTrue(manifest.common_controls_manifest(data))

    def test_missing_wrong_or_misplaced_dependency(self):
        for text in (VALID.replace('6.0.0.0','5.0.0.0'),
                     VALID.replace('6595b64144ccf1df','0000000000000000'),
                     VALID.replace('Microsoft.Windows.Common-Controls','other'),
                     VALID.replace('urn:schemas-microsoft-com:asm.v1','other'),
                     VALID.replace('<dependency>','<other>').replace('</dependency>','</other>'),
                     VALID.replace('manifestVersion="1.0"','manifestVersion="2.0"')):
            self.assertFalse(manifest.common_controls_manifest(text.encode()))

    def test_malformed_or_duplicate_manifest_rejected(self):
        dep=VALID[VALID.index('<dependency>'):VALID.index('</assembly>')]
        duplicate=VALID.replace('</assembly>',dep+'</assembly>')
        for data in (b'', b'bad', b'\xff', b'x'*65537, duplicate.encode(),
                     ('<!DOCTYPE assembly [<!ENTITY x "bad">]>'+VALID).encode()):
            self.assertFalse(manifest.common_controls_manifest(data))

    def test_readback_failure_cannot_pass(self):
        path=Path('fixture.exe')
        with patch.object(manifest,'read_manifest_resource',return_value=VALID.encode()) as read:
            self.assertTrue(manifest.executable_has_common_controls(path))
            read.assert_called_once_with(path)
        with patch.object(manifest,'read_manifest_resource',side_effect=OSError('private')):
            self.assertFalse(manifest.executable_has_common_controls(path))

    def test_missing_executable_rejected_without_execution(self):
        self.assertFalse(manifest.executable_has_common_controls(Path('missing-fixture.exe')))

if __name__ == '__main__':
    unittest.main()
