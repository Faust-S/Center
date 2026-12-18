"""One-shot managed Mesa qualification, installed GUI not included."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "commit": "38350148f3c4532d90403ffb227317b1145364a0",
    "tree": "efe862a47d6c5a615502fc7109cefa2dece7d054",
    "scope": "AGENT0616_WINDOWS_MESA_LOCAL_ZIP_RETAIN_AND_RESTORE",
    "installed_gui": False,
    "publish": False
}
REQUEST = ".github/ci-requests/agent0616-mesa-user-path.json"
PREFIX = "refs/heads/ci/once/agent0616-mesa-user-path/"
HELPER_DIR = ".ci/agent065-modeling"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9"
}
CLEANUP_PREFIX = "iwxa-agent065-mesa-"
SHA = re.compile(r"[a-f0-9]{40}\Z")


def status(key, value):
    print(f"{key}={value}", flush=True)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, encoding="utf-8").strip()


def admit():
    if (os.environ.get("GITHUB_REPOSITORY") != "Faust-S/Center"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("RUNNER_OS") != "Windows"):
        return False
    ref = os.environ.get("GITHUB_REF", "")
    if not ref.startswith(PREFIX):
        return False
    parent = ref.removeprefix(PREFIX)
    if not SHA.fullmatch(parent):
        return False
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    head = git("rev-parse", "HEAD")
    return (all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ.get("GITHUB_SHA")
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST
            and not git("status", "--porcelain", "--untracked-files=no")
            and json.loads(Path(REQUEST).read_text(encoding="utf-8")) == {**PIN, "prepared_sha": parent}
            and all(git("rev-parse", "HEAD:" + HELPER_DIR + "/" + p) == sha for p, sha in HELPERS.items()))





TEST_FILE = "tests/test_agent0616_mesa_user_path.py"
TEST_CASE = "test_managed_mesa_installs_runs_and_reopens_real_batch"
TEST_PINS = {
    TEST_FILE: "ef7975da26200d290953a1171f1b51f4d625851c",
    "tools/qualify_mesa_offline_fixture.py":"cd0af6ad596dc1063108b3d6f0779fab3cb443fe",
    "runtime/professional_install.py": "9c92552c1683b65a1d3c7edf13733fbf3137feea",
    "skills/administrative-preparation/SKILL.md": "ff47b326c0cc08beef2d1d080119d32f17815263",
    "skills/administrative-preparation/skill.json": "88aa9b8db8db915ba93f160e44a02727f084b789",
    "schemas/skill-descriptor.schema.json": "418e5faec8f4430648ca3ae2650ad6ea89b465f1",
    "requirements-ci.txt": "02fb6d155c55fac9433ab00f074a2307dc393b58",
    "requirements.txt": "fd09c5c906c6f8bd6813f050c3f4f97469162bf6",
    "tools/qualify_setup_core_modeling.py": "8b7c7203315a81dd0fccf9d213c7241e718aa3d6",
    "config/runtime-bootstrap/windows-python.json": "98ca6dfe040f1efb8177efabe2bffbb0d7744cb6",
    "tools/ensure_windows_python_runtime.ps1": "3fdced6fbe1c76ff293b909a6af226cdb3cf75fc",
}
PHASES = ("OWNER","PLAN","INSTALL","DISCOVERY","CONNECT","DRAFT_INPUT","DRAFT_COMMAND","DRAFT_ACK","DRAFT_READBACK","APPROVAL","EXECUTE","RESULT","COLD","DISCONNECT","REMOVE","RESTORE_CONFLICT","RESTORE")
WITNESS = ("MESA_PC_PLAN_CONSENT_PASS","MESA_PC_LOCAL_SOURCE_UNCHANGED_PASS","MESA_PC_NATIVE_INSTALL_PASS",
           "MESA_PC_CONNECTION_PASS","MESA_PC_DRAFT_INPUT_PASS","MESA_PC_REAL_TASK_PASS",
           "MESA_PC_COLD_TASK_AND_INSTALL_PASS","MESA_PC_DISCONNECT_AND_HISTORY_PASS",
           "MESA_PC_REMOVE_RETAINED_AND_HISTORY_PASS","MESA_PC_RESTORE_CONFLICT_PASS",
           "MESA_PC_RESTORE_RECONNECT_AND_HISTORY_PASS")

def milestones(output):
    rows=[line[1:] if line.startswith((".MESA_PC_","FMESA_PC_")) else line
          for line in output.splitlines()]
    for name in PHASES:
        if "MESA_PC_PHASE="+name in rows:
            status("MESA_PC_PHASE",name)
    for reason in ("modeling_experiment_specification_invalid","mesa_explicit_parameter_values_required",
                   "modeling_explicit_trusted_model_required","modeling_source_symbol_invalid","modeling_source_parse_failed",
                   "modeling_source_symbol_missing","modeling_experiment_fields_invalid","u01_program_connection_changed",
                   "u01_operation_unsupported","u01_workspace_changed","INTERACTION_ENVELOPE","INTERACTION_ACK",
                   "INTERACTION_REVISION","u01_explicit_intent_required","u01_context_invalid",
                   "ValueError","KeyError","TypeError","FileNotFoundError","WitnessError","RuntimeError","AssertionError","OTHER"):
        if "MESA_PC_DRAFT_REASON="+reason in rows:
            status("MESA_PC_DRAFT_REASON",reason)
    for code in ("READY","UNAVAILABLE"):
        if "MESA_PC_DASHBOARD_STATE="+code in rows:
            status("MESA_PC_DASHBOARD_STATE",code)
    result=tuple(line for line in rows if line in WITNESS)
    for code in WITNESS:
        status(code,"OBSERVED" if code in result else "NOT_OBSERVED")
    return result==WITNESS

def verified_case(code,report):
    if code==-2:
        return "TIMEOUT"
    try:
        rows=list(ET.parse(report).iter("testcase"))
    except (OSError,ET.ParseError):
        return "REPORT_NOT_OBSERVED"
    if any(row.find("error") is not None for row in rows):
        return "COLLECTION_OR_SETUP_ERROR"
    if any(row.find("failure") is not None for row in rows):
        return "ASSERTION_FAILED"
    if len(rows)!=1 or rows[0].get("name")!=TEST_CASE or rows[0].find("skipped") is not None:
        return "UNEXPECTED_CASE_OR_SKIP"
    return "PASS" if code==0 else "PYTEST_EXIT"

def run(q, token, blob_id):
    from private_sparse_task import checkout
    if not checkout(q, token, PIN["commit"], PIN["tree"], status):
        return False
    del token
    for name,sha in TEST_PINS.items():
        if name not in q.files or not (q.src/name).is_file() or blob_id((q.src/name).read_bytes())!=sha:
            status("PRIVATE_TEST_PIN","FAIL")
            return False
    status("PRIVATE_TEST_PIN","PASS")
    py=q.venv("agent0616mesa",["requirements-ci.txt","requirements.txt"])
    if py is None:
        return False
    env={k:v for k,v in q.env.items() if not k.startswith(("IWXA_NATIVE_","IWXA_PROFESSIONAL_","IWXA_MESA_"))}
    env.update({"IWXA_AGENT0616_MESA_USER_PATH":"1","PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1"})
    core,_=q.run("MESA_TASK_SKILL_PREFLIGHT",[
        py,"-B","-c",
        "from runtime.personal_agent import load_skill; "
        "from runtime.daily_driver_routing import route; "
        "r=route('MESA_MODEL_V1: batch','administrative-preparation','PREPARE','personal/agent-export'); "
        "load_skill(r['skill_id'],{'skill_id':r['skill_id'],'task_primitive':r['primitive'],"
        "'context_domain':r['domain'],'autonomy_level':'A1'})",
    ],env=env,timeout=120,report=False)
    status("MESA_TASK_SKILL_PREFLIGHT","PASS" if core==0 else "FAIL")
    if core:
        return False
    rule,_=q.run("MESA_REQUIREMENT_REGRESSION",[
        py,"-m","pytest","-q","--tb=no",TEST_FILE+"::test_mesa_install_requirements_keep_exact_artifact_and_viz_extra"
    ],env=env,timeout=90,report=False)
    status("MESA_REQUIREMENT_REGRESSION","PASS" if rule==0 else "FAIL")
    if rule:
        return False
    fixture=q.root/"Mesa package from this PC.zip"
    cache=q.root/"public-mesa-fixture-downloads"
    downloaded,fixture_output=q.run("MESA_FIXTURE",[py,"-B","tools/qualify_mesa_offline_fixture.py",fixture,cache],
                                    env=env,timeout=620,report=False)
    ready=downloaded==0 and fixture.is_file() and "MESA_FIXTURE_EXACT_ARCHIVE=PASS" in fixture_output.splitlines()
    if not ready:
        for reason in ("MESA_FIXTURE_ORIGIN","MESA_FIXTURE_REDIRECT","MESA_FIXTURE_SIZE",
                       "MESA_FIXTURE_PIN","MESA_FIXTURE_HASH","MESA_FIXTURE_OUTER_HASH","UNCLASSIFIED"):
            if "MESA_FIXTURE_REASON="+reason in fixture_output.splitlines():
                status("MESA_FIXTURE_REASON",reason)
    status("MESA_FIXTURE_EXACT_ARCHIVE","PASS" if ready else "FAIL")
    if not ready:
        return False
    env["IWXA_AGENT0616_MESA_LOCAL_ZIP"]=str(fixture)
    env["IWXA_AGENT0616_MESA_RETAIN_RESTORE"]="1"
    report=q.logs/"MESA.xml"
    code,output=q.run("NATIVE_MESA",[
        py,"-m","pytest","-q","-s","--tb=no",TEST_FILE+"::"+TEST_CASE,
        "--basetemp="+str(q.root/"m"),"--junitxml="+str(report),
    ],env=env,timeout=1800,report=False)
    test=verified_case(code,report)
    status("NATIVE_MESA_PYTEST",test)
    if test=="ASSERTION_FAILED":
        failures=" ".join(tag.get("message","") for tag in ET.parse(report).iter("failure"))
        known=("MESA_WORKSPACE_NOT_CONFIRMED","MESA_CORE_NOT_DISCOVERED",
               "MESA_CONNECTION_NOT_CONFIRMED","MESA_CONNECTION_WRONG_INSTALL","MESA_CONNECTION_EPOCH_MISSING",
               "MESA_TASK_DRAFT","MESA_TASK_DRAFT_READBACK","MESA_PREMATURE_EXECUTION",
               "MESA_EXECUTION_IDENTITY","MESA_EXECUTION_NOT_CONFIRMED","MESA_BATCH_RESULT_MESA_MEASUREMENTS",
               "MESA_BATCH_RESULT_RESULT_SOURCE")
        match=next((v for v in sorted(known,key=len,reverse=True)
                    if re.search(r"\b"+re.escape(v)+r"\b",failures)),"UNCLASSIFIED")
        status("MESA_PC_REASON",match)
    bounded=milestones(output)
    return test=="PASS" and bounded


def cleanup_probe(cleanup, runner_temp):
    proof = Path(tempfile.mkdtemp(prefix=CLEANUP_PREFIX, dir=runner_temp))
    (proof / "synthetic-marker.txt").write_text("no private source", encoding="utf-8")
    return bool(cleanup(proof) and not proof.exists())


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    root = cleanup = None
    ok, clean = False, True
    try:
        if os.name != "nt" or sys.version_info[:2] != (3, 12) or not admit():
            status("ADMISSION", "FAIL")
            return 1
        status("ADMISSION", "PASS")
        sys.path.insert(0, str(Path.cwd() / HELPER_DIR))
        from qualify import Qualification, cleanup_private, git_blob
        cleanup = cleanup_private
        if sys.argv[1:] == ["--admit"]:
            from private_sparse_task import self_test
            self_test()
            clean = cleanup_probe(cleanup, os.environ["RUNNER_TEMP"])
            status("CLEANUP_PRECHECK", "PASS" if clean else "FAIL")
            return 0 if clean else 1
        if sys.argv[1:] or not token:
            status("PRIVATE_READ", "TOKEN_OR_RUN_SCOPE_UNAVAILABLE")
            return 1
        root = Path(tempfile.mkdtemp(prefix=CLEANUP_PREFIX, dir=os.environ["RUNNER_TEMP"]))
        ok = run(Qualification(root), token, git_blob)
    except Exception:
        status("QUALIFICATION_INTERNAL", "FAIL")
    finally:
        del token
        if root is not None:
            try:
                clean = bool(cleanup and cleanup(root))
            except Exception:
                clean = False
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
    status("INSTALLED_GUI", "NOT_RUN")
    status("PRODUCT_ACCEPTED", "false")
    status("WINDOWS_MESA_USER_PATH_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
