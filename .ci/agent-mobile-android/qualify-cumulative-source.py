"""Run the existing full source qualification on the admitted private revision.

Only fixed stage codes, counts and failing TAP indices are public.
No source, private compiler text, APK, artifacts or credentials leave the runner.
"""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

def status(key, value):
    print(key + "=" + str(value), flush=True)

class StageFailure(Exception):
    pass

def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    if not token:
        status("PRIVATE_READ", "TOKEN_UNAVAILABLE")
        return 1
    pin, tree = os.environ["PRIVATE_PIN"], os.environ["PRIVATE_TREE"]
    with tempfile.TemporaryDirectory(prefix="iwxa-mobile-source-", dir=os.environ["RUNNER_TEMP"]) as tmp:
        root = Path(tmp)
        source = root / "source"
        source.mkdir()
        env = dict(os.environ)
        env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1",
                    "npm_config_cache": str(root / "npm")})
        def run(args, cwd=source, timeout=600, custom=None):
            return subprocess.run(args, cwd=cwd, env=env if custom is None else custom,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        def require(ok, stage):
            if not ok:
                status(stage, "FAIL")
                raise StageFailure()
        def stage(label, args, cwd=source, timeout=600):
            status(label, "STARTED")
            result = run(args, cwd=cwd, timeout=timeout)
            require(result.returncode == 0, label)
            status(label, "PASS")
            return result.stdout
        try:
            stage("GIT_INIT", ["git", "init", "-q"])
            auth = dict(env)
            auth.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
                         "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " +
                         base64.b64encode(("x-access-token:" + token).encode()).decode()})
            fetched = run(["git", "fetch", "--no-tags", "--depth", "1",
                           "https://github.com/Faust-S/iwxa-personal-agent.git", pin],
                          custom=auth, timeout=180)
            del auth, token
            require(fetched.returncode == 0, "PRIVATE_READ")
            stage("PRIVATE_CHECKOUT", ["git", "checkout", "--detach", "-q", pin])
            require(run(["git", "rev-parse", "HEAD"]).stdout.decode().strip() == pin
                    and run(["git", "rev-parse", "HEAD^{tree}"]).stdout.decode().strip() == tree,
                    "PRIVATE_PIN")
            status("PRIVATE_READ", "PASS")
            status("SOURCE_PIN", pin)
            mobile = source / "mobile"
            spec = json.loads((mobile / "product/t3-source.json").read_text())
            require(spec.get("repository") == "Faust-S/knowledge"
                    and spec.get("revision") == env["T3_PIN"]
                    and spec.get("tree") == env["T3_TREE"], "T3_SOURCE_PIN")
            status("T3_SOURCE_PIN", "PASS")
            stage("HOST_DEPENDENCIES", [sys.executable, "-m", "pip", "install",
                  "--disable-pip-version-check", "-r", "requirements.txt", "pytest==9.0.2"],
                  timeout=300)
            stage("NPM_CI", ["npm", "ci", "--no-audit", "--no-fund"], cwd=mobile, timeout=300)
            status("FULL_MOBILE_SOURCE_REGRESSION", "STARTED")
            result = run(["npm", "run", "check:source"], cwd=mobile, timeout=900)
            log = result.stdout.decode("utf-8", "replace")
            counts = {}
            for name in ("tests", "pass", "fail", "skipped", "cancelled", "todo"):
                values = re.findall(r"(?m)^# " + name + r" ([0-9]{1,6})\s*$", log)
                if values:
                    counts[name] = int(values[-1])
                    status("SOURCE_" + name.upper(), counts[name])
            for index in sorted({int(v) for v in re.findall(r"(?m)^not ok ([0-9]{1,6})(?: |$)", log)})[:100]:
                status("SOURCE_FAILED_INDEX", index)
            require(result.returncode == 0 and "SOURCE_PASS; NATIVE_NOT_RUN" in log
                    and counts.get("tests", 0) > 0 and counts.get("pass", 0) > 0
                    and counts.get("fail") == 0 and counts.get("cancelled", 0) == 0
                    and counts.get("todo", 0) == 0
                    and counts["pass"] + counts.get("skipped", 0) == counts["tests"],
                    "FULL_MOBILE_SOURCE_REGRESSION")
            status("FULL_MOBILE_SOURCE_REGRESSION", "PASS")
            status("ANDROID_INSTALLED", "NOT_RUN")
            return 0
        except (StageFailure, OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            status("QUALIFICATION", "FAIL")
            return 1

if __name__ == "__main__":
    sys.exit(main())
