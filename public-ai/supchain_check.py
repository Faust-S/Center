"""Execute original deterministic oracle, independently check identity and test the evaluator."""
import copy
import functools
import json
import math
import numpy as np
from pathlib import Path
import pandas as pd
import get_results as oracle
from src.tool import TOOL_REGISTRY
from scripts.evaluation import load_ground_truth_lines, run_evaluation_for_file
import generate_data

# Keep the released dataset separate from the generated fixture.
released=Path('data/tool_use_answers.jsonl')
trace=[]
def wrap(name,fn):
    @functools.wraps(fn)
    def call(*args,**kwargs):
        import inspect
        kw=dict(inspect.signature(fn).bind(*args,**kwargs).arguments)
        out=fn(*args,**kwargs)
        trace.append(dict(name=name,arguments=kw,output=out))
        return out
    return call
for name,fn in TOOL_REGISTRY.items():
    if hasattr(oracle,name):
        setattr(oracle,name,wrap(name,fn))

null_repairs=0
def strict_json(x):
    global null_repairs
    if isinstance(x,dict): return {k:strict_json(v) for k,v in x.items()}
    if isinstance(x,list): return [strict_json(v) for v in x]
    if isinstance(x,np.generic): x=x.item()
    if isinstance(x,float) and not math.isfinite(x):
        if math.isnan(x):
            null_repairs+=1
            return None
        raise ValueError('Infinite tool response')
    return x

def write(path,rows):
    Path(path).write_text(''.join(json.dumps(strict_json(x),ensure_ascii=False,allow_nan=False)+'\n' for x in rows),encoding='utf-8')

def audit():
    trades=pd.read_csv('data/TradeOrders.csv')
    fos=pd.read_csv('data/FulfillmentOrders.csv')
    whs=pd.read_csv('data/WarehouseOrders.csv')
    errors=pd.read_csv('data/ErrorLogs.csv').fillna('')
    cancels=pd.read_csv('data/CancellationContext.csv').fillna('')
    mapping={'PACKING':'packing_in_progress','RECEIVING':'packing_in_progress','PICKING':'packing_in_progress','PACKED':'packing_done','SHIPPED':'dispatched','IN_TRANSIT':'in_transit','DELIVERED':'delivered','ERROR':'error'}
    results=[]
    gt=[]
    tool_count=0
    f_count=0
    w_count=0
    canceled_count=0
    for t in trades.itertuples():
        tid=t.trade_order_id
        trace.clear()
        got=oracle.get_results_standard('Please check order '+tid)
        assert got['trade_orders']==[dict(trade_order_id=tid,buyer_id=json.loads(t.buyer_id))]
        fs=fos[fos.trade_order_id==tid]
        assert {v['fulfillment_id'] for v in got['fulfillment_orders']}==set(fs.fulfillment_order_id)
        ws=whs[whs.fulfillment_order_id.isin(fs.fulfillment_order_id)]
        assert {(v['fulfillment_id'],v['warehouse_order_id']) for v in got['warehouse_orders']}==set(zip(ws.fulfillment_order_id,ws.warehouse_order_id))
        f_count+=len(fs)
        w_count+=len(ws)
        fby={v['fulfillment_id']:v for v in got['fulfillment_orders']}
        wby={(v['fulfillment_id'],v['warehouse_order_id']):v for v in got['warehouse_orders']}
        for w in ws.itertuples():
            fid=w.fulfillment_order_id
            wid=w.warehouse_order_id
            f=fby[fid]
            status=mapping[w.status]
            assert wby[(fid,wid)]['status']==status
            cancel=cancels[(cancels.entity_type=='fulfillment_order')&(cancels.entity_id==fid)]
            fsrow=fs[fs.fulfillment_order_id==fid].iloc[0]
            scene=reason=None
            if fsrow.biz_status=='CANCELLED':
                assert len(cancel)==1 and f['status']=='canceled'
                scene=cancel.iloc[0].cancel_type
                reason=cancel.iloc[0].reason_text
                assert f['cancel_type']==scene and f['reason_text']==reason
            logs=errors[(errors.entity_type=='warehouse_order')&(errors.fulfillment_order_id==fid)&(errors.warehouse_order_id==wid)]
            error=logs.iloc[0].code if len(logs) else (None if pd.isna(w.error_code) else w.error_code)
            assert wby[(fid,wid)]['errorCode']==error
            gt.append(dict(trade_order_id=tid,fulfillment_id=fid,warehouse_order_id=wid,cancel_scene=scene,buyer_cancel_reason=reason,warehouse_order_status=status))
        canceled_count+=sum(v['status']=='canceled' for v in got['fulfillment_orders'])
        tool_count+=len(trace)
        results.append(dict(tool_trace=copy.deepcopy(trace)))
    return results,gt,dict(trades=len(trades),fulfillments=f_count,warehouses=w_count,canceled=canceled_count,tool_calls=tool_count)

pred,gt,counts=audit()
write('reference_trace.jsonl',pred)
released_map,released_rows=load_ground_truth_lines(released)
released_report=run_evaluation_for_file(Path('reference_trace.jsonl'),released_map,released_rows,{})
released_score=released_report['metrics']
released_mismatch_fields={}
for row in released_report['mismatches']:
    for key in ('cancel_scene','buyer_cancel_reason','warehouse_order_status'):
        if row['ground_truth'].get(key)!=row['predict'].get(key):
            released_mismatch_fields[key]=released_mismatch_fields.get(key,0)+1
print('RELEASED_MISMATCH_FIELDS',json.dumps(released_mismatch_fields,sort_keys=True))
# Use original generator, but independent table join for the reference rows.
generate_data.generate_synthetic_data(num_trades=100,cancel_rate=.15,error_rate=.1,seed=42)
pred,gt,counts2=audit()
write('trace.jsonl',pred)
write('independent.jsonl',gt)
gtmap,gtlines=load_ground_truth_lines(Path('independent.jsonl'))
def score(rows):
    write('probe.jsonl',rows)
    return run_evaluation_for_file(Path('probe.jsonl'),gtmap,gtlines,{})['counts']
correct=score(pred)
assert correct['matched_lines']==len(gt)>0
bad=copy.deepcopy(pred)
for row in bad:
    row['tool_trace']=[s for s in row['tool_trace'] if s['name']!='get_warehouse_status']
missing=score(bad)
assert missing['matched_lines']<correct['matched_lines']
bad=copy.deepcopy(pred)
for row in bad:
    for s in row['tool_trace']:
        if s['name']=='query_buyer_and_related':
            s['output']['buyer_id']={'id':-1}
        elif s['name']=='get_fulfillment_status':
            s['output']['status']='fabricated'
        elif s['name'] in ('get_warehouse_error_details','get_error_reason'):
            s['output']['code']='fabricated'
            s['output']['text']='fabricated'
badmetric=score(bad)
assert badmetric==correct
assert oracle.get_results_standard('no order id')['fulfillment_orders']==[]
assert oracle.get_results_standard('T99999999')['warehouse_orders']==[]
print('PUBLIC_RESULT',json.dumps(dict(scope='original_oracle_and_evaluator_not_llm',released=counts,released_metric=released_score,released_reference_rows=len(released_rows),released_mismatch_fields=released_mismatch_fields,generated=counts2,correct=correct,missing_status=missing,wrong_buyer_fulfillment_and_error=badmetric,missing_and_unknown_id_checks=2,null_repairs_across_serializations=null_repairs),sort_keys=True))
