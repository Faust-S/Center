import hashlib
from pathlib import Path
import tempfile
import unittest
from qwen_reply_input import PUBLIC, PACKAGE, profile, download_args, verify_file, remote_commands

ID = "10000000-0000-4000-8000-000000000001_" + PUBLIC["file"]


class PublicInputTest(unittest.TestCase):
    def test_exact_profile(self):
        self.assertEqual(profile({"schema": 1, "profiles": [{**PUBLIC, "id": ID}]}), ID)

    def test_profile_rejections(self):
        for key, value in [("repository", "other/model"), ("revision", "main"), ("file", "other.gguf"),
                           ("bytes", 1), ("bytes", float(PUBLIC["bytes"])), ("sha256", "a" * 64),
                           ("license", "other"), ("ramGiB", 6), ("id", "../x"), ("projector", {})]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                profile({"schema": 1, "profiles": [{**PUBLIC, "id": ID, key: value}]})
        row = {**PUBLIC, "id": ID}
        for catalog in ({}, {"schema": 2, "profiles": [row]}, {"schema": 1, "profiles": []},
                        {"schema": 1, "profiles": [row, row]}):
            with self.subTest(catalog=catalog), self.assertRaises(ValueError):
                profile(catalog)

    def test_download_pinned_and_bounded(self):
        args = download_args("/tmp/model.gguf")
        self.assertEqual(args[0:2], ["curl", "--disable"])
        for option in ("--proto", "--proto-redir"):
            self.assertEqual(args[args.index(option)+1], "=https")
        self.assertEqual(args[args.index("--max-filesize")+1], str(PUBLIC["bytes"]))
        self.assertEqual(args[-1], "https://huggingface.co/" + PUBLIC["repository"] + "/resolve/" + PUBLIC["revision"] + "/" + PUBLIC["file"])
        self.assertEqual(args[args.index("--output")+1], "/tmp/model.gguf")

    def test_verify_file(self):
        raw = b"GGUF" + bytes(range(256))
        digest = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model.gguf"
            self.assertFalse(verify_file(path, len(raw), digest))
            path.write_bytes(raw)
            self.assertTrue(verify_file(path, len(raw), digest))
            self.assertFalse(verify_file(path, len(raw) - 1, digest))
            self.assertFalse(verify_file(path, len(raw), "0" * 64))
            link = Path(d) / "link"
            link.symlink_to(path)
            self.assertFalse(verify_file(link, len(raw), digest))
            path.write_bytes(b"not_gguf")
            self.assertFalse(verify_file(path, 8, hashlib.sha256(b"not_gguf").hexdigest()))

    def test_remote_commands_are_private_and_staged(self):
        commands = remote_commands(ID)
        dest = "no_backup/gguf/" + ID
        self.assertEqual(set(commands), {"receive", "hash", "size", "publish"})
        self.assertTrue(all(c.startswith("run-as " + PACKAGE + " ") for c in commands.values()))
        self.assertIn("umask 077", commands["receive"])
        self.assertIn("test ! -e " + dest + ";", commands["receive"])
        self.assertIn("cat > " + dest + ".partial", commands["receive"])
        self.assertEqual(commands["hash"], "run-as " + PACKAGE + " sha256sum " + dest + ".partial")
        self.assertEqual(commands["size"], "run-as " + PACKAGE + " wc -c " + dest + ".partial")
        self.assertEqual(commands["publish"], "run-as " + PACKAGE + " mv " + dest + ".partial " + dest)
        for value in ("../model.gguf", ID + ";id", ID + "\n", ID + "/x", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                remote_commands(value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
