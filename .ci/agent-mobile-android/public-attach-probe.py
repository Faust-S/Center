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
import java.lang.reflect.Method;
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
    private static final class DirectCall {
        static int read(Context app) { return InternalOwner.status(app); }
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
            step = "OWNER_ACCESS";
            String direct;
            try {
                int ignored = DirectCall.read(app);
                direct = "PASS";
            } catch (LinkageError e) {
                direct = e.getClass().getSimpleName();
            }
            event("direct", direct);
            Class<?> owner = Class.forName("org.example.attachprobe.InternalOwner", true,
                    app.getApplicationContext().getClassLoader());
            Method read = owner.getDeclaredMethod("status", Context.class);
            read.setAccessible(true);
            assertEquals("attach".equals(mode) ? 1 : 0, ((Integer) read.invoke(null, app)).intValue());
            event("owner", "PASS");
            event("loader", getClass().getClassLoader() == owner.getClassLoader() ? "SAME" : "DIFFERENT");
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
  <uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED"/>
  <application android:label="Public attach probe" android:theme="@android:style/Theme.Material.Light">
    <activity android:name=".ProbeActivity" android:exported="true"/>
    <service android:name=".ProbeJobService" android:exported="true" android:permission="android.permission.BIND_JOB_SERVICE"/>
  </application>
</manifest>
""")
    write(root, "app/src/main/java/org/example/attachprobe/ProbeActivity.java", """package org.example.attachprobe;
public class ProbeActivity extends android.app.Activity {
    @Override protected void onCreate(android.os.Bundle state) { super.onCreate(state); InternalOwner.launched(); }
}
""")
    write(root, "app/src/main/java/org/example/attachprobe/InternalOwner.java", """package org.example.attachprobe;
final class InternalOwner {
    private static int launches;
    static void launched() { launches++; }
    static int status(android.content.Context app) { return launches; }
}
""")
    write(root, "app/src/main/java/org/example/attachprobe/ProbeJobService.java", """package org.example.attachprobe;
import android.app.job.JobService;
import android.app.job.JobParameters;
import java.io.File;
import java.io.FileOutputStream;
public final class ProbeJobService extends JobService {
    @Override public boolean onStartJob(JobParameters params) {
        try (FileOutputStream out = new FileOutputStream(new File(getNoBackupFilesDir(), "wake-proof"))) {
            out.write(Integer.toString(android.os.Process.myPid()).getBytes(java.nio.charset.StandardCharsets.US_ASCII));
            out.getFD().sync();
        } catch (Exception e) { throw new IllegalStateException(e); }
        return false;
    }
    @Override public boolean onStopJob(JobParameters params) { return false; }
}
""")
    write(root, "app/src/androidTest/java/org/example/attachprobe/PeriodicWakeTest.java", """package org.example.attachprobe;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.os.Bundle;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
@RunWith(AndroidJUnit4.class)
public class PeriodicWakeTest {
    @Test public void register() throws Exception {
        Context app = InstrumentationRegistry.getInstrumentation().getTargetContext();
        JobScheduler scheduler = app.getSystemService(JobScheduler.class);
        scheduler.cancel(71302);
        File proof = new File(app.getNoBackupFilesDir(), "wake-proof");
        if (proof.exists()) assertTrue(proof.delete());
        JobInfo info = new JobInfo.Builder(71302, new ComponentName(app, "org.example.attachprobe.ProbeJobService"))
            .setPeriodic(15*60*1000L).setPersisted(true)
            .setRequiresBatteryNotLow(true).setRequiresStorageNotLow(true).build();
        assertEquals(JobScheduler.RESULT_SUCCESS, scheduler.schedule(info));
        assertNotNull(scheduler.getPendingJob(71302));
        Thread.sleep(8000);
        Bundle b = new Bundle(); b.putString("probe_wake_before_trigger", proof.exists() ? "YES" : "NO");
        InstrumentationRegistry.getInstrumentation().sendStatus(2,b);
    }
}
""")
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
    direct, owner, loader = fields("direct"), fields("owner"), fields("loader")
    status(label + "_DIRECT_ACCESS", direct[0] if len(direct) == 1 else "MISSING")
    status(label + "_OWNER_REFLECTION", owner[0] if len(owner) == 1 else "MISSING")
    status(label + "_CLASS_LOADER", loader[0] if len(loader) == 1 else "MISSING")
    ok = ok and owner == ["PASS"] and len(direct) == len(loader) == 1
    for check in checks:
        if check in CHECKS: status(label + "_CHECK", check)
    status(label, "PASS" if ok else "FAIL")
    if not ok:
        # All data on this device are synthetic, public probe data.
        print(raw, flush=True)
        for line in fields("failed_step"): status(label + "_FAILED_STEP", line)
        for line in fields("exception"): status(label + "_EXCEPTION", line)
    return bool(ok)



def periodic_probe(adb):
    def shell(*args, **kwargs):
        return run([adb, "shell", *args], **kwargs)

    def require(condition, code):
        if not condition:
            raise RuntimeError(code)

    def prepare(label):
        shell("am", "force-stop", APP)
        shell("am", "start", "-W", "-n", APP + "/.ProbeActivity")
        pid = shell("pidof", APP).stdout.decode().strip()
        p = shell("am", "instrument", "--no-restart", "-w", "-r", "-e", "class",
                  APP + ".PeriodicWakeTest#register", RUNNER, checked=False, timeout=120)
        raw = p.stdout.decode("utf-8", "replace")
        print(raw, flush=True)
        vals = re.findall(r"(?m)^INSTRUMENTATION_STATUS: probe_wake_before_trigger=(YES|NO)\s*$", raw)
        require(p.returncode == 0 and len(vals) == 1 and re.search(r"(?m)^OK \(1 test\)\s*$", raw)
                and re.search(r"(?m)^INSTRUMENTATION_CODE: -1\s*$", raw), "PUBLIC_PERIODIC_PREPARE")
        status(label + "_EARLY_WAKE", vals[0])
        return pid, vals[0]

    try:
        shell("cmd", "battery", "reset")
        # Observe normal registration first. An early wake here is evidence, not a failure.
        prepare("PUBLIC_PERIODIC_NORMAL")
        shell("am", "force-stop", APP)
        # Use the same battery constraint mechanism as Android's own CTS.
        shell("cmd", "jobscheduler", "monitor-battery", "on")
        shell("cmd", "battery", "unplug")
        shell("cmd", "battery", "set", "-f", "level", "5")
        end = time.monotonic()+20
        while time.monotonic()<end:
            low = shell("cmd", "jobscheduler", "get-battery-not-low").stdout.strip() == b"false"
            charging = shell("cmd", "jobscheduler", "get-battery-charging").stdout.strip() == b"true"
            if low and not charging:
                break
            time.sleep(0.25)
        else: raise RuntimeError("PUBLIC_BATTERY_CONSTRAINT_NOT_OBSERVED")
        status("PUBLIC_BATTERY_CONSTRAINT", "PASS")
        pid, early = prepare("PUBLIC_PERIODIC_BLOCKED")
        require(early == "NO", "PUBLIC_EARLY_EXECUTION_WHILE_BLOCKED")
        shell("am", "start", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.HOME")
        end = time.monotonic()+20
        while time.monotonic()<end:
            shell("am", "kill", APP)
            if shell("pidof", APP, checked=False).returncode == 1:
                break
            time.sleep(0.5)
        else: raise RuntimeError("PUBLIC_PROCESS_NOT_STOPPED")
        job = shell("cmd", "jobscheduler", "get-job-state", "-u", "0", APP, "71302").stdout.decode()
        require("waiting" in job and "unknown" not in job, "PUBLIC_JOB_NOT_HELD")
        status("PUBLIC_HELD_JOB_SURVIVES_PROCESS_EXIT", "PASS")
        shell("cmd", "jobscheduler", "run", "-f", "-u", "0", APP, "71302")
        end = time.monotonic()+30
        while time.monotonic()<end:
            proof = shell("run-as", APP, "cat", "no_backup/wake-proof", checked=False)
            value = proof.stdout.decode().strip()
            if proof.returncode == 0 and re.fullmatch(r"[1-9][0-9]*", value):
                require(value != pid, "PUBLIC_WAKE_NOT_COLD")
                status("PUBLIC_FORCED_COLD_WAKE", "PASS")
                return True
            time.sleep(0.25)
        raise RuntimeError("PUBLIC_COLD_WAKE_MISSING")
    finally:
        shell("am", "force-stop", APP, checked=False)
        shell("cmd", "battery", "reset", checked=False)
        shell("cmd", "jobscheduler", "monitor-battery", "off", checked=False)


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
                periodic = periodic_probe(adb) if standard and attach else False
                status("PUBLIC_PERIODIC_PROBE", "PASS" if periodic else "FAIL")
                return 0 if standard and attach and periodic else 1
            finally:
                emu.terminate()
                try: emu.wait(timeout=20)
                except subprocess.TimeoutExpired: emu.kill(); emu.wait()


if __name__ == "__main__":
    raise SystemExit(main())
