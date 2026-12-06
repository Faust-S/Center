"""One exact Agent/Atlas installed integration qualification.
Reuse original Setup Core, the original unified build-only admission, and the
private installed witness. Never publish private product files or logs.
"""
import base64,hashlib,json,os,re,shutil,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
from release_gate import verify_receipt_preflight,read_json

P=json.loads("{\"agent\":\"8056520fc8aacd7abd137d0ea68d7394153c0f41\",\"agentTree\":\"1f5acace1f5ba90f124122bdb6c6ddf23c423c79\",\"atlas\":\"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3\",\"atlasTree\":\"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1\",\"atlasArtifact\":15980292325,\"atlasRun\":47630843293,\"atlasArchiveSha256\":\"58f0561006f970f45c593c7ba5fdea7a99aa778ee8af4027252048b431d41b40\",\"atlasSetupSha256\":\"01b2ae99de207c7a05404518c9a58a417673a284fc4197edb89e4a0b976a431c\",\"knowledge\":\"7933f74cbe4c268f77c81826a6f21cc50b258f69\",\"knowledgeTree\":\"de29dfa8b857666ae4c19d83ed448f2f0b8d2cd1\",\"scope\":\"INSTALLED_ATLAS0131_AGENT0611_MAIN_INTEGRATED_STABLE_T3_041_WINDOWS_WHEEL_SUPPLY\",\"productionAccepted\":false,\"setup\":\"029c43c203cb2198e5ede8d482a3ffcdd9256c33\",\"setupTree\":\"b41aa615f660acf319efe764197b9fa9197a266d\",\"agentVersion\":\"0.6.11\",\"sourceRun\":47644402627,\"sourceRequest\":\"ecd81f94c42d1fe46982198f5a3e75ad7c809218\",\"kernelCandidateActivated\":false,\"nativeOwner\":\"98755b1214e6b0cf4ca775370c62805a505b60c7\",\"nativeOwnerTree\":\"d33299f7c7b84d1a208863402286921e38dfdccc\",\"kernelArtifact\":\"iwxa-kernel-k036-security-20261204-qualified.1\",\"kernelSha256\":\"3c7dbbb0fe4d2ee4ac24d4f90b9eccf3fd069ee2b8e708791bb92c94181f07cd\",\"kernelRuntimeSha256\":\"6faf7e4f8d2b0d986d3113e11a039ffa934d086735524bc59400e2ae387aac75\"}")
REQUEST=".github/ci-requests/agent-atlas013-installed.json"
PREFIX="refs/heads/ci/once/agent067-unified/"
STAGES=("INSTALL_OWNER","ATLAS_IMPORT","AGENT_COLD_LAUNCH","NATIVE_READ","NATIVE_COMPARE",
        "SEND_REVIEW","READ_PENDING","SAVE_PROPOSAL","SAVE_APPROVAL","APPLY_PLAN","ATTACH_TASK","COLD_RESTORE",
        "REAL_MODEL","ATLAS_GRAPH","GRAPH_TASK","TASK_REVIEW","GRAPH_TASK_RESTART",
        "ATLAS_MATERIAL_SAVE","ATLAS_MATERIAL_RESTART","ATLAS_MATERIAL_DRAFT","ATLAS_MATERIAL_LIVE_EDITOR","ATLAS_MATERIAL_DRAFT_TASK")
CHECKPOINTS=frozenset(["INSTALL_RECEIPT","FIXTURE_READ","CLEAN_HEAD","FIRST_LAUNCH","FIRST_STORE_ROUTE","FIRST_PORTFOLIO","FIRST_ARCHIVE_ENTRY","FIRST_PICKER","FIRST_PREVIEW","FIRST_DRAFT","FIRST_SAVE","FIRST_READBACK","FIRST_RESTART","PREPARED_READBACK","AGENT_LAUNCH","WORKSPACE_READ","FILES_CONNECT","FILES_READBACK","ATLAS_CATALOG","SCHEDULE_READ","COMPARE_READ","SEND","PENDING_OBSERVE","OPEN_REVIEW","RECALCULATE","PREPARE_PROPOSAL","PROPOSAL_OBSERVE","PROPOSAL_SAVE","APPROVAL_OPEN","APPROVAL_OBSERVE","APPROVAL_SAVE","APPLICATION_OPEN","APPLICATION_OBSERVE","APPLICATION_SAVE","TASK_DRAFT_READ","TASK_DRAFT_SAVE","TASK_ATTACH","TASK_READBACK","COLD_STOP","COLD_ATLAS","COLD_AGENT","COLD_OBSERVE","COMPLETE"]) | frozenset(["REAL_MODEL","ATLAS_GRAPH","GRAPH_TASK","TASK_REVIEW","GRAPH_TASK_RESTART","ATLAS_MATERIAL_SAVE","ATLAS_MATERIAL_RESTART","ATLAS_MATERIAL_DRAFT","ATLAS_MATERIAL_LIVE_EDITOR","ATLAS_MATERIAL_DRAFT_TASK"])
FAILURES=frozenset(["CORE_TOKEN","CORE_CONTRACT","CORE_DATA","CORE_QUERY","CORE_REVISION","CORE_ACK","INSTALLED_OWNER","INSTALL_RECEIPT","INSTALL_PYTHON","INSTALL_EXE","AGENT_ALREADY_STARTED","AGENT_EXITED","AGENT_NOT_READY","AGENT_STOP","CORE_CALL","FIXTURE","CLEAN_ATLAS_REQUIRED","EARLY_IMPORT","IMPORT_READBACK","PREPARED_ATLAS_INVALID","WORKSPACE_REQUIRED","NATIVE_RECEIPT","READ_CHANGED_STORE","COMPARE_READBACK","SEND_RECEIPT","FEEDBACK_STATE","PREVIEW_MUTATED","EARLY_DRAFT","PROPOSAL_LINK","PROPOSAL_ID","EARLY_APPROVAL","EARLY_APPLY","PLAN_READBACK","APPLICATION_PROOF","TASK_ATTACHMENT","COLD_OWNER","COLD_FEEDBACK","INCOMPLETE","HTTP_400","HTTP_401","HTTP_403","HTTP_404","HTTP_409","HTTP_422","HTTP_500","HTTP_503","HTTP_OTHER","TIMEOUT","ASSERTION","FILE_NOT_FOUND","KEY_MISSING","ATTRIBUTE_MISSING","FIXTURE_MEMBER_MISSING","INVALID_VALUE","OS_ERROR","OTHER"])
FAILURES=FAILURES | frozenset(["FILES_SCOPE","FILES_CONNECTION","FILES_READBACK","ATLAS_CATALOG","ATLAS_CATALOG_UNAVAILABLE","ATLAS_NATIVE_UNAVAILABLE","ATLAS_PERSONAL_FILES_CONNECTION_REQUIRED","ATLAS_ORIGINAL_CALCULATOR_UNAVAILABLE","ATLAS_NATIVE_INSTALLATION_UNAVAILABLE","ATLAS_PLANNING_ARGUMENTS_INVALID","ATLAS_PLANNING_SOURCE_CHANGED","ATLAS_PLANNING_WORKSPACE_CHANGED","ATLAS_PLANNING_NATIVE_PERSONAL_ONLY","ATLAS_PLANNING_NODE_REVISION_CHANGED","ATLAS_PLANNING_ORIGINAL_REVISION_CHANGED","ATLAS_PLANNING_ORIGINAL_FILE_UNAVAILABLE","ATLAS_PLANNING_ORIGINAL_ROOT_LINK","ATLAS_PLANNING_EXECUTION_UNAVAILABLE","ATLAS_PLANNING_CALCULATION_FAILED","ATLAS_PLANNING_OWNER_RESPONSE_CHANGED","ATLAS_PLANNING_ATTACHMENT_LIMIT","ATLAS_NATIVE_SETUP_REGISTRATION_INVALID","ATLAS_NATIVE_SETUP_PATH_INVALID","ATLAS_NATIVE_SETUP_PATH_LINK","ATLAS_NATIVE_SETUP_OWNER_UNQUALIFIED","ATLAS_NATIVE_HEAD_UNAVAILABLE","ATLAS_NATIVE_HEAD_INVALID","ATLAS_NATIVE_HEAD_DIGEST_CHANGED","ATLAS_NATIVE_HEAD_REVISION_CHANGED","ATLAS_NATIVE_INSTALLATION_CHANGED","ATLAS_NATIVE_READ_UNAVAILABLE","ATLAS_REVIEW_RECEIPT_CHANGED","ATLAS_REVIEW_SOURCE_CHANGED","ATLAS_REVIEW_WORKSPACE_CHANGED","ATLAS_REVIEW_FEEDBACK_CHANGED","PERSONAL_WORKFLOW_AREA_CHANGED","PERSONAL_WORKFLOW_COMPANY_AREA_FORBIDDEN"])
FAILURES=FAILURES | frozenset(["REAL_MODEL_BASELINE","REAL_MODEL_PIN","REAL_GRAPH_CATALOG","REAL_GRAPH_GOAL","REAL_GRAPH_PREVIEW","REAL_GRAPH_APPROVAL","REAL_GRAPH_SELECTION","REAL_GRAPH_CALCULATION","REAL_GRAPH_READBACK","REAL_TASK_ATTACHMENT","REAL_TASK_SUBMIT","REAL_TASK_MODEL","REAL_TASK_RESULT","REAL_TASK_REVIEW","REAL_TASK_COLD_READBACK"])
FAILURES=FAILURES | frozenset(["AGENT_BOOTSTRAP_PORT_OCCUPIED","AGENT_BOOTSTRAP_CORE_TIMEOUT","AGENT_BOOTSTRAP_CORE_EXITED","AGENT_BOOTSTRAP_CORE_DEPENDENCY","AGENT_BOOTSTRAP_CORE_DATA_ACCESS","AGENT_BOOTSTRAP_CORE_POWERSHELL","AGENT_BOOTSTRAP_LOCAL_STATE_UNAVAILABLE","AGENT_BOOTSTRAP_INSTANCE_UNVERIFIED","AGENT_BOOTSTRAP_INSTALL_SETTINGS","AGENT_BOOTSTRAP_UNKNOWN","AGENT_NATIVE_STARTUP_DIALOG","AGENT_WINDOW_MISSING_CORE_READY","AGENT_WINDOW_MISSING_CORE_UNREADY","AGENT_WINDOW_CORE_UNREADY","AGENT_STATUS_QUERY_FAILED","AGENT_WINDOW_READY_NOT_OBSERVED","AGENT_STARTUP_PROBE_FAILED"])
FAILURES=FAILURES | frozenset(["MATERIAL_GUI_ATLAS_MATERIAL_OPEN","MATERIAL_GUI_ATLAS_MATERIAL_SELECT_GRAPH","MATERIAL_GUI_ATLAS_MATERIAL_SELECT_STEP","MATERIAL_GUI_ATLAS_MATERIAL_PREVIEW","MATERIAL_GUI_ATLAS_MATERIAL_CONTENT","MATERIAL_GUI_ATLAS_MATERIAL_SAVE","MATERIAL_GUI_ATLAS_MATERIAL_RECOVER","MATERIAL_GUI_LOCAL_MODE","MATERIAL_GUI_WORKSPACE_NAVIGATION","MATERIAL_GUI_OPEN_ORIGINAL_HOST","MATERIAL_GUI_ORIGINAL_CATALOG","MATERIAL_GUI_CATALOG_READBACK","MATERIAL_GUI_OTHER","MATERIAL_WORKSPACE_SCOPE","MATERIAL_GUI_PROOF","MATERIAL_MODEL_MODE","MATERIAL_SOURCE_CHANGED"])
FAILURES=FAILURES | frozenset(("MATERIAL_GUI_ATLAS_MATERIAL_GRAPH_MODE","MATERIAL_GUI_ATLAS_MATERIAL_GRAPH_CATALOG","MATERIAL_COLD_GRAPH_CHANGED","MATERIAL_GUI_ATLAS_MATERIAL_DRAFT","MATERIAL_DRAFT_CHANGED","MATERIAL_DRAFT_COLD_READBACK","MATERIAL_DRAFT_TASK_RESULT","MATERIAL_DRAFT_TASK_REVIEW","MATERIAL_GUI_ATLAS_MATERIAL_SAVED_CATALOG","MATERIAL_GUI_ATLAS_MATERIAL_SAVED_SELECT","MATERIAL_GUI_ATLAS_MATERIAL_SAVED_OPEN","MATERIAL_EDITOR_PROOF","MATERIAL_EDITOR_DRAFT_CHANGED","MATERIAL_EDITOR_TASK_SOURCE_CHANGED","MATERIAL_EDITOR_PROCESS_CHANGED","MATERIAL_GUI_ATLAS_EDITOR_OPEN","MATERIAL_GUI_ATLAS_EDITOR_READBACK","MATERIAL_GUI_ATLAS_EDITOR_EDIT","MATERIAL_GUI_ATLAS_EDITOR_SEND"))
FAILURES=FAILURES | frozenset(
    "MATERIAL_GUI_"+stage+"_"+reason
    for stage in ("ATLAS_MATERIAL_GRAPH_MODE","ATLAS_MATERIAL_GRAPH_CATALOG",
                  "ATLAS_MATERIAL_SELECT_GRAPH","ATLAS_MATERIAL_SELECT_STEP","ATLAS_MATERIAL_SAVED_SELECT")
    for reason in ("BUTTON_UNAVAILABLE","BUTTON_NOT_CLICKABLE","COMBO_UNAVAILABLE",
                   "FOCUS_UNCONFIRMED","SELECTION_UNCONFIRMED"))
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
def checkout_native_personal_owner(q,token):
    # The same read-only temporary credential and exact checkout protocol
    # already used by the original protected-history qualification.
    # Authentication is confined to a single Git fetch process.
    require(bool(token),"PRIVATE_NATIVE_OWNER")
    root=q.root/"native-personal-owner";root.mkdir()
    for args in (["git","init","-q"],["git","config","core.autocrlf","false"],
                 ["git","config","core.longpaths","true"]):
        require(q.run("NATIVE_OWNER_INIT",args,cwd=root,report=False)[0]==0,"PRIVATE_NATIVE_OWNER")
    auth={**q.env,"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0":"AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode()}
    try:
        require(q.run("NATIVE_OWNER_FETCH",["git","fetch","--no-tags","--depth","1",
            "https://github.com/Faust-S/T3.git",P["nativeOwner"]],cwd=root,env=auth,timeout=480,report=False)[0]==0,"PRIVATE_NATIVE_OWNER")
    finally:auth.clear()
    require(q.run("NATIVE_OWNER_CHECKOUT",["git","checkout","--detach","-q",P["nativeOwner"]],cwd=root,timeout=180,report=False)[0]==0,"PRIVATE_NATIVE_OWNER")
    for revision,expected in (("HEAD",P["nativeOwner"]),("HEAD^{tree}",P["nativeOwnerTree"])):
        code,data=q.run("NATIVE_OWNER_PIN",["git","rev-parse",revision],cwd=root,report=False)
        require(code==0 and data.strip()==expected,"PRIVATE_NATIVE_OWNER")
    status("ORIGINAL_NATIVE_PERSONAL_OWNER","PASS")
    return root

def require_source_qualification(token):
    # Public GitHub Actions metadata only, before any private checkout.
    require(bool(token),"SOURCE_QUALIFICATION")
    env={**os.environ,"GH_TOKEN":token}
    # A queued exact source run may finish while Windows starts. Wait only
    # for this fixed run; no private checkout/build until its success.
    deadline=time.monotonic()+2700
    while True:
        proc=subprocess.run(["gh","api","repos/Faust-S/Center/actions/runs/"+str(P["sourceRun"])],
            env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
        source=json.loads(proc.stdout)
        require(source.get("id")==P["sourceRun"] and source.get("head_sha")==P["sourceRequest"]
            and source.get("path")==".github/workflows/agent-atlas013-source.yml","SOURCE_QUALIFICATION")
        if source.get("status")=="completed":
            require(source.get("conclusion")=="success","SOURCE_QUALIFICATION")
            break
        require(source.get("status") in ("queued","pending","in_progress","requested","waiting")
            and time.monotonic()<deadline,"SOURCE_QUALIFICATION")
        time.sleep(10)
    status("EXACT_SOURCE_QUALIFICATION","PASS")

# Fixed diagnostic labels and known error classes only. No paths, private
# log text, command arguments, or product artifacts leave this runner.
_BUILD_LOGS = (
    ("WRAPPER", "private-build-result.json"),
    ("PREFLIGHT", "modeling-receipt-preflight.status"),
    ("T3_DEPS", "original-t3-dependencies.log"),
    ("T3_HOST", "original-t3-compiled-host.log"),
    ("T3_DIST", "original-agent-one-dist-build.json"),
    ("STUB", "native-setup-build.json"),
    ("PYTHON", "test-python-bootstrap.log"),
    ("SOURCE", "native-desktop-source-stage.json"),
    ("ICON", "native-desktop-icon.json"),
    ("MODEL_STAGE", "native-modeling-stage.json"),
    ("U04_PREPARE", "u04-source-preparation.json"),
    ("U04_STAGE", "u04-stage.json"),
    ("ACTIVITY_PREPARE", "activity-source-preparation.json"),
    ("DESKTOP_DEPS", "native-desktop-dependencies.log"),
    ("DESKTOP_DEPS_ERR", "native-desktop-dependencies.log.stderr"),
    ("MODEL_DEPS", "native-modeling-dependencies.log"),
    ("MODEL_DEPS_ERR", "native-modeling-dependencies.log.stderr"),
    ("MODEL_VERIFY", "native-modeling-stage-verified.json"),
    ("CORPORATE_TEST", "native-desktop-corporate-work-flow.log"),
    ("CORPORATE_TEST_ERR", "native-desktop-corporate-work-flow.log.stderr"),
    ("TAURI", "native-desktop-build.log"),
    ("TAURI_ERR", "native-desktop-build.log.stderr"),
    ("RUST_TEST", "native-rust-test-compile.log"),
    ("RUST_TEST_ERR", "native-rust-test-compile.log.stderr"),
    ("PACKAGE", "package-build-only.json"),
    ("PACKAGE_A", "package/package-a.log"),
    ("SETUP_BUNDLE", "setup-build.json"),
)
_BUILD_CODES = (
    "TypeNotFound",
    "ParserError",
    "UnexpectedToken",
    "PropertyNotFoundStrict",
    "CommandNotFoundException",
    "original_t3_g4_pinned_one_core_source_required",
    "native_candidate_stub_compile_failed",
    "native_candidate_test_python_failed",
    "native_candidate_desktop_source_stage_failed",
    "native_candidate_rc_icon_conversion_failed",
    "native_candidate_modeling_stage_failed",
    "native_candidate_u04_sources_failed",
    "native_candidate_u04_stage_failed",
    "native_candidate_activity_sources_failed",
    "native_candidate_frontend_dependencies_failed",
    "native_candidate_modeling_dependencies_failed",
    "native_candidate_modeling_inputs_changed",
    "native_candidate_corporate_work_flow_contract_failed",
    "native_candidate_tauri_build_failed",
    "native_candidate_rust_test_compile_failed",
    "native_candidate_tauri_artifacts_missing",
    "native_candidate_package_build_failed",
    "native_candidate_package_outputs_missing",
    "native_candidate_package_identity_mismatch",
    "native_candidate_atlas_original_not_bundled",
    "native_candidate_browser_mcp_not_bundled",
    "native_candidate_setup_build_failed",
    "native_browser_mcp_pins_failed",
    "Stable core package A build failed",
    "original_stable_041_personal_owner_required",
    "agent06_original_t3_original_employee_owner_pin_changed",
    "agent06_original_t3_original_employee_owner_imports_incomplete",
    "agent06_original_t3_stable_041_kernel_changed",
    "agent06_original_t3_original_agent_d6_unduly_broad_t2_passport",
    "agent06_original_t3_original_agent_atlas_material_declaration_invalid",
    "agent06_original_t3_public_original_core_payload_too_large",
    "agent06_original_t3_public_original_t3_release_or_workflow_paths_changed",
    "agent06_original_t3_public_original_core_source_modified",
    "agent06_original_t3_original_qualified_t2_witness_missing_or_changed",
    "release_worktree_not_clean",
    "release_payload_not_tracked",
    "desktop_native_modeling_build_required",
    "atlas_planning_original_revision_changed",
    "atlas_planning_original_file_unavailable",
    "browser_archive_digest_mismatch",
    "windows_runtime_wheel_requirements_mismatch",
    "windows_runtime_wheel_byte_limit_invalid",
    "windows_runtime_wheel_identity_invalid",
    "windows_runtime_wheel_url_identity_invalid",
    "windows_runtime_wheel_fetch_failed",
    "windows_release_pinned_file_oversize",
    "windows_python_release_digest_mismatch",
    "phase1_package_runtime_wheel_cache_oversize",
    "phase1_package_runtime_wheel_byte_limit_invalid",
    "Managed release Python bootstrap failed",
    "Managed runtime dependency provisioning failed",
    "Managed CPython capsule build failed",
)
def nested_build_diagnostics(q, out, outer):
    def report(label, value):
        for code in _BUILD_CODES:
            if code in value:
                status("AGENT_BUILD_" + label + "_REASON", code)
        q.diagnostics("AGENT_BUILD_" + label, value)
    report("OUTER", outer)
    root = out / "logs"
    for label, relative in _BUILD_LOGS:
        path = root / relative
        try:
            if not path.is_file() or path.is_symlink():
                continue
            # Bounded reads. PS5.1 redirection emits UTF-16 with BOM.
            with path.open("rb") as stream:
                raw = stream.read(4 * 1024 * 1024)
                if stream.read(1):
                    stream.seek(-4 * 1024 * 1024, 2)
                    raw += stream.read(4 * 1024 * 1024)
            encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            report(label, raw.decode(encoding, errors="replace"))
            status("AGENT_BUILD_LOG_" + label, "PRESENT")
        except (OSError, UnicodeError, ValueError):
            status("AGENT_BUILD_LOG_" + label, "UNREADABLE")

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

def get_atlas_setup(q,token):
    # The repository-scoped Actions token is used only against GitHub's
    # official public artifact API. It never enters a build or private process.
    require(bool(token),"ARTIFACT_ACCESS")
    env={**q.env,"GH_TOKEN":token}
    url="repos/Faust-S/Atlas/actions/artifacts/"+str(P["atlasArtifact"])
    meta=subprocess.run(["gh","api",url],env=env,cwd=q.root,
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    a=json.loads(meta.stdout)
    require(a["id"]==P["atlasArtifact"] and a["name"]=="Atlas-0.13.1-qualified-development-6fa3389e1f3cac3fe23eaac851c25a0367aed7e3"
        and a["expired"] is False and a["workflow_run"]["id"]==P["atlasRun"]
        and a["digest"]=="sha256:"+P["atlasArchiveSha256"],"ARTIFACT_IDENTITY")
    archive=q.root/"atlas-accepted.zip"
    with archive.open("wb") as out:
        run=subprocess.run(["gh","api",url+"/zip"],env=env,cwd=q.root,stdout=out,
            stderr=subprocess.DEVNULL,timeout=180)
    require(run.returncode==0 and sha(archive)==P["atlasArchiveSha256"],"ARTIFACT_DOWNLOAD")
    exe=q.root/"IWXA-Atlas-0.13.1-Setup.exe"
    with zipfile.ZipFile(archive) as z:
        name=exe.name
        require(sorted(z.namelist())==sorted([name,name+".sha256"]),"ARTIFACT_MEMBERS")
        require(z.read(name+".sha256").decode("ascii").strip()==P["atlasSetupSha256"]+" *"+name,"ARTIFACT_CHECKSUM")
        exe.write_bytes(z.read(name))
    require(sha(exe)==P["atlasSetupSha256"],"ARTIFACT_CHECKSUM")
    return exe
def native(q,setup,mode,label):
    output=q.root/(label+".json")
    require(not output.exists(),"SETUP_OUTPUT_EXISTS")
    code,_=q.run(label,[setup,mode,output],cwd=q.root,timeout=180,report=False)
    require(code==0 and output.is_file(),"SETUP_NATIVE")
    return read_json(output)
def run(q,token,artifact_token):
    status("EXACT_ADMISSION","PASS")
    require(q.checkout(token,P["agent"],P["agentTree"]),"PRIVATE_SOURCE")
    atlas=public_checkout(q,"Atlas",P["atlas"],P["atlasTree"],"atlas")
    core=public_checkout(q,"knowledge",P["knowledge"],P["knowledgeTree"],"knowledge")/"packages/t3-core"
    owner=public_checkout(q,"Center",P["setup"],P["setupTree"],"setup-owner")
    native_owner=checkout_native_personal_owner(q,token)
    status("ORIGINAL_SETUP_SOURCE","PASS")
    lock=read_json(q.src/"config/public-module-sources.json")
    t3=[x for x in lock["modules"] if x["id"]=="t3"]
    require(len(t3)==1 and t3[0]["revision"]==P["knowledge"]
        and t3[0]["platformRelease"]["version"]=="0.4.1"
        and t3[0]["platformRelease"]["kernelArtifact"]==P["kernelArtifact"]
        and t3[0]["platformRelease"]["kernelArchiveSha256"]==P["kernelSha256"]
        and sha(core/"qualified-runtime"/(P["kernelArtifact"]+".zip"))==P["kernelSha256"],"ORIGINAL_T3_PIN")
    status("ORIGINAL_STABLE_T3_041_KERNEL","PASS")
    # Fail before any costly native build if the actual original owner
    # cannot be staged. This calls the real product packager, not a mock.
    stage_probe="from pathlib import Path;import sys;from tools.t3_one_core_payload import prepared_original_native_employee_owner_payload as stage;rows=stage(Path(sys.argv[1]),stable_personal_workspace=True);print('ORIGINAL_OWNER_STAGE_ROWS='+str(len(rows)))"
    require(q.run("ACTUAL_ORIGINAL_OWNER_PACKAGE_PREFLIGHT",[sys.executable,"-B","-c",stage_probe,native_owner],timeout=120)[0]==0,"OWNER_PACKAGE_PREFLIGHT")
    node=shutil.which("node.exe",path=q.env.get("PATH"))
    require(bool(node),"OWNER_SOURCE_TESTS")
    require(q.run("ORIGINAL_PERSONAL_MANAGEMENT_REGRESSION",[node,"--test",
        "tests/t3-native-personal-workflow-mount.test.mjs","tests/management-analysis-admission.test.mjs",
        "tests/management-decision-receipt.test.mjs","tests/management-result-inbox.test.mjs"],cwd=native_owner,timeout=300)[0]==0,"OWNER_SOURCE_TESTS")
    setup=get_atlas_setup(q,artifact_token)
    status("QUALIFIED_ATLAS_ARTIFACT","PASS")
    py=q.venv("atlasnativeqa",["requirements-ci.txt","qualification/modeling-preparation/requirements.txt"])
    require(py is not None,"QA_DEPENDENCIES")
    require(q.pytest("CHANGED_OWNER_PACKAGING_REGRESSION",py,["tests/test_agent06_t3_setup_payload.py"],timeout=300),"OWNER_PACKAGE_PREFLIGHT")
    require(q.run("NATIVE_QA_DEPENDENCIES",[py,"-m","pip","install","--disable-pip-version-check","--no-cache-dir",
        "pywinauto==0.6.9","pillow==12.3.0","ortools==9.14.6206"],timeout=600)[0]==0,"QA_DEPENDENCIES")
    require(q.run("PAIR_WITNESS_SYNTAX",[py,"-m","py_compile","qualification/atlas013/installed_pair.py","qualification/atlas013/real_model_chain.py"],timeout=60)[0]==0,"WITNESS_SYNTAX")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    parser="$tokens=$null;$errors=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('"+str(q.src/"tools/qualify_setup_core_native_gui.ps1").replace("'","''")+"',[ref]$tokens,[ref]$errors);if($errors.Count){exit 1}"
    require(q.run("MATERIAL_GUI_WITNESS_SYNTAX",[ps,"-NoProfile","-NonInteractive","-Command",parser],timeout=60)[0]==0,"WITNESS_SYNTAX")
    parser="$tokens=$null;$errors=$null;[void][System.Management.Automation.Language.Parser]::ParseFile(\'"+str(q.src/"tools/build_setup_core_windows_candidate.ps1").replace("\'","\'\'")+"\',[ref]$tokens,[ref]$errors);if($errors.Count){exit 1}"
    require(q.run("ORIGINAL_SETUP_WRAPPER_SYNTAX",[ps,"-NoProfile","-NonInteractive","-Command",parser],timeout=60)[0]==0,"WITNESS_SYNTAX")
    out=q.root/"setup-output"
    env=dict(q.env)
    env["PATH"]=str(Path(py).parent)+os.pathsep+env.get("PATH","")
    env["IWXA_AGENT065_MODELING_PYTHON"]=str(py)
    env["IWXA_AGENT06_QUALIFICATION_SCOPE"]="PERSONAL_RELEASE"
    # This is the original unified-owner-preview build-only profile.
    # The real push ref already matches its admission; do not override it.
    env["QUALIFICATION_GROUP"]="unified-owner-preview"
    env.pop("CARGO_TARGET_DIR",None)
    env.pop("PSModulePath",None)
    # Preflight all public fixtures before spending time building private Agent.
    # The original archive writer imports fflate from Atlas desktop/node_modules.
    npm=shutil.which("npm.cmd",path=q.env.get("PATH"))
    node=shutil.which("node.exe",path=q.env.get("PATH"))
    require(bool(npm and node),"ATLAS_FIXTURE_TOOLS")
    require(q.run("ATLAS_FIXTURE_DEPENDENCIES",[npm,"ci","--ignore-scripts","--no-audit","--no-fund"],
        cwd=atlas/"desktop",timeout=600)[0]==0,"ATLAS_FIXTURE_DEPENDENCIES")
    for key,script,name,extra in (
        ("ATLAS06_VISUAL_IWXA","atlas06-visual-portfolio.mjs","visual.iwxa",[]),
        ("ATLAS12_RESOURCE_ALTERNATIVES_IWXA","atlas12-resource-alternatives.mjs","resources.iwxa",[]),
        ("ATLAS12_PLAN_ALTERNATIVES_IWXA","atlas12-plan-alternatives.mjs","plans.iwxa",[]),
        ("ATLAS12_CONFLICT_RESOLUTION_IWXA","atlas12-resource-conflict-resolution.mjs","conflict.iwxa",[]),
        ("ATLAS12_CONFLICT_FOUR_IWXA","atlas12-resource-conflict-resolution.mjs","four.iwxa",["--four"])):
        target=q.root/name
        code,data=q.run("FIXTURE_"+key,[node,atlas/"tests/fixtures"/script,target,*extra],cwd=atlas,timeout=180)
        good=code==0 and target.is_file()
        status("ATLAS_FIXTURE_"+key,"PASS" if good else "FAIL")
        require(good,"ATLAS_FIXTURE")
        env[key]=str(target)
    pre=native(q,setup,"--preflight-file","ATLAS_PREFLIGHT")
    require(pre["status"]=="READY_FOR_FIRST_INSTALL","ATLAS_CLEAN_REQUIRED")
    installed=False
    try:
        receipt=native(q,setup,"--install-file","ATLAS_INSTALL")
        require(receipt["status"]=="INSTALLED_NOT_LAUNCHED" and receipt["product"]=="iwxa.atlas","ATLAS_INSTALL")
        installed=True
        verified=native(q,setup,"--verify-installed-file","ATLAS_VERIFY")
        require(verified["status"]=="OWNED_FILES_VERIFIED" and verified["product"]=="iwxa.atlas","ATLAS_INSTALL")
        loc=native(q,setup,"--locations-file","ATLAS_LOCATIONS")
        require(loc["status"]=="LOCATIONS_VERIFIED","ATLAS_LOCATIONS")
        require(Path(loc["dataRoot"]).resolve()==(Path(os.environ["LOCALAPPDATA"])/"ru.iwxa.atlas").resolve(),"ATLAS_DATA_SCOPE")
        app=Path(loc["programRoot"])/"iwxa-atlas-desktop.exe"
        require(app.is_file(),"ATLAS_EXE")
        env.update(ATLAS_INSTALLED_EXE=str(app),IWXA_PAIR_ATLAS_ROOT=str(atlas),IWXA_PAIR_QA_PYTHON=str(py))
        status("ATLAS_ACTUAL_INSTALL","PASS")
        # Exercise first-start navigation and the exact fixture before Agent
        # compilation. Retain the same real installed Atlas and native head.
        proof=q.root/"atlas-first-import.json"
        code,_=q.run("ATLAS_FIRST_IMPORT",[py,"-B",q.src/"qualification/atlas013/installed_pair.py",
            "--prepare-atlas",proof],cwd=atlas,env=env,report=False,timeout=600)
        observed=None
        try:observed=read_json(proof)
        except (OSError,ValueError):pass
        if isinstance(observed,dict):
            if observed.get("checkpoint") in CHECKPOINTS:status("ATLAS_FIRST_CHECKPOINT",observed["checkpoint"])
            if observed.get("failure") in FAILURES:status("ATLAS_FIRST_FAILURE",observed["failure"])
        prepared=(code==0 and isinstance(observed,dict) and observed.get("status")=="PASS"
            and observed.get("checkpoint")=="FIRST_RESTART" and observed.get("failure") is None
            and observed.get("atlas_revision")==P["atlas"] and isinstance(observed.get("head"),dict)
            and observed.get("fixture_sha256")==sha(Path(env["ATLAS12_CONFLICT_RESOLUTION_IWXA"])))
        status("ATLAS_FIRST_IMPORT_COLD_READBACK","PASS" if prepared else "FAIL")
        if not prepared:return False
        env["IWXA_PAIR_ATLAS_PROOF"]=str(proof)
        cmd=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
             "-File",q.src/"tools/build_setup_core_windows_candidate.ps1","-CenterRoot",owner,
             "-CenterCommit",P["setup"],"-ReleaseCacheRoot",q.root/"release-cache","-OutputRoot",out,
             "-PublicT3CoreRoot",core,"-OriginalT3OwnerRoot",native_owner,"-PublicAtlasRoot",atlas,"-RequireOriginalT3","-QualificationBuildOnly"]
        code,data=q.run("AGENT_ORIGINAL_SETUP_BUILD",cmd,env=env,report=False,timeout=9000)
        built=code==0 and "AGENT067_UNIFIED_CANDIDATE_BUILT_UNQUALIFIED" in data and verify_receipt_preflight(out) and verify_exact_setup_build(out)
        status("AGENT_ORIGINAL_SETUP_BUILD","PASS" if built else "FAIL")
        if not built:
            status("AGENT_ORIGINAL_SETUP_EXIT",str(code))
            q.diagnostics("AGENT_ORIGINAL_SETUP_BUILD",data)
            nested_build_diagnostics(q,out,data)
            for marker in ("private_setup_upgrade_build_scope_denied","original_t3_g4_pinned_one_core_source_required","original_t3_qualified_product_one_dist_build_failed",
                "private_setup_native_product_package_build_failed","private_setup_core_package_build_failed","atlas_planning_pinned_node_required"):
                if marker in data:status("AGENT_BUILD_REASON",marker)
            return False
        manifest=read_json(out/"build/package/bootstrap/package-manifest.json")
        inventory={row["path"]:row["sha256"] for row in manifest["files"]}
        require(manifest.get("atlas_planning_original_included") is True
            and manifest.get("t3_original_one_dist_included") is True
            and manifest.get("t3_original_signer_included") is True
            and inventory.get("t3-one-dist/_iwxa/runtime/0.3.6/runtime.js")==P["kernelRuntimeSha256"]
            and all(key in inventory for key in (
                "t3-original-owner/interop/native-employee-d3.mjs",
                "t3-original-owner/access-control/original-personal-workspace-owner.mjs",
                "t3-original-owner/interop/management-analysis-admission.mjs",
                "t3-one-core/src/t3/atlas-calculation-material-contract.mjs"))
            and not any(key in manifest for key in ("t3_original_kernel_candidate_artifact",
                "t3_original_protected_history_write_activated")),"ORIGINAL_PAYLOAD")
        status("ORIGINAL_ATLAS_T3_PAYLOAD","PASS")
        fixture=q.root/"installed-pair"
        env["IWXA_ATLAS_PAIR_REAL_MODEL"]="1"
        agent_setup=out/"IWXA-Private-SetupCore-Candidate.exe"
        args=[ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
            "-File",owner/"installer/windows/qualify-local-bundle.ps1","-Setup",agent_setup,
            "-ProductId","iwxa.personal-agent","-SandboxRoot",fixture,"-SourceCommit",P["agent"],
            "-WitnessScript",q.src/"qualification/atlas013/witness.ps1","-WitnessTimeoutSeconds","3600"]
        code,data=q.run("INSTALLED_PAIR",args,env=env,report=False,timeout=4200)
        witness=None
        try:witness=read_json(fixture/"installed-witness.json")
        except (OSError,ValueError):pass
        if isinstance(witness,dict):
            done=witness.get("stages")
            if isinstance(done,list) and done==list(STAGES[:len(done)]):
                for stage in done:status("PAIR_"+stage,"PASS")
            if witness.get("stage") in STAGES:status("PAIR_LAST_STAGE",witness["stage"])
            if witness.get("checkpoint") in CHECKPOINTS:status("PAIR_CHECKPOINT",witness["checkpoint"])
            if witness.get("failure") in FAILURES:status("PAIR_FAILURE_CODE",witness["failure"])
        good=(code==0 and isinstance(witness,dict) and witness.get("status")=="PASS"
            and witness.get("stages")==list(STAGES) and witness.get("atlas_revision")==P["atlas"]
            and witness.get("checkpoint")=="COMPLETE" and witness.get("failure") is None
            and witness.get("agent_gui_workflow")=="NOT_RUN" and witness.get("local_model_graph_w05")=="NOT_RUN"
            and witness.get("real_model_graph_task")=="PASS"
            and witness.get("atlas_material_workspace")=="PASS"
            and "IWXA_SETUP_LOCAL_RUNTIME_WITNESS_PASS" in data
            and "IWXA_SETUP_LOCAL_NATIVE_INSTALL_AND_PRESERVE_PASS" in data)
        status("INSTALLED_PAIR_REAL_MODEL_GRAPH_TASK","PASS" if isinstance(witness,dict) and witness.get("real_model_graph_task")=="PASS" else "FAIL")
        status("INSTALLED_ORIGINAL_ATLAS_MATERIAL_WORKSPACE","PASS" if good else "FAIL")
        status("INSTALLED_ATLAS_MATERIAL_CONTENT","PASS" if good else "FAIL")
        if not good:
            for marker in ("SETUP_LOCAL_WITNESS_EXIT_FAILED","SETUP_LOCAL_WITNESS_TIMEOUT","SETUP_LOCAL_PRODUCT_IDENTITY_INVALID","SETUP_LOCAL_WITNESS_RECEIPT_MISSING"):
                if marker in data:status("PAIR_REASON",marker)
        return good
    finally:
        if installed:
            removed=native(q,setup,"--uninstall-file","ATLAS_UNINSTALL")
            require(removed["status"]=="UNINSTALLED_USER_DATA_PRESERVED","ATLAS_CLEANUP")
            status("ATLAS_NATIVE_UNINSTALL","PASS")

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    artifact_token=os.environ.pop("GH_TOKEN","")
    root=None;good=False
    try:
        admit()
        require_source_qualification(artifact_token)
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-atlas013-pair-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token,artifact_token)
    except Exception as error:
        codes={"ADMISSION","SOURCE_QUALIFICATION","SOURCE_DELTA","OWNER_PACKAGE_PREFLIGHT","OWNER_SOURCE_TESTS","PRIVATE_SOURCE","PRIVATE_NATIVE_OWNER","PUBLIC_SOURCE","SETUP_SOURCE","ORIGINAL_T3_PIN","ARTIFACT_ACCESS","ARTIFACT_IDENTITY","ARTIFACT_DOWNLOAD","ARTIFACT_MEMBERS","ARTIFACT_CHECKSUM","QA_DEPENDENCIES","WITNESS_SYNTAX","ORIGINAL_PAYLOAD","ATLAS_FIXTURE","ATLAS_FIXTURE_TOOLS","ATLAS_FIXTURE_DEPENDENCIES","ATLAS_CLEAN_REQUIRED","ATLAS_INSTALL","ATLAS_LOCATIONS","ATLAS_DATA_SCOPE","ATLAS_EXE","SETUP_NATIVE","SETUP_OUTPUT_EXISTS","ATLAS_CLEANUP"}
        if isinstance(error,ValueError) and str(error) in codes:status("PAIR_FAILURE",str(error))
        elif type(error).__name__ in ("CalledProcessError","TimeoutExpired","FileNotFoundError","KeyError","JSONDecodeError","OSError","ValueError","BadZipFile"):status("PAIR_ERROR_CLASS",type(error).__name__)
        status("PAIR_INTERNAL","FAIL")
    finally:
        token="";artifact_token=""
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("AGENT_GUI_GRAPH_W05","NOT_RUN")
    status("PROTECTED_HISTORY_CANDIDATE_ACTIVATED","false")
    status("PRODUCT_ACCEPTED","false")
    status("EXACT_INSTALLED_PAIR","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":raise SystemExit(main())
