"""Synthetic Windows file identity diagnostic; no native evidence, no raw values."""
import sys,unittest,os
from collections import deque
from pathlib import Path
from unittest.mock import patch
folder=Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(folder))
import native_engineering_evidence as checker
import test_native_engineering_evidence as tests

roles={getattr(tests,k):k for k in ("AGG","NATIVE","RUNTIME","ROLLBACK","MANIFEST","UI","LOG","SETUP")}
orig_stamp=checker.stamp
orig_need=checker.need
recent=deque(maxlen=2)
traces=0
reopens=0
def mask(a,b):
    if type(a) is not tuple or type(b) is not tuple or len(a)!=5 or len(b)!=5:return "NA"
    return "".join("1" if x!=y else "0" for x,y in zip(a,b))
def stamp(info):
    result=orig_stamp(info)
    recent.append(result)
    return result
def need(ok,code):
    global traces,reopens
    if not ok and code=="input_changed":
        frame=sys._getframe(1)
        local=frame.f_locals
        role=roles.get(local.get("rel"),"UNKNOWN")
        site="OTHER";left=right=None
        if frame.f_code.co_name=="read_checked":
            if frame.f_lineno==56:site="LENGTH"
            elif frame.f_lineno==57:site="READ_HANDLE"
            elif frame.f_lineno==58:site="READ_PATH"
            if site in ("READ_HANDLE","READ_PATH") and len(recent)==2:
                left,right=recent
        elif frame.f_code.co_name=="verify" and frame.f_lineno==191:
            site="FINAL_PATH"
            left=local.get("identity")
            right=recent[-1] if recent else None
        reopened=None
        if role!="UNKNOWN":
            try:
                p=local["root"]/local["rel"]
                with p.open("rb") as f:
                    reopened=orig_stamp(os.fstat(f.fileno()))
                reopens+=1
            except OSError:pass
        print("STAMP",site,role,mask(left,right),mask(left,reopened),mask(right,reopened),flush=True)
        traces+=1
    return orig_need(ok,code)
def main():
    if os.name!="nt":return 2
    cases=0
    names=("test_absent_input","test_marker_order_and_uniqueness","test_bounds")
    with patch.object(checker,"stamp",stamp),patch.object(checker,"need",need):
        for n in range(1,6):
            for name in names:
                recent.clear()
                result=unittest.TestResult()
                unittest.TestSuite([tests.EvidenceTests(name)]).run(result)
                state="ERROR" if result.errors else "FAIL" if result.failures else "SKIP" if result.skipped else "PASS"
                print("TRACE_CASE",name,state,n,flush=True)
                cases+=1
    for name,value in (("CASES",cases),("REOPENS",reopens),("TRACES",traces)):
        print("TRACE_SUMMARY",name,value,flush=True)
    return 0 if cases==15 else 1
if __name__=="__main__":sys.exit(main())
