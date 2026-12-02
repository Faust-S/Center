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

MODEL="Qwen/Qwen3-1.7B"
REV="70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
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
REV=local.name
# The larger checkpoint is sharded; verify all indexed original weights.
index=json.loads((local/"model.safetensors.index.json").read_text())
names=sorted(set(index["weight_map"].values()))
weights=[]
for name in names:
    f=local/name
    assert f.is_file() and f.stat().st_size>0
    with f.open("rb") as src:
        weights.append(dict(file=name,bytes=f.stat().st_size,sha256=hashlib.file_digest(src,"sha256").hexdigest()))
assert set(names)=={x.name for x in local.glob("*.safetensors")}
weights_bytes=sum(w["bytes"] for w in weights)
assert weights_bytes>3_000_000_000
digest=hashlib.sha256(dumps(weights).encode()).hexdigest()
tok=AutoTokenizer.from_pretrained(local,local_files_only=True,trust_remote_code=False)
model=AutoModelForCausalLM.from_pretrained(local,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float32)
model.eval()
print("MODEL_LOADED",dumps(dict(model=MODEL,revision=REV,manifest_sha256=digest,shards=weights,bytes=weights_bytes,parameters=sum(p.numel() for p in model.parameters()),device=str(model.device))))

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
# A bounded selection benchmark: logits select a single permitted letter, not a generated tool argument.
# A separate original deterministic workflow retrieves facts; the model only classifies a known fulfillment state.
import random
from string import ascii_uppercase
assert len(digest)==64
letters=list(ascii_uppercase)
token_ids={c:tok.encode(c,add_special_tokens=False) for c in letters}
assert all(len(v)==1 for v in token_ids.values())
assert len({v[0] for v in token_ids.values()})==len(letters)
function_names=list(TOOL_REGISTRY)
def decide(question,choices,evidence,rng):
    choices=list(choices)
    rng.shuffle(choices)
    assert 1<=len(choices)<=len(letters)
    mapping=dict(zip(letters,choices))
    options="\n".join(c+". "+dumps(v) for c,v in mapping.items())
    messages=[dict(role="system",content="You are a supply chain decision assistant. Select the best next option using only the observed evidence. Answer with the option letter only. Do not invent facts."),
              dict(role="user",content=question+"\nObserved facts:\n"+dumps(evidence)+"\nOptions:\n"+options)]
    rendered=tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=False)
    inputs=tok(rendered,return_tensors="pt")
    with torch.inference_mode():
        scores=model(**inputs,use_cache=False,logits_to_keep=1).logits[0,-1]
    ids=[token_ids[c][0] for c in mapping]
    vals=scores[ids].float()
    assert torch.isfinite(vals).all()
    probs=torch.softmax(vals,dim=0).tolist()
    winner=list(mapping)[int(vals.argmax())]
    return mapping[winner],dict(options=mapping,chosen=winner,relative_probabilities=dict(zip(mapping,probs)),prompt_tokens=int(inputs.input_ids.shape[1]))
def action(name,args): return dict(name=name,arguments=args)
def menu(tid,trace):
    if not trace:
        return [action("query_buyer_and_related",{"order_id":tid}),dict(name="stop",arguments={})]
    first=trace[0]["output"]
    links={(x["fulfillment_id"],x["warehouse_order_id"]) for x in first["related_item"]}
    fids=sorted({f for f,w in links})
    used={key(x["name"],x["arguments"]) for x in trace}
    options=[dict(name="stop",arguments={})]
    for f in fids:
        for name in function_names:
            if name=="query_buyer_and_related" or "warehouse_order_id" in schemas[name]["required"]:continue
            args={"fulfillment_id":f}
            if key(name,args) not in used: options.append(action(name,args))
    for f,w in sorted(links):
        for name in ("get_warehouse_status","get_warehouse_error_details"):
            args={"fulfillment_id":f,"warehouse_order_id":w}
            if key(name,args) not in used:options.append(action(name,args))
    return options
gt=[]
records=[]
for i,(kind,tid) in enumerate(sorted(chosen.items())):
    ref_trace.clear()
    ref=oracle.get_results_standard("Please audit order "+tid)
    reference=list(ref_trace)
    expected={key(s["name"],s["arguments"]):s["output"] for s in reference}
    fby={f["fulfillment_id"]:f for f in ref["fulfillment_orders"]}
    for w in ref["warehouse_orders"]:
        f=fby[w["fulfillment_id"]]
        gt.append(dict(trade_order_id=tid,fulfillment_id=w["fulfillment_id"],warehouse_order_id=w["warehouse_order_id"],cancel_scene=f["cancel_type"],buyer_cancel_reason=f["reason_text"],warehouse_order_status=w["status"]))
    trace=[]
    decisions=[]
    rng=random.Random(77+i)
    start=time.monotonic()
    for t in range(8):
        opts=menu(tid,trace)
        if len(opts)==1 and opts[0]["name"]=="stop":break
        act,rec=decide("Audit trade order "+tid+". First discover related orders, then retrieve fulfillment status. For cancellation get cancellation scene and error code, for error get error reason. Always get warehouse status and warehouse error details. Do not request irrelevant tools. Select stop only after required facts are gathered.",opts,trace,rng)
        decisions.append(rec)
        if act["name"]=="stop":break
        value=clean(TOOL_REGISTRY[act["name"]](**act["arguments"]))
        trace.append(dict(**act,output=value))
    selected={key(x["name"],x["arguments"]):x["output"] for x in trace}
    assert len(selected)==len(trace)
    exact=sum(k in selected and selected[k]==v for k,v in expected.items())
    seconds=time.monotonic()-start
    # Do not claim the LLM performed deterministic reads. It chooses a triage label from factual evidence.
    start=time.monotonic()
    label,classification=decide("Classify the fulfillment exception from the observed fulfillment status: cancellation, fulfillment error, or neither. Choose review if evidence is missing. Do not classify based on a warehouse status alone.",
        ["cancellation","fulfillment_error","neither","review"],reference,random.Random(177+i))
    triage_seconds=time.monotonic()-start
    expected_label={"cancel":"cancellation","error":"fulfillment_error","normal":"neither"}[kind]
    record=dict(kind=kind,trade=tid,required_calls=len(expected),retrieved_required=exact,complete=exact==len(expected),extra_calls=len(set(selected)-set(expected)),decisions=decisions,trace=trace,reference=reference,menu_seconds=round(seconds,3),hybrid=dict(deterministic_calls=len(reference),label=label,expected=expected_label,correct=label==expected_label,decision=classification,llm_seconds=round(triage_seconds,3)))
    records.append(record)
    print("CASE_RESULT",dumps(record))
def write(path,rows): Path(path).write_text("".join(dumps(row)+"\n" for row in rows))
write("local_predictions.jsonl",[dict(tool_trace=r["trace"]) for r in records])
write("local_reference.jsonl",gt)
gmap,glines=load_ground_truth_lines(Path("local_reference.jsonl"))
score=run_evaluation_for_file(Path("local_predictions.jsonl"),gmap,glines,{})["counts"]
assert len(records)==3 and sum(len(r["decisions"]) for r in records)>0
print("PUBLIC_LARGER_RESULT",dumps(dict(scope="larger_checkpoint_same_typed_choice_and_triage",model=MODEL,revision=REV,weights_manifest_sha256=digest,weight_shards=weights,weights_bytes=weights_bytes,parameters=sum(p.numel() for p in model.parameters()),required=sum(r["required_calls"] for r in records),retrieved=sum(r["retrieved_required"] for r in records),complete=sum(r["complete"] for r in records),extras=sum(r["extra_calls"] for r in records),hybrid_correct=sum(r["hybrid"]["correct"] for r in records),original_metric=score,records=records)))
