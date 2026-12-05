"""Archive preparation tests only. No executable or generated image fixture."""
import tempfile
from pathlib import Path
import unittest
import zipfile

from qualify_release_windows import extract_release


class ReleasePreparationTests(unittest.TestCase):
    def archive(self, folder, entries):
        path = Path(folder) / 'fixture.zip'
        with zipfile.ZipFile(path, 'w') as zf:
            for name, content in entries:
                zf.writestr(name, content)
        return path

    def test_exact_file_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.archive(folder, [('bin/sd-cli.exe', b'not an executable'), ('bin/native.dll', b'data')])
            exe, files = extract_release(path, Path(folder) / 'out')
            self.assertEqual(exe.name, 'sd-cli.exe')
            self.assertEqual({row['path'] for row in files}, {'bin/sd-cli.exe', 'bin/native.dll'})
            self.assertEqual(exe.read_bytes(), b'not an executable')

    def test_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.archive(folder, [('../escape', b'bad')])
            with self.assertRaisesRegex(ValueError, 'ARCHIVE_PATH'):
                extract_release(path, Path(folder) / 'out')
            self.assertFalse((Path(folder) / 'escape').exists())

    def test_ambiguous_executables_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.archive(folder, [('a/sd-cli.exe', b'a'), ('b/sd-cli.exe', b'b')])
            with self.assertRaisesRegex(ValueError, 'ARCHIVE_CLI_AMBIGUOUS'):
                extract_release(path, Path(folder) / 'out')

    def test_casefold_collision_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.archive(folder, [('sd-cli.exe', b'a'), ('SD-CLI.EXE', b'b')])
            with self.assertRaisesRegex(ValueError, 'ARCHIVE_DUPLICATE_OR_LINK'):
                extract_release(path, Path(folder) / 'out')


if __name__ == '__main__':
    unittest.main()
