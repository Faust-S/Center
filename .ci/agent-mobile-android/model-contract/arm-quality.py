"""Public ARM64-only experiment. No private source, credentials or APK."""
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import tempfile
import time
import diagnose as d

def once(text, before, after):
    d.require(text.count(before) == 1, "PROBE_ANCHOR")
    return text.replace(before, after, 1)


def classify(final, expected, finish):
    if finish != b"EOG":
        return "LIMIT"
    if final is None:
        return "NO_FINAL"
    if final == expected:
        return "EXACT"
    # Only unambiguous numerical punctuation or a single explicit wrapper.
    # Do not credit free-form answers which merely contain the expected digit.
    if re.fullmatch(r"(?:\*\*)?"+re.escape(expected)+r"(?:\*\*)?[.!]?", final):
        return "FORMAT_ONLY"
    if re.fullmatch(r"[+-]?[0-9]+", expected) and re.fullmatch(r"[+-]?[0-9]+", final):
        return "WRONG_INTEGER"
    return "NONEXACT"


def classify_self_test():
    for final, expected, finish, result in (
        ("72","72",b"EOG","EXACT"),
        ("72.","72",b"EOG","FORMAT_ONLY"),
        ("**72**","72",b"EOG","FORMAT_ONLY"),
        ("71","72",b"EOG","WRONG_INTEGER"),
        ("72 and 71","72",b"EOG","NONEXACT"),
        ("A-205","A-205",b"EOG","EXACT"),
        (None,"72",b"EOG","NO_FINAL"),
        ("72","72",b"LIMIT","LIMIT"),
    ):
        d.require(classify(final, expected, finish)==result,"CLASSIFIER_SELF_TEST")
    d.status("CLASSIFIER_SELF_TEST","8/8")


def memory_probe(model_pin, root, env):
    comparison = runpy.run_path(str(d.HERE/"compare-range.py"))
    comparison["self_test"]()
    d.require(platform.machine() == "aarch64", "HOST_NOT_ARM64")
    d.require(d.LLAMA_PIN == "5220a2d4040aa75f52678ebf52d77a0fba85de9f", "LLAMA_PIN")
    d.status("HOST_ARCH", platform.machine())
    d.status("MODEL", model_pin["key"])
    d.status("MODEL_SHA256", model_pin["sha256"])
    d.status("LLAMA_PIN", d.LLAMA_PIN)
    d.status("CONTEXT", 2048)
    d.status("BATCH", 512)
    d.status("THREADS", 2)
    d.status("SEEDS", "17,23")
    d.status("ANSWER_BUDGET", 512)
    d.status("GGML_NATIVE", "ON")
    d.status("ANDROID_PHYSICAL", "NOT_RUN")
    llama = root/"llama"
    d.checkout(llama, "https://github.com/ggml-org/llama.cpp.git", d.LLAMA_PIN, None, env)
    probe = (d.HERE/"probe.cpp").read_text()
    probe = once(probe, "#include <algorithm>", "#include <algorithm>\n#include <cstdlib>")
    probe = once(probe, "static void probe(char **argv) {", r"""// Read current Linux process memory, not Android memory or free device RAM.
static void rss(const char *stage) {
    std::ifstream f("/proc/self/status");
    std::string line;
    long long resident=-1,peak=-1,anon=-1,file=-1;
    while (std::getline(f,line)) {
        auto value=[&](const char *key,long long &target) {
            std::string prefix(key);
            if (line.compare(0,prefix.size(),prefix)==0)
                target=std::stoll(line.substr(prefix.size()));
        };
        value("VmRSS:",resident);value("VmHWM:",peak);
        value("RssAnon:",anon);value("RssFile:",file);
    }
    if(resident<0||peak<0||anon<0||file<0)throw std::runtime_error("rss");
    std::cout<<"IWXA_RSS="<<stage<<":"<<resident<<":"<<peak<<":"<<anon<<":"<<file<<std::endl;
}
static void probe(char **argv) {""")
    probe = once(probe, "    mp.n_gpu_layers = 0;", r"""    mp.n_gpu_layers = 0;
    const auto *repack = std::getenv("IWXA_EXTRA_BUFFERS");
    const auto *batch_size = std::getenv("IWXA_BATCH_SIZE");
    const std::string extra = repack ? repack : "";
    const int batch_limit = batch_size ? std::atoi(batch_size) : 0;
    if((extra!="0"&&extra!="1")||(batch_limit!=128&&batch_limit!=512))
        throw std::runtime_error("settings");
    mp.use_extra_bufts = extra=="1";
    rss("BEFORE_LOAD");""")
    probe = once(probe, '    if (!model) throw std::runtime_error("model");',
        '    if (!model) throw std::runtime_error("model");\n    rss("AFTER_MODEL");')
    probe = once(probe, "    cp.n_ctx = 8192; cp.n_batch = 512; cp.n_ubatch = 512;",
        "    cp.n_ctx = 2048; cp.n_batch = batch_limit; cp.n_ubatch = batch_limit;")
    probe = once(probe, '    if (!ctx) throw std::runtime_error("context");',
        '''    if (!ctx || llama_n_ctx(ctx.get())!=2048 ||
        llama_n_batch(ctx.get())!=static_cast<uint32_t>(batch_limit) ||
        llama_n_ubatch(ctx.get())!=static_cast<uint32_t>(batch_limit))
        throw std::runtime_error("context");
    rss("AFTER_CONTEXT");
    std::cout<<"IWXA_ALLOC_SETTINGS="<<extra<<":"<<batch_limit<<":2048"<<std::endl;''')
    probe = once(probe, "    for (size_t i = 0; i < tokens.size(); i += 512) {",
        "    const size_t chunk=llama_n_batch(ctx);\n    for (size_t i = 0; i < tokens.size(); i += chunk) {")
    probe = once(probe, "        const size_t n = std::min<size_t>(512, tokens.size() - i);",
        "        const size_t n = std::min<size_t>(chunk, tokens.size() - i);")
    probe = once(probe, "    const auto prefilled = clock::now();",
        '    const auto prefilled = clock::now();\n    rss("AFTER_PREFILL");')
    probe = once(probe, '        std::cout << "IWXA_PROBE_TIMING="',
        '        rss("AFTER_GENERATION");\n        std::cout << "IWXA_PROBE_TIMING="')
    work = root/"probe"
    work.mkdir()
    (work/"probe.cpp").write_text(probe)
    cmake = (d.HERE/"CMakeLists.txt").read_text()
    cmake = once(cmake, 'set(GGML_NATIVE OFF CACHE BOOL "" FORCE)', 'set(GGML_NATIVE ON CACHE BOOL "" FORCE)')
    (work/"CMakeLists.txt").write_text(cmake)
    build = root/"build"
    d.command("PUBLIC_CONFIGURE", ["cmake","-S",str(work),"-B",str(build),
        "-DCMAKE_BUILD_TYPE=Release","-DLLAMA_SOURCE="+str(llama)], root, env, 180)
    d.command("PUBLIC_BUILD", ["cmake","--build",str(build),"--target","iwxa-contract-probe",
        "--parallel","4"], root, env, 1500)
    available = int(next(l.split()[1] for l in Path("/proc/meminfo").read_text().splitlines()
                         if l.startswith("MemAvailable:")))
    d.status("HOST_AVAILABLE_KIB", available)
    d.status("HOST_DISK_FREE_BYTES", shutil.disk_usage(root).free)
    d.require(available*1024 >= model_pin["bytes"]+2*1024**3, "HOST_MEMORY_PREFLIGHT")
    d.require(shutil.disk_usage(root).free >= model_pin["bytes"]+512*1024**2, "HOST_DISK_PREFLIGHT")
    model = root/"model.gguf"
    comparison["download"](model_pin, model, root, env)
    binary = build/"bin/iwxa-contract-probe"
    system = comparison["SYSTEM"]
    classify_self_test()
    passed = 0
    quality_passed = 0
    cases = (("INVENTORY",0,17),("INVENTORY",1,17),
             ("INVENTORY",0,23),("INVENTORY",1,23),
             ("DOCUMENT",0,17),("CODE_TRACE",0,17))
    for case,extra,seed in cases:
        batch = 512
        prompt, expected = comparison["OBJECTIVE"][case]
        tag = f"{case}_EXTRA_{extra}_SEED_{seed}"
        f = root/tag; f.mkdir()
        (f/"system.txt").write_text(system,encoding="utf-8")
        (f/"prompt.txt").write_text(prompt,encoding="utf-8")
        out = f/"answer.txt"; peak = f/"peak.txt"
        e = dict(env);e["IWXA_EXTRA_BUFFERS"]=str(extra);e["IWXA_BATCH_SIZE"]=str(batch)
        d.status("ALLOC_STARTED", tag)
        try:
            start = time.monotonic()
            raw = d.command("ALLOC_INFERENCE", ["/usr/bin/time","-f","%M","-o",str(peak),
                str(binary),str(model),str(f/"system.txt"),str(f/"prompt.txt"),str(out),str(seed),"-"],
                f,e,1200,announce=False)
            elapsed = round((time.monotonic()-start)*1000)
            settings = re.findall(rb"(?m)^IWXA_ALLOC_SETTINGS=([01]):([0-9]+):2048\r?$",raw)
            d.require(settings==[(str(extra).encode(),str(batch).encode())],"ALLOC_SETTINGS")
            rss = re.findall(rb"(?m)^IWXA_RSS=([A-Z_]+):([0-9]+):([0-9]+):([0-9]+):([0-9]+)\r?$",raw)
            d.require([r[0] for r in rss] == [b"BEFORE_LOAD",b"AFTER_MODEL",b"AFTER_CONTEXT",
                      b"AFTER_PREFILL",b"AFTER_GENERATION"], "RSS_RECEIPT")
            d.require(all(int(resident)>0 and int(hwm)>=int(resident) for _,resident,hwm,_,_ in rss), "RSS_VALUES")
            for stage,resident,hwm,anon,file in rss:
                d.status("ALLOC_RSS", f"{tag}:{stage.decode()}:RSS_KIB_{int(resident)}:HWM_KIB_{int(hwm)}:ANON_KIB_{int(anon)}:FILE_KIB_{int(file)}")
            # Native logs can distinguish mapped, repacked, KV and compute
            # allocation sizes; only recognized buffer names/numbers leave.
            for line in raw.decode("utf-8","replace").splitlines():
                m = re.search(r"\b(CPU_Mapped|CPU_REPACK|CPU)\s+(model|KV|compute)\s+buffer size\s*=\s*([0-9]+(?:\.[0-9]+)?)\s+MiB\b",line)
                if m: d.status("ALLOC_BUFFER", f"{tag}:{m[1]}:{m[2]}:MIB_{m[3]}")
            end = re.findall(rb"(?m)^IWXA_PROBE=(EOG|LIMIT):([0-9]+)\r?$",raw)
            prefill = re.findall(rb"(?m)^IWXA_TEMPLATE_THINK_PREFILL=([01])\r?$",raw)
            timing = re.findall(rb"(?m)^IWXA_PROBE_TIMING=([0-9]+):([0-9]+):([0-9]+)\r?$",raw)
            d.require(len(end)==len(prefill)==len(timing)==1 and out.is_file()
                      and out.stat().st_size<=80000,"ALLOC_GENERATION_RECEIPT")
            body = out.read_text(encoding="utf-8",errors="strict")
            thinking,final = comparison["assess_thinking"](body,prefill[0]==b"1")
            assessment = classify(final, expected, end[0][0])
            quality = assessment == "EXACT"
            d.status("ANSWER_CLASS",tag+":"+assessment)
            # Only final text for the fixed public fixture, never chain of thought,
            # private input, user conversations, environment or source.
            if final is not None and len(final)<=160:
                d.status("PUBLIC_FIXTURE_FINAL",tag+":"+json.dumps(final, ensure_ascii=True))
            else:
                d.status("PUBLIC_FIXTURE_FINAL",tag+":OMITTED")

            load,pref,decode=map(int,timing[0])
            d.status("ALLOC_CASE",f"{tag}:{end[0][0].decode()}:{int(end[0][1])}:THINK_{thinking}:QUALITY_{int(quality)}:PEAK_KIB_{int(peak.read_text().strip())}:TOTAL_MS_{elapsed}:LOAD_MS_{load}:PREFILL_MS_{pref}:DECODE_MS_{decode}")
            passed+=1
            quality_passed += int(quality)
        except d.StageFailure as exc:
            d.status("ALLOC_CASE",tag+":FAIL_"+str(exc))
        except (OSError,UnicodeError,ValueError):
            d.status("ALLOC_CASE",tag+":INVALID_RECEIPT")
    d.status("DIAGNOSTIC_RECEIPTS",str(passed)+"/"+str(len(cases)))
    d.status("STRICT_OBJECTIVE_QUALITY",str(quality_passed)+"/"+str(len(cases)))
    d.status("ANDROID_MEMORY","NOT_RUN")
    d.require(passed==len(cases),"DIAGNOSTIC_INCOMPLETE")
    d.status("QUALITY_ACCEPTANCE","NOT_ESTABLISHED")


def main():
    key = "qweneight"
    pins = json.loads((d.HERE/"arm-memory-pins.json").read_text())
    matches = [p for p in pins if p["key"] == key]
    d.require(len(matches) == 1, "MODEL_SELECTION")
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-arm-memory-", dir=env["RUNNER_TEMP"]) as folder:
        memory_probe(matches[0], Path(folder), env)

if __name__ == "__main__":
    try:
        main()
    except d.StageFailure as exc:
        d.status("ARM_MEMORY_BLOCKED", str(exc))
        raise SystemExit(1)
    except Exception as exc:
        d.status("ARM_MEMORY_BLOCKED", type(exc).__name__)
        raise SystemExit(1)
