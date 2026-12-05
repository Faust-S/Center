"""Preparation tests only; never generate or substitute an image."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from qualify_windows import arguments, observed_lcm, LCM_NAME, inspect_image


class WindowsPreparationTests(unittest.TestCase):
    def test_paired_arguments(self):
        root = Path.cwd()
        args = [arguments(root/'sd-cli.exe', root/'base.gguf', root/LCM_NAME,
                          root/'prompt.txt', root/'out.png', mode) for mode in (False, True)]
        for flag in ('--seed', '--width', '--height', '--threads', '--backend', '-m'):
            self.assertEqual(args[0][args[0].index(flag)+1], args[1][args[1].index(flag)+1])
        self.assertEqual([a[a.index('--steps')+1] for a in args], ['12', '4'])
        self.assertNotIn('--lora-model-dir', args[0])
        self.assertIn('--lora-model-dir', args[1])

    def test_lcm_log(self):
        path = Path.cwd()/LCM_NAME
        def record(a,b,p):
            return f'[I] diffusion: ({a} / {b}) LoRA tensors have been applied, lora_file_path = {p} --- lora.hpp:123\n'
        good = record(834,834,path)
        self.assertTrue(observed_lcm(good, path))
        for bad in ('', record(833,834,path), record(834,834,path.with_name('other.safetensors')),
                    good+'skip incompatible LoRA tensor', good+'(1 / 834) incompatible LoRA tensors'):
            self.assertFalse(observed_lcm(bad,path))

    def test_missing_and_invalid_image_are_not_results(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'missing.png'
            with self.assertRaises(ValueError):
                inspect_image(path)
            path.write_bytes(b'not a png')
            with self.assertRaises(OSError):
                inspect_image(path)


if __name__ == '__main__':
    unittest.main()
