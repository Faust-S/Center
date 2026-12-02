"""Bounded local inference on the original public supply-chain tools; no API key."""
import collections
import functools
import hashlib
import inspect
import json
import math
from pathlib import Path
import re
import time
import numpy as np
import pandas as pd
import torch
import yaml
from huggingface_hub import snapshot_download
from transformers import AutoModelForCausalLM, AutoTokenizer
from src.tool import TOOL_REGISTRY, tools
import get_results as oracle
from scripts.evaluation import run_evaluation_for_file, load_ground_truth_lines

MODEL="Qwen/Qwen3-0.6B"
REV="c1899de289a04d12100db370d81485cdf75e47ca"
torch.set_num_threads(4)
torch.set_num_interop_threads(1)
torch.manual_seed(77)
def clean(x):
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
    if isinstance(x,list): return [clean(v) for v in x]
    if isinstance(x,np.generic): x=x.item()
    if isinstance(x,float) and not math.isfinite(x):
        if math.isnan(x): return None
        raise ValueError("infinite result")
    return x
def dumps(x): return json.dumps(clean(x),ensure_ascii=False,allow_nan=False,sort_keys=True)
def key(name,args): return name+":"+dumps(args)
local=Path(snapshot_download(MODEL,revision=REV,allow_patterns=["*.json","*.safetensors","*.txt","LICENSE"]))
assert local.name==REV
weights=local/"model.safetensors"
assert weights.stat().st_size>1_000_000_000
with weights.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
tok=AutoTokenizer.from_pretrained(local,local_files_only=True,trust_remote_code=False)
model=AutoModelForCausalLM.from_pretrained(local,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float32)
model.eval()
print("MODEL_LOADED",dumps(dict(model=MODEL,revision=REV,sha256=digest,bytes=weights.stat().st_size,parameters=sum(p.numel() for p in model.parameters()),device=str(model.device))))

# Deterministic minimum-sized cases, one normal, one canceled, one error.
# Select on public table only; do not disclose the answer or related IDs to the model.
fo=pd.read_csv("data/FulfillmentOrders.csv")
wh=pd.read_csv("data/WarehouseOrders.csv")
chosen={}
for tid,grp in fo.groupby("trade_order_id",sort=True):
    if len(grp)!=1:continue
    fid=grp.iloc[0].fulfillment_order_id
    sub=wh[wh.fulfillment_order_id==fid]
    if len(sub)!=1:continue
    status=grp.iloc[0].biz_status
    kind="cancel" if status=="CANCELLED" else ("error" if status=="ERROR" or sub.iloc[0].status=="ERROR" else "normal")
    chosen.setdefault(kind,tid)
assert set(chosen)=={"normal","cancel","error"},chosen
prompt=yaml.safe_load(Path("config/prompt_tool_sessions_with_sop.yaml").read_text())["system_prompt"]
prompt+="\nUse the available functions. For this complete order audit, do every required step for all related orders. Only report information actually obtained. Stop after gathering the necessary evidence. Do not guess IDs."
schemas={x["function"]["name"]:x["function"]["parameters"] for x in tools}
records=[]
ref_trace=[]
def record_fn(name,fn):
    @functools.wraps(fn)
    def inner(*args,**kwargs):
        bound=dict(inspect.signature(fn).bind(*args,**kwargs).arguments)
        value=clean(fn(*args,**kwargs))
        ref_trace.append(dict(name=name,arguments=bound,output=value))
        return value
    return inner
for name,fn in TOOL_REGISTRY.items():
    if hasattr(oracle,name):setattr(oracle,name,record_fn(name,fn))
gt=[]
for kind,tid in sorted(chosen.items()):
    ref_trace.clear()
    ref=oracle.get_results_standard("Please audit order "+tid)
    required={key(s["name"],s["arguments"]) for s in ref_trace}
    ref_by_key={key(s["name"],s["arguments"]):s["output"] for s in ref_trace}
    deterministic=list(ref_trace)
    fby={f["fulfillment_id"]:f for f in ref["fulfillment_orders"]}
    for w in ref["warehouse_orders"]:
        f=fby[w["fulfillment_id"]]
        gt.append(dict(trade_order_id=tid,fulfillment_id=w["fulfillment_id"],warehouse_order_id=w["warehouse_order_id"],cancel_scene=f["cancel_type"],buyer_cancel_reason=f["reason_text"],warehouse_order_status=w["status"]))
    q="Please audit trade order "+tid+". Retrieve buyer, all fulfillment and warehouse statuses, applicable cancellation reasons and error details."
    messages=[dict(role="system",content=prompt),dict(role="user",content=q)]
    trace=[]
    rounds=[]
    denied=[]
    ids=set()
    links=set()
    seen=set()
    tokens=0
    final=None
    start=time.monotonic()
    for i in range(10):
        rendered=tok.apply_chat_template(messages,tools=tools,tokenize=False,add_generation_prompt=True,enable_thinking=False)
        inputs=tok(rendered,return_tensors="pt")
        with torch.inference_mode():
            out=model.generate(**inputs,max_new_tokens=96,do_sample=False,pad_token_id=tok.eos_token_id)
        new=out[0,inputs.input_ids.shape[1]:]
        tokens+=len(new)
        response=tok.decode(new,skip_special_tokens=False).replace("<|im_end|>","").replace("<|endoftext|>","").strip()
        rounds.append(response)
        calls=re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>",response,flags=re.S)
        if not calls:
            final=response
            break
        messages.append(dict(role="assistant",content=response))
        for call in calls:
            reason=None
            try:
                val=json.loads(call)
                name=val["name"];args=val["arguments"]
                assert isinstance(args,dict)
            except (ValueError,KeyError,TypeError,AssertionError):
                denied.append(dict(reason="invalid_json",raw=call))
                messages.append(dict(role="tool",content=dumps(dict(error="Invalid tool-call JSON."))))
                continue
            spec=schemas.get(name)
            if not spec or set(args)!=set(spec["required"]) or any(not isinstance(v,str) for v in args.values()):reason="invalid_schema"
            elif name=="query_buyer_and_related" and args["order_id"]!=tid:reason="wrong_trade"
            elif name!="query_buyer_and_related" and args["fulfillment_id"] not in ids:reason="undiscovered_fulfillment"
            elif "warehouse_order_id" in args and (args["fulfillment_id"],args["warehouse_order_id"]) not in links:reason="undiscovered_warehouse"
            elif key(name,args) in seen:reason="duplicate_call"
            if reason:
                denied.append(dict(name=name,arguments=args,reason=reason))
                value=dict(error=reason)
            else:
                value=clean(TOOL_REGISTRY[name](**args))
                trace.append(dict(name=name,arguments=args,output=value))
                seen.add(key(name,args))
                if name=="query_buyer_and_related":
                    for link in value.get("related_item",[]):
                        ids.add(link["fulfillment_id"]);links.add((link["fulfillment_id"],link["warehouse_order_id"]))
            messages.append(dict(role="tool",content=dumps(value)))
        if len(trace)+len(denied)>=16:break
    exact=sum(key(s["name"],s["arguments"]) in ref_by_key and ref_by_key[key(s["name"],s["arguments"])]==s["output"] for s in trace)
    result=dict(kind=kind,trade=tid,required_calls=len(required),retrieved_required=len(required&seen),exact_required_outputs=exact,complete=required<=seen,extra_calls=len(seen-required),denied=denied,generated_tokens=tokens,elapsed_seconds=round(time.monotonic()-start,3),tool_trace=trace,reference_trace=deterministic,raw_generations=rounds,final=final)
    print("CASE_RESULT",dumps(result))
    records.append(result)
def write(path,rows): Path(path).write_text("".join(dumps(row)+"\n" for row in rows))
write("local_predictions.jsonl",[dict(tool_trace=r["tool_trace"]) for r in records])
write("local_reference.jsonl",gt)
gmap,glines=load_ground_truth_lines(Path("local_reference.jsonl"))
score=run_evaluation_for_file(Path("local_predictions.jsonl"),gmap,glines,{})["counts"]
assert len(records)==3 and sum(r["generated_tokens"] for r in records)>0
print("PUBLIC_RESULT",dumps(dict(scope="actual_local_qwen_original_tools_three_selected_cases_not_full_benchmark",model=MODEL,revision=REV,weights_sha256=digest,weights_bytes=weights.stat().st_size,parameters=sum(p.numel() for p in model.parameters()),torch=torch.__version__,device=str(model.device),oracle_required=sum(r["required_calls"] for r in records),retrieved_required=sum(r["retrieved_required"] for r in records),completed=sum(r["complete"] for r in records),denied=sum(len(r["denied"]) for r in records),original_metric=score,records=records)))
