"""Host-only evidence on exact original header and real pinned model.
The candidate sources, inputs and outputs are confined to disposable runner files.
This is not the installed Android JNI, APK or Task/Graph lifecycle acceptance.
"""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sys
import tempfile
import diagnose as d
import resolved_cases as r

def once(source,old,new):
    d.require(source.count(old)==1,"PROBE_ANCHOR")
    return source.replace(old,new,1)

def production_projection(mobile):
    owner=mobile/"native/android/python/iwxa_task_owner.py"
    tree=ast.parse(owner.read_text(encoding="utf-8"))
    selected=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ("require","project_native_reasoning")]
    d.require(len(selected)==2,"PROJECTION_OWNER")
    namespace={"hashlib":hashlib}
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(owner),"exec"),namespace)
    return namespace["project_native_reasoning"]

def patched_probe(mobile,work):
    plan=json.loads((mobile/"native/llama-adapter/plan.json").read_text())
    entry=next(f for f in plan["files"] if f["path"].endswith("/ai_chat.cpp"))
    setup=next(e["next"] for e in entry["edits"] if "Compare against the SAME message" in e["next"])
    setup=setup[setup.index("    if (has_chat_template) {"):setup.index("    if (decode_tokens_in_batches")]
    # Same candidate selection logic, with the original host probe's names.
    setup=setup.replace("g_chat_templates.get()","templates.get()").replace("g_context","ctx.get()").replace("chat_msgs","history").replace("message, false, false","user, false, false").replace("formatted, without","prompt, without")
    source=(d.HERE/"probe.cpp").read_text()
    source=once(source,'#include "ggml-backend.h"','#include "ggml-backend.h"\n#include "iwxa_context_budget.h"')
    source=once(source,"static void probe(char **argv) {",r"""// Count UTF-16 units for completed UTF-8 fragments as the JNI observation does.
// This is a host projection: no claim of executing Android NewStringUTF.
static int utf16_units(const std::string &s) {
    int n = 0;
    for (size_t i = 0; i < s.size();) {
        unsigned char a = s[i++];
        if (a < 0x80) { ++n; continue; }
        int k = a >= 0xc2 && a <= 0xdf ? 1 : a >= 0xe0 && a <= 0xef ? 2 : a >= 0xf0 && a <= 0xf4 ? 3 : -1;
        if (k < 0 || i + k > s.size()) return -1;
        unsigned int v = a & ((1u << (6-k))-1);
        for (int j=0;j<k;++j) { unsigned char b=s[i++]; if ((b&0xc0)!=0x80) return -1; v=(v<<6)|(b&0x3f); }
        if ((k==1&&v<0x80)||(k==2&&v<0x800)||(k==3&&v<0x10000)||v>0x10ffff||(v>=0xd800&&v<=0xdfff)) return -1;
        n += v >= 0x10000 ? 2 : 1;
    }
    return n;
}
static void probe(char **argv) {""")
    source=once(source,"    auto sys_tokens = common_tokenize(ctx.get(), sys, true, true);",'''    const bool has_chat_template = common_chat_templates_was_explicit(templates.get());
    iwxa_android::ReasoningWitness reasoning;
    llama_token thinking_open = -1, thinking_close = -1;
'''+setup+'''    std::string pending;
    auto report = [&]() {
        if (!pending.empty()) reasoning.invalidate();
        std::cout << "IWXA_REASONING=" << (reasoning.capable ? 1 : 0) << ":"
                  << reasoning.phase << ":" << reasoning.final_start << ":" << reasoning.raw_units << std::endl;
    };
    auto sys_tokens = common_tokenize(ctx.get(), sys, true, true);''')
    source=once(source,'            std::cout << "IWXA_PROBE=EOG:" << n << std::endl;','            report();\n            std::cout << "IWXA_PROBE=EOG:" << n << std::endl;')
    source=once(source,'    std::cout << "IWXA_PROBE=LIMIT:512" << std::endl;','    report();\n    std::cout << "IWXA_PROBE=LIMIT:512" << std::endl;')
    source=once(source,"        auto piece = common_token_to_piece(ctx.get(), id);",r"""        auto piece = common_token_to_piece(ctx.get(), id);
        const int mark = id == thinking_open ? 1 : id == thinking_close ? 2 : 0;
        if (mark && !pending.empty()) reasoning.invalidate();
        pending += piece;
        const int units = utf16_units(pending);
        if (units >= 0) {
            const bool blank = pending.find_first_not_of(" \t\r\n") == std::string::npos;
            reasoning.observe(mark, blank, units);
            pending.clear();
        }""")
    work.mkdir()
    (work/"probe.cpp").write_text(source)
    shutil.copyfile(d.HERE/"CMakeLists.txt",work/"CMakeLists.txt")
    shutil.copyfile(mobile/"native/llama-adapter/iwxa_context_budget.h",work/"iwxa_context_budget.h")

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    env=dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m346-",dir=env["RUNNER_TEMP"]) as folder:
        root=Path(folder);source=root/"source";auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        d.command("WITNESS_COMPILE",["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined",
            str(mobile/"qualification/reasoning-witness.test.cpp"),"-o",str(root/"witness")],root,env,90)
        raw=d.command("WITNESS_UNIT", [str(root/"witness")],root,env)
        d.require(b"REASONING_WITNESS=16/16" in raw,"WITNESS_RECEIPT")
        d.status("WITNESS_UNIT_COUNT","16/16")
        raw=d.command("PROJECTION_UNIT",["python3",str(mobile/"qualification/test_native_reasoning_projection.py")],root,env)
        d.require(b"Ran 12 tests" in raw and b"OK" in raw,"PROJECTION_RECEIPT")
        d.status("PROJECTION_UNIT_COUNT","12/12")
        compare=runpy.run_path(str(d.HERE/"compare-4b.py"))
        p=next(p for p in compare["PINS"] if p["key"]=="qwenfour")
        rows=json.loads((mobile/"native/recommended-models.json").read_text())["profiles"]
        actual=[a for a in rows if a["key"]==p["key"]]
        d.require(len(actual)==1 and all(actual[0].get(k)==v for k,v in p.items()),"MODEL_PIN")
        project=production_projection(mobile)
        sys.path.insert(0,str(mobile/"native/android/python"))
        import iwxa_document_source as doc
        d.require(Path(doc.__file__).resolve()==(mobile/"native/android/python/iwxa_document_source.py").resolve(),"PARSER_PIN")
        fixtures=r.expanded_cases(doc,d.cases(doc))
        llama=root/"llama"
        pin=json.loads((mobile/"native/llama-source.json").read_text())
        d.require(pin["revision"]==d.LLAMA_PIN,"LLAMA_PIN")
        d.checkout(llama,"https://github.com/ggml-org/llama.cpp.git",d.LLAMA_PIN,None,env)
        work=root/"probe";patched_probe(mobile,work)
        build=root/"build"
        d.command("PUBLIC_CONFIGURE",["cmake","-S",str(work),"-B",str(build),"-DCMAKE_BUILD_TYPE=Release","-DLLAMA_SOURCE="+str(llama)],root,env,180)
        d.command("PUBLIC_BUILD",["cmake","--build",str(build),"--target","iwxa-contract-probe","--parallel","4"],root,env,1500)
        model=root/"model.gguf";compare["download"](p,model,root,env)
        binary=build/"bin/iwxa-contract-probe"
        passed=closed=rejected=0
        for name in ("INVENTORY","CODE_TRACE","REPLY_KNOWN"):
            if name=="REPLY_KNOWN":
                _,system,prompt,_=fixtures[name]
                system,prompt=r.reply_text_experiment(system,prompt)
            else:system=compare["SYSTEM"];prompt=compare["OBJECTIVE"][name][0]
            f=root/name;f.mkdir()
            for k,v in (("system",system),("prompt",prompt)):(f/(k+".txt")).write_text(v)
            out=f/"answer.txt"
            receipt=d.command("INFERENCE",[str(binary),str(model),str(f/"system.txt"),str(f/"prompt.txt"),str(out),"17","-"],f,env,360,announce=False)
            end=re.findall(rb"(?m)^IWXA_PROBE=(EOG|LIMIT):([0-9]+)\r?$",receipt)
            witness=re.findall(rb"(?m)^IWXA_REASONING=([01]):([0-3]):([0-9]+):([0-9]+)\r?$",receipt)
            d.require(len(end)==1 and len(witness)==1,"ACTUAL_RECEIPT")
            capable,state,offset,units=map(int,witness[0])
            d.require(capable==1,"ACTUAL_TEMPLATE_UNSUPPORTED")
            finish=end[0][0].decode().lower()
            body=out.read_text(encoding="utf-8",errors="strict")
            native={"text":body,"finish":finish,"reasoning":{"state":state,"raw_utf16":units,"final_start_utf16":offset}}
            if state==2 and finish=="eog":
                final,meta=project(native,body)
                d.require(meta["reasoning_raw_sha256"]==hashlib.sha256(body.encode()).hexdigest() and native["text"]==body,"RAW_RECEIPT")
                expected=(final.strip()==compare["OBJECTIVE"][name][1] if name!="REPLY_KNOWN" else doc.valid_reply_artifact(final) and d.reply_screen(final,True) and r.russian(final))
                d.status("ACTUAL_CASE",f"{name}:CLOSED:QUALITY_{int(expected)}")
                closed+=1;passed+=1
            elif state in (1,3) or finish=="limit":
                try:project(native,body)
                except ValueError as exc:
                    d.require(str(exc) in ("LOCAL_TASK_REASONING_INCOMPLETE","LOCAL_TASK_REASONING_INVALID"),"REJECTION_CODE")
                    d.status("ACTUAL_CASE",f"{name}:REJECTED:{exc}")
                    rejected+=1;passed+=1
                else:raise d.StageFailure("INCOMPLETE_ACCEPTED")
            else:
                final,meta=project(native,body)
                d.require(final==body and not meta,"NORMAL_CHANGED")
                d.status("ACTUAL_CASE",f"{name}:ORDINARY")
                passed+=1
        d.require(passed==3 and closed>=1,"REAL_WITNESS_INCOMPLETE")
        d.status("REAL_WITNESS_CASES",f"{passed}/3")
        d.status("CLOSED",closed);d.status("REJECTED",rejected)
        d.status("ANDROID_JNI","NOT_RUN");d.status("PRODUCT_ACCEPTANCE","NOT_RUN")

if __name__=="__main__":
    try:main()
    except d.StageFailure as exc:
        d.status("M346_BLOCKED",str(exc));raise SystemExit(1)
    except Exception:
        d.status("M346_BLOCKED","UNCLASSIFIED");raise SystemExit(1)
