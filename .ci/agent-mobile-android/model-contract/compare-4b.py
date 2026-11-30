"""Host-only fixed comparison. No private content is logged, uploaded or published."""
import base64
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import diagnose as d
import resolved_cases as r
import metrics as m

PINS = (
    d.balanced.PUBLIC,
    dict(key="qweninstruct", repository="unsloth/Qwen3-4B-Instruct-2507-GGUF",
         revision="18727206c51467496bfba014368bd0a30e97f411", file="Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
         bytes=2497281120, sha256="3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597",
         license="Apache-2.0", ramGiB=8),
    dict(key="qwenfour", repository="Qwen/Qwen3-4B-GGUF",
         revision="a9a60d009fa7ff9606305047c2bf77ac25dbec49", file="Qwen3-4B-Q4_K_M.gguf",
         bytes=2497280256, sha256="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
         license="Apache-2.0", ramGiB=8),
)
PRODUCT = ("PHOTO_CORRECTION","PHOTO_DETAILS","PHOTO_NUMERIC","PHOTO_LIMIT_CONTEXT","REPLY_KNOWN","REPLY_UNKNOWN")
SYSTEM = "Выполни задачу. Верни только ответ в указанном формате, без объяснений."
OBJECTIVE = {
    "INVENTORY": ("На складе 84 коробки. Получили 36, выдали 57, вернули 9 из выданных. Сколько коробок на складе? Только целое число.", "72"),
    "DOCUMENT": ("Из выписки: заказ A-204 от 3 ноября, 12 единиц; заказ A-205 от 4 ноября, 8 единиц. У A-204 дата поставки не подтверждена. У A-205 поставка 7 ноября. Верни только номер заказа с подтверждённой датой поставки.", "A-205"),
    "CODE_TRACE": ("Что напечатает Python: x = [2, 4, 6]; print(sum(v * 2 for v in x if v > 2)) ? Только число.", "20"),
}
SEED = 17

def assess_thinking(raw, prefill):
    # A diagnostic separation only; never changes the product answer.
    if raw.count("</think>") > 1 or raw.count("<think>") > 1:
        return "MALFORMED", None
    if "</think>" in raw:
        before, after = raw.split("</think>", 1)
        if "<think>" in after or (not prefill and "<think>" not in before):
            return "MALFORMED", None
        return "CLOSED", after.strip() or None
    if prefill or "<think>" in raw:
        return "OPEN", None
    return "NONE", raw.strip() or None

def self_test():
    assert assess_thinking("42", False) == ("NONE","42")
    assert assess_thinking("<think>work</think>42", False) == ("CLOSED","42")
    assert assess_thinking("work</think>42", True) == ("CLOSED","42")
    assert assess_thinking("work", True) == ("OPEN",None)
    assert assess_thinking("<think>work", False) == ("OPEN",None)
    assert assess_thinking("</think>42", False) == ("MALFORMED",None)
    assert assess_thinking("<think>work</think>", False) == ("CLOSED",None)
    assert len(set(PRODUCT)|set(OBJECTIVE)) == 9
    assert len({p["key"] for p in PINS}) == 3
    assert 84+36-57+9 == int(OBJECTIVE["INVENTORY"][1])
    assert sum(v*2 for v in [2,4,6] if v>2)==int(OBJECTIVE["CODE_TRACE"][1])
    d.status("COMPARISON_HARNESS_SELF_TEST","PASS")

def download(p, model, root, env):
    url="https://huggingface.co/{repository}/resolve/{revision}/{file}".format(**p)
    d.command("PUBLIC_MODEL_DOWNLOAD",["curl","--disable","--fail","--silent","--show-error","--location",
              "--proto","=https","--proto-redir","=https","--connect-timeout","30","--max-time","900",
              "--max-filesize",str(p["bytes"]),"--output",str(model),url],root,env,920)
    d.require(d.qwen.verify_file(model,p["bytes"],p["sha256"]),"PUBLIC_MODEL_DIGEST")
    d.status("PUBLIC_MODEL_DIGEST","PASS")

def main():
    self_test()
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    env=dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m34-compare-",dir=env["RUNNER_TEMP"]) as tmp:
        root=Path(tmp); source=root/"source"
        auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        native=json.loads((mobile/"native/llama-source.json").read_text())
        d.require(native["repository"]=="https://github.com/ggml-org/llama.cpp.git" and native["revision"]==d.LLAMA_PIN,"LLAMA_PIN")
        rows=json.loads((mobile/"native/recommended-models.json").read_text())["profiles"]
        for p in PINS:
            found=[row for row in rows if row["key"]==p["key"]]
            d.require(len(found)==1 and all(found[0].get(k)==v for k,v in p.items()) and "projector" not in found[0],"MODEL_PIN")
        sys.path.insert(0,str(mobile/"native/android/python"))
        import iwxa_document_source as doc
        d.require(Path(doc.__file__).resolve()==(mobile/"native/android/python/iwxa_document_source.py").resolve(),"PARSER_PIN")
        fixtures=r.expanded_cases(doc,d.cases(doc))
        llama=root/"llama"
        d.checkout(llama,"https://github.com/ggml-org/llama.cpp.git",d.LLAMA_PIN,None,env)
        build=root/"build"
        d.command("PUBLIC_CONFIGURE",["cmake","-S",str(d.HERE),"-B",str(build),"-DCMAKE_BUILD_TYPE=Release","-DLLAMA_SOURCE="+str(llama)],root,env,180)
        d.command("PUBLIC_BUILD",["cmake","--build",str(build),"--target","iwxa-contract-probe","--parallel","4"],root,env,1500)
        binary=build/"bin/iwxa-contract-probe"
        d.require(binary.is_file(),"PROBE_BINARY")
        failures=0
        d.status("PRODUCT_ACCEPTANCE","NOT_RUN")
        d.status("ANDROID_PHYSICAL","NOT_RUN")
        d.status("CONTEXT",8192)
        d.status("ANSWER_BUDGET",512)
        d.status("SEED",SEED)
        for p in PINS:
            key=p["key"];model=root/"model.gguf"
            d.status("MODEL",key)
            download(p,model,root,env)
            counts=dict(raw_pass=0,final_pass=0,closed=0,open=0,malformed=0,limit=0,infra=0)
            for case in (*PRODUCT,*OBJECTIVE):
                if case in PRODUCT:
                    src,system,prompt,color=fixtures[case]
                    if case in r.REPLY: system,prompt=r.reply_text_experiment(system,prompt)
                else:
                    system=SYSTEM;prompt=OBJECTIVE[case][0]
                def score(body,finish):
                    if finish!="EOG" or not body:return False
                    if case in r.PHOTO:
                        contract, visible=r.photo_contract(doc,src,body,finish)
                        return contract=="OK" and r.photo_screen(case,visible,color) and r.russian(visible)
                    if case in r.REPLY:
                        return m.visible_body(body) and doc.valid_reply_artifact(body) and d.reply_screen(body,case=="REPLY_KNOWN") and r.russian(body)
                    return body.strip()==OBJECTIVE[case][1]
                with tempfile.TemporaryDirectory(dir=root,prefix="case-") as folder:
                    f=Path(folder)
                    for name,value in (("system",system),("prompt",prompt)):
                        (f/(name+".txt")).write_text(value,encoding="utf-8")
                    out=f/"answer.txt";rss=f/"rss.txt"
                    try:
                        start=time.monotonic()
                        receipt=d.command("INFERENCE",["/usr/bin/time","-f","%M","-o",str(rss),str(binary),str(model),
                            str(f/"system.txt"),str(f/"prompt.txt"),str(out),str(SEED),"-"],f,env,240,announce=False)
                        elapsed=round((time.monotonic()-start)*1000)
                        end=re.findall(rb"(?m)^IWXA_PROBE=(EOG|LIMIT):([0-9]{1,3})\r?$",receipt)
                        pre=re.findall(rb"(?m)^IWXA_TEMPLATE_THINK_PREFILL=([01])\r?$",receipt)
                        d.require(len(end)==1 and len(pre)==1,"INFERENCE_RECEIPT")
                        finish=end[0][0].decode();sampled=int(end[0][1])
                        d.require(1<=sampled<=512 and (finish!="LIMIT" or sampled==512),"INFERENCE_BUDGET")
                        d.require(out.is_file() and out.stat().st_size<=80000,"OUTPUT_BOUND")
                        raw=out.read_text(encoding="utf-8",errors="strict")
                        memory=int(rss.read_text().strip())
                        thinking,final=assess_thinking(raw,pre[0]==b"1")
                        raw_pass=thinking=="NONE" and score(raw,finish)
                        final_pass=score(final,finish)
                        counts["raw_pass"]+=int(raw_pass);counts["final_pass"]+=int(final_pass)
                        for t in ("closed","open","malformed"):counts[t]+=int(thinking==t.upper())
                        counts["limit"]+=int(finish=="LIMIT")
                        d.status("CASE",f"{key}:{case}:{finish}:{sampled}:THINK_{thinking}:RAW_{int(raw_pass)}:FINAL_{int(final_pass)}:HOST_MS_{elapsed}:HOST_RSS_KIB_{memory}")
                    except (d.StageFailure,OSError,UnicodeError,ValueError):
                        failures+=1;counts["infra"]+=1
                        d.status("CASE",f"{key}:{case}:INFRA_FAILURE")
            model.unlink()
            for metric,value in counts.items():d.status("MODEL_COUNT",f"{key}:{metric.upper()}:{value}/9")
        d.status("INFRA_FAILURES",failures)
        d.status("COMPARISON_COMPLETE","PASS" if failures==0 else "FAIL")
        return int(failures!=0)

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--self-test"]:self_test()
        else:sys.exit(main())
    except d.StageFailure as exc:
        d.status("COMPARISON_BLOCKED",str(exc))
        sys.exit(1)
    except Exception:
        d.status("COMPARISON_BLOCKED","UNCLASSIFIED")
        sys.exit(1)
