"""Repeat the original owner build only for a confirmed Gradle rate limit."""
import math
import re
import time
from gradle_retry import RETRY_DELAYS, retry_delay


def owner_retry_delay(output, attempt, node_tests):
    text = output.decode("utf-8", "replace")
    lines = text.splitlines()
    required = ("IMAGE_PACKAGING_TESTS=PASS", "ANDROID_GRADLE_WRAPPER_PASS",
                "ANDROID_GRADLE_CONFIGURATION_STARTED", "Error: RELEASE_STAGE_FAILED: ./gradlew")
    if any(lines.count(marker) != 1 for marker in required):
        return None
    if "OWNER_ARM64_CANDIDATE_BUILT; PHYSICAL_EXECUTION_AND_RELEASE_SIGNING_NOT_RUN" in lines:
        return None
    for key, value in (("tests", node_tests), ("pass", node_tests), ("fail", 0), ("skipped", 0), ("todo", 0)):
        if re.findall(r"(?m)^# " + key + r" (\d+)\s*$", text) != [str(value)]:
            return None
    return retry_delay(output, attempt)


def run_owner_release(invoke, reset, status, node_tests, *, budget=6600,
                      clock=time.monotonic, sleep=time.sleep):
    """Keep one deadline across the original build attempts and cooldowns."""
    deadline = clock() + budget
    for attempt in range(1 + len(RETRY_DELAYS)):
        remaining = math.floor(deadline - clock())
        if remaining <= 0:
            raise ValueError("OWNER_ASSEMBLY_BUDGET")
        status("OWNER_ASSEMBLY_ATTEMPT", attempt + 1)
        result = invoke(min(5400, remaining))
        if result.returncode == 0:
            return result
        delay = owner_retry_delay(result.stdout, attempt, node_tests)
        if delay is None or deadline - clock() <= delay + 60:
            return result
        status("OWNER_ASSEMBLY_RETRY_REASON", "HTTP_429")
        status("OWNER_ASSEMBLY_RETRY_DELAY_SECONDS", delay)
        reset()
        if deadline - clock() <= delay + 60:
            return result
        sleep(delay)
    raise AssertionError("OWNER_ASSEMBLY_RETRY_EXHAUSTED")


def reset_generated_android(source, pin, tree, checked, env):
    """Remove only the ignored, generated Android tree of the disposable checkout."""
    from pathlib import Path
    import shutil
    source = Path(source)
    mobile = source / "mobile"
    android = mobile / "android"
    def require(ok):
        if not ok:
            raise ValueError("OWNER_ANDROID_RESET_REFUSED")
    def git(*args):
        return checked(["git", *args], source, env, 60)
    require(source.is_dir() and not source.is_symlink() and mobile.is_dir() and not mobile.is_symlink()
            and android.is_dir() and not android.is_symlink())
    require(android.resolve() == source.resolve() / "mobile" / "android")
    for ref, expected in (("HEAD", pin), ("HEAD^{tree}", tree)):
        result = git("rev-parse", ref)
        require(result.returncode == 0 and result.stdout.decode().strip() == expected)
    require(git("diff", "--quiet", "HEAD", "--").returncode == 0)
    tracked = git("ls-files", "--", "mobile/android")
    require(tracked.returncode == 0 and tracked.stdout == b"")
    require(git("check-ignore", "-q", "--", "mobile/android/").returncode == 0)
    shutil.rmtree(android)
    require(not android.exists() and not android.is_symlink())
