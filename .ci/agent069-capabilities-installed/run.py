"""Exact native capabilities qualification. Original Setup Core and existing installed-Core helper. Only bounded status codes leave the disposable runner."""
import hashlib,json,os,re,shutil,subprocess,sys,tempfile,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
from release_gate import verify_receipt_preflight,read_json

P=json.loads("{\"agent\":\"f47d632b5befd63fb5d7a2cdef4aad80c076a317\",\"agentTree\":\"812f79a4bf68d8c99f75966d4fec6309372e67cd\",\"atlas\":\"6a8526b407416539646b32f9e253c7f0afee0d29\",\"atlasTree\":\"66f9eee3b21c5dac4801409321126212c509025d\",\"knowledge\":\"d6f96faed5d52241b2b525561118e1849c15d74e\",\"knowledgeTree\":\"b7fba2715726ee6ffc02087b2b9f92eeb7eac586\",\"setup\":\"5fb1b1c0ebb40bac0a75fea801f6cc4ecc10d7ac\",\"setupTree\":\"682b47a73d5bb4eb7f0c4e24586027209a48ad49\",\"agentVersion\":\"0.6.9\",\"sourceRun\":46834896082,\"sourceRequest\":\"00ca2fd5f9d441c13c0697d18cf4083bb56cbd44\",\"scope\":\"INSTALLED_CAPABILITIES_NATIVE_UI_ONLY\",\"productionAccepted\":false,\"kernelCandidateActivated\":false}")
REQUEST=".github/ci-requests/agent069-capabilities-installed.json"
PREFIX="refs/heads/ci/once/agent067-unified/"
STAGES=["LAUNCH","CATALOG","SEARCH","GOOGLE","MCP","N8N","MODEL_ROUTE","FILES_CONNECT","FILES_READBACK","COLD_RESTART","COLD_READBACK"]
def require(ok,code):
    if not ok:raise ValueError(code)
def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()
def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"];head=git("rev-parse","HEAD")
    require(os.name=="nt" and os.environ["GITHUB_REPOSITORY"]=="Faust-S/Center"
        and os.environ["GITHUB_EVENT_NAME"]=="push" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
        and ref.startswith(PREFIX),"ADMISSION")
    parent=ref[len(PREFIX):]
    require(bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent},"ADMISSION")
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def public_checkout(q,repo,pin,tree,name):
    root=q.root/name;root.mkdir()
    commands=(["git","init","-q"],["git","config","core.autocrlf","false"],
        ["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/"+repo+".git",pin],
        ["git","checkout","--detach","-q",pin])
    for args in commands:
        require(q.run(name.upper()+"_CHECKOUT",args,cwd=root,timeout=480,report=False)[0]==0,"PUBLIC_SOURCE")
    for revision,expected in (("HEAD",pin),("HEAD^{tree}",tree)):
        code,data=q.run(name.upper()+"_PIN",["git","rev-parse",revision],cwd=root,report=False)
        require(code==0 and data.strip()==expected,"PUBLIC_SOURCE")
    return root
def require_source_qualification(token):
    # Public GitHub Actions metadata only, before any private checkout.
    require(bool(token),"SOURCE_QUALIFICATION")
    env={**os.environ,"GH_TOKEN":token}
    proc=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["sourceRun"])],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    source=json.loads(proc.stdout)
    require(source.get("id")==P["sourceRun"] and source.get("head_sha")==P["sourceRequest"]
        and source.get("path")==".github/workflows/agent069-management.yml"
        and source.get("status")=="completed" and source.get("conclusion")=="success",
        "SOURCE_QUALIFICATION")
    status("EXACT_SOURCE_QUALIFICATION","PASS")

def verify_exact_setup_build(out):
    try:
        setup=out/"IWXA-Private-SetupCore-Candidate.exe"
        receipt=read_json(out/"logs"/"private-setup-core-build.json")
        return (setup.is_file() and receipt.get("status")=="BUILT_UNQUALIFIED"
            and receipt.get("private_source_commit")==P["agent"]
            and receipt.get("private_source_tree")==P["agentTree"]
            and receipt.get("public_setup_core_commit")==P["setup"]
            and receipt.get("version")==P["agentVersion"]
            and receipt.get("setup_sha256")==sha(setup))
    except (OSError,ValueError,TypeError,AttributeError):
        return False


def run(q,token):
    status("EXACT_ADMISSION","PASS")
    require(q.checkout(token,P["agent"],P["agentTree"]),"PRIVATE_SOURCE")
    atlas=public_checkout(q,"Atlas",P["atlas"],P["atlasTree"],"atlas")
    core=public_checkout(q,"knowledge",P["knowledge"],P["knowledgeTree"],"knowledge")/"packages/t3-core"
    owner=public_checkout(q,"Center",P["setup"],P["setupTree"],"setup-owner")
    status("ORIGINAL_SETUP_SOURCE","PASS")
    lock=read_json(q.src/"config/public-module-sources.json")
    t3=[x for x in lock["modules"] if x["id"]=="t3"]
    require(len(t3)==1 and t3[0]["revision"]==P["knowledge"] and t3[0]["platformRelease"]["version"]=="0.4.0","ORIGINAL_T3_PIN")
    py=q.venv("capabilitiesqa",["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
    require(py is not None,"QA_DEPENDENCIES")
    require(q.run("NATIVE_QA_DEPENDENCIES",[py,"-m","pip","install","--disable-pip-version-check","--no-cache-dir","pywinauto==0.6.9","pillow==11.3.0","ortools==9.14.6206"],timeout=600)[0]==0,"QA_DEPENDENCIES")
    here=Path(__file__).resolve().parent
    require(q.run("WITNESS_SYNTAX",[py,"-m","py_compile",here/"witness.py",q.src/"qualification/atlas013/installed_pair.py"],timeout=60)[0]==0,"WITNESS_SYNTAX")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    out=q.root/"setup-output"
    env=dict(q.env)
    env["PATH"]=str(Path(py).parent)+os.pathsep+env.get("PATH","")
    env["IWXA_AGENT065_MODELING_PYTHON"]=str(py)
    env["IWXA_AGENT06_QUALIFICATION_SCOPE"]="PERSONAL_RELEASE"
    env["QUALIFICATION_GROUP"]="unified-owner-preview"
    env.pop("CARGO_TARGET_DIR",None)
    env.pop("PSModulePath",None)
    cmd=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
         "-File",q.src/"tools/build_setup_core_windows_candidate.ps1","-CenterRoot",owner,
         "-CenterCommit",P["setup"],"-ReleaseCacheRoot",q.root/"release-cache","-OutputRoot",out,
         "-PublicT3CoreRoot",core,"-PublicAtlasRoot",atlas,"-RequireOriginalT3","-QualificationBuildOnly"]
    code,data=q.run("AGENT_ORIGINAL_SETUP_BUILD",cmd,env=env,report=False,timeout=9000)
    built=code==0 and "AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED" in data and verify_receipt_preflight(out) and verify_exact_setup_build(out)
    status("AGENT_ORIGINAL_SETUP_BUILD","PASS" if built else "FAIL")
    if not built:
        q.diagnostics("AGENT_ORIGINAL_SETUP_BUILD",data)
        for marker in ("private_setup_upgrade_build_scope_denied","original_t3_g4_pinned_one_core_source_required","original_t3_qualified_product_one_dist_build_failed","private_setup_native_product_package_build_failed","private_setup_core_package_build_failed","atlas_planning_pinned_node_required"):
            if marker in data:status("AGENT_BUILD_REASON",marker)
        return False
    manifest=read_json(out/"build/package/bootstrap/package-manifest.json")
    require(manifest.get("atlas_planning_original_included") is True and manifest.get("t3_original_one_dist_included") is True,"ORIGINAL_PAYLOAD")
    status("ORIGINAL_ATLAS_T3_PAYLOAD","PASS")
    env.update(IWXA_CAPABILITIES_QA_PYTHON=str(py),IWXA_CAPABILITIES_OWNER_HELPER=str(q.src/"qualification/atlas013/installed_pair.py"))
    fixture=q.root/"installed-capabilities"
    args=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
          "-File",owner/"installer/windows/qualify-local-bundle.ps1","-Setup",out/"IWXA-Private-SetupCore-Candidate.exe",
          "-ProductId","iwxa.personal-agent","-SandboxRoot",fixture,"-SourceCommit",P["agent"],
          "-WitnessScript",here/"witness.ps1","-WitnessTimeoutSeconds","1200"]
    code,data=q.run("INSTALLED_CAPABILITIES",args,env=env,report=False,timeout=1800)
    witness=None
    try:witness=read_json(fixture/"installed-witness.json")
    except (OSError,ValueError):pass
    if isinstance(witness,dict):
        done=witness.get("stages")
        if isinstance(done,list) and done==STAGES[:len(done)]:
            for stage in done:status("GUI_"+stage,"PASS")
        if witness.get("stage") in STAGES:status("GUI_LAST_STAGE",witness["stage"])
        if witness.get("failure") in {"UIA_CONTROL","UIA_ACTION","UIA_READBACK","GUI_WINDOW","GUI_TIMEOUT","CORE_READBACK","OTHER","ASSERTION","AGENT_NOT_READY","AGENT_STOP","FILES_READBACK"}:
            status("GUI_FAILURE",witness["failure"])
    good=(code==0 and isinstance(witness,dict) and witness.get("status")=="PASS"
        and witness.get("stages")==STAGES and witness.get("failure") is None
        and witness.get("input")=="NATIVE_WINDOWS_UI_AUTOMATION"
        and "IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS" in data
        and "IWXA_SETUP_LOCAL_REPAIR_AND_CONFIRM_PASS" in data
        and "IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS" in data)
    for marker in ("SETUP_LOCAL_WITNESS_EXIT_FAILED","SETUP_LOCAL_WITNESS_TIMEOUT","SETUP_LOCAL_PRODUCT_IDENTITY_INVALID","SETUP_LOCAL_WITNESS_RECEIPT_MISSING"):
        if not good and marker in data:status("GUI_SETUP_REASON",marker)
    status("INSTALLED_CAPABILITIES_NATIVE_UI","PASS" if good else "FAIL")
    return good

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    artifact_token=os.environ.pop("GH_TOKEN","")
    root=None;good=False
    try:
        admit()
        require_source_qualification(artifact_token)
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-capabilities-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception as error:
        allowed={"ADMISSION","SOURCE_QUALIFICATION","PRIVATE_SOURCE","PUBLIC_SOURCE","ORIGINAL_T3_PIN","QA_DEPENDENCIES","WITNESS_SYNTAX","ORIGINAL_PAYLOAD"}
        if type(error) is ValueError and str(error) in allowed:status("CAPABILITIES_FAILURE",str(error))
        else:status("CAPABILITIES_INTERNAL","FAIL")
    finally:
        token="";artifact_token=""
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("PRODUCT_ACCEPTED","false")
    status("CAPABILITIES_INSTALLED","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":raise SystemExit(main())
