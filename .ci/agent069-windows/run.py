"""Exact Agent 0.6.9 Windows engineering qualification on a disposable runner.
Reuse the original installer, native UI witness and rollback owner.
No product bytes, private logs, or raw diagnostics leave the runner.
"""
import hashlib,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status,git_blob
from release_gate import verify_receipt_preflight,read_json,witness_diagnostics

P=json.loads("{\"agent\":\"1b4cf890982b478b9fff3c39680004fa34f8b405\",\"agentTree\":\"983fd0e2b5358a7f7591e900e20fc76908ce41a0\",\"atlas\":\"6a8526b407416539646b32f9e253c7f0afee0d29\",\"atlasTree\":\"66f9eee3b21c5dac4801409321126212c509025d\",\"knowledge\":\"d6f96faed5d52241b2b525561118e1849c15d74e\",\"knowledgeTree\":\"b7fba2715726ee6ffc02087b2b9f92eeb7eac586\",\"setup\":\"5fb1b1c0ebb40bac0a75fea801f6cc4ecc10d7ac\",\"setupTree\":\"682b47a73d5bb4eb7f0c4e24586027209a48ad49\",\"modelingLock\":\"9da7e581c3bd6041b45499a11deb1571e73d77d0\",\"agentVersion\":\"0.6.9\",\"sourceRun\":47104928850,\"sourceRequest\":\"d527376b6202562cc182c041bc36b5cb78f79b86\",\"scope\":\"ENGINEERING_NATIVE_CLEAN_INSTALL_QWEN_GUI_REPAIR_ROLLBACK\",\"productionAccepted\":false,\"kernelCandidateActivated\":false}")
REQUEST=".github/ci-requests/agent069-windows.json"
PREFIX="refs/heads/ci/once/agent069-windows/"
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
    commands=(["git","init","-q"],["git","config","core.autocrlf","false"],["git","config","core.longpaths","true"],
        ["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/"+repo+".git",pin],
        ["git","checkout","--detach","-q",pin])
    for args in commands:
        require(q.run(name.upper()+"_CHECKOUT",args,cwd=root,timeout=480,report=False)[0]==0,"PUBLIC_SOURCE")
    for revision,expected in (("HEAD",pin),("HEAD^{tree}",tree)):
        code,data=q.run(name.upper()+"_PIN",["git","rev-parse",revision],cwd=root,report=False)
        require(code==0 and data.strip()==expected,"PUBLIC_SOURCE")
    return root
def require_source_qualification(token):
    require(bool(token),"SOURCE_QUALIFICATION")
    env={**os.environ,"GH_TOKEN":token}
    result=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["sourceRun"])],
        env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    run=json.loads(result.stdout)
    require(run.get("id")==P["sourceRun"] and run.get("head_sha")==P["sourceRequest"]
        and run.get("path")==".github/workflows/agent069-engineering.yml"
        and run.get("status")=="completed" and run.get("conclusion")=="success","SOURCE_QUALIFICATION")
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
    require(q.checkout(token,P["agent"],P["agentTree"]),"PRIVATE_SOURCE")
    token=""
    owner=public_checkout(q,"Center",P["setup"],P["setupTree"],"setup-owner")
    core=public_checkout(q,"knowledge",P["knowledge"],P["knowledgeTree"],"knowledge")/"packages/t3-core"
    atlas=public_checkout(q,"Atlas",P["atlas"],P["atlasTree"],"atlas")
    lock=read_json(q.src/"config/public-module-sources.json")
    t3=[x for x in lock["modules"] if x["id"]=="t3"]
    require(len(t3)==1 and t3[0]["revision"]==P["knowledge"]
        and t3[0]["platformRelease"]["version"]=="0.4.0","ORIGINAL_T3_PIN")
    native_lock=q.src/"desktop/modeling-native/package-lock.json"
    require(git_blob(native_lock.read_bytes())==P["modelingLock"],"MODELING_LOCK")
    status("ORIGINAL_PUBLIC_SOURCES","PASS")
    py=q.venv("installedqa",["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
    require(py is not None,"QA_DEPENDENCIES")
    require(q.run("NATIVE_QA_DEPENDENCIES",[py,"-m","pip","install","--disable-pip-version-check","--no-cache-dir",
        "pywinauto==0.6.9","pillow==11.3.0","ortools==9.14.6206"],timeout=600)[0]==0,"QA_DEPENDENCIES")
    out=q.root/"setup-output"
    env=dict(q.env)
    env["PATH"]=str(Path(py).parent)+os.pathsep+env.get("PATH","")
    env["IWXA_AGENT065_MODELING_PYTHON"]=str(py)
    env["IWXA_AGENT06_QUALIFICATION_SCOPE"]="PERSONAL_RELEASE"
    env["QUALIFICATION_GROUP"]="engineering-installed"
    env.pop("CARGO_TARGET_DIR",None)
    env.pop("PSModulePath",None)
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    # Do not select build-only, privacy-only or protected-candidate modes.
    # The original script must run its full native installation, Qwen, GUI,
    # repair/uninstall and rollback checks on this exact build.
    cmd=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
        "-File",q.src/"tools/build_setup_core_windows_candidate.ps1",
        "-CenterRoot",owner,"-CenterCommit",P["setup"],
        "-ReleaseCacheRoot",q.root/"release-cache","-OutputRoot",out,
        "-PublicT3CoreRoot",core,"-PublicAtlasRoot",atlas,"-RequireOriginalT3"]
    code,data=q.run("ORIGINAL_SETUP_AND_INSTALLED",cmd,env=env,report=False,timeout=15000)
    preflight=verify_receipt_preflight(out)
    built=verify_exact_setup_build(out)
    status("MODELING_RECEIPT_PREFLIGHT","PASS" if preflight else "NOT_CONFIRMED")
    status("ORIGINAL_SETUP_BUILD","PASS" if built else "NOT_CONFIRMED")
    payload=False
    try:
        manifest=read_json(out/"build/package/bootstrap/package-manifest.json")
        payload=(manifest.get("atlas_planning_original_included") is True
            and manifest.get("t3_original_one_dist_included") is True)
    except (OSError,ValueError,TypeError,AttributeError):pass
    status("ORIGINAL_ATLAS_T3_PAYLOAD","PASS" if payload else "NOT_CONFIRMED")
    unchanged=git_blob(native_lock.read_bytes())==P["modelingLock"]
    status("MODELING_LOCK_UNCHANGED","PASS" if unchanged else "FAIL")
    accepted=False
    try:
        result=json.loads(data)
        accepted=(code==0 and preflight and built and payload and unchanged
            and result.get("status")=="PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS"
            and result.get("source_commit")==P["agent"] and result.get("source_tree")==P["agentTree"]
            and result.get("setup_core_commit")==P["setup"] and result.get("version")==P["agentVersion"]
            and result.get("setup_sha256")==sha(out/"IWXA-Private-SetupCore-Candidate.exe")
            and result.get("private_artifacts_uploaded_to_public") is False
            and all(result.get(k) is True for k in (
                "installed_runtime_launch_accepted","native_gui_window_accepted",
                "installed_native_modeling_verified","installed_native_modeling_cold_readback_verified",
                "installed_native_modeling_gui_verified","installed_native_modeling_live_verified",
                "native_same_version_repair_rollback_accepted","native_clean_install_and_repair_accepted")))
    except (OSError,ValueError,TypeError,AttributeError):pass
    if not accepted:
        for key,value in witness_diagnostics(out).items():status(key,value)
        # Read the existing private checkpoint only as a finite public label.
        try:
            phase=(out/"logs/clean-setup-phase.status").read_text(encoding="utf-8-sig").strip()
            if phase in ("LOCAL_ACCEPTANCE","LOCAL_ACCEPTANCE_READBACK","NATIVE_RUNTIME_READBACK",
                    "ROLLBACK","ROLLBACK_READBACK","FINAL_RECEIPT"):status("CLEAN_SETUP_PHASE",phase)
        except (OSError,ValueError):pass
        for marker in (
            "native_candidate_tauri_build_failed","native_candidate_modeling_dependencies_failed",
            "private_setup_native_product_package_build_failed","private_setup_core_package_build_failed",
            "original_t3_qualified_product_one_dist_build_failed","private_setup_core_local_acceptance_failed",
            "private_setup_core_installed_runtime_not_verified","private_setup_core_installed_modeling_not_verified",
            "private_setup_core_rollback_failed","private_setup_core_rollback_proof_invalid",
            "private_setup_core_local_acceptance_not_confirmed"):
            if marker in data:status("NATIVE_FAILURE_CODE",marker.upper())
        q.diagnostics("ORIGINAL_SETUP_AND_INSTALLED",data)
    status("NATIVE_CLEAN_INSTALL_QWEN_GUI_REPAIR_ROLLBACK","PASS" if accepted else "NOT_CONFIRMED")
    return accepted

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    api_token=os.environ.pop("GH_TOKEN","")
    root=None;good=False
    try:
        admit()
        status("EXACT_ADMISSION","PASS")
        require_source_qualification(api_token)
        api_token=""
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-engineering-windows-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception as error:
        known={"ADMISSION","SOURCE_QUALIFICATION","PRIVATE_SOURCE","PUBLIC_SOURCE","ORIGINAL_T3_PIN",
               "MODELING_LOCK","QA_DEPENDENCIES"}
        if type(error) is ValueError and str(error) in known:status("NATIVE_GATE_REASON",str(error))
        elif type(error) is RuntimeError and str(error) in known:status("NATIVE_GATE_REASON",str(error))
        elif type(error).__name__ in ("CalledProcessError","TimeoutExpired","FileNotFoundError",
                "KeyError","JSONDecodeError","OSError","ValueError","TypeError"):
            status("NATIVE_ERROR_CLASS",type(error).__name__)
        status("NATIVE_GATE_INTERNAL","FAIL")
    finally:
        token="";api_token=""
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
            good=good and clean
    status("UPGRADE_FROM_068","NOT_RUN")
    status("INDEPENDENT_FINAL_ACCEPTANCE","NOT_RUN")
    status("PROTECTED_KERNEL_CANDIDATE_ACTIVATED","false")
    status("PRODUCT_ACCEPTED","false")
    status("AGENT069_WINDOWS_ENGINEERING","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":raise SystemExit(main())
