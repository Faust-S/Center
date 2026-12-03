import unittest

from stage_report import assess_stage


class StageReportTest(unittest.TestCase):
    def evaluate(self, code, lines=(), required=()):
        output = []
        result = assess_stage("CHECK", code, iter(lines), required, emit=output.append)
        return result, output

    def test_real_node_summary_regression(self):
        passed, output = self.evaluate(0, ["TAP version 13", "ok 1 - confidential", "# tests 135", "# pass 135", "# fail 0"])
        self.assertTrue(passed)
        self.assertEqual(output, ["CHECK_EXIT=0", "CHECK_TESTS=135", "CHECK_PASS=135", "CHECK_FAIL=0", "CHECK=PASS"])

    def test_nonzero_never_passes_even_with_positive_counts(self):
        for code in (1, 2, -9, -15):
            with self.subTest(code=code):
                passed, output = self.evaluate(code, ["# tests 135", "# pass 135", "# fail 0"])
                self.assertFalse(passed)
                self.assertIn(f"CHECK_EXIT={code}", output)
                self.assertEqual(output[-1], "CHECK=FAIL")

    def test_timeout(self):
        self.assertEqual(self.evaluate(None, ["PRIVATE"]), (False, ["CHECK=TIMEOUT"]))

    def test_required_markers(self):
        markers = (r"LLAMA_AAR_BUILT=[0-9a-f]{64}", r"LLAMA_EXECUTION_WITNESS_ASSEMBLED")
        good = ["LLAMA_AAR_BUILT=" + "a" * 64, "LLAMA_EXECUTION_WITNESS_ASSEMBLED"]
        self.assertTrue(self.evaluate(0, good, markers)[0])
        self.assertFalse(self.evaluate(1, good, markers)[0])
        self.assertIn("CHECK_REQUIRED_MISSING=1", self.evaluate(0, good[:1], markers)[1])
        self.assertFalse(self.evaluate(0, [good[0] + " PRIVATE", good[1]], markers)[0])

    def test_matrix_markers(self):
        marker = "CMAKE_VULKAN_INPUT_MATRIX=41/41"
        self.assertEqual(self.evaluate(0, [marker], (marker,)), (True, ["CHECK_EXIT=0", marker, "CHECK=PASS"]))
        self.assertFalse(self.evaluate(0, ["CMAKE_VULKAN_INPUT_MATRIX=18/18"], (marker,))[0])

    def test_diagnostic_redaction(self):
        passed, output = self.evaluate(1, ["/private/file: error: detail PRIVATE", "IWXA_VULKAN_INPUT_MISSING:NDK_LOADER /private/path", "QA_MODEL_HASH_MISMATCH secret"])
        self.assertFalse(passed)
        self.assertIn("CHECK_DIAGNOSTIC=VULKAN_NDK_LOADER_MISSING", output)
        self.assertIn("CHECK_DIAGNOSTIC=NATIVE_COMPILATION", output)
        self.assertIn("CHECK_DIAGNOSTIC=QA_MODEL_HASH_MISMATCH", output)
        self.assertNotIn("private", "\n".join(output).lower())
        self.assertNotIn("secret", "\n".join(output).lower())

    def test_all_components_and_original_code_preserved(self):
        for component in ("NDK_LOADER", "GLSLC", "VULKAN_HEADERS", "SPIRV_HEADERS"):
            with self.subTest(component=component):
                passed, output = self.evaluate(1, ["IWXA_VULKAN_INPUT_MISSING:" + component])
                self.assertFalse(passed)
                self.assertIn("CHECK_DIAGNOSTIC=VULKAN_" + component + "_MISSING", output)
                self.assertIn("CHECK_EXIT=1", output)

    def test_unrecognized_output_is_not_public(self):
        self.assertEqual(self.evaluate(0, ["secret", "# pass 1 secret", "LLAMA_AAR_BUILT=private", "CMAKE_VULKAN_INPUT_MATRIX=0/41"]), (True, ["CHECK_EXIT=0", "CHECK=PASS"]))

    def test_empty_output_and_no_required_markers(self):
        self.assertEqual(self.evaluate(0), (True, ["CHECK_EXIT=0", "CHECK=PASS"]))
        self.assertFalse(self.evaluate(0, [], ("MISSING",))[0])

    def test_duplicate_required_markers(self):
        self.assertTrue(self.evaluate(0, ["CMAKE_VULKAN_INPUT_MATRIX=41/41"], ("CMAKE_VULKAN_INPUT_MATRIX=41/41",) * 2)[0])


if __name__ == "__main__":
    unittest.main()
