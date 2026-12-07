"""Disposable Android product CPU witness for real public catalog files.

No private source, prompts, generated text, credentials, or unencrypted APK
leave this runner. No physical phone or GPU performance claim.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import zipfile

APP = "ru.iwxa.agent.mobile"
TEST = APP + ".test"
RUNNER = TEST + "/androidx.test.runner.AndroidJUnitRunner"
KEYS = ("light", "qwenmini", "qwensmall", "balanced", "qwenmedium", "qwentwo",
        "qweninstruct", "qwenfour", "qwenmodern")
MODES = ("compact", "default")
STAGES = {"DEVICE_WEIGHTS", "DISCOVERY", "CATALOG_STATUS", "LOAD", "LOAD_STATUS",
          "TURN_1", "TURN_2", "TURN_STATUS", "UNLOAD", "UNLOAD_STATUS",
          "RELOAD", "FINAL_UNLOAD", "FINAL_STATUS"}

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def receipts(output):
    def field(name, pattern):
        return re.findall(rb"(?m)^INSTRUMENTATION_STATUS: " + name.encode() +
                          b"=(" + pattern + rb")\r?$", output)
    passed = (field("iwxa_catalog_weights", b"PASS") == [b"PASS"] and
              field("iwxa_catalog_product_cpu", b"PASS") == [b"PASS"] and
              re.search(rb"(?m)^OK \(1 test\)\s*$", output) is not None)
    stages = [x.decode("ascii") for x in field("iwxa_catalog_stage", b"[A-Z_0-9]{1,40}")]
    if stages and stages[-1] not in STAGES:
        stages = []
    quality = field("iwxa_catalog_quality", b"[0-2]/2")
    mode = field("iwxa_catalog_generation_mode", b"FAST|AUTO")
    thinking = field("iwxa_catalog_thinking", b"AVAILABLE|UNAVAILABLE")
    expected_stages = ["DEVICE_WEIGHTS","DISCOVERY","CATALOG_STATUS","LOAD","LOAD_STATUS",
                       "TURN_1","TURN_STATUS","TURN_2","TURN_STATUS","UNLOAD","UNLOAD_STATUS",
                       "RELOAD","LOAD_STATUS","FINAL_UNLOAD","FINAL_STATUS"]
    metrics = field("iwxa_catalog_metric", b"(?:AVAILABLE_RAM_BYTES|LOAD_MS|TURN_[12]_(?:MS|TOKENS|FIRST_TEXT_MS|PEAK_RSS_KIB|THERMAL)):[0-9]{1,15}")
    finishes = field("iwxa_catalog_finish", b"TURN_[12]:(?:EOG|LIMIT)")
    parsed = {}
    for item in metrics:
        name, value = item.decode("ascii").split(":")
        if name in parsed:
            passed = False
        parsed[name] = int(value)
    passed = (passed and stages == expected_stages and len(quality) == len(mode) == len(thinking) == 1 and
              len(finishes) == 2 and finishes[0].startswith(b"TURN_1:") and finishes[1].startswith(b"TURN_2:") and
              all(parsed.get(k, 0) > 0 for k in ("LOAD_MS","TURN_1_MS","TURN_2_MS","TURN_1_TOKENS","TURN_2_TOKENS","AVAILABLE_RAM_BYTES")))
    errors = field("iwxa_catalog_error", b"LOCAL_[A-Z_]{1,64}|NATIVE_REJECTED|TIMEOUT")
    assertion = re.findall(rb"\b(CATALOG_[A-Z_]{1,64})\b", output)
    return dict(passed=passed, stages=stages, metrics=parsed, quality=quality, mode=mode,
                thinking=thinking, finishes=finishes, errors=errors, assertions=sorted(set(assertion))[:8])

def run_catalog(adb, apk, mobile, root, env, keys, emit):
    def run(args, timeout=60, stdin=None):
        return subprocess.run([str(x) for x in args], env=env, stdin=stdin,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    def disposable():
        return (run([adb,"shell","getprop","ro.kernel.qemu"]).stdout.strip() == b"1" and
                run([adb,"emu","avd","name"]).stdout.splitlines()[:1] == [b"iwxa_mobile_ci"] and
                run([adb,"shell","getprop","ro.product.cpu.abi"]).stdout.strip() == b"x86_64")
    if not disposable():
        raise RuntimeError("CATALOG_DISPOSABLE_EMULATOR")
    keys = tuple(keys.split(","))
    if not keys or len(set(keys)) != len(keys) or any(k not in KEYS for k in keys):
        raise RuntimeError("CATALOG_BATCH")
    manifest = (mobile / "native/recommended-models.json").read_bytes()
    with zipfile.ZipFile(apk) as z:
        if z.read("assets/iwxa/recommended-models.json") != manifest:
            raise RuntimeError("CATALOG_APK_MANIFEST_IDENTITY")
    profiles = json.loads(manifest)["profiles"]
    emit("CATALOG_APK_MANIFEST_IDENTITY","PASS")
    emit("CATALOG_ENVIRONMENT","ANDROID_X86_64_EMULATOR_CPU")
    emit("CATALOG_PHYSICAL_ARM64","NOT_RUN")
    emit("CATALOG_GPU","NOT_RUN")
    end = time.monotonic() + 5400
    successes = 0
    def reset():
        if not disposable():
            raise RuntimeError("CATALOG_DISPOSABLE_EMULATOR")
        run([adb,"shell","am","force-stop",TEST])
        run([adb,"shell","am","force-stop",APP])
        clear = run([adb,"shell","pm","clear",APP])
        if clear.returncode or clear.stdout.strip() != b"Success":
            raise RuntimeError("CATALOG_RESET")
    for key in keys:
        prefix = "CATALOG_" + key.upper()
        found = [p for p in profiles if p.get("key") == key]
        if len(found) != 1:
            raise RuntimeError("CATALOG_PROFILE_IDENTITY")
        p = found[0]
        file, model_id, size, sha = p["file"], p["id"], p["bytes"], p["sha256"]
        if (p.get("retired") or "projector" in p or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}\.gguf",file) or
            not re.fullmatch(r"[a-f0-9-]{36}_" + re.escape(file),model_id) or
            type(size) is not int or not 4 <= size <= 4*1024**3 or
            not re.fullmatch(r"[0-9a-f]{64}",sha) or not re.fullmatch(r"[0-9a-f]{40}",p["revision"]) or
            not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+",p["repository"])):
            raise RuntimeError("CATALOG_PROFILE_IDENTITY")
        path = root / (key + ".gguf")
        if time.monotonic() >= end:
            emit(prefix+"_DOWNLOAD","NOT_RUN_TIME_BUDGET")
            for mode in MODES: emit(prefix+"_"+mode.upper(),"NOT_RUN_TIME_BUDGET")
            continue
        emit("CATALOG_MODEL",key)
        url = "https://huggingface.co/" + p["repository"] + "/resolve/" + p["revision"] + "/" + file
        try:
            try:
                t = run(["curl","--silent","--show-error","--fail","--location","--retry","2",
                         "--proto","=https","--proto-redir","=https","--max-time","900",
                         "--max-filesize",str(size),"--output",path,url],timeout=920)
                verified = t.returncode == 0 and path.is_file() and path.stat().st_size == size and digest(path) == sha
            except (OSError, subprocess.TimeoutExpired):
                verified = False
            emit(prefix+"_DOWNLOAD","PASS" if verified else "FAIL")
            if not verified:
                for mode in MODES: emit(prefix+"_"+mode.upper(),"NOT_RUN_DOWNLOAD")
                continue
            for mode in MODES:
                label = prefix+"_"+mode.upper()
                if time.monotonic() >= end:
                    emit(label,"NOT_RUN_TIME_BUDGET")
                    continue
                try:
                    reset()
                    # Staging is test-only, with no extra inference path.
                    remote = "no_backup/gguf/" + model_id
                    command = "run-as " + APP + " sh -c 'mkdir -p no_backup/gguf && cat > " + remote + "'"
                    with path.open("rb") as f:
                        transfer = run([adb,"shell","-T",command],timeout=300,stdin=f)
                    if transfer.returncode:
                        emit(label+"_TRANSFER","FAIL"); emit(label,"FAIL"); continue
                    emit(label+"_TRANSFER","PASS")
                    timeout = min(1000, max(1, int(end-time.monotonic())))
                    r = run([adb,"shell","am","instrument","-w","-r","-e","class",
                             APP+".InstalledRouteTest#installedCatalogTextModel",
                             "-e","iwxaCatalogKey",key,"-e","iwxaCatalogMode",mode,RUNNER],timeout=timeout)
                    result = receipts(r.stdout)
                    if result["stages"]: emit(label+"_LAST_STAGE",result["stages"][-1])
                    for metric,value in result["metrics"].items(): emit(label+"_"+metric,value)
                    for name in ("quality","mode","thinking","finishes","errors","assertions"):
                        for item in result[name]: emit(label+"_"+name.upper(),item.decode("ascii"))
                    ok = r.returncode == 0 and result["passed"]
                    emit(label,"PASS" if ok else "FAIL")
                    successes += int(ok)
                except subprocess.TimeoutExpired:
                    emit(label,"TIMEOUT")
                finally:
                    reset()
        finally:
            path.unlink(missing_ok=True)
    emit("CATALOG_CPU_ROUTES",str(successes)+"/"+str(2*len(keys)))
    return successes == 2*len(keys)

def self_test():
    def out(stages, tail):
        return ("\n".join("INSTRUMENTATION_STATUS: iwxa_catalog_stage="+s for s in stages)+"\n"+tail).encode()
    good = ["DEVICE_WEIGHTS","DISCOVERY","CATALOG_STATUS","LOAD","LOAD_STATUS",
            "TURN_1","TURN_STATUS","TURN_2","TURN_STATUS","UNLOAD","UNLOAD_STATUS",
            "RELOAD","LOAD_STATUS","FINAL_UNLOAD","FINAL_STATUS"]
    data = "\n".join("INSTRUMENTATION_STATUS: "+line for line in [
        "iwxa_catalog_weights=PASS","iwxa_catalog_product_cpu=PASS",
        "iwxa_catalog_quality=1/2","iwxa_catalog_generation_mode=FAST","iwxa_catalog_thinking=AVAILABLE",
        "iwxa_catalog_finish=TURN_1:EOG","iwxa_catalog_finish=TURN_2:LIMIT",
        *["iwxa_catalog_metric="+x+":1" for x in ("LOAD_MS","AVAILABLE_RAM_BYTES","TURN_1_MS","TURN_2_MS","TURN_1_TOKENS","TURN_2_TOKENS")]])+"\nOK (1 test)\n"
    assert receipts(out(good,data))["passed"]
    assert not receipts(out(good[:-1],data))["passed"]
    assert not receipts(out(good,data.replace("iwxa_catalog_weights=PASS","iwxa_catalog_weights=FAIL")))["passed"]
    assert not receipts(out(good,data.replace("iwxa_catalog_finish=TURN_2:LIMIT","iwxa_catalog_finish=TURN_1:LIMIT")))["passed"]
    assert not receipts(out(good,data.replace("iwxa_catalog_metric=LOAD_MS:1","iwxa_catalog_metric=LOAD_MS:0")))["passed"]
    assert not receipts(out(good,data.replace("OK (1 test)","FAILURES!!!")))["passed"]
    assert not receipts(out(good,data+"\nINSTRUMENTATION_STATUS: iwxa_catalog_metric=LOAD_MS:3"))["passed"]
    print("CATALOG_RECEIPT_POLICY=7/7",flush=True)

if __name__ == "__main__":
    self_test()
