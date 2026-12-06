"""Exact private Agent/public Atlas source qualification. No private artifacts."""
import json,os,re,subprocess,sys,tempfile,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P=json.loads("{\"agent\":\"8056520fc8aacd7abd137d0ea68d7394153c0f41\",\"agentTree\":\"1f5acace1f5ba90f124122bdb6c6ddf23c423c79\",\"atlas\":\"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3\",\"atlasTree\":\"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1\",\"scope\":\"SOURCE_ATLAS0131_AGENT0611_MAIN_INTEGRATED_STABLE_T3_041_FLINT_WINDOWS_WHEEL_SUPPLY\",\"installed_accepted\":false,\"knowledge\":\"7933f74cbe4c268f77c81826a6f21cc50b258f69\",\"knowledgeTree\":\"de29dfa8b857666ae4c19d83ed448f2f0b8d2cd1\"}")
REQUEST=".github/ci-requests/agent-atlas013-source.json"
PREFIX="refs/heads/ci/once/agent-atlas013-source/"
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
def checkout_public(q,name,repo,pin,tree):
    folder=q.root/name;folder.mkdir()
    for args in (["git","init","-q"],["git","config","core.autocrlf","false"],
                 ["git","fetch","--no-tags","--depth","1","https://github.com/Faust-S/"+repo+".git",pin],
                 ["git","checkout","--detach","-q",pin]):
        if q.run(name.upper()+"_FETCH",args,cwd=folder,timeout=300,report=False)[0]:return None
    for revision,expected in (("HEAD",pin),("HEAD^{tree}",tree)):
        code,out=q.run(name.upper()+"_ID",["git","rev-parse",revision],cwd=folder,report=False)
        if code or out.strip()!=expected:return None
    return folder
def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    atlas=checkout_public(q,"atlas","Atlas",P["atlas"],P["atlasTree"])
    status("ATLAS_EXACT_SOURCE","PASS" if atlas else "FAIL")
    if atlas is None:return False
    knowledge=checkout_public(q,"knowledge","knowledge",P["knowledge"],P["knowledgeTree"])
    status("ORIGINAL_W05_EXACT_SOURCE","PASS" if knowledge else "FAIL")
    if knowledge is None:return False
    q.env["IWXA_ATLAS_TEST_ROOT"]=str(atlas)
    q.run("AGENT0611_EXACT_VERSION", [sys.executable,"-c", "import json; assert json.load(open('desktop/package.json',encoding='utf-8'))['version']=='0.6.11'"],timeout=60)
    q.run("ORIGINAL_ATLAS_MATERIAL_SCHEMA",[sys.executable,"-c","import json,subprocess,sys\nfrom tools.t3_one_core_payload import _atlas_material_declaration_valid\njs=\"import {pathToFileURL} from 'node:url';const m=await import(pathToFileURL(process.argv[1]).href);process.stdout.write(JSON.stringify(m.ATLAS_CALCULATION_MATERIAL_DECLARATION));\"\nvalue=json.loads(subprocess.check_output(['node','--input-type=module','-e',js,sys.argv[1]],text=True))\nassert _atlas_material_declaration_valid(value)\n",knowledge/"packages/t3-core/src/t3/atlas-calculation-material-contract.mjs"],timeout=60)
    q.run("PYTHON_COMPILE",[sys.executable,"-m","compileall","-q","runtime","cells","adapters","surfaces"],timeout=180)
    q.run("INSTALLED_PAIR_WITNESS_SYNTAX",[sys.executable,"-m","py_compile","qualification/atlas013/installed_pair.py","qualification/atlas013/real_model_chain.py"],timeout=60)
    q.run("PERSONAL_NATIVE_WORKFLOW_PORT_SYNTAX",["node","--check","runtime/t3_original_personal_workflow_port.mjs"],timeout=60)
    q.run("NATIVE_PERSONAL_MATERIAL_WORKER_SYNTAX",["node","--check","runtime/t3_original_employee_worker.mjs"],timeout=60)
    python=q.venv("atlasqa",["requirements-ci.txt"])
    if python is None:q.block("ATLAS_REGRESSION","ATLAS_MATERIAL_VIEW_REAL_INPUTS","T3_ATLAS_REAL_RESPONSES")
    else:
        tests=[p for p in q.files if re.fullmatch(r"tests/test_atlas_.*\.py",p)]
        good=q.pytest("ATLAS_REGRESSION",python,tests,timeout=600)
        report=q.logs/"ATLAS_REGRESSION.xml"
        try:skips=sum(t.find("skipped") is not None for t in ET.parse(report).iter("testcase"))
        except (OSError,ValueError,ET.ParseError):skips=-1
        q.results["ATLAS_REQUIRED_TESTS"]=good and skips==0
        status("ATLAS_REQUIRED_TESTS","PASS" if q.results["ATLAS_REQUIRED_TESTS"] else "FAIL")
        q.pytest("ORIGINAL_T3_SETUP_PAYLOAD",python,["tests/test_agent06_t3_setup_payload.py"],timeout=600)
        view_fixture=q.root/"atlas-material-view-calculations.json"
        view_proof=q.root/"atlas-material-view-proof.json"
        view_code,view_out=q.run("ATLAS_MATERIAL_VIEW_GENERATOR",[python,"-m","qualification.atlas013.material_view_witness",view_fixture],timeout=300,report=False)
        try: view_count=len(json.loads(view_fixture.read_text(encoding="utf-8")))
        except (OSError,ValueError,TypeError):view_count=0
        view_ok=(view_code==0 and view_count==14 and "ORIGINAL_ATLAS_MATERIAL_VIEW_RESPONSES=14" in view_out.splitlines())
        q.results["ATLAS_MATERIAL_VIEW_REAL_INPUTS"]=view_ok
        status("ATLAS_MATERIAL_VIEW_REAL_INPUTS","PASS" if view_ok else "FAIL")
        if view_ok:
            status("ATLAS_MATERIAL_VIEW_RESPONSE_COUNT","14")
            q.env["IWXA_ATLAS_MATERIAL_VIEW_FIXTURE"]=str(view_fixture)
            q.env["IWXA_ATLAS_MATERIAL_VIEW_PROOF"]=str(view_proof)
        else:q.diagnostics("ATLAS_MATERIAL_VIEW_GENERATOR",view_out)
        # Qualify the exact stable Kernel and original assembled product, not
        # only the synthetic passport fixture. No candidate or browser driver.
        core=knowledge/"packages/t3-core"
        assembly=q.root/"stable-t3-041-assembly"
        assembly.mkdir()
        kernel=assembly/"kernel"
        kernel.mkdir()
        import hashlib,zipfile
        pin=json.loads((q.src/"config/public-module-sources.json").read_text(encoding="utf-8"))
        platform=next(m["platformRelease"] for m in pin["modules"] if m["id"]=="t3")
        archive=core/"qualified-runtime"/(platform["kernelArtifact"]+".zip")
        kernel_ok=platform["version"]=="0.4.1" and hashlib.sha256(archive.read_bytes()).hexdigest()==platform["kernelArchiveSha256"]
        status("ORIGINAL_STABLE_T3_KERNEL", "PASS" if kernel_ok else "FAIL")
        q.results["ORIGINAL_STABLE_T3_KERNEL"]=kernel_ok
        if kernel_ok:
            with zipfile.ZipFile(archive) as z:
                z.extractall(kernel)
        deps=kernel_ok and q.run("T3_041_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=core,timeout=600)[0]==0
        if deps:
            tests=["t3-original-personal-atlas-material.test.mjs","t3-original-personal-workspace-access.test.mjs",
                   "t3-subject-binding.test.mjs","t3-subject-kernel-scope.test.mjs",
                   "t3-original-company-workspace-persistence.test.mjs","t3-personal-workflow-route-port.test.mjs",
                   "t3-d1-signed-control-dist.test.mjs"]
            q.run("T3_ATLAS_SOURCE",["node","--test",*["tests/"+name for name in tests]],cwd=core,timeout=180)
            interface_ok=q.run("T3_ATLAS_INTERFACE",["npm","run","test:workspace","--",
                "tests/workspace-atlas-materials.dom.test.tsx","tests/workspace-method-route-selection.dom.test.tsx"],cwd=core,timeout=180)[0]==0
            # Test itself writes the exclusive proof only after all 14 render assertions.
            # Do not infer the result from the configured reporter output path.
            try:
                proof=json.loads(view_proof.read_text(encoding="utf-8"))
                real_views=proof=={"schema":"ATLAS_MATERIAL_VIEW_PROOF_V1","verified":14,
                    "fixtureSha256":hashlib.sha256(view_fixture.read_bytes()).hexdigest()}
            except (OSError,ValueError,TypeError):real_views=False
            status("T3_ATLAS_REAL_PROOF_PRESENT","YES" if view_proof.is_file() else "NO")
            if real_views:status("T3_ATLAS_REAL_RESPONSE_COUNT","14")
            q.results["T3_ATLAS_REAL_RESPONSES"]=view_ok and interface_ok and real_views
            status("T3_ATLAS_REAL_RESPONSES","PASS" if q.results["T3_ATLAS_REAL_RESPONSES"] else "FAIL")
            q.run("T3_041_TYPECHECK",["npm","run","typecheck"],cwd=core,timeout=300)
            compiled=q.run("T3_041_BUILD",["npm","run","build"],cwd=core,timeout=600)[0]==0
            if compiled:
                built=q.run("T3_041_ORIGINAL_ASSEMBLY",["node",core/"scripts/build-original-agent-one-dist.mjs",
                    "--qualified-kernel-dist",kernel,"--agent-profile",q.src/"config/original-t2-agent-product.json",
                    "--t3-build",core/"dist","--output",assembly/"agent-dist","--receipt",assembly/"receipt.json",
                    "--desktop-agent-control"],cwd=core,timeout=300)[0]==0
                if built:
                    q.env["IWXA_T3_041_ASSEMBLY_ROOT"]=str(assembly)
                    q.env["IWXA_T3_041_SOURCE_ROOT"]=str(core)
                    ok=q.pytest("T3_041_NATIVE_PAYLOAD",python,["tests/test_agent0610_t3_041_adoption.py"],timeout=300)
                    try:
                        report=ET.parse(q.logs/"T3_041_NATIVE_PAYLOAD.xml")
                        skips=sum(t.find("skipped") is not None for t in report.iter("testcase"))
                    except (OSError,ValueError,ET.ParseError):skips=-1
                    q.results["T3_041_REQUIRED_TESTS"]=ok and skips==0
                    status("T3_041_REQUIRED_TESTS","PASS" if q.results["T3_041_REQUIRED_TESTS"] else "FAIL")
                else:q.block("T3_041_NATIVE_PAYLOAD")
            else:q.block("T3_041_ORIGINAL_ASSEMBLY","T3_041_NATIVE_PAYLOAD")
        else:q.block("T3_ATLAS_SOURCE","T3_ATLAS_INTERFACE","T3_041_BUILD","T3_041_NATIVE_PAYLOAD")
        compatibility=[
            "tests/test_fc6_graph_node_config.py","tests/test_fc6_graph_node_executor.py",
            "tests/test_fc6_graph_tool_read_executor.py","tests/test_local_document_text_v3.py",
            "tests/test_original_personal_workflow_task_owner.py",
        ]
        if all(p in q.files for p in compatibility):
            q.pytest("CORE_COMPATIBILITY",python,compatibility,timeout=600)
        else:q.block("CORE_COMPATIBILITY")
        corporate=[
            "tests/test_agent06_company_original_core_result.py",
            "tests/test_agent06_company_saved_document_route.py",
            "tests/test_agent06_corporate_t3_employee.py",
        ]
        if all(p in q.files for p in corporate):
            q.pytest("UNIFIED_CORPORATE_REGRESSION",python,corporate,timeout=600)
        else:q.block("UNIFIED_CORPORATE_REGRESSION")
        office=[
            "tests/test_agent0610_powerpoint_attach_candidate.py",
            "tests/test_agent0610_powerpoint_borrowed_bundle.py",
            "tests/test_agent0610_powerpoint_live_selection.py",
            "tests/test_agent0610_powerpoint_install_supply.py",
            "tests/test_agent06_setup_core_script_integrity.py",
        ]
        if all(p in q.files for p in office):
            q.pytest("UNIFIED_OFFICE_SOURCE",python,office,timeout=600)
        else:q.block("UNIFIED_OFFICE_SOURCE")
        q.pytest("UNIFIED_PROFESSIONAL_INSTALL_SOURCE",python,["tests/test_agent067_professional_install.py"],timeout=600)
        q.run("UNIFIED_COMPANY_MATERIAL_SOURCE",["node","--test","tests/test_agent06_company_material_source.mjs"],timeout=180)
        q.pytest("POST_STABLE_T4_REGRESSION",python,["tests/test_crossref_agent_tool_runtime.py","tests/test_freeserp_agent_preview.py"],timeout=600)
        q.pytest("AGENT0611_RUNTIME_RELEASE_AND_FLINT",python,["tests/test_runtime_release_manifest_authority.py","tests/test_flint_chart_request.py"],timeout=300)
        graphics_tests=sorted(p for p in q.files if re.fullmatch(r"tests/test_graphics_.*\.py",p))
        status("AGENT0611_GRAPHICS_SOURCE_MODULES",str(len(graphics_tests)))
        if len(graphics_tests)==37:
            q.pytest("AGENT0611_GRAPHICS_SOURCE",python,graphics_tests,timeout=900)
        else:q.block("AGENT0611_GRAPHICS_SOURCE")
        q.run("ATLAS_MATERIAL_DRAFT_NATIVE_PORT",["node","--test","tests/test_atlas_material_draft_native_port.mjs"],timeout=180)
        q.pytest("ORIGINAL_COMPOSER_REGRESSION",python,["tests/test_original_personal_workflow_composer.py"],timeout=180)
        witness=q.src/"qualification/atlas013/workflow_material_chain.mjs"
        code,out=q.run("ORIGINAL_W05_ATLAS_MATERIAL_CHAIN",["node",witness,q.src,knowledge,atlas,python],timeout=600,report=False)
        good=code==0 and "ORIGINAL_ATLAS_W05_ACCEPTED_CHAIN_PASS" in out.splitlines()
        q.results["ORIGINAL_W05_ATLAS_MATERIAL_CHAIN"]=good
        status("ORIGINAL_W05_ATLAS_MATERIAL_CHAIN","PASS" if good else "FAIL")
        if not good:
            for phase in ("SETUP","ORIGINAL_ATLAS_CALCULATION","ORIGINAL_MATERIAL_SAVE","ATLAS_MATERIAL_DRAFT","ROOT_DRAFT","ROOT_SUBMIT","ROOT_BEFORE_REVIEW","ROOT_REVIEW","ROOT_ACCEPTED_READBACK","NEXT_STAGE","NEXT_SUBMIT","NEXT_REVIEW","RECOVER","COLD_REOPEN","CHANGED_MATERIAL"):
                if "WORKFLOW_WITNESS_PHASE="+phase in out.splitlines():status("ORIGINAL_W05_ATLAS_PHASE",phase)
            for code in ("T3_ATLAS_MATERIAL_NATIVE_READBACK_CHANGED","T3_ATLAS_MATERIAL_CALCULATION_REQUIRED",
                         "T3_ATLAS_MATERIAL_OBJECT_CHANGED","T3_ATLAS_MATERIAL_EVENT_CHANGED",
                         "T3_ATLAS_MATERIAL_CONTEXT_CHANGED","T3_ATLAS_MATERIAL_ATTACHMENT_CHANGED",
                         "T3_METHOD_PERSONAL_TASK_INPUT_CHANGED","T3_METHOD_PERSONAL_TASK_ACCEPTED_RUN_MISMATCH",
                         "T3_METHOD_PERSONAL_DRAFT_NATIVE_SCOPE_CHANGED","T3_METHOD_PERSONAL_TASK_MANIFEST_INVALID",
                         "T3_METHOD_PERSONAL_TASK_MANIFEST_SCOPE_MISMATCH","T3_METHOD_PERSONAL_DRAFT_CONTENT_LIMIT",
                         "personal_workflow_task_not_human_accepted","model_provider_not_configured"):
                if "WORKFLOW_WITNESS_CODE="+code in out.splitlines():status("ORIGINAL_W05_ATLAS_CODE",code)


    desktop=q.src/"desktop"
    if q.run("DESKTOP_NPM_CI",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],cwd=desktop,timeout=600)[0]==0:
        suite=["tests/atlas-planning-form.test.mjs","tests/pe04-request-model-guidance.test.mjs","tests/agent05-graph-full-result-readback.test.mjs","tests/agent06-current-google-telegram-accounts.test.mjs","tests/agent06-current-online-accounts.test.mjs","tests/agent062-v8-shell.test.mjs","tests/native-setup-optional-args.test.mjs","tests/program-availability.test.mjs","tests/program-management-model.test.mjs","tests/workspace-navigation-integration.test.mjs","tests/agent-02-navigation.test.mjs","tests/agent062-v8-progressive-ux.test.mjs","tests/corporate-work-flow.test.mjs","tests/office-native-live-task-ui.test.mjs","tests/office-word-result-append.test.mjs","tests/office-task-entry.test.mjs","tests/task-composer-native-return.test.mjs","tests/work-area-flow.test.mjs"]
        code,out=q.run("ATLAS_FRONTEND_REGRESSION",["node","--test","--test-reporter=tap",*suite],cwd=desktop,timeout=180)
        if code:
            q.node_locations(out)
            # The allow-listed test positions are finite and contain no
            # private assertion values, source text or test log attachments.
            for index,test in enumerate(suite,1):
                rc,report=q.run("ATLAS_FRONTEND_DIAG_"+str(index),["node","--test","--test-reporter=tap",test],cwd=desktop,timeout=90,report=False)
                if rc:
                    status("ATLAS_FRONTEND_FAILED_MODULE",index)
                    q.node_locations(report)
        else:
            for pattern,label in ((r"(?m)^# tests (\\d+)$","ATLAS_FRONTEND_TESTS"),(r"(?m)^# pass (\\d+)$","ATLAS_FRONTEND_PASS")):
                count=re.search(pattern,out)
                if count:status(label,int(count.group(1)))
        graphics_frontend=sorted(p[len("desktop/"):] for p in q.files if re.fullmatch(r"desktop/tests/graphics-.*\.test\.mjs",p))
        extra_frontend=["tests/browser-pane-model.test.mjs","tests/browser-pane-queue-race.test.mjs","tests/task-composer-workspace.test.mjs","tests/web-research-entry.test.mjs"]
        status("AGENT0611_GRAPHICS_FRONTEND_MODULES",str(len(graphics_frontend)))
        if len(graphics_frontend)==15 and all("desktop/"+p in q.files for p in extra_frontend):
            q.run("AGENT0611_GRAPHICS_RESEARCH_FRONTEND",["node","--test","--test-reporter=tap",*graphics_frontend,*extra_frontend],cwd=desktop,timeout=300)
        else:q.block("AGENT0611_GRAPHICS_RESEARCH_FRONTEND")
        code,out=q.run("DESKTOP_CORE_BUILD",["npm","run","build:core"],cwd=desktop,timeout=600)
        if code:
            for path,line,col in re.findall(r"(src/[^\s(]+)\(([0-9]+),([0-9]+)\): error TS[0-9]+",out):
                location=q.coordinate(path,int(line),int(col),cwd="desktop")
                if location:status("DESKTOP_CORE_BUILD_LOCATION",location)
    else:q.block("ATLAS_FRONTEND_REGRESSION","DESKTOP_CORE_BUILD")
    status("INSTALLED_AGENT_AND_ATLAS","NOT_RUN")
    return all(q.results.values())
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
    status("ATLAS_AGENT_SOURCE_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
