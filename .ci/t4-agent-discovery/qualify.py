"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"9395e9c72613b628241f2dc25bea9ecd2095fea4\",\"agentTree\":\"c922e2eae1eb25a6ae743ef9af46ae5324dda9e2\",\"t4\":\"6784f5789e8d370dcb33794d48069bd1ce589725\",\"t4Tree\":\"227d49c0629993c1a236e6d57b474d997cd1396b\",\"scope\":\"T4_LIVE_MANUFACTURER_AGENT_PRODUCT_CALCULATION\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-agent-discovery.json"
PREFIX="refs/heads/ci/once/t4-agent-discovery/"
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})
def checkout_t4(q,token):
    target=q.root/"t4";target.mkdir()
    if not token:return None
    if q.run("T4_INIT",["git","init","-q"],cwd=target,report=False)[0]:return None
    auth=dict(q.env)
    auth.update({"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
                 "GIT_CONFIG_VALUE_0":"Authorization: Basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()})
    if q.run("T4_FETCH",["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/T4.git",P["t4"]],cwd=target,env=auth,report=False,timeout=180)[0]:return None
    del auth
    if q.run("T4_CHECKOUT",["git","checkout","--detach","-q",P["t4"]],cwd=target,report=False)[0]:return None
    head=q.run("T4_HEAD",["git","rev-parse","HEAD"],cwd=target,report=False)
    tree=q.run("T4_TREE",["git","rev-parse","HEAD^{tree}"],cwd=target,report=False)
    exact=head[0]==tree[0]==0 and head[1].strip()==P["t4"] and tree[1].strip()==P["t4Tree"]
    status("T4_EXACT_SOURCE","PASS" if exact else "FAIL")
    return target if exact else None
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    t4=checkout_t4(q,token);token=""
    if t4 is None:status("T4_EXACT_SOURCE","BLOCKED");return False
    public=Path(os.environ["GITHUB_WORKSPACE"])/".public-u01"
    candidate=Path(os.environ["RUNNER_TEMP"])/"t4-u01-candidate"
    code,head=q.run("U01_PUBLIC_PIN",["git","rev-parse","HEAD"],cwd=public,report=False)
    good=code==0 and head.strip()=="afb49d5912b9f6ab8fc8054d8b554079a6bbda2e"
    status("U01_PUBLIC_PIN","PASS" if good else "FAIL")
    if not good:return False
    py=q.venv("t4live",["requirements-ci.txt"])
    if py is None:return False
    witness=t4/"search/qualification/agent-technical-frequency-live.py"
    if q.run("T4_WITNESS_SYNTAX",[py,"-m","py_compile",witness,"qualification/t4_publication_live.py"],timeout=60)[0]:return False
    if q.run("T4_NODE_SYNTAX",["node","--check",q.src/"runtime/t4_quantity_entry.mjs"],timeout=60)[0]:return False
    q.env.update({"IWXA_T4_LIVE_PUBLIC":"1","IWXA_T4_U01_PUBLIC_ROOT":str(public),"IWXA_T4_U01_CANDIDATE":str(candidate)})
    code,out=q.run("T4_TECHNICAL_LIVE",[py,witness],timeout=300)
    pair={}
    for line in out.splitlines():
        value=line.strip()
        if re.fullmatch(r"T4_TECH_(?:SOURCE_[12]_SHA256=[a-f0-9]{64}|PAGE_[12]_(?:HTTP=(?:[1-5]\d{2}|UNKNOWN)|FORMAT=(?:TEXT|OTHER)|(?:REQUEST|ORIGIN)_MATCH=(?:PASS|FAIL)|READABLE=(?:PASS|UNAVAILABLE))|(?:ARTIFACT_PIN|NATIVE_INSTALL|BINDINGS|DEFAULT_LOCAL_MODE|EXPLICIT_PUBLIC_ROUTE|PAGE_[12]|COLD_RECEIPTS|COLD_ATTACHMENTS|EXACT_SPANS|UNKNOWN_BASIS|CALCULATION_LOCAL_MODE|PRODUCT_TOOL_RECEIPTS|PRODUCT_DRAFT_ATTACHMENT|PRODUCT_COLD_RESTART|DIAGNOSTIC_SAVED|CLEANUP)=PASS|CLOCK_(?:RELATION=(?:EQUAL|LEFT_LESS|LEFT_GREATER|NOT_COMPARABLE)|CANDIDATES=\d{1,6})|NODE_SCOPE=LINUX_SOURCE_RUNNER|MODEL=NOT_RUN|TASK_SUBMISSION=NOT_RUN|STATUS=(?:COMPLETE|SOURCE_UNAVAILABLE)|(?:NODE_FAILURE|READ_FAILURE)=[A-Z_]{1,100})",value):
            key,val=value.split("=",1)
            if key in pair:return False
            pair[key]=val
            print(value,flush=True)
        if code:
            m=re.search(r'File "[^"]*agent-technical-frequency-live\.py", line (\d{1,5}),',value)
            if m:status("T4_WITNESS_LINE",m[1])
            m=re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*\.)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))(?:: technical_node_failed)?",value)
            if m:status("T4_FINITE_FAILURE",m[1])
    required={**dict.fromkeys(("ARTIFACT_PIN","NATIVE_INSTALL","BINDINGS","DEFAULT_LOCAL_MODE","EXPLICIT_PUBLIC_ROUTE","PAGE_1","PAGE_2","PAGE_1_READABLE","PAGE_2_READABLE","COLD_RECEIPTS","COLD_ATTACHMENTS","EXACT_SPANS","UNKNOWN_BASIS","CALCULATION_LOCAL_MODE","PRODUCT_TOOL_RECEIPTS","PRODUCT_DRAFT_ATTACHMENT","PRODUCT_COLD_RESTART","CLEANUP"),"PASS"),
        "CLOCK_RELATION":"LEFT_GREATER","NODE_SCOPE":"LINUX_SOURCE_RUNNER","MODEL":"NOT_RUN","TASK_SUBMISSION":"NOT_RUN","STATUS":"COMPLETE"}
    complete=all(pair.get("T4_TECH_"+key)==val for key,val in required.items()) and all("T4_TECH_SOURCE_"+str(i)+"_SHA256" in pair for i in (1,2))
    blocked=pair.get("T4_TECH_STATUS")=="SOURCE_UNAVAILABLE" and pair.get("T4_TECH_DIAGNOSTIC_SAVED")=="PASS"
    status("T4_TECHNICAL_EXECUTION","COMPLETE" if complete else "SOURCE_UNAVAILABLE" if blocked else "INCOMPLETE")
    status("PRODUCT_SOURCE_ROUTE","PASS" if complete else "NOT_QUALIFIED")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    return code==0 and complete and all(q.results.values())

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():
            status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("SOURCE_QUALIFICATION_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_AGENT_PRODUCT_CALCULATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
