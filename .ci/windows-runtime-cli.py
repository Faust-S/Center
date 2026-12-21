import importlib.util
import json
import os
import platform
import re
import subprocess
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("windows_runtime_cpu", here / "windows-runtime-cpu.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

def read_turn(text, ask):
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    pattern = "User:\n" + ask + "\n\nAssistant:\n"
    if not normalized.startswith(pattern):
        return "frame_mismatch", ""
    out = normalized[len(pattern):].strip()
    stream = re.compile(r"<think>|</think>|\[Start thinking\]|\[End thinking\]",re.I)
    bits, cursor, ending = [],0,None
    for marker in stream.finditer(out):
        tag = marker.group().lower()
        if tag in ("<think>","[start thinking]"):
            if ending is not None:
                return "reasoning_format", ""
            bits.append(out[cursor:marker.start()])
            ending = "</think>" if tag=="<think>" else "[end thinking]"
        else:
            if tag != ending:
                return "reasoning_format", ""
            cursor,ending=marker.end(),None
    if ending:
        return "reasoning_unfinished",""
    message=("".join(bits)+out[cursor:]).strip()
    return ("framed",message) if message else ("empty_answer","")

def quality(case, value):
    if case == "literal":
        if value == "17":
            return "pass"
        if re.search(r"\b17\b",value) and not re.search(r"\b71\b",value):
            return "target_present_not_exact"
        return "different_or_missing_value"
    try:
        o=json.loads(value)
    except ValueError:
        return "invalid_json"
    if not isinstance(o,dict) or set(o)!={"date","count"}:
        return "wrong_fields"
    if o["date"] is not None or type(o["count"]) is not int or o["count"]!=0:
        return "wrong_values"
    return "pass"

def output(result):
    print("WINDOWS_CLI_RESULT "+json.dumps(result,ensure_ascii=True),flush=True)

def run(exe, weights, engine, model, case):
    prompt = ("В заявке Z-184 17 коробок. В старой заявке Z-148 было 71. Сколько коробок в Z-184? Ответь только числом."
              if case=="literal" else "Верни только объект JSON с ключами date и count. Дата неизвестна (null), количество явно равно 0.")
    row={"engine":engine,"model":model,"case":case}
    with tempfile.TemporaryDirectory(prefix="cli-exercise-") as temp:
        root=Path(temp)
        user,system,out=(root/n for n in ("user.txt","system.txt","assistant.txt"))
        user.write_bytes((prompt+"\n").encode())
        system.write_bytes("Выполняй просьбу пользователя точно. Не добавляй пояснений, если просят краткий ответ.".encode())
        env=dict(os.environ)
        env["PATH"]=str(exe.parent)+os.pathsep+env.get("PATH","")
        args=[str(exe),"-m",str(weights),"-f",str(user),"-sysf",str(system),"-n","96","-c","2048","-t","2",
              "-ngl","0","--single-turn","--simple-io","--no-display-prompt","--no-show-timings","--no-escape",
              "-o",str(out)]
        try:
            q=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                             timeout=120,cwd=exe.parent,env=env)
        except subprocess.TimeoutExpired:
            row["transport"]="timeout"
        else:
            row["exit"]=q.returncode
            if q.returncode:
                err=q.stderr[:65536].decode("utf-8",errors="replace")
                row["transport"]=("unrecognized_option" if re.search(r"invalid argument|unknown argument|unrecognized option",err,re.I)
                    else "unknown_architecture" if "unknown model architecture" in err.lower()
                    else "nonzero_exit")
            elif not out.exists() or out.stat().st_size > 2*1024*1024:
                row["transport"]="transcript_missing_or_large"
            else:
                mode,val=read_turn(out.read_text(encoding="utf-8"),prompt)
                row["transport"]=mode
                if mode=="framed":
                    row["quality"]=quality(case,val)
    output(row)
    return row

def main():
    ask="first\r\nsecond"
    assert read_turn("User:\r\nfirst\r\nsecond\r\n\r\nAssistant:\r\n<think>aux</think>17","first\nsecond")==("framed","17")
    assert read_turn("Untrusted header\nAssistant:\n17",ask)[0]=="frame_mismatch"
    assert read_turn("User:\nask\n\nAssistant:\n<think>unfinished","ask")[0]=="reasoning_unfinished"
    assert quality("object",'{"date":null,"count":false}')=="wrong_values"
    if platform.system()!="Windows" or platform.machine().lower() not in ("amd64","x86_64"):
        raise ValueError("expected Windows x64")
    pins=json.loads((here/"windows-runtime-cli.lock.json").read_text())
    with tempfile.TemporaryDirectory(prefix="windows-cpu-cli-") as temp:
        root=Path(temp).resolve()
        exes,weights={},{}
        for tag,pin in pins["engines"].items():
            arc=root/(tag+".zip")
            base.fetch(pin,arc)
            base.unpack(arc,root/tag)
            exes[tag]=next((root/tag).rglob("llama-cli.exe"))
        for key,pin in pins["models"].items():
            weights[key]=root/(key+".gguf")
            base.fetch(pin,weights[key])
        rows=[]
        for tag,key,case in [("b11827","qwen","literal"),("b11836","qwen3","literal"),("b11836","qwen3","object"),
                             ("b13559","qwen3","literal"),("b13559","qwen3","object"),
                             ("b13559","lfm","literal"),("b13559","lfm","object"),
                             ("b11836","lfm","literal")]:
            rows.append(run(exes[tag],weights[key],tag,key,case))
        immutable=all(base.digest(p)==pins["models"][k]["sha256"] for k,p in weights.items())
        output({"weights_unchanged":immutable,"windows_cpu":True,"checks":len(rows)})
        return 0 if immutable else 1

if __name__=="__main__":
    raise SystemExit(main())
