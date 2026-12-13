"""Original ordinary Desktop unit tests after exact compiler prefix. No packaging or installation."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"T4_EXACT_ORDINARY_NATIVE_DESKTOP_UNIT_TEST_EXECUTION","agent":"2db78881362d6a71a1eb94b4a7293f08661387c2","agentTree":"756e5d4d01da23497cada7d627a9946d1b29af15","desktopTree":"f5ab3f96b38a75e8f518b34a79636fbe4463aec4","originalPhaseBlob":"07dfd9330807ecb47fb3a247ec570a6cca163fac","publicSourcePrepBlob":"7e597da3ab418a564b056662dfbeaa22495c5786","candidate":"","node":"22.16.0","rust":"1.100.1","sourceQualificationRuns":[49016131758,49017100889,49018738913,49023117089,49026141840,49093282615,49101125225],"privateT3Checkout":false,"privateSigner":false,"packageBuild":false,"installerBuild":false,"productionActivation":false,"installedQualification":false,"publish":false,"productAccepted":false,"privateBinaryUpload":false,"expectedTests":44,"excludedPrivacyFeatureTests":["typed_webview2_open_error_retains_hresult_without_strings","native_open_observation_rejects_unbounded_or_raw_data"],"originalTestSourceBlobs":{"src/main.rs":"60b7aa675050ba842cbb479c0ea13afa287a4538","src/browser_pane.rs":"4e5dca46534cfe6fbcfad2db56de1587684d93fe","src/browser_download.rs":"a6a7c6c7422b96ae6e35bd87980698ca99d74d95","src/browser_environment_args.rs":"41f1303950febc6a3f2ac26012757e091a86cba6","src/browser_proxy_native_auth.rs":"b62f6be66cc23e99dcf2a94a12f4573e5763ec2b","src/browser_proxy_receipt.rs":"c9286a536221a4f6f7d405bff4d6f8b5b43f6dba","src/mesa_live_window.rs":"57150f4564a49354b410cb46b4f8e73a4319a13f","src/pane_geometry.rs":"f700c9be3cb9d2eb2e5e265aecb38e505c4b91d9","src/u04_windows_host.rs":"c6410a114ded7ccb3468f6e75df0d5892aa22d73"},"expectedTestNames":["browser_download::tests::native_transfer_is_one_shot_and_does_not_overwrite","browser_download::tests::unavailable_download_distinguishes_native_folder_and_core_ack","browser_download::tests::windows_names_rejected","browser_environment_args::tests::direct_route_preserves_original_flags","browser_environment_args::tests::gateway_arguments_contain_no_credentials_or_arbitrary_input","browser_environment_args::tests::proxy_route_adds_exactly_one_loopback_endpoint","browser_pane::tests::browser_has_no_route_to_core_or_file_schemes","browser_pane::tests::created_child_waits_for_its_own_bootstrap","browser_pane::tests::fixed_proxy_rejection_and_closure_diagnostics","browser_pane::tests::guest_profile_names_are_strict","browser_pane::tests::guest_profiles_are_distinct_and_legacy_is_untouched","browser_pane::tests::long_shell_does_not_lengthen_new_guest_and_old_data_is_not_replaced","browser_pane::tests::native_identity_never_reused","browser_pane::tests::previous_pane_cannot_target_replacement","browser_pane::tests::proxy_tabs_require_native_confirmation_and_https","browser_pane::tests::proxy_user_validation_does_not_close_live_route","browser_pane::tests::uncertain_ai_ack_keeps_authority_possible","browser_proxy_native_auth::tests::exact_gateway_uri_and_realm","browser_proxy_native_auth::tests::only_ephemeral_token_shape","browser_proxy_receipt::tests::bind_and_release_carry_only_generation_and_identity","browser_proxy_receipt::tests::exact_native_receipt","browser_proxy_receipt::tests::rejects_extra_or_invalid_identity_fields","browser_proxy_receipt::tests::rejects_invalid_gateway_and_generation","browser_proxy_receipt::tests::stale_owner_or_profile_rejected","mesa_live_window::tests::launch_only_exact_distinct_localhost","pane_geometry::tests::dpi_150_percent","pane_geometry::tests::invalid_or_empty_rectangles_are_rejected","pane_geometry::tests::one_hundred_percent","pane_geometry::tests::rounding_preserves_client_edges","pane_geometry::tests::viewport_zoom_and_resize","tests::browser_handoff_accepts_only_google_oauth_pkce_for_local_callback","tests::browser_ipc_has_only_exact_core_origin_and_main_webview","tests::cancelling_failed_core_launch_does_not_initiate_another_attempt","tests::close_permission_is_scoped_to_verified_core_window","tests::initial_core_failure_requires_explicit_retry_and_keeps_one_identity","tests::native_renewal_rejects_wrong_window_origin_and_ticket","tests::native_startup_keeps_private_errors_out_of_ui_codes","tests::unverified_install_or_origin_never_requests_retry","tests::webview_data_is_outside_setup_core_owned_program_tree","u04_windows_host::os::document_tests::selected_docx_rechecks_exact_sha_and_disallows_stale_copy","u04_windows_host::tests::office_app_ids_are_explicit_and_no_generic_program_is_supported","u04_windows_host::tests::selected_docx_must_be_relative_and_not_windows_reserved","u04_windows_host::tests::unobserved_office_process_never_confers_a_window","u04_windows_host::tests::unsupported_app_never_qualifies_as_native_window"]}''')
BASE = "a1109a658ed3aea459325c46aa6f8d15c25d1bfa"
PREFIX = "refs/heads/ci/once/t4-native-desktop-unit-tests/"
REQ = ".github/ci-requests/t4-native-desktop-unit-tests.json"
WF = ".github/workflows/t4-native-desktop-unit-tests.yml"
SCRIPT = ".ci/t4-native-desktop-unit-tests/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "t4-native-desktop-unit-tests"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def read(path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig"))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def git(root, *args):
    return subprocess.check_output(["git","-C",str(root),*args],
        stderr=subprocess.DEVNULL,encoding="utf-8",timeout=30).strip()

def admit():
    env=os.environ
    ref=env["GITHUB_REF"]
    parent=ref[len(PREFIX):]
    head=git(REQUEST,"rev-parse","HEAD")
    event=read(Path(env["GITHUB_EVENT_PATH"]))
    need(env.get("GITHUB_ACTIONS")=="true" and env.get("RUNNER_ENVIRONMENT")=="github-hosted"
        and env.get("GITHUB_REPOSITORY")=="Faust-S/Center" and env.get("GITHUB_EVENT_NAME")=="push"
        and env.get("GITHUB_RUN_ATTEMPT")=="1" and sys.version_info[:2]==(3,12)
        and ref.startswith(PREFIX) and bool(re.fullmatch("[a-f0-9]{40}",parent))
        and event.get("before")==parent and event.get("after")==head==env["GITHUB_SHA"]
        and event.get("ref")==ref and all(event.get(k) is False for k in ("created","deleted","forced"))
        and git(REQUEST,"rev-list","--parents","-n","1","HEAD")==head+" "+parent
        and git(REQUEST,"rev-parse",parent+"^")==BASE
        and set(git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent).splitlines())=={"A\t"+WF,"A\t"+SCRIPT}
        and git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQ
        and not git(REQUEST,"status","--porcelain","--untracked-files=all")
        and read(REQUEST/REQ)==dict(PIN,preparedSha=parent),"ADMISSION_REFUSED")
    print("ADMISSION=PASS",flush=True)

def exact(agent):
    need(git(agent,"rev-parse","HEAD")==PIN["agent"]
        and git(agent,"rev-parse","HEAD^{tree}")==PIN["agentTree"]
        and git(agent,"rev-parse","HEAD:desktop")==PIN["desktopTree"]
        and git(agent,"rev-parse","HEAD:qualification/phase1/build_native_windows_setup_candidate.ps1")==PIN["originalPhaseBlob"]
        and git(agent,"rev-parse","HEAD:scripts/prepare-public-modules.mjs")==PIN["publicSourcePrepBlob"]
        and not git(agent,"status","--porcelain","--untracked-files=all"),"EXACT_AGENT_INPUT_REQUIRED")

def tool_output(args):
    return subprocess.check_output(args,stderr=subprocess.DEVNULL,encoding="utf-8",timeout=30).strip()

def pe(path):
    need(path.is_file() and path.stat().st_size>1024,"NATIVE_BINARY_MISSING")
    with path.open("rb") as f:
        header=f.read(64)
        need(header[:2]==b"MZ","NATIVE_BINARY_DOS_HEADER")
        f.seek(struct.unpack_from("<I",header,60)[0])
        need(f.read(4)==b"PE\x00\x00","NATIVE_BINARY_PE_HEADER")
        machine=struct.unpack("<H",f.read(2))[0]
        need(machine in (0x8664,0x14c),"NATIVE_BINARY_MACHINE")
    return {"bytes":path.stat().st_size,"sha256":file_sha(path),"machine":hex(machine)}

def plain(p):
    info=p.lstat()
    need(not stat.S_ISLNK(info.st_mode) and not
         (getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)),
         "COMPONENT_LINK")

def verify():
    admit()
    need(os.name=="nt","WINDOWS_REQUIRED")
    agent=WORK/"private-agent"
    exact(agent)
    need(tool_output(["node","--version"])=="v"+PIN["node"]
         and tool_output(["rustc","--version"]).split()[1]==PIN["rust"],
         "EXACT_TOOLCHAIN_REQUIRED")
    # Confirm that this original component's only fetched module owners are
    # the two public, already pinned source modules, not native private T3.
    modules=read(agent/"config/public-module-sources.json")["modules"]
    need({m["id"]:(m["repository"],m["revision"]) for m in modules if m["id"] in ("u04","activity")}
         =={"u04":("Faust-S/Br-test","1548cf607616904f78085e1e6f32a984022efa5b"),
            "activity":("Faust-S/knowledge","173002a585438615a2695e9beb4ada54fe4c83f2")},"PUBLIC_MODULE_PINS")
    OUT.mkdir(mode=0o700)
    build=OUT/"build"; logs=OUT/"logs"; cache=OUT/"cache"
    for path in (build,logs,cache):
        path.mkdir()
    # Take an exact prefix of the original, pinned phase-1 builder only in
    # this disposable witness. Stop BEFORE its first product-package line.
    # Do not change the original script or its native-owner/installer gates.
    source=(agent/"qualification/phase1/build_native_windows_setup_candidate.ps1").read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(source)).encode()+b"\x00"+source).hexdigest()
    need(blob==PIN["originalPhaseBlob"],"ORIGINAL_PHASE_BYTES")
    marker=b"$packageBuild=Join-Path $BuildRoot 'package'"
    need(source.count(marker)==1,"ORIGINAL_PHASE_BOUNDARY")
    prefix=source.split(marker,1)[0]
    need(b"Invoke-NativeNpm @('run','tauri:build','--','--no-bundle')" in prefix
         and b"'native_candidate_rust_test_compile_failed'" in prefix
         and b"'native_candidate_tauri_artifacts_missing'" in prefix
         and b"$packageBuild=" not in prefix,"ORIGINAL_COMPILE_STAGES")
    witness=OUT/"native-component-stage.ps1"
    witness.write_bytes(prefix+b"\nWrite-Output 'NATIVE_DESKTOP_STAGE_ONLY=PASS'\n")
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    parser=OUT/"parse.ps1"
    parser.write_text("$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$t,[ref]$e);if($e.Count -ne 0){exit 1}",encoding="ascii")
    env={k:v for k,v in os.environ.items() if k.lower() not in ("psmodulepath","cargo_target_dir")}
    def run(args,name,timeout,cwd=agent):
        path=logs/(name+".log")
        with path.open("xb") as log:
            result=subprocess.run([str(x) for x in args],cwd=cwd,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=timeout)
        raw=path.read_bytes()
        text=raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig",errors="replace")
        if result.returncode:
            for code in sorted(set(re.findall(r"\bnative_candidate_[a-z0-9_]{1,100}\b",text))):
                print("BOUNDED_REASON="+code,flush=True)
        need(result.returncode==0,name+"_FAILED")
        print(name+"=PASS",flush=True)
        return text
    run([ps,"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",parser,witness],"ORIGINAL_PHASE_PARSE",60)
    print("ORIGINAL_NATIVE_COMPONENT_COMPILATION=STARTED",flush=True)
    out=run([ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",witness,
         "-RepoRoot",agent,"-BuildRoot",build,"-LogsRoot",logs,"-ReleaseCache",cache,
         "-SourceCommit",PIN["agent"],"-SourceTree",PIN["agentTree"]],"ORIGINAL_NATIVE_COMPONENT_COMPILE",6200)
    need("NATIVE_DESKTOP_STAGE_ONLY=PASS" in out,"ORIGINAL_STAGE_NOT_COMPLETED")
    stage=read(logs/"native-desktop-source-stage.json")
    need(stage["status"]=="READY" and stage["source_commit"]==PIN["agent"]
         and stage["source_tree"]==PIN["agentTree"],"DESKTOP_STAGE_IDENTITY")
    dist=build/"native-desktop/dist"
    model=read(dist/"modeling-native-build.json")
    modelstage=read(logs/"native-modeling-stage.json")
    need(model["schema"]=="IWXA_MODELING_NATIVE_BUILD/1" and model["ready"] is True
         and model["lock_sha256"]==modelstage["lock_sha256"],"MODELING_BUILD_IDENTITY")
    exe=build/"native-desktop/src-tauri/target/release/iwxa-personal.exe"
    binary=pe(exe)
    need(binary["machine"]=="0x8664","DESKTOP_NOT_X64")
    stub=pe(build/"IWXA Personal Setup.stub.exe")
    rows=[]
    for path in sorted(dist.rglob("*")):
        plain(path)
        if path.is_file():
            rows.append({"path":path.relative_to(dist).as_posix(),"bytes":path.stat().st_size,"sha256":file_sha(path)})
    need(len(rows)>2 and len({x["path"].casefold() for x in rows})==len(rows)
         and (dist/"index.html").is_file() and (dist/"modeling-native/index.html").is_file(),
         "DESKTOP_DIST_INVENTORY")
    need(not (build/"package").exists(),"PRODUCT_PACKAGE_NOT_PERMITTED")
    need(not (build/"IWXA Personal Setup.exe").exists(),"FINAL_SETUP_NOT_PERMITTED")
    # Check all original test source blobs in the staged tree, not only in checkout.
    native=build/"native-desktop/src-tauri"
    for relative, expected_blob in PIN["originalTestSourceBlobs"].items():
        path=native/relative
        plain(path)
        data=path.read_bytes()
        actual_blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()
        need(actual_blob==expected_blob,"STAGED_TEST_SOURCE_IDENTITY")
    # Reuse the locked Cargo target produced by the original compiler; discover
    # the exact test harness via structured cargo output, not a glob or app launch.
    env["CARGO_TARGET_DIR"]=str(native/"target")
    cargo_out=run(["cargo","test","--manifest-path",native/"Cargo.toml","--locked",
        "--offline","--bin","iwxa-personal","--no-run","--message-format=json"],
        "ORIGINAL_TEST_HARNESS_DISCOVERY",1200,cwd=native.parent)
    executables=[]
    for line in cargo_out.splitlines():
        try:
            message=json.loads(line)
        except ValueError:
            continue
        if not isinstance(message,dict):
            continue
        target=message.get("target") or {}
        if (message.get("reason")=="compiler-artifact" and
            target.get("name")=="iwxa-personal" and target.get("kind")==["bin"] and
            (message.get("profile") or {}).get("test") is True and message.get("executable")):
            executables.append(Path(message["executable"]))
    need(len(executables)==1,"EXACT_TEST_HARNESS_REQUIRED")
    harness=executables[0]
    plain(harness)
    need(harness.resolve().is_relative_to((native/"target").resolve()),"TEST_HARNESS_SCOPE")
    need(pe(harness)["machine"]=="0x8664","TEST_HARNESS_NOT_X64")
    fixture=OUT/"tmp"
    fixture.mkdir()
    for var in ("TMP","TEMP","TMPDIR"):
        env[var]=str(fixture)
    expected_names=set(PIN["expectedTestNames"])
    need(len(expected_names)==PIN["expectedTests"]==44,"TEST_PIN_INVENTORY")
    listing=run([harness,"--list","--format","terse"],"ORIGINAL_TEST_INVENTORY",120,cwd=native.parent)
    listed=re.findall(r"^([A-Za-z0-9_:]+): test\s*$",listing,re.M)
    need(len(listed)==len(expected_names) and set(listed)==expected_names,"ORIGINAL_TEST_SET_MISMATCH")
    result_text=run([harness,"--test-threads=1","--format","pretty","--color","never"],
        "ORIGINAL_RUST_UNIT_TEST_EXECUTION",600,cwd=native.parent)
    passed=re.findall(r"^test ([A-Za-z0-9_:]+) \.\.\. ok\s*$",result_text,re.M)
    need(len(passed)==len(expected_names) and set(passed)==expected_names,"ORIGINAL_TEST_RESULTS_MISMATCH")
    need(len(re.findall(r"^test result: ok\. 44 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;",result_text,re.M))==1,"ORIGINAL_TEST_TOTALS_MISMATCH")
    need(not any(fixture.iterdir()),"TEST_FIXTURE_CLEANUP")
    for relative, expected_blob in PIN["originalTestSourceBlobs"].items():
        data=(native/relative).read_bytes()
        need(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()==expected_blob,
            "STAGED_TEST_SOURCE_CHANGED")
    exact(agent)
    result={"schema":"IWXA_T4_NATIVE_DESKTOP_UNIT_TEST_EXECUTION_V1","status":"PASS_ORIGINAL_ORDINARY_UNIT_TESTS_ONLY",
        "originalTestFiles":len(PIN["originalTestSourceBlobs"]),"originalTestsPassed":len(passed),
        "originalTestsFailed":0,"originalTestsIgnored":0,"originalTestsFiltered":0,
        "excludedPrivacyFeatureTests":PIN["excludedPrivacyFeatureTests"],
        "originalTestInventorySha256":sha(json.dumps(sorted(expected_names),separators=(",",":")).encode()),
        "originalTestResultsSha256":sha(json.dumps(sorted(passed),separators=(",",":")).encode()),
        "fixtureCleanup":"PASS","actualApplicationLaunched":False,
        "agent":PIN["agent"],"agentTree":PIN["agentTree"],"desktopTree":PIN["desktopTree"],
        "originalPhaseBlob":PIN["originalPhaseBlob"],"originalCompilePrefixSha256":sha(prefix),
        "node":PIN["node"],"rust":PIN["rust"],"stagedSourceFiles":stage["files"],
        "nativeDesktop":binary,"historicalSetupStub":stub,
        "distFiles":len(rows),"distBytes":sum(x["bytes"] for x in rows),
        "distInventorySha256":sha(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()),
        "modelingLockSha256":model["lock_sha256"],"nativeRustTestCompile":"PASS",
        "corporateWorkflowSourceTests":"NOT_APPLICABLE_ORDINARY","originalFrontendModelingBuild":"PASS",
        "privateT3Checkout":False,"privateSignerUsed":False,"privateBinaryUploaded":False,
        "componentBinaryRetained":False,"kernelRebuilt":False,"workspaceRebuilt":False,
        "oneDistRebuilt":False,"powerPointRebuilt":False,"productPackageBuilt":False,
        "finalSetupBuilt":False,"installedQualification":"NOT_RUN","productionWriteActivation":False,
        "stageDPassed":False,"productAccepted":False,"publicationAuthorized":False}
    data=json.dumps(result,sort_keys=True,separators=(",",":"))
    print("T4_ORIGINAL_NATIVE_RUST_UNIT_TESTS=PASS:44",flush=True)
    print("NORMALIZED_T4_NATIVE_RUST_UNIT_TESTS_SHA256="+sha(data.encode()),flush=True)
    print("NORMALIZED_T4_NATIVE_RUST_UNIT_TESTS="+data,flush=True)

if __name__=="__main__":
    try:
        {"--admit":admit,"--verify":verify}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,150}",code) else type(error).__name__),flush=True)
        sys.exit(1)
