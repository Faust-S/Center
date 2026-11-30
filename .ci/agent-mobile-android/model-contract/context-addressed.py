"""Exact host-only comparison of three context allocations, without APK or private artifacts."""
import base64
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sys
import tempfile
import time
import diagnose as d
import resolved_cases as r
import metrics as m

SIZES=(2048,4096,8192)
CASES=("INVENTORY","REPLY_KNOWN","PHOTO_DETAILS")

def once(s,a,b):
    d.require(s.count(a)==1,"CONTEXT_PROBE_ANCHOR")
    return s.replace(a,b,1)

def source_checks(mobile,root,env):
    for name in ("main.mjs","local-model-state.mjs","local-dialogue.mjs"):
        d.command("JS_SYNTAX",["node","--check",str(mobile/"product"/name)],root,env)
    # Run actual source tests. Capture only TAP totals and fail after the
    # allocation fault matrix, so a stale assertion does not hide that evidence.
    import subprocess
    names=("model-state.test.mjs","model-catalog-view.test.mjs","llama-adapter.test.mjs","native-wiring.test.mjs")
    p=subprocess.run(["node","--test",*[str(mobile/"qualification"/n) for n in names]],
        cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    for key in ("tests","pass","fail","skipped"):
        matches=re.findall(rb"(?m)^# "+key.encode()+rb" ([0-9]+)\r?$",p.stdout)
        d.require(len(matches)==1,"NODE_RECEIPT")
        d.status("NODE_"+key.upper(),int(matches[0]))
    # Public runner logs contain only test numbers, not private test names/data.
    for match in re.findall(rb"(?m)^not ok ([0-9]+)(?: |$)",p.stdout):
        d.status("NODE_FAILED_INDEX",match.decode())
    raw=d.command("CONTEXT_ROLLBACK_MATRIX",["node",str(mobile/"qualification/run-llama-load-rollback.mjs")],root,env,120)
    d.require(b"ROLLBACK_FAULT_MATRIX=12/12" in raw and b"CONTEXT_ALLOCATION_MATRIX=10/10" in raw,"ALLOCATION_RECEIPT")
    d.status("ROLLBACK_FAULT_MATRIX","12/12")
    d.status("CONTEXT_ALLOCATION_MATRIX","10/10")
    d.require(p.returncode==0,"NODE_REGRESSION_FAIL")

def prepare_probe(mobile,work):
    s=(d.HERE/"probe.cpp").read_text()
    s=once(s,'#include "ggml-backend.h"','#include "ggml-backend.h"\n#include "iwxa_context_budget.h"\n#include <cstdlib>')
    s=once(s,"    cp.n_ctx = 8192; cp.n_batch = 512; cp.n_ubatch = 512;",'''    const auto *size_env = std::getenv("IWXA_CONTEXT_TOKENS");
    const int requested = size_env ? std::atoi(size_env) : 0;
    if (!iwxa_android::validContextSize(requested)) throw std::runtime_error("context_request");
    cp.n_ctx = requested; cp.n_batch = 512; cp.n_ubatch = 512;''')
    s=once(s,'    if (!ctx) throw std::runtime_error("context");','''    if (!ctx || llama_n_ctx(ctx.get()) != static_cast<uint32_t>(requested)) throw std::runtime_error("context");
    std::cout << "IWXA_CONTEXT_ALLOCATED=" << llama_n_ctx(ctx.get()) << std::endl;''')
    s=once(s,'''    if (sys_tokens.size() + user_tokens.size() + 512 + 4 > llama_n_ctx(ctx.get()))
        throw std::runtime_error("capacity");''','''    const auto input_tokens = sys_tokens.size() + user_tokens.size();
    if (input_tokens > INT32_MAX) throw std::runtime_error("token_count");
    std::cout << "IWXA_INPUT_TOKENS=" << input_tokens << std::endl;
    if (!iwxa_android::fits(requested, 0, static_cast<int>(input_tokens), 512)) {
        std::cout << "IWXA_CONTEXT_ADMISSION=REJECT" << std::endl;
        return;
    }
    std::cout << "IWXA_CONTEXT_ADMISSION=FIT" << std::endl;''')
    work.mkdir()
    (work/"probe.cpp").write_text(s)
    shutil.copyfile(d.HERE/"CMakeLists.txt",work/"CMakeLists.txt")
    shutil.copyfile(mobile/"native/llama-adapter/iwxa_context_budget.h",work/"iwxa_context_budget.h")

def memory_checks(mobile,root,env):
    compare=runpy.run_path(str(d.HERE/"compare-range.py"))
    p=next(p for p in compare["PINS"] if p["key"]=="qwenfourteen")
    rows=json.loads((mobile/"native/recommended-models.json").read_text())["profiles"]
    actual=[row for row in rows if row["key"]==p["key"]]
    d.require(len(actual)==1 and all(actual[0].get(k)==v for k,v in p.items()),"MODEL_PIN")
    sys.path.insert(0,str(mobile/"native/android/python"))
    import iwxa_document_source as doc
    d.require(Path(doc.__file__).resolve()==(mobile/"native/android/python/iwxa_document_source.py").resolve(),"PARSER_PIN")
    fixtures=r.expanded_cases(doc,d.cases(doc))
    pin=json.loads((mobile/"native/llama-source.json").read_text())
    d.require(pin["revision"]==d.LLAMA_PIN,"LLAMA_PIN")
    llama=root/"llama"
    d.checkout(llama,"https://github.com/ggml-org/llama.cpp.git",d.LLAMA_PIN,None,env)
    work=root/"probe";prepare_probe(mobile,work);build=root/"build"
    d.command("PUBLIC_CONFIGURE",["cmake","-S",str(work),"-B",str(build),"-DCMAKE_BUILD_TYPE=Release","-DLLAMA_SOURCE="+str(llama)],root,env,180)
    d.command("PUBLIC_BUILD",["cmake","--build",str(build),"--target","iwxa-contract-probe","--parallel","4"],root,env,1500)
    available=int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:")))
    d.require(available*1024>=p["bytes"]+2*1024**3,"HOST_MEMORY_BELOW_PREFLIGHT")
    d.require(shutil.disk_usage(root).free>=p["bytes"]+512*1024**2,"HOST_DISK_BELOW_PREFLIGHT")
    model=root/"model.gguf";compare["download"](p,model,root,env)
    binary=build/"bin/iwxa-contract-probe"
    outcomes=[]
    # Interleave each prompt across all three allocations on the same runner.
    # The exact same model bytes, seed, context-independent batch and threads.
    for name in CASES+("LONG_REJECT",):
        for size in (SIZES if name!="LONG_REJECT" else (2048,)):
            try:
                if name=="INVENTORY":
                    system=compare["SYSTEM"];prompt,expected=compare["OBJECTIVE"][name]
                elif name=="LONG_REJECT":
                    system="Answer the question."
                    prompt=" Склад."*3000
                else:
                    src,system,prompt,color=fixtures[name]
                    if name in r.REPLY:system,prompt=r.reply_text_experiment(system,prompt)
                f=root/(name+"-"+str(size));f.mkdir()
                for k,v in (("system",system),("prompt",prompt)):(f/(k+".txt")).write_text(v,encoding="utf-8")
                out=f/"answer.txt";rss=f/"rss.txt"
                e=dict(env);e["IWXA_CONTEXT_TOKENS"]=str(size)
                start=time.monotonic()
                raw=d.command("CONTEXT_INFERENCE",["/usr/bin/time","-f","%M","-o",str(rss),str(binary),str(model),
                    str(f/"system.txt"),str(f/"prompt.txt"),str(out),"17","-"],f,e,600,announce=False)
                elapsed=round((time.monotonic()-start)*1000)
                actual=re.findall(rb"(?m)^IWXA_CONTEXT_ALLOCATED=([0-9]+)\r?$",raw)
                inputs=re.findall(rb"(?m)^IWXA_INPUT_TOKENS=([0-9]+)\r?$",raw)
                admission=re.findall(rb"(?m)^IWXA_CONTEXT_ADMISSION=(FIT|REJECT)\r?$",raw)
                d.require(len(actual)==len(inputs)==len(admission)==1 and int(actual[0])==size,"CONTEXT_ALLOCATION_RECEIPT")
                tokens=int(inputs[0]);peak=int(rss.read_text().strip())
                fits=tokens+512+1<=size-4
                d.require((admission[0]==b"FIT")==fits,"CONTEXT_ADMISSION_MISMATCH")
                if not fits:
                    d.require(not out.exists(),"REJECTED_GENERATION")
                    d.status("CONTEXT_CASE",f"{size}:{name}:REJECT:INPUT_{tokens}:HOST_RSS_KIB_{peak}")
                    outcomes.append((size,name,"REJECT"));continue
                d.require(name!="LONG_REJECT","LONG_INPUT_NOT_REJECTED")
                end=re.findall(rb"(?m)^IWXA_PROBE=(EOG|LIMIT):([0-9]+)\r?$",raw)
                pre=re.findall(rb"(?m)^IWXA_TEMPLATE_THINK_PREFILL=([01])\r?$",raw)
                timing=re.findall(rb"(?m)^IWXA_PROBE_TIMING=([0-9]+):([0-9]+):([0-9]+)\r?$",raw)
                d.require(len(end)==len(pre)==len(timing)==1,"INFERENCE_RECEIPT")
                finish=end[0][0].decode();sampled=int(end[0][1]);load,fill,decode=map(int,timing[0])
                d.require(1<=sampled<=512 and out.is_file() and out.stat().st_size<=80000,"OUTPUT_BOUND")
                body=out.read_text(encoding="utf-8",errors="strict")
                thinking,final=compare["assess_thinking"](body,pre[0]==b"1")
                quality=False
                if finish=="EOG" and final:
                    if name=="INVENTORY":quality=final.strip()==expected
                    elif name in r.PHOTO:
                        contract,visible=r.photo_contract(doc,src,final,finish)
                        quality=contract=="OK" and r.photo_screen(name,visible,color) and r.russian(visible)
                    else:quality=m.visible_body(final) and doc.valid_reply_artifact(final) and d.reply_screen(final,True) and r.russian(final)
                d.status("CONTEXT_CASE",f"{size}:{name}:{finish}:{sampled}:INPUT_{tokens}:THINK_{thinking}:QUALITY_{int(quality)}:HOST_RSS_KIB_{peak}:HOST_MS_{elapsed}:LOAD_MS_{load}:PREFILL_MS_{fill}:DECODE_MS_{decode}")
                outcomes.append((size,name,"FIT"))
            except (d.StageFailure,OSError,UnicodeError,ValueError) as exc:
                d.status("CONTEXT_CASE",f"{size}:{name}:INFRA_FAILURE")
    d.require(len(outcomes)==10 and all((size,"INVENTORY","FIT") in outcomes for size in SIZES) and (2048,"LONG_REJECT","REJECT") in outcomes,"CONTEXT_COMPARISON_INCOMPLETE")
    d.status("CONTEXT_COMPARISON_RECEIPTS","10/10")
    d.status("ANDROID_PHYSICAL","NOT_RUN")
    d.status("PRODUCT_ACCEPTANCE","NOT_RUN")

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    phase=os.environ.get("CONTEXT_PHASE","")
    d.require(phase in ("source","memory"),"PHASE")
    env=dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m349-",dir=env["RUNNER_TEMP"]) as folder:
        root=Path(folder);source=root/"source";auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        if phase=="source":source_checks(mobile,root,env)
        else:memory_checks(mobile,root,env)
        d.status("PRODUCT_APK","NOT_RUN")
        d.status("ANDROID_AAR","NOT_RUN")

if __name__=="__main__":
    try:main()
    except d.StageFailure as exc:
        d.status("M349_BLOCKED",str(exc));raise SystemExit(1)
    except Exception:
        d.status("M349_BLOCKED","UNCLASSIFIED");raise SystemExit(1)
