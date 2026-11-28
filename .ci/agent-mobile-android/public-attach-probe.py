"""Public Android API probe. No Agent source, credentials, model, or private artifacts."""
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time

APP = "org.example.attachprobe"
RUNNER = APP + ".test/androidx.test.runner.AndroidJUnitRunner"
TEST = APP + ".EarlyOperationsTest"
CHECKS = ("TARGET_CONTEXT", "APPLICATION_CONTEXT", "ARGUMENTS", "OFFLINE",
          "ASSET", "FILE_SYNC", "PREFERENCES", "JOB_SCHEDULER", "NOTIFICATIONS")


def run(args, *, cwd=None, timeout=300, checked=True, stdin=None):
    p = subprocess.run(args, cwd=cwd, input=stdin, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=timeout)
    if checked and p.returncode:
        print(p.stdout.decode("utf-8", "replace"), flush=True)
        raise RuntimeError("PUBLIC_PROBE_COMMAND_FAILED")
    return p


def status(key, value):
    print(key + "=" + str(value), flush=True)


def write(root, name, data):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data, encoding="utf-8")


JAVA = """package org.example.attachprobe;
import android.app.NotificationManager;
import android.app.job.JobScheduler;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.net.ConnectivityManager;
import android.os.Bundle;
import android.os.Process;
import android.provider.Settings;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.Locale;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class EarlyOperationsTest {
    private void event(String key, String value) {
        Bundle b = new Bundle(); b.putString("probe_" + key, value);
        InstrumentationRegistry.getInstrumentation().sendStatus(2, b);
    }
    @Test public void earlyOperations() throws Exception {
        String step = "TARGET_CONTEXT";
        try {
            Context app = InstrumentationRegistry.getInstrumentation().getTargetContext();
            assertEquals("org.example.attachprobe", app.getPackageName());
            assertTrue((app.getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
            event("check", step);
            step = "APPLICATION_CONTEXT";
            assertNotNull(app.getApplicationContext());
            event("check", step);
            step = "ARGUMENTS";
            String mode = InstrumentationRegistry.getArguments().getString("probe_mode");
            assertTrue("standard".equals(mode) || "attach".equals(mode));
            event("check", step);
            step = "OFFLINE";
            assertEquals(1, Settings.Global.getInt(app.getContentResolver(), Settings.Global.AIRPLANE_MODE_ON, 0));
            ConnectivityManager cm = app.getSystemService(ConnectivityManager.class);
            assertNotNull(cm); assertNull(cm.getActiveNetwork());
            event("check", step);
            step = "ASSET";
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            File file = new File(app.getNoBackupFilesDir(), "probe-" + mode);
            assertTrue(file.createNewFile());
            try (InputStream in = InstrumentationRegistry.getInstrumentation().getContext().getAssets().open("sample.bin");
                 FileOutputStream out = new FileOutputStream(file)) {
                byte[] bytes = new byte[65536]; int n;
                while ((n = in.read(bytes)) != -1) { digest.update(bytes, 0, n); out.write(bytes, 0, n); }
                StringBuilder h = new StringBuilder();
                for (byte b : digest.digest()) h.append(String.format(Locale.ROOT, "%02x", b & 255));
                assertEquals("@DIGEST@", h.toString());
                event("check", step);
                step = "FILE_SYNC"; out.getFD().sync();
            }
            assertTrue(file.delete()); event("check", step);
            step = "PREFERENCES";
            assertFalse(app.getApplicationContext().getSharedPreferences("probe", Context.MODE_PRIVATE).getBoolean("enabled", false));
            event("check", step);
            step = "JOB_SCHEDULER";
            JobScheduler scheduler = app.getSystemService(JobScheduler.class);
            assertNotNull(scheduler); assertNull(scheduler.getPendingJob(71302)); event("check", step);
            step = "NOTIFICATIONS";
            NotificationManager manager = app.getSystemService(NotificationManager.class);
            assertNotNull(manager); assertTrue(manager.areNotificationsEnabled()); event("check", step);
            event("pid", Integer.toString(Process.myPid()));
            event("result", "PASS");
        } catch (Throwable t) {
            event("failed_step", step);
            event("exception", t.getClass().getSimpleName());
            throw t;
        }
    }
}
"""


def build(root):
    write(root, "settings.gradle", """pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }
rootProject.name = 'AttachProbe'
include ':app'
""")
    write(root, "gradle.properties", "android.useAndroidX=true\norg.gradle.jvmargs=-Xmx2g\n")
    write(root, "app/build.gradle", """plugins { id 'com.android.application' version '8.13.2' }
android {
    namespace 'org.example.attachprobe'
    compileSdk 36
    defaultConfig {
        applicationId 'org.example.attachprobe'
        minSdk 24
        targetSdk 36
        versionCode 1
        versionName '1'
        testInstrumentationRunner 'androidx.test.runner.AndroidJUnitRunner'
    }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_21
        targetCompatibility JavaVersion.VERSION_21
    }
}
dependencies {
    androidTestImplementation 'androidx.test:core:1.7.0'
    androidTestImplementation 'androidx.test:runner:1.7.0'
    androidTestImplementation 'androidx.test.ext:junit:1.3.0'
    androidTestImplementation 'androidx.test.espresso:espresso-core:3.7.0'
    androidTestImplementation 'androidx.test.uiautomator:uiautomator:2.3.0'
}
""")
    write(root, "app/src/main/AndroidManifest.xml", """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE"/>
  <uses-permission android:name="android.permission.POST_NOTIFICATIONS"/>
  <application android:label="Public attach probe" android:theme="@android:style/Theme.Material.Light">
    <activity android:name=".ProbeActivity" android:exported="true"/>
  </application>
</manifest>
""")
    write(root, "app/src/main/java/org/example/attachprobe/ProbeActivity.java",
          "package org.example.attachprobe; public class ProbeActivity extends android.app.Activity {}\n")
    data = bytes(range(256)) * 8192
    asset = root / "app/src/androidTest/assets/sample.bin"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(data)
    write(root, "app/src/androidTest/java/org/example/attachprobe/EarlyOperationsTest.java",
          JAVA.replace("@DIGEST@", hashlib.sha256(data).hexdigest()))
    run(["gradle", ":app:assembleDebug", ":app:assembleDebugAndroidTest",
         "--no-daemon", "--console=plain"], cwd=root, timeout=600)
    status("PUBLIC_PROBE_BUILD", "PASS")


def probe(adb, mode):
    def shell(*args, **kwargs):
        return run([adb, "shell", *args], **kwargs)
    shell("am", "force-stop", APP)
    before = None
    args = ["am", "instrument"]
    if mode == "attach":
        shell("am", "start", "-W", "-n", APP + "/.ProbeActivity")
        before = shell("pidof", APP).stdout.decode().strip()
        if not re.fullmatch(r"[1-9][0-9]*", before):
            raise RuntimeError("ATTACH_PID_MISSING")
        args.append("--no-restart")
    p = shell(*args, "-w", "-r", "-e", "class", TEST,
              "-e", "probe_mode", mode, RUNNER, checked=False, timeout=120)
    raw = p.stdout.decode("utf-8", "replace")
    fields = lambda key: re.findall(r"(?m)^INSTRUMENTATION_STATUS: probe_" + key + r"=([A-Za-z0-9_]+)\s*$", raw)
    checks = tuple(fields("check"))
    pids = fields("pid")
    result = fields("result")
    ok = (p.returncode == 0 and checks == CHECKS and result == ["PASS"]
          and len(pids) == 1 and (before is None or before == pids[0])
          and re.search(r"(?m)^OK \(1 test\)\s*$", raw)
          and re.search(r"(?m)^INSTRUMENTATION_CODE: -1\s*$", raw))
    label = "PUBLIC_" + mode.upper()
    for check in checks:
        if check in CHECKS: status(label + "_CHECK", check)
    status(label, "PASS" if ok else "FAIL")
    if not ok:
        # All data on this device are synthetic, public probe data.
        print(raw, flush=True)
        for line in fields("failed_step"): status(label + "_FAILED_STEP", line)
        for line in fields("exception"): status(label + "_EXCEPTION", line)
    return bool(ok)


def main():
    sdk = Path(os.environ["ANDROID_HOME"])
    manager = sdk / "cmdline-tools/latest/bin/sdkmanager"
    avdmanager = sdk / "cmdline-tools/latest/bin/avdmanager"
    adb = str(sdk / "platform-tools/adb")
    image = "system-images;android-35;google_apis;x86_64"
    run([str(manager), "--install", "platforms;android-36", "build-tools;36.0.0",
         "platform-tools", "emulator", image], stdin=b"y\n"*100, timeout=600)
    with tempfile.TemporaryDirectory(prefix="public-attach-", dir=os.environ["RUNNER_TEMP"]) as tmp:
        root = Path(tmp)
        # Match the successful M26.11 Android runner; never use pre-existing AVD data.
        for name, folder in (("ANDROID_AVD_HOME", "avd"), ("ANDROID_EMULATOR_HOME", "emulator-home")):
            target = root / folder
            target.mkdir()
            os.environ[name] = str(target)
        os.environ["ANDROID_SDK_ROOT"] = str(sdk)
        build(root)
        run([str(avdmanager), "create", "avd", "-n", "public_attach_probe", "-k", image, "--force"], stdin=b"no\n")
        status("PUBLIC_PROBE_AVD", "PASS")
        log_path = root / "emulator.log"
        with log_path.open("wb") as log:
            emu = subprocess.Popen([str(sdk/"emulator/emulator"), "-avd", "public_attach_probe",
                "-no-window", "-no-boot-anim", "-no-snapshot", "-gpu", "swiftshader_indirect",
                "-accel", "on", "-memory", "4096", "-cores", "4", "-partition-size", "8192"],
                stdout=log, stderr=subprocess.STDOUT)
            try:
                end = time.monotonic()+300
                ready = False
                while time.monotonic()<end and emu.poll() is None:
                    try:
                        boot = run([adb,"shell","getprop","sys.boot_completed"],checked=False,timeout=10)
                        if boot.returncode == 0 and boot.stdout.strip() == b"1":
                            pm = run([adb,"shell","pm","path","android"],checked=False,timeout=10)
                            if pm.returncode == 0 and b"package:" in pm.stdout:
                                ready = True
                                break
                    except subprocess.TimeoutExpired: pass
                    time.sleep(5)
                if not ready:
                    status("PUBLIC_PROBE_EMULATOR_EXIT", emu.poll())
                    log.flush()
                    print(log_path.read_bytes()[-32768:].decode("utf-8","replace"), flush=True)
                    raise RuntimeError("PUBLIC_PROBE_EMULATOR_BOOT")
                status("PUBLIC_PROBE_EMULATOR", "PASS")
                run([adb, "install", str(root/"app/build/outputs/apk/debug/app-debug.apk")])
                run([adb, "install", str(root/"app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")])
                run([adb, "shell", "pm", "grant", APP, "android.permission.POST_NOTIFICATIONS"])
                run([adb, "shell", "cmd", "connectivity", "airplane-mode", "enable"])
                run([adb, "shell", "svc", "wifi", "disable"])
                run([adb, "shell", "svc", "data", "disable"])
                time.sleep(3)
                standard = probe(adb, "standard")
                attach = probe(adb, "attach")
                status("PUBLIC_PROBE_BOTH", "PASS" if standard and attach else "FAIL")
                return 0 if standard and attach else 1
            finally:
                emu.terminate()
                try: emu.wait(timeout=20)
                except subprocess.TimeoutExpired: emu.kill(); emu.wait()


if __name__ == "__main__":
    raise SystemExit(main())
