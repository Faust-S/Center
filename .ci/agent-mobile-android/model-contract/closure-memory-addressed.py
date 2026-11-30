"""Two isolated checks, no private artifacts and no Android APK rebuild."""
import base64
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import diagnose as d


def once(text, before, after):
    d.require(text.count(before) == 1, "PROBE_ANCHOR")
    return text.replace(before, after, 1)


def t3_check(mobile, root, env):
    raw = d.command("MODULE_CLOSURE_TEST", [sys.executable,
        str(mobile/"qualification/test_t3_native_module_sources.py")], root, env, 60)
    d.require(b"Ran 1 test" in raw and b"OK" in raw, "CLOSURE_RECEIPT")
    d.status("MODULE_CLOSURE_TESTS", "1/1")
    raw = d.command("T3_SESSION_REGRESSION", ["node", "--test", "--test-reporter=tap",
        str(mobile/"qualification/t3-native-session.test.mjs"),
        str(mobile/"qualification/t3-staging.test.mjs")], root, env, 120)
    counts = {}
    for key in ("tests", "pass", "fail", "skipped"):
        v = re.findall(rb"(?m)^# "+key.encode()+rb" ([0-9]+)\r?$", raw)
        d.require(len(v) == 1, "T3_NODE_RECEIPT")
        counts[key] = int(v[0])
        d.status("T3_NODE_"+key.upper(), counts[key])
    d.require(counts["tests"] >= 39 and counts["tests"] == counts["pass"]
              and counts["fail"] == counts["skipped"] == 0, "T3_NODE_INCOMPLETE")
    pin = json.loads((mobile/"product/t3-source.json").read_text())
    d.require(pin["repository"] == "Faust-S/knowledge" and
              pin["revision"] == env["T3_PIN"] and pin["tree"] == env["T3_TREE"], "T3_PIN")
    source = root/"t3"
    d.checkout(source, "https://github.com/Faust-S/knowledge.git", env["T3_PIN"], env["T3_TREE"], env)
    build = root/"t3-build"
    d.status("STAGE_STARTED", "ORIGINAL_T3_BUILD")
    result = subprocess.run([sys.executable, str(mobile/"scripts/prepare-original-t3.py"),
        str(source), str(build)], cwd=root, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=1800, check=False)
    # Only fixed public receipt keys and allowlisted error codes, never
    # raw compiler output, private module text or host paths.
    output = result.stdout.decode("utf-8", "replace")
    for line in output.splitlines():
        if re.fullmatch(r"MOBILE_T3_(?:ORIGINAL_KERNEL|NATIVE_MODULE_STAGE|EXCHANGE_ADAPTER_TEST|CONVERSATION_REGISTRATION_TEST|ORIGINAL_BUILD|ONE_DIST)=PASS", line) or re.fullmatch(r"MOBILE_T3_NATIVE_MODULE_SOURCES=[0-9]{1,3}", line) or re.fullmatch(r"MOBILE_T3_ASSEMBLER_TYPE=(?:TypeError|ReferenceError|SyntaxError|RangeError)", line) or re.fullmatch(r"MOBILE_T3_ASSEMBLER_CODE=(?:T3_AGENT_ONE_DIST_|T3_D1_DIST_|T2_QUALIFIED_KERNEL_STAGE_|T3_D5_MODULE_|T2_EXTERNAL_MODULE_|FACTORY2_WITNESS_|ERR_)[A-Z0-9_]{1,100}", line) or re.fullmatch(r"MOBILE_T3_TYPE_LOCATION=(?:NativeInferencePanel\.tsx|NativeInferenceLauncher\.tsx|ConversationArchivePanel\.tsx|native-t3-session\.d\.mts|ExportView\.tsx|ImportView\.tsx|android-package-file\.d\.mts|index\.ts):[0-9]{1,5}:[0-9]{1,4}:TS[0-9]{4,5}", line):
            print(line, flush=True)
        if re.fullmatch(r"RuntimeError: MOBILE_T3_[A-Z0-9_]{1,100}", line):
            d.status("T3_FAILURE_CODE", line.split(": ", 1)[1])
    d.require(result.returncode == 0 and "MOBILE_T3_NATIVE_MODULE_SOURCES=9" in output
              and "MOBILE_T3_ONE_DIST=PASS" in output, "ORIGINAL_T3_BUILD_FAIL")
    d.status("ORIGINAL_T3_BUILD", "PASS")
    staging = root/"www-stage"
    staging.mkdir()
    # Execute the actual Agent staging function on the original built dist.
    verify = """import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [mobile,buildRoot,stage]=process.argv.slice(1);
const {stageOriginalT3}=await import(pathToFileURL(mobile+'/scripts/stage-original-t3.mjs').href);
const pin=JSON.parse(readFileSync(mobile+'/product/t3-source.json','utf8'));
const productVersion=JSON.parse(readFileSync(mobile+'/package.json','utf8')).version;
const receipt=stageOriginalT3({buildRoot,stage,pin,productVersion});
if(!receipt.workspaceLifecycle||!receipt.nativeModelBridge||!receipt.exchangeEnabled||!receipt.conversationArchiveEnabled||receipt.signedOwner)throw Error('STAGE_RECEIPT');
console.log('T3_STAGED_FILES='+receipt.files);"""
    raw = d.command("EXACT_T3_ASSET_STAGE", ["node","--input-type=module","-e",verify,
        str(mobile),str(build),str(staging)], root, env, 180)
    rows = re.findall(rb"(?m)^T3_STAGED_FILES=([0-9]+)\r?$", raw)
    d.require(len(rows) == 1 and int(rows[0]) > 0, "T3_STAGE_RECEIPT")
    d.status("T3_STAGED_FILES", int(rows[0]))


def memory_probe(mobile, root, env):
    comparison = runpy.run_path(str(d.HERE/"compare-range.py"))
    model_pin = next(p for p in comparison["PINS"] if p["key"] == "qwenfourteen")
    catalog = json.loads((mobile/"native/recommended-models.json").read_text())["profiles"]
    matches = [p for p in catalog if p["key"] == model_pin["key"]]
    d.require(len(matches) == 1 and all(matches[0].get(k) == v for k,v in model_pin.items()), "MODEL_PIN")
    native = json.loads((mobile/"native/llama-source.json").read_text())
    d.require(native["revision"] == d.LLAMA_PIN, "LLAMA_PIN")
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
    shutil.copyfile(d.HERE/"CMakeLists.txt", work/"CMakeLists.txt")
    build = root/"build"
    d.command("PUBLIC_CONFIGURE", ["cmake","-S",str(work),"-B",str(build),
        "-DCMAKE_BUILD_TYPE=Release","-DLLAMA_SOURCE="+str(llama)], root, env, 180)
    d.command("PUBLIC_BUILD", ["cmake","--build",str(build),"--target","iwxa-contract-probe",
        "--parallel","4"], root, env, 1500)
    available = int(next(l.split()[1] for l in Path("/proc/meminfo").read_text().splitlines()
                         if l.startswith("MemAvailable:")))
    d.require(available*1024 >= model_pin["bytes"]+2*1024**3, "HOST_MEMORY_PREFLIGHT")
    d.require(shutil.disk_usage(root).free >= model_pin["bytes"]+512*1024**2, "HOST_DISK_PREFLIGHT")
    model = root/"model.gguf"
    comparison["download"](model_pin, model, root, env)
    binary = build/"bin/iwxa-contract-probe"
    system = comparison["SYSTEM"]
    prompt, expected = comparison["OBJECTIVE"]["INVENTORY"]
    passed = 0
    for extra,batch in ((1,512),(0,512),(1,128),(0,128)):
        tag = f"EXTRA_{extra}_BATCH_{batch}"
        f = root/tag; f.mkdir()
        (f/"system.txt").write_text(system,encoding="utf-8")
        (f/"prompt.txt").write_text(prompt,encoding="utf-8")
        out = f/"answer.txt"; peak = f/"peak.txt"
        e = dict(env);e["IWXA_EXTRA_BUFFERS"]=str(extra);e["IWXA_BATCH_SIZE"]=str(batch)
        try:
            start = time.monotonic()
            raw = d.command("ALLOC_INFERENCE", ["/usr/bin/time","-f","%M","-o",str(peak),
                str(binary),str(model),str(f/"system.txt"),str(f/"prompt.txt"),str(out),"17","-"],
                f,e,600,announce=False)
            elapsed = round((time.monotonic()-start)*1000)
            settings = re.findall(rb"(?m)^IWXA_ALLOC_SETTINGS=([01]):([0-9]+):2048\r?$",raw)
            d.require(settings==[(str(extra).encode(),str(batch).encode())],"ALLOC_SETTINGS")
            rss = re.findall(rb"(?m)^IWXA_RSS=([A-Z_]+):([0-9]+):([0-9]+):([0-9]+):([0-9]+)\r?$",raw)
            d.require([r[0] for r in rss] == [b"BEFORE_LOAD",b"AFTER_MODEL",b"AFTER_CONTEXT",
                      b"AFTER_PREFILL",b"AFTER_GENERATION"], "RSS_RECEIPT")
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
            quality = end[0][0]==b"EOG" and final==expected
            load,pref,decode=map(int,timing[0])
            d.status("ALLOC_CASE",f"{tag}:{end[0][0].decode()}:{int(end[0][1])}:THINK_{thinking}:QUALITY_{int(quality)}:PEAK_KIB_{int(peak.read_text().strip())}:TOTAL_MS_{elapsed}:LOAD_MS_{load}:PREFILL_MS_{pref}:DECODE_MS_{decode}")
            passed+=1
        except (d.StageFailure,OSError,UnicodeError,ValueError):
            d.status("ALLOC_CASE",tag+":INFRA_FAILURE")
    d.require(passed==4,"ALLOC_COMPARISON_INCOMPLETE")
    d.status("ALLOC_COMPARISON_RECEIPTS","4/4")
    d.status("ANDROID_MEMORY","NOT_RUN")


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    phase = os.environ.get("QUALIFICATION_PHASE","")
    d.require(phase in ("t3-closure","memory-causal"),"PHASE")
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m3411-",dir=env["RUNNER_TEMP"]) as folder:
        root=Path(folder);source=root/"source";auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        if phase=="t3-closure":t3_check(source/"mobile",root,env)
        else:memory_probe(source/"mobile",root,env)
        d.status("PRODUCT_APK","NOT_RUN")
        d.status("PHYSICAL_ARM64","NOT_RUN")

if __name__=="__main__":
    try:main()
    except d.StageFailure as exc:
        d.status("M3411_BLOCKED",str(exc));raise SystemExit(1)
    except Exception:
        d.status("M3411_BLOCKED","UNCLASSIFIED");raise SystemExit(1)
