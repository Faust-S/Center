"""Exact read-only private checkout; publish only finite infrastructure codes."""
import base64
import re
from pathlib import Path
import time

SHA = re.compile(r"[0-9a-f]{40}\Z")
REMOTE = "https://github.com/Faust-S/iwxa-personal-agent.git"
SPARSE = ("adapters","cells","config","providers","runtime","schemas","surfaces","tests","tools","profiles","windows","skills","authority")

def reason(code, data, *, phase):
    if code==-2:
        return "TIMEOUT"
    text=data.lower()
    if phase=="FETCH":
        if any(key in text for key in ("authentication failed","could not read username","repository not found","requested url returned error: 401","requested url returned error: 403","requested url returned error: 404")):
            return "ACCESS_OR_REPOSITORY"
        if any(key in text for key in ("not our ref","couldn't find remote ref","unadvertised object")):
            return "PIN_UNAVAILABLE"
        if any(key in text for key in ("could not resolve host","connection reset","operation timed out","failed to connect","early eof","http/2 stream","requested url returned error: 502","requested url returned error: 503","requested url returned error: 504")):
            return "TRANSIENT_TRANSPORT"
    elif phase=="CHECKOUT":
        if "filename too long" in text or "file name too long" in text:
            return "WINDOWS_PATH_LENGTH"
        if any(key in text for key in ("invalid path","unable to create file","unable to unlink")):
            return "WORKTREE_WRITE"
    return "UNCLASSIFIED"

def checkout(q, token, pin, tree, status):
    if not token or not SHA.fullmatch(pin) or not SHA.fullmatch(tree):
        status("PRIVATE_READ","TOKEN_OR_PIN_UNAVAILABLE")
        return False
    if q.run("PRIVATE_INIT",["git","init","-q"],report=False)[0]:
        status("PRIVATE_READ","INIT_FAIL")
        return False
    for label,args in (
        ("PRIVATE_REMOTE",["git","remote","add","origin",REMOTE]),
        ("PRIVATE_PROMISOR",["git","config","remote.origin.promisor","true"]),
        ("PRIVATE_FILTER",["git","config","remote.origin.partialclonefilter","blob:none"]),
        ("PRIVATE_SPARSE",["git","sparse-checkout","set","--cone",*SPARSE]),
    ):
        if q.run(label,args,report=False)[0]:
            status("PRIVATE_READ","SPARSE_PREP_FAIL")
            return False
    status("PRIVATE_SPARSE_PREP","PASS")
    auth=dict(q.env)
    auth.update({
        "GIT_CONFIG_COUNT":"2",
        "GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0":"AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode(),
        "GIT_CONFIG_KEY_1":"http.https://github.com/.version",
        "GIT_CONFIG_VALUE_1":"HTTP/1.1",
        "GIT_TERMINAL_PROMPT":"0",
    })
    del token
    try:
        for attempt in range(2):
            code,data=q.run("PRIVATE_FETCH",["git","fetch","--no-tags","--depth","1","--filter=blob:none","origin",pin],
                            env=auth,timeout=300,report=False)
            if code==0:
                status("PRIVATE_GIT_FETCH","PASS")
                break
            cause=reason(code,data,phase="FETCH")
            if attempt==0 and cause in ("TRANSIENT_TRANSPORT","TIMEOUT"):
                status("PRIVATE_GIT_FETCH_RETRY","TRANSIENT_ONLY")
                time.sleep(2)
                continue
            status("PRIVATE_GIT_FETCH",cause)
            status("PRIVATE_READ","FETCH_FAIL")
            return False
        code,data=q.run("PRIVATE_CHECKOUT",["git","checkout","--detach","-q",pin],
                        env=auth,timeout=300,report=False)
        if code:
            status("PRIVATE_GIT_CHECKOUT",reason(code,data,phase="CHECKOUT"))
            status("PRIVATE_READ","CHECKOUT_FAIL")
            return False
        status("PRIVATE_GIT_CHECKOUT","PASS")
    finally:
        auth.clear()
    if (q.src/"qualification").exists() or (q.src/"desktop").exists():
        status("PRIVATE_READ","SPARSE_BOUNDARY_MISMATCH")
        return False
    status("PRIVATE_SPARSE_SCOPE","PASS")
    for op,args,expected,failure in (
        ("PRIVATE_HEAD",["git","rev-parse","HEAD"],pin,"PIN_MISMATCH"),
        ("PRIVATE_TREE",["git","rev-parse","HEAD^{tree}"],tree,"TREE_MISMATCH"),
    ):
        code,data=q.run(op,args,report=False)
        if code or data.strip()!=expected:
            status("PRIVATE_READ",failure)
            return False
    code,data=q.run("SOURCE_INVENTORY",["git","ls-files"],report=False)
    if code:
        status("PRIVATE_READ","INVENTORY_FAIL")
        return False
    q.files=sorted(data.splitlines())
    q.coordinates={p:i+1 for i,p in enumerate(q.files)}
    status("PRIVATE_READ","PASS")
    status("SOURCE_PIN",pin)
    status("SOURCE_TREE",tree)
    return True

def self_test():
    global time
    pin,tree="a"*40,"b"*40
    class Fixture:
        env={"TEST":"enabled"}
        def __init__(self,fetch,checkout_pair=(0,""),actual=pin):
            self.src=Path(__file__).resolve().parent
            self.fetch=list(fetch)
            self.checked=checkout_pair
            self.actual=actual
            self.calls=[]
        def run(self,step,args,**options):
            self.calls.append(step)
            assert options["report"] is False
            assert ("env" in options)==(step in ("PRIVATE_FETCH","PRIVATE_CHECKOUT"))
            if step=="PRIVATE_FETCH":
                assert args[1:]==["fetch","--no-tags","--depth","1","--filter=blob:none","origin",pin]
                return self.fetch.pop(0)
            if step=="PRIVATE_CHECKOUT":
                assert args[-1]==pin
                return self.checked
            if step=="PRIVATE_HEAD":return 0,self.actual
            if step=="PRIVATE_TREE":return 0,tree
            if step=="SOURCE_INVENTORY":return 0,"z.py\na.py"
            return 0,""
    def call(fixture, ok):
        out={}
        assert checkout(fixture,"mock-private-data",pin,tree,out.__setitem__)==ok
        assert "mock-private-data" not in repr(out)
        return out
    first=Fixture([(128,"remote: Authentication failed mock-private-data")])
    assert call(first,False)["PRIVATE_GIT_FETCH"]=="ACCESS_OR_REPOSITORY"
    assert first.calls.count("PRIVATE_FETCH")==1 and "PRIVATE_CHECKOUT" not in first.calls
    checkout_error=Fixture([(0,"")],(128,"fatal: Filename too long mock-private-data"))
    assert call(checkout_error,False)["PRIVATE_GIT_CHECKOUT"]=="WINDOWS_PATH_LENGTH"
    assert call(Fixture([(0,"")],actual="c"*40),False)["PRIVATE_READ"]=="PIN_MISMATCH"
    from unittest.mock import patch
    with patch.object(time,"sleep"):
        retry=Fixture([(128,"curl: connection reset mock-private-data"),(0,"")])
        assert call(retry,True)["PRIVATE_GIT_FETCH_RETRY"]=="TRANSIENT_ONLY"
        assert retry.files==["a.py","z.py"]
    print("PRIVATE_READ_SELFTEST=PASS")

if __name__=="__main__":
    self_test()
