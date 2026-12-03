import contextlib
import importlib.util
import io
import pathlib
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("sdk", pathlib.Path(__file__).with_name("prepare-android-sdk.py"))
sdk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdk)


class PrepareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = pathlib.Path(self.tmp.name)
        self.root = self.base / "android"
        self.root.mkdir()
        self.env = {"ANDROID_SDK_ROOT": str(self.root), "JAVA_HOME_17_X64": str(self.base / "java17"),
                    "JAVA_HOME_21_X64": str(self.base / "java21"), "PATH": "", "GITHUB_ENV": str(self.base / "env"),
                    "GITHUB_PATH": str(self.base / "path")}
        self.touch(self.base / "java17/bin/java")
        self.touch(self.base / "java21/bin/java")
        self.manager = self.root / "cmdline-tools/19.0/bin/sdkmanager"
        self.touch(self.manager)
        self.calls = []

    def touch(self, path, content=""):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        path.chmod(0o755)

    def install(self, packages=sdk.PACKAGES):
        for package in packages:
            kind, version = package.split(";")
            p = self.root / kind / version
            prop = "AndroidVersion.ApiLevel = 36" if kind == "platforms" else "Pkg.Revision = " + version
            self.touch(p / "source.properties", prop)
            self.touch(p / {"platforms": "android.jar", "build-tools": "aapt2", "ndk": "toolchains/llvm/prebuilt/linux-x86_64/bin/clang", "cmake": "bin/cmake"}[kind])

    def run_command(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if "--install" in args:
            self.install(args[4:])
        return subprocess.CompletedProcess(args, 0, "ok")

    def prepare(self, run=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = sdk.prepare(self.env, run or self.run_command)
        return result, out.getvalue()

    def test_exact_inputs_already_present(self):
        self.install()
        self.manager.unlink()
        self.assertEqual(self.prepare()[0], 0)
        self.assertEqual(self.calls, [])

    def test_install_uses_explicit_manager_java21_channel_and_licenses(self):
        self.assertEqual(self.prepare()[0], 0)
        self.assertEqual(len(self.calls), 2)
        args, kw = self.calls[1]
        self.assertEqual(args, [str(self.manager), "--sdk_root=" + str(self.root), "--install", "--channel=3", *sdk.PACKAGES])
        self.assertEqual(kw["env"]["JAVA_HOME"], self.env["JAVA_HOME_21_X64"])
        self.assertEqual(kw["input"], "y\n" * 100)
        self.assertIn("JAVA_HOME=" + self.env["JAVA_HOME_17_X64"], pathlib.Path(self.env["GITHUB_ENV"]).read_text())

    def test_latest_and_numerical_sdkmanager_selection(self):
        older = self.root / "cmdline-tools/9.0/bin/sdkmanager"
        self.touch(older)
        self.assertEqual(sdk.sdkmanager(self.root, self.env), str(self.manager))
        latest = self.root / "cmdline-tools/latest/bin/sdkmanager"
        self.touch(latest)
        self.assertEqual(sdk.sdkmanager(self.root, self.env), str(latest))

    def test_partial_install_only_missing_pins(self):
        self.install(sdk.PACKAGES[:2])
        self.assertEqual(self.prepare()[0], 0)
        self.assertEqual(self.calls[1][0][4:], list(sdk.PACKAGES[2:]))

    def test_wrong_revision_rejected(self):
        self.install()
        self.touch(self.root / "ndk/29.0.13113456/source.properties", "Pkg.Revision = 28.0.0")
        self.assertEqual(sdk.missing_packages(self.root), [sdk.PACKAGES[2]])

    def test_missing_manager(self):
        self.manager.unlink()
        code, out = self.prepare()
        self.assertEqual(code, 1)
        self.assertIn("ANDROID_SDKMANAGER=MISSING", out)

    def test_missing_java17(self):
        (self.base / "java17/bin/java").unlink()
        self.assertIn("ANDROID_GRADLE_JAVA17=MISSING", self.prepare()[1])

    def test_missing_java21(self):
        (self.base / "java21/bin/java").unlink()
        self.assertIn("ANDROID_SDK_JAVA21=MISSING", self.prepare()[1])

    def test_false_success_no_packages(self):
        code, out = self.prepare(lambda args, **kw: subprocess.CompletedProcess(args, 0, "ok"))
        self.assertEqual(code, 1)
        self.assertIn("ANDROID_SDK_PIN=FAIL", out)

    def test_failure_codes_without_raw_output(self):
        for diagnostic, sample in [("JAVA_RUNTIME", "UnsupportedClassVersionError"), ("LICENSE", "license not accepted"),
                                   ("PACKAGE_NOT_FOUND", "Failed to find package"), ("SDK_ROOT", "Could not determine SDK root"),
                                   ("DISK_SPACE", "No space left"), ("NETWORK", "SSLHandshakeException"), ("NONZERO_EXIT", "other")]:
            with self.subTest(diagnostic=diagnostic):
                code, out = self.prepare(lambda args, **kw: subprocess.CompletedProcess(args, 1, sample + " PRIVATE_MARKER"))
                self.assertEqual(code, 1)
                self.assertIn("ANDROID_SDKMANAGER_VERSION=" + diagnostic, out)
                self.assertNotIn("PRIVATE_MARKER", out)

    def test_timeout(self):
        def fail(args, **kw):
            raise subprocess.TimeoutExpired(args, 1)
        self.assertIn("ANDROID_SDKMANAGER_VERSION=TIMEOUT", self.prepare(fail)[1])

    def test_start_failed(self):
        def fail(args, **kw):
            raise FileNotFoundError()
        self.assertIn("ANDROID_SDKMANAGER_VERSION=START_FAILED", self.prepare(fail)[1])


if __name__ == "__main__":
    unittest.main()
