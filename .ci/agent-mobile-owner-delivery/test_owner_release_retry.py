import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from owner_release_retry import owner_retry_delay, run_owner_release, reset_generated_android

BASE = (b'# tests 1352\n# pass 1352\n# fail 0\n# skipped 0\n# todo 0\n'
        b'IMAGE_PACKAGING_TESTS=PASS\nANDROID_GRADLE_WRAPPER_PASS\nANDROID_GRADLE_CONFIGURATION_STARTED\n'
        b'Could not resolve public dependency. Received status code 429 from server: Too Many Requests\n'
        b'Error: RELEASE_STAGE_FAILED: ./gradlew\n')

class OwnerRetryTest(unittest.TestCase):
    def test_configuration_and_assembly(self):
        self.assertEqual(owner_retry_delay(BASE, 0, 1352), 180)
        self.assertEqual(owner_retry_delay(BASE + b'ANDROID_GRADLE_CONFIGURATION_PASS\nANDROID_GRADLE_ASSEMBLY_STARTED\n', 1, 1352), 600)
    def test_unrelated_error_not_retried(self):
        for raw in (BASE.replace(b'./gradlew', b'scripts/prepare-image.mjs'),
                    BASE.replace(b'ANDROID_GRADLE_CONFIGURATION_STARTED\n', b''),
                    BASE.replace(b'429', b'403'), BASE+b'Checksum verification failed\n',
                    BASE+b'Unresolved reference\n', BASE+b'Could not compile\n',
                    BASE+b'Retry-After: 601\n'):
            with self.subTest(raw=raw):self.assertIsNone(owner_retry_delay(raw, 0, 1352))
    def test_failed_or_incomplete_regression_not_retried(self):
        for raw in (BASE.replace(b'# fail 0',b'# fail 1'), BASE.replace(b'# pass 1352',b'# pass 1351'),
                    BASE.replace(b'# skipped 0',b'# skipped 1'), BASE+b'# tests 1352\n',
                    BASE.replace(b'# todo 0\n',b'')):
            with self.subTest(raw=raw):self.assertIsNone(owner_retry_delay(raw, 0, 1352))
    def test_complete_or_exhausted_not_retried(self):
        self.assertIsNone(owner_retry_delay(BASE, 2, 1352))
        self.assertIsNone(owner_retry_delay(BASE+b'OWNER_ARM64_CANDIDATE_BUILT; PHYSICAL_EXECUTION_AND_RELEASE_SIGNING_NOT_RUN\n',0,1352))
    def simulate(self, outputs, budget=6600, duration=5, reset_duration=0):
        now=0; events=[]; timeouts=[]
        def clock():return now
        def invoke(timeout):
            nonlocal now
            timeouts.append(timeout);now+=duration
            if not outputs:raise AssertionError('unexpected invocation')
            return subprocess.CompletedProcess(['npm'], *outputs.pop(0))
        def reset():
            nonlocal now
            events.append(('reset',));now+=reset_duration
        def sleep(delay):
            nonlocal now
            events.append(('sleep',delay));now+=delay
        result=run_owner_release(invoke,reset,lambda *p:events.append(p),1352,budget=budget,clock=clock,sleep=sleep)
        return result,events,timeouts
    def test_success_no_reset(self):
        result,events,timeouts=self.simulate([(0,b'OK')])
        self.assertEqual(result.returncode,0);self.assertEqual(events,[('OWNER_ASSEMBLY_ATTEMPT',1)])
        self.assertEqual(timeouts,[5400])
    def test_two_cooldowns_then_success(self):
        result,events,timeouts=self.simulate([(1,BASE),(1,BASE),(0,b'OK')])
        self.assertEqual(result.returncode,0)
        self.assertEqual([x for x in events if x[0]=='reset'],[('reset',),('reset',)])
        self.assertEqual([x[1] for x in events if x[0]=='sleep'],[180,600])
        self.assertEqual(len(timeouts),3)
    def test_three_failures_stop(self):
        result,events,timeouts=self.simulate([(1,BASE)]*3)
        self.assertEqual(result.returncode,1);self.assertEqual(len(timeouts),3)
        self.assertEqual([x[1] for x in events if x[0]=='sleep'],[180,600])
    def test_nontransient_after_first_retry(self):
        result,events,timeouts=self.simulate([(1,BASE),(1,BASE+b'Checksum verification failed')])
        self.assertEqual(result.returncode,1);self.assertEqual(len(timeouts),2)
        self.assertEqual([x[1] for x in events if x[0]=='sleep'],[180])
    def test_shared_time_budget(self):
        result,events,timeouts=self.simulate([(1,BASE),(1,BASE),(0,b'OK')],budget=1000)
        self.assertEqual(result.returncode,0);self.assertEqual(timeouts,[1000,815,210])
    def test_insufficient_time_no_retry(self):
        result,events,timeouts=self.simulate([(1,BASE)],budget=240)
        self.assertEqual(result.returncode,1);self.assertEqual(len(timeouts),1)
        self.assertNotIn(('reset',),events)
    def test_reset_counts_against_budget(self):
        result,events,timeouts=self.simulate([(1,BASE)],budget=260,reset_duration=30)
        self.assertEqual(result.returncode,1);self.assertEqual(len(timeouts),1)
        self.assertFalse(any(x[0]=='sleep' for x in events))
    def test_timeout_not_retried(self):
        def invoke(timeout):raise subprocess.TimeoutExpired(['npm'],timeout)
        with self.assertRaises(subprocess.TimeoutExpired):
            run_owner_release(invoke,lambda:self.fail('reset on timeout'),lambda *a:None,1352,sleep=lambda _:self.fail('sleep on timeout'))

class ResetTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.source=Path(self.tmp.name)/"source";self.source.mkdir()
        self.mobile=self.source/"mobile";self.mobile.mkdir()
        self.android=self.mobile/"android"
        self.git("init","-q");self.git("config","user.name","Fixture");self.git("config","user.email","fixture@example.invalid")
        (self.mobile/".gitignore").write_text("android/\n.native-inputs/\n")
        (self.mobile/"package.json").write_text("{}\n")
        self.git("add",".");self.git("commit","-qm","fixture")
        self.android.mkdir();(self.android/"generated.txt").write_text("generated")
        self.inputs=self.mobile/".native-inputs";self.inputs.mkdir();(self.inputs/"keep").write_text("cache")
    def git(self,*args):
        return subprocess.check_output(["git",*args],cwd=self.source,stderr=subprocess.PIPE).decode().strip()
    @staticmethod
    def checked(args,cwd,env,timeout):
        return subprocess.run(args,cwd=cwd,env=env,timeout=timeout,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    def reset(self,pin=None):
        reset_generated_android(self.source,pin or self.git("rev-parse","HEAD"),self.git("rev-parse","HEAD^{tree}"),self.checked,dict(os.environ))
    def test_only_generated_tree_removed(self):
        self.reset();self.assertFalse(self.android.exists());self.assertTrue((self.inputs/"keep").is_file())
        self.assertEqual((self.mobile/"package.json").read_text(),"{}\n")
    def test_dirty_source_refused(self):
        (self.mobile/"package.json").write_text("modified")
        with self.assertRaisesRegex(ValueError,"OWNER_ANDROID_RESET_REFUSED"):self.reset()
        self.assertTrue(self.android.exists())
    def test_wrong_pin_refused(self):
        with self.assertRaisesRegex(ValueError,"OWNER_ANDROID_RESET_REFUSED"):self.reset("f"*40)
        self.assertTrue(self.android.exists())
    def test_tracked_android_refused(self):
        self.git("add","-f","mobile/android/generated.txt");self.git("commit","-qm","tracked")
        with self.assertRaisesRegex(ValueError,"OWNER_ANDROID_RESET_REFUSED"):self.reset()
        self.assertTrue(self.android.exists())
    def test_nonignored_android_refused(self):
        (self.mobile/".gitignore").write_text(".native-inputs/\n");self.git("add","mobile/.gitignore");self.git("commit","-qm","unignored")
        with self.assertRaisesRegex(ValueError,"OWNER_ANDROID_RESET_REFUSED"):self.reset()
        self.assertTrue(self.android.exists())
    def test_symlink_refused(self):
        import shutil
        shutil.rmtree(self.android);self.android.symlink_to(self.inputs,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"OWNER_ANDROID_RESET_REFUSED"):self.reset()
        self.assertTrue((self.inputs/"keep").is_file())

if __name__=='__main__':unittest.main(verbosity=2)
