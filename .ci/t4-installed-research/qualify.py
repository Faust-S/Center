"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,hashlib,json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"63f84662fb26a488347bc311812e2c2114ef2e11\",\"agentTree\":\"0b844fc4cf2b105c76ba29e92124b8ba17d825a6\",\"t4\":\"5caaf7e3fd10f034c416e806f7abbbdfd212de98\",\"t4Tree\":\"2e02e3a9a3f517a01394593c959f5f7517c0bd76\",\"knowledge\":\"ce2ad361fc8db2b106062606bd108b76d9058ffe\",\"knowledgeTree\":\"88ccbb96addad54ced121ad008079756810d297e\",\"atlas\":\"649ceccec0aeb104f0d92d026d1ef2c0e2b96f49\",\"atlasTree\":\"e266b7166ce9eeb580351db8795289222d644fd0\",\"setup\":\"029c43c203cb2198e5ede8d482a3ffcdd9256c33\",\"setupTree\":\"b41aa615f660acf319efe764197b9fa9197a266d\",\"sourceRun\":47656559325,\"liveRun\":47656774169,\"scope\":\"EXACT_ISOLATED_T4_INSTALLED_RESEARCH_GUI\",\"installed_accepted\":false}")
REQUEST=".github/ci-requests/t4-installed-research.json"
PREFIX="refs/heads/ci/once/agent067-unified/"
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

STAGES=("INSTALL","WINDOW","OBSCURA_INSTALL","OBSCURA_CONNECT","PUBLIC_READ","LOCAL_MODEL","LOCAL_FILES",
        "COMPUTATION","DRAFT_RESTART","RESEARCH_PANEL","GUI_SUBMIT","REAL_RESULT","GUI_REVIEW","COLD_RESULT")
FAILURES=frozenset(("ASSERTION","TIMEOUT","KEY_MISSING","INVALID_VALUE","OS_ERROR","PROCESS_ERROR",
                    "OWNER_ERROR","OTHER","STOP_FAILED"))
def require(ok):
    if not ok:raise ValueError("qualification_stage_failed")
def read_json(path):
    raw=path.read_bytes()
    return json.loads(raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig"))
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def public_checkout(q,repo,pin,tree,name):
    root=q.root/name;root.mkdir()
    for args in (["git","init","-q"],["git","config","core.autocrlf","false"],
                 ["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/"+repo+".git",pin],
                 ["git","checkout","--detach","-q",pin]):
        require(q.run(name.upper()+"_CHECKOUT",args,cwd=root,timeout=480,report=False)[0]==0)
    for rev,expected in (("HEAD",pin),("HEAD^{tree}",tree)):
        code,out=q.run(name.upper()+"_PIN",["git","rev-parse",rev],cwd=root,report=False)
        require(code==0 and out.strip()==expected)
    return root
def run(q,token):
    require(os.name=="nt" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted")
    require(q.checkout(token,P["agent"],P["agentTree"]))
    t4=checkout_t4(q,token);token=""
    require(t4 is not None)
    status("EXACT_T4_INSTALLED_INPUT","PASS")
    core=public_checkout(q,"knowledge",P["knowledge"],P["knowledgeTree"],"knowledge")/"packages/t3-core"
    atlas=public_checkout(q,"Atlas",P["atlas"],P["atlasTree"],"atlas")
    owner=public_checkout(q,"Center",P["setup"],P["setupTree"],"setup-owner")
    lock=read_json(q.src/"config/public-module-sources.json")
    pins={v["id"]:v["revision"] for v in lock["modules"]}
    require(pins["t3"]==P["knowledge"] and pins["u05"]==P["atlas"])
    status("ORIGINAL_BUILD_DEPENDENCIES","PASS")
    public=Path(os.environ["GITHUB_WORKSPACE"])/".public-u01"
    candidate=Path(os.environ["RUNNER_TEMP"])/"t4-u01-candidate"
    code,head=q.run("U01_PUBLIC_PIN",["git","rev-parse","HEAD"],cwd=public,report=False)
    require(code==0 and head.strip()=="afb49d5912b9f6ab8fc8054d8b554079a6bbda2e")
    status("U01_PUBLIC_PIN","PASS")
    py=q.venv("t4installed",["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
    require(py is not None)
    require(q.run("T4_NATIVE_QA_DEPENDENCIES",[py,"-m","pip","install","--disable-pip-version-check",
        "--no-cache-dir","pywinauto==0.6.9","pillow==12.3.0"],timeout=600)[0]==0)
    witness=t4/"search/qualification/technical_installed_research.py"
    wrapper=witness.with_suffix(".ps1")
    require(q.run("T4_INSTALLED_WITNESS_SYNTAX",[py,"-m","py_compile",witness],timeout=60)[0]==0)
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    parser="$tokens=$null;$errors=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('"+str(wrapper).replace("'","''")+"',[ref]$tokens,[ref]$errors);if($errors.Count){exit 1}"
    require(q.run("T4_INSTALLED_WRAPPER_SYNTAX",[ps,"-NoProfile","-NonInteractive","-Command",parser],timeout=60)[0]==0)
    env=dict(q.env)
    env["PATH"]=str(Path(py).parent)+os.pathsep+env.get("PATH","")
    env["IWXA_AGENT065_MODELING_PYTHON"]=str(py)
    env["IWXA_AGENT06_QUALIFICATION_SCOPE"]="PERSONAL_RELEASE"
    # Use the original allowed build-only scope of the pinned candidate.
    # No new product build permission, no source patch, no release.
    env["QUALIFICATION_GROUP"]="unified-owner-preview"
    env["IWXA_T4_AGENT_SOURCE"]=str(q.src)
    env["IWXA_T4_QA_PYTHON"]=str(py)
    env.pop("CARGO_TARGET_DIR",None);env.pop("PSModulePath",None)
    out=q.root/"setup-output"
    cmd=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
        "-File",q.src/"tools/build_setup_core_windows_candidate.ps1","-CenterRoot",owner,
        "-CenterCommit",P["setup"],"-ReleaseCacheRoot",q.root/"release-cache","-OutputRoot",out,
        "-PublicT3CoreRoot",core,"-PublicAtlasRoot",atlas,"-PublicObscuraCandidate",candidate,
        "-RequireOriginalT3","-QualificationBuildOnly"]
    code,data=q.run("ORIGINAL_SETUP_BUILD",cmd,env=env,report=False,timeout=9000)
    setup=out/"IWXA-Private-SetupCore-Candidate.exe"
    try:
        receipt=read_json(out/"logs/private-setup-core-build.json")
        built=(code==0 and "AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED" in data
            and receipt["status"]=="BUILT_UNQUALIFIED" and receipt["private_source_commit"]==P["agent"]
            and receipt["private_source_tree"]==P["agentTree"] and receipt["public_setup_core_commit"]==P["setup"]
            and receipt["setup_sha256"]==sha(setup))
    except (OSError,ValueError,KeyError,TypeError):
        built=False
    status("ORIGINAL_SETUP_BUILD","PASS" if built else "FAIL")
    if not built:
        q.diagnostics("ORIGINAL_SETUP_BUILD",data)
        for marker in ("private_setup_upgrade_build_scope_denied","original_t3_g4_pinned_one_core_source_required",
                       "original_t3_qualified_product_one_dist_build_failed","private_setup_native_product_package_build_failed",
                       "private_setup_core_package_build_failed","atlas_planning_pinned_node_required",
                       "original_t3_041_exact_imported_kernel_required","windows_runtime_wheel_fetch_failed"):
            if marker in data:status("T4_BUILD_REASON",marker)
        return False
    manifest=read_json(out/"build/package/bootstrap/package-manifest.json")
    require(manifest.get("t3_original_one_dist_included") is True)
    inventory={row["path"]:row["sha256"] for row in manifest["files"]}
    require(inventory.get("t3-one-dist/_iwxa/runtime/0.3.6/runtime.js")=="6faf7e4f8d2b0d986d3113e11a039ffa934d086735524bc59400e2ae387aac75")
    for path in ("runtime/t4_research_task.py","runtime/t4_combined_worker.mjs","runtime/t4-original/evidence-model.mjs"):
        require(inventory.get(path)==sha(q.src/path))
    status("ORIGINAL_T4_PACKAGE_BYTES","PASS")
    status("NATIVE_PERSONAL_SIGNER_INCLUDED","YES" if manifest.get("t3_original_signer_included") is True else "NO")
    fixture=q.root/"installed-research"
    args=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
        "-File",owner/"installer/windows/qualify-local-bundle.ps1","-Setup",setup,
        "-ProductId","iwxa.personal-agent","-SandboxRoot",fixture,"-SourceCommit",P["agent"],
        "-WitnessScript",wrapper,"-WitnessTimeoutSeconds","3600"]
    code,data=q.run("INSTALLED_T4_GUI",args,env=env,report=False,timeout=4200)
    proof=None
    try:proof=read_json(fixture/"installed-witness.json")
    except (OSError,ValueError):pass
    if isinstance(proof,dict):
        done=proof.get("stages")
        if type(done) is list and done==list(STAGES[:len(done)]):
            for stage in done:status("T4_INSTALLED_"+stage,"PASS")
        if proof.get("stage") in STAGES:status("T4_INSTALLED_LAST_STAGE",proof["stage"])
        if proof.get("failure") in FAILURES:status("T4_INSTALLED_FAILURE",proof["failure"])
        for key in ("model_proposals","cited_documents","unanswered"):
            n=proof.get(key)
            if type(n) is int and 0<=n<=100:status("T4_INSTALLED_"+key.upper(),n)
    good=(code==0 and isinstance(proof,dict) and proof.get("schema")=="IWXA_T4_INSTALLED_RESEARCH/1"
        and proof.get("status")=="PASS" and proof.get("stages")==list(STAGES)
        and proof.get("failure") is None and proof.get("model_proposals",0)>0
        and proof.get("semantic_acceptance")=="NOT_RUN"
        and "IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS" in data
        and "IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS" in data)
    status("INSTALLED_WINDOWS_RESEARCH_GUI","PASS" if good else "NOT_QUALIFIED")
    status("SEMANTIC_INDEPENDENT_ACCEPTANCE","NOT_RUN")
    if not good:
        for marker in ("SETUP_LOCAL_WITNESS_EXIT_FAILED","SETUP_LOCAL_WITNESS_TIMEOUT",
                       "SETUP_LOCAL_PRODUCT_IDENTITY_INVALID","SETUP_LOCAL_WITNESS_RECEIPT_MISSING"):
            if marker in data:status("T4_INSTALLED_REASON",marker)
    return good and all(q.results.values())
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-t4-installed-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("T4_INSTALLED_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_INSTALLED_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
