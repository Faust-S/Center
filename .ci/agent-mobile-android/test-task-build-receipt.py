"""Regression of the installed Task receipt gate (no SDK, APK or credentials)."""
from pathlib import Path
import runpy
import unittest

verify = runpy.run_path(str(Path(__file__).with_name("installed-task-route.py")))["verify_build_receipt"]


class TaskReceiptTest(unittest.TestCase):
    def pair(self, files=203):
        source = dict(scope="MEMORY_AUTOMATION_QA_ONLY", revision="a"*40,
                      tree="b"*40, archive_sha256="c"*64, files=files)
        build = dict(source, scope="MEMORY_AUTOMATION_PRODUCT_PORT", release_variant=True)
        return build, source

    def test_current_archive(self):
        verify(*self.pair(203))

    def test_previous_and_future_archives(self):
        for files in (175, 204, 260):
            verify(*self.pair(files))

    def test_stale_count_rejected(self):
        build, source = self.pair()
        build["files"] = 175
        with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
            verify(build, source)

    def test_mismatched_identities_rejected(self):
        for field, value in (("revision", "d"*40), ("tree", "d"*40), ("archive_sha256", "d"*64)):
            build, source = self.pair()
            build[field] = value
            with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
                verify(build, source)

    def test_invalid_counts_rejected(self):
        for files in (0, -1, True, "203", 203.0):
            with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
                verify(*self.pair(files))

    def test_wrong_release_or_scope_rejected(self):
        for field, value in (("release_variant", False), ("scope", "MEMORY_AUTOMATION_QA_ONLY")):
            build, source = self.pair()
            build[field] = value
            with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
                verify(build, source)
        build, source = self.pair()
        source["scope"] = "MEMORY_AUTOMATION_PRODUCT_PORT"
        with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
            verify(build, source)

    def test_malformed_source_rejected(self):
        for field, value in (("revision", "x"*40), ("tree", None), ("archive_sha256", "c"*63)):
            build, source = self.pair()
            source[field] = build[field] = value
            with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
                verify(build, source)
        build, source = self.pair()
        del source["files"]
        with self.assertRaisesRegex(RuntimeError, "TASK_PRODUCT_BUILD_RECEIPT"):
            verify(build, source)


if __name__ == "__main__":
    unittest.main()
