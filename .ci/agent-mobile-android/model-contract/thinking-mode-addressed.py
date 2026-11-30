"""Exact candidate helper + original llama.cpp. Host-only, no APK or private artifacts."""
import base64
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile
import diagnose as d
import resolved_cases as r

def once(s,a,b):
    d.require(s.count(a)==1,"MODE_PROBE_ANCHOR")
    return s.replace(a,b,1)

def mode_probe(mobile,work,witness):
    witness["patched_probe"](mobile,work)
    path=work/"probe.cpp"
    s=path.read_text()
    plan=json.loads((mobile/"native/llama-adapter/plan.json").read_text())
    entry=next(f for f in plan["files"] if f["path"].endswith("/ai_chat.cpp"))
    helper=next(e["next"] for e in entry["edits"] if "static std::string iwxa_render_thinking_suffix(" in e["next"])
    helper=helper[helper.index("static std::string iwxa_render_thinking_suffix("):helper.index('\nextern "C"\nJNIEXPORT jint JNICALL\nJava_com_arm_aichat_internal_InferenceEngineImpl_readIwxaThinkingModes')]
    s=once(s,"#include <algorithm>","#include <algorithm>\n#include <cstdlib>")
    s=once(s,"static void probe(char **argv) {","static common_chat_templates_ptr g_chat_templates;\n"+helper+"\nstatic void probe(char **argv) {")
    s=once(s,'    auto templates = common_chat_templates_init(model.get(), "");','''    g_chat_templates = common_chat_templates_init(model.get(), "");
    struct TemplateReset { ~TemplateReset() { g_chat_templates.reset(); } } reset;
    auto &templates = g_chat_templates;''')
    s=once(s,"    auto prompt = common_chat_format_single(templates.get(), history, user, true, false);",'''    auto prompt = common_chat_format_single(templates.get(), history, user, true, false);
    const auto *mode_env = std::getenv("IWXA_EXPLICIT_MODE");
    const int mode = mode_env ? std::atoi(mode_env) : 0;
    auto fast = prompt, deep = prompt;
    if (!iwxa_explicit_thinking_prompt(user,history,fast,1) ||
        !iwxa_explicit_thinking_prompt(user,history,deep,2) || fast == deep ||
        (mode != 1 && mode != 2)) throw std::runtime_error("mode_template");
    prompt = mode == 1 ? fast : deep;
    std::cout << "IWXA_MODE_TEMPLATE=" << mode << std::endl;''')
    s=once(s,"    for (int n = 1; n <= 512; ++n) {",r'''    std::string raw_answer;
    // Exercise a second actual turn without resetting the original context.
    auto follow = [&]() {
        if (!std::getenv("IWXA_FOLLOW_FAST")) return;
        history.push_back(user);
        common_chat_msg assistant;
        assistant.role = "assistant"; assistant.content = raw_answer;
        history.push_back(assistant);
        common_chat_msg next;
        next.role = "user";
        next.content = "Return the ticket code from my first message. Only the code.";
        auto formatted = common_chat_format_single(templates.get(),history,next,true,false);
        if (!iwxa_explicit_thinking_prompt(next,history,formatted,1)) throw std::runtime_error("follow_template");
        auto more = common_tokenize(ctx.get(),formatted,true,true);
        if (more.empty() || pos + more.size() + 128 + 4 > llama_n_ctx(ctx.get()))
            throw std::runtime_error("follow_capacity");
        prefill(ctx.get(),batch,more,pos,true);
        std::ofstream extra(std::string(argv[4])+".next",std::ios::binary|std::ios::trunc);
        if (!extra) throw std::runtime_error("follow_output");
        for (int n=1;n<=128;++n) {
            auto id=common_sampler_sample(sampler.get(),ctx.get(),-1);
            common_sampler_accept(sampler.get(),id,true);
            batch.clear(); batch.add(id,pos++,0,true);
            if (llama_process(ctx.get(),LLAMA_PROCESS_TYPE_DECODE,batch.get())!=0)
                throw std::runtime_error("follow_decode");
            if (llama_vocab_is_eog(vocab,id)) {
                extra.close();
                if (!extra) throw std::runtime_error("follow_write");
                std::cout << "IWXA_FOLLOW=EOG:" << n << std::endl;
                return;
            }
            const auto piece=common_token_to_piece(ctx.get(),id);
            extra.write(piece.data(),piece.size());
            if (!extra) throw std::runtime_error("follow_write");
        }
        extra.close();
        if (!extra) throw std::runtime_error("follow_write");
        std::cout << "IWXA_FOLLOW=LIMIT:128" << std::endl;
    };
    for (int n = 1; n <= 512; ++n) {''')
    s=once(s,'            std::cout << "IWXA_PROBE=EOG:" << n << std::endl;\n            return;', '            std::cout << "IWXA_PROBE=EOG:" << n << std::endl;\n            follow();\n            return;')
    s=once(s,"        out.write(piece.data(), piece.size());","        raw_answer += piece;\n        out.write(piece.data(), piece.size());")
    path.write_text(s)

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    env=dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m347-",dir=env["RUNNER_TEMP"]) as folder:
        root=Path(folder); source=root/"source"; auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        for name in ("main.mjs","local-dialogue.mjs","local-model-state.mjs"):
            d.command("JS_SYNTAX",["node","--check",str(mobile/"product"/name)],root,env)
        raw=d.command("NODE_REGRESSION",["node","--test",str(mobile/"qualification/model-state.test.mjs"),str(mobile/"qualification/model-catalog-view.test.mjs")],root,env,120)
        for key in ("tests","pass","fail","skipped"):
            v=re.findall(rb"(?m)^# "+key.encode()+rb" ([0-9]+)\r?$",raw)
            d.require(len(v)==1,"NODE_RECEIPT")
            d.status("NODE_"+key.upper(),int(v[0]))
        d.command("MODE_UNIT_COMPILE",["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined",str(mobile/"qualification/thinking-suffix.test.cpp"),"-o",str(root/"unit")],root,env,90)
        raw=d.command("MODE_UNIT",[str(root/"unit")],root,env)
        d.require(b"THINKING_SUFFIX_MATRIX=16/16" in raw,"MODE_UNIT_RECEIPT")
        d.status("MODE_UNIT_COUNT","16/16")
        witness=runpy.run_path(str(d.HERE/"reasoning-addressed.py"))
        compare=runpy.run_path(str(d.HERE/"compare-4b.py"))
        p=next(p for p in compare["PINS"] if p["key"]=="qwenfour")
        rows=json.loads((mobile/"native/recommended-models.json").read_text())["profiles"]
        actual=[a for a in rows if a["key"]==p["key"]]
        d.require(len(actual)==1 and all(actual[0].get(k)==v for k,v in p.items()),"MODEL_PIN")
        project=witness["production_projection"](mobile)
        sys.path.insert(0,str(mobile/"native/android/python"))
        import iwxa_document_source as doc
        d.require(Path(doc.__file__).resolve()==(mobile/"native/android/python/iwxa_document_source.py").resolve(),"PARSER_PIN")
        _,reply_system,reply_prompt,_=r.expanded_cases(doc,d.cases(doc))["REPLY_KNOWN"]
        reply_system,reply_prompt=r.reply_text_experiment(reply_system,reply_prompt)
        pin=json.loads((mobile/"native/llama-source.json").read_text())
        d.require(pin["revision"]==d.LLAMA_PIN,"LLAMA_PIN")
        llama=root/"llama"
        d.checkout(llama,"https://github.com/ggml-org/llama.cpp.git",d.LLAMA_PIN,None,env)
        work=root/"probe";mode_probe(mobile,work,witness)
        build=root/"build"
        d.command("PUBLIC_CONFIGURE",["cmake","-S",str(work),"-B",str(build),"-DCMAKE_BUILD_TYPE=Release","-DLLAMA_SOURCE="+str(llama)],root,env,180)
        d.command("PUBLIC_BUILD",["cmake","--build",str(build),"--target","iwxa-contract-probe","--parallel","4"],root,env,1500)
        model=root/"model.gguf";compare["download"](p,model,root,env)
        binary=build/"bin/iwxa-contract-probe"
        inventory,expected=compare["OBJECTIVE"]["INVENTORY"]
        cases=[
            ("INVENTORY_FAST",1,compare["SYSTEM"],inventory,expected,False),
            ("INVENTORY_DEEP",2,compare["SYSTEM"],inventory,expected,False),
            ("REPLY_FAST",1,reply_system,reply_prompt,None,False),
            ("RESIDENT_SWITCH",2,"Answer only in the requested format.","Remember the ticket code ZX-593. Reply only OK.","OK",True),
        ]
        outcomes=[]
        for name,mode,system,prompt,expected,follow in cases:
            f=root/name;f.mkdir()
            for k,v in (("system",system),("prompt",prompt)):(f/(k+".txt")).write_text(v,encoding="utf-8")
            out=f/"answer.txt"
            e=dict(env);e["IWXA_EXPLICIT_MODE"]=str(mode)
            if follow:e["IWXA_FOLLOW_FAST"]="1"
            receipt=d.command("MODE_INFERENCE",[str(binary),str(model),str(f/"system.txt"),str(f/"prompt.txt"),str(out),"17","-"],f,e,480,announce=False)
            end=re.findall(rb"(?m)^IWXA_PROBE=(EOG|LIMIT):([0-9]+)\r?$",receipt)
            observed=re.findall(rb"(?m)^IWXA_REASONING=([01]):([0-3]):([0-9]+):([0-9]+)\r?$",receipt)
            modes=re.findall(rb"(?m)^IWXA_MODE_TEMPLATE=([12])\r?$",receipt)
            d.require(len(end)==len(observed)==len(modes)==1 and int(modes[0])==mode,"MODE_RECEIPT")
            capable,state,offset,units=map(int,observed[0])
            d.require(capable==1,"ACTUAL_TEMPLATE_UNSUPPORTED")
            finish=end[0][0].decode().lower()
            sampled=int(end[0][1]);body=out.read_text(encoding="utf-8",errors="strict")
            native={"text":body,"finish":finish,"reasoning":{"state":state,"raw_utf16":units,"final_start_utf16":offset}}
            accepted=False;quality=False;classification="REJECTED"
            try:
                final,_=project(native,body)
                accepted=True;classification="DIRECT" if state==0 else "CLOSED"
                quality=final.strip()==expected if expected is not None else doc.valid_reply_artifact(final) and d.reply_screen(final,True) and r.russian(final)
            except ValueError as exc:
                d.require(str(exc) in ("LOCAL_TASK_REASONING_INCOMPLETE","LOCAL_TASK_REASONING_INVALID"),"PROJECTION_CODE")
            d.status("MODE_CASE",f"{name}:{mode}:{finish.upper()}:{sampled}:{classification}:QUALITY_{int(quality)}")
            outcomes.append((name,accepted,classification))
            if follow:
                readback=re.findall(rb"(?m)^IWXA_FOLLOW=(EOG|LIMIT):([0-9]+)\r?$",receipt)
                d.require(len(readback)==1,"RESIDENT_FOLLOW_NOT_RUN")
                follow_body=Path(str(out)+".next").read_text(encoding="utf-8",errors="strict")
                d.status("RESIDENT_FOLLOW",f"{readback[0][0].decode()}:{int(readback[0][1])}:QUALITY_{int(follow_body.strip()=='ZX-593')}")
                d.require(readback[0][0]==b"EOG" and follow_body.strip()=="ZX-593","RESIDENT_FOLLOW_QUALITY")
        d.require(len(outcomes)==4,"MODE_CASES")
        d.require(all(ok and classification=="DIRECT" for name,ok,classification in outcomes if name.endswith("_FAST")),"FAST_MODE_NOT_DIRECT")
        d.status("REAL_TEMPLATE_MODE_CASES","4/4")
        d.status("ANDROID_JNI","NOT_RUN");d.status("PRODUCT_ACCEPTANCE","NOT_RUN")

if __name__=="__main__":
    try: main()
    except d.StageFailure as exc:
        d.status("M347_BLOCKED",str(exc));raise SystemExit(1)
    except Exception:
        d.status("M347_BLOCKED","UNCLASSIFIED");raise SystemExit(1)
