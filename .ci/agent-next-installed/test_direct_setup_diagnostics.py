import json,tempfile,unittest
from pathlib import Path
from direct_setup_diagnostics import report_error,safe_report

class DirectSetupDiagnosticsTests(unittest.TestCase):
    def test_public_runner_sources_compile_before_private_checkout(self):
        directory=Path(__file__).resolve().parent
        for path in (directory/'admit.py',directory/'windows-installed.py',
                     directory/'release_gate.py',directory/'direct_setup_diagnostics.py',
                     directory.parent/'agent065-modeling/report_evidence.py'):
            with self.subTest(source=path.name):
                compile(path.read_bytes(),str(path),'exec')
    def test_keeps_original_stage_and_safe_source_coordinate(self):
        with tempfile.TemporaryDirectory() as directory:
            repo=Path(directory).resolve()
            file=repo/"tools/build_setup_core_release.py"
            try:
                exec(compile("raise ValueError('private_package_missing:private-path')",str(file),"exec"))
            except ValueError as exc:
                report=report_error(exc,repo,"PACKAGE_ADMISSION")
            self.assertEqual(report["codes"],["private_package_missing"])
            self.assertEqual(report["types"],["ValueError"])
            self.assertEqual(report["coordinates"],[["BUILDER",1]])
            self.assertNotIn("private-path",json.dumps(report))
            self.assertEqual(safe_report(report),report)
    def test_preserves_underlying_stage_failure(self):
        try:
            try:
                raise OSError(13,"private data")
            except OSError as exc:
                raise RuntimeError("private_setup_core_stage_materialize_product:managed_runtime_dependency_check_failed") from exc
        except RuntimeError as exc:
            report=report_error(exc,Path.cwd().resolve(),"ORIGINAL_BUILD")
        self.assertIn("private_setup_core_stage_materialize_product",report["codes"])
        self.assertIn("managed_runtime_dependency_check_failed",report["codes"])
        self.assertEqual(report["numbers"],[["errno",13]])
        self.assertIn("PermissionError",report["types"])
        self.assertNotIn("private data",json.dumps(report))
    def test_does_not_export_unrecognized_values(self):
        base={"status":"FAIL","stage":"IMPORT","codes":[],"types":[],"coordinates":[],"numbers":[]}
        for key,value in (("stage","private"),("codes",["private"]),
                          ("types",["private"]),("coordinates",[["private",1]]),
                          ("numbers",[["private",1]])):
            self.assertIsNone(safe_report({**base,key:value}))
        self.assertEqual(safe_report(base),base)

if __name__=="__main__":unittest.main()
