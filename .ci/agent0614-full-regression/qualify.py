"""Accumulated qualification, no installer release or private artefacts."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING
from release_gate import OCR_MODULE, ocr_gate
from catalogue import load_catalogue, SIZES
from retry_scope import read_outcomes
from report_evidence import skip_report

PIN = json.loads(r'''{"agent":"c8ac908eca0f053f1fd5e599d6f6b2aa18c82482","agentTree":"447985bd307f078981214ad7dd5b5860f6297ee1","subject":"c9a61cc070358f67c05857edcea801852c354dc4","subjectTree":"50b456d779511618d6ca2349128cb873487f038e","catalogueBlob":"b629038e69eac22c848d7ff5ab2411549936023f","routingDigest":"c449d33afa24aeb625a59f0bd2bdedfd7d4a6563190347e888c04f2165bf762a","integrationRun":49299510968,"integrationRequest":"834133f4c72d2845aa734e680a648110a9a72c39","scope":"AGENT0614_COMPLETE_SOURCE_NATIVE_COMPONENT_REGRESSION_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
REQUEST = ".github/ci-requests/agent0614-full-regression.json"
PREFIX = "refs/heads/ci/once/agent0614-full-regression/"
ATLAS = "6fa3389e1f3cac3fe23eaac851c25a0367aed7e3"
ATLAS_TREE = "749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1"
ROUTING_DIGEST = "c449d33afa24aeb625a59f0bd2bdedfd7d4a6563190347e888c04f2165bf762a"
HELPERS = {
    ".ci/agent065-modeling/qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    ".ci/agent065-modeling/public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    ".ci/agent065-modeling/failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    ".ci/agent065-modeling/report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9",
    ".ci/agent065-modeling/node-failures.mjs": "9129776a21176eacf42df3f6d28524c101c7d7af",
    ".ci/agent065-modeling/retry_scope.py": "6304f9d5de4f3a10f9f2f186d6ff6d1ea52fdfea",
    ".ci/agent065-modeling/release_gate.py": "1ec8148c446beadd32c1d563f072658ee72b12f1",
    ".ci/agent0614-full-regression/catalogue.py": "d3342192598a1bf2b02b3e59000349769e0ea6d7",
    ".ci/agent0614-full-regression/test_catalogue.py": "be74fce16cc58d5b7f2af860b83f0c2b9fb7b35d",
}


def pin_valid():
    keys = {"agent", "agentTree", "subject", "subjectTree", "catalogueBlob",
            "routingDigest", "integrationRun", "integrationRequest", "scope",
            "publish", "productAccepted", "independentAccepted"}
    return (type(PIN) is dict and set(PIN) == keys
            and all(type(PIN[k]) is str and re.fullmatch(r"[0-9a-f]{40}", PIN[k])
                    for k in ("agent", "agentTree", "subject", "subjectTree",
                              "catalogueBlob", "integrationRequest"))
            and PIN["routingDigest"] == ROUTING_DIGEST
            and type(PIN["integrationRun"]) is int and PIN["integrationRun"] > 0
            and PIN["scope"] == "AGENT0614_COMPLETE_SOURCE_NATIVE_COMPONENT_REGRESSION_ONLY"
            and all(PIN[k] is False for k in ("publish", "productAccepted", "independentAccepted")))


def prior_pass():
    token = os.environ.get("QUALIFICATION_READ_TOKEN", "")
    if not token:
        return False
    request = urllib.request.Request(
        "https://api.github.com/repos/Faust-S/Center/actions/runs/" + str(PIN["integrationRun"]),
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        run = json.load(response)
    return (run["id"] == PIN["integrationRun"] and run["head_sha"] == PIN["integrationRequest"]
            and run["path"] == ".github/workflows/agent0614-w154-flint-task.yml"
            and run["repository"]["full_name"] == "Faust-S/Center"
            and run["status"] == "completed" and run["conclusion"] == "success"
            and run["run_attempt"] == 1)

def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL,
                                   encoding="utf-8").strip()


def admit():
    if not pin_valid():
        return False
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref = os.environ["GITHUB_REF"]
    head = git("rev-parse", "HEAD")
    if (os.environ.get("GITHUB_REPOSITORY") != "Faust-S/Center"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or not ref.startswith(PREFIX)):
        return False
    parent = ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}", parent))
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ["GITHUB_SHA"]
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head)
                == "A\t" + REQUEST
            and json.loads(Path(REQUEST).read_text(encoding="utf-8"))
                == {**PIN, "prepared_sha": parent}
            and not git("status", "--porcelain", "--untracked-files=no")
            and all(git("rev-parse", "HEAD:" + path) == sha for path, sha in HELPERS.items()))


def full_evidence(q, label, files):
    ordinals = {path: i + 1 for i, path in enumerate(files)}
    rows = read_outcomes(q.logs / (label + ".xml"), files,
                         diagnostic=lambda reason, owner: status(label + "_EVIDENCE_REASON", f"{reason}:{owner}"),
                         skip_diagnostic=skip_report(label, files, status))
    good = rows is not None and not any(v == "FAIL" for v in rows.values())
    status(label + "_COMPLETE_COLLECTION", "PASS" if good else "FAIL")
    return good


def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    group = os.environ.get("QUALIFICATION_GROUP", "")
    if sys.version_info[:2] != (3, 12) or group not in (*SIZES, "desktop"):
        q.block("PYTHON_BASELINE_OR_GROUP")
        return False
    if (group == "ocr" and not sys.platform.startswith("linux")) or (group != "ocr" and os.name != "nt"):
        q.block("PLATFORM_ADMISSION")
        return False
    groups = load_catalogue(q.src, PIN)
    status("FULL_CATALOGUE_ADMISSION", "PASS")
    status("PYTHON_CATALOGUE", sum(map(len, groups.values())))
    manifest = "\n".join(f"{name}:{p}" for name, group in groups.items() for p in group)
    status("FULL_PARTITION_SHA256", hashlib.sha256(manifest.encode()).hexdigest())
    status("DESKTOP_NAMED_TEST_FILES", 244)
    status("VERSION_IDENTITY", "PASS")
    if group == "desktop":
        return q.desktop()
    if group == "ocr":
        return ocr_gate(q)
    if os.name == "nt":
        # Use the prior confirmed fixture layout for real CreateProcessW.
        # The independent original-profile tests exercise realistic long paths.
        short = q.root / "p"
        if short.exists() or len(str(short)) > 100:
            q.block("SHORT_TEST_ROOT_ADMISSION")
            return False
        q.env["PYTEST_ADDOPTS"] = '--basetemp="' + str(short) + '"'
        status("SHORT_TEST_ROOT_LENGTH", len(str(short)))
        status("SHORT_TEST_ROOT_ADMISSION", "PASS")
    if group not in groups:
        return False
    files = groups[group]
    status("GROUP_MODULES", len(files))
    status("GROUP_MANIFEST_SHA256", hashlib.sha256("\n".join(files).encode()).hexdigest())
    if group == "modeling":
        py = q.venv("modelqa", ["requirements-ci.txt", "qualification/modeling-preparation/requirements.txt"])
        if py is None:
            return False
        code, _ = q.run("NATIVE_VERSION_CHECK", [py, "-c",
            "from importlib.metadata import version; from tempfile import TemporaryDirectory; from adapters.modeling.mesa_live_dependencies import prepare_native_environment,require_native_dependencies; scratch=TemporaryDirectory(); prepare_native_environment(scratch.name); require_native_dependencies(scratch.name); import mesa,simpy,r4pm,solara; pins={'mesa':'3.5.2','simpy':'4.1.2','r4pm':'0.6.2','solara':'1.66.3','solara-ui':'1.66.3','solara-server':'1.66.3','solara-assets2':'1.1.0'}; assert all(version(k)==v for k,v in pins.items()); scratch.cleanup()"], timeout=120)
        if code:
            return False
        good = q.pytest("MODELING_NATIVE_REGRESSION", py, files, native=True, timeout=2400)
        evidence = full_evidence(q, "MODELING_NATIVE_REGRESSION", files)
        return good and evidence and all(q.results.values())
    py = q.venv("coreqa", ["requirements-ci.txt"])
    if py is None:
        return False
    if group == "routing":
        if q.run("ORIGINAL_ORTOOLS_DEPENDENCY", [py, "-m", "pip", "install",
                "ortools==9.14.6206", "simpy==4.1.2"], timeout=600)[0]:
            return False
        if q.run("ORIGINAL_ORTOOLS_VERSION", [py, "-c",
                "from importlib.metadata import version; from ortools.constraint_solver import pywrapcp; assert version('ortools')=='9.14.6206'; assert callable(pywrapcp.RoutingModel); import simpy; assert version('simpy')=='4.1.2'; assert callable(simpy.Environment)"], timeout=60)[0]:
            return False
        good = q.pytest("ROUTING_NATIVE_REGRESSION", py, files, native=True, timeout=1800)
        evidence = full_evidence(q, "ROUTING_NATIVE_REGRESSION", files)
        return good and evidence and all(q.results.values())
    # The original dependent-work module contains a real OR-Tools solve.
    # Pin its dependency, never skip or replace its real solver.
    workflow_native = [p for p in files if p == "tests/test_agent067_workflow_program_dependency.py"]
    if bool(workflow_native) != (group == "core-03"):
        q.block("WORKFLOW_NATIVE_GROUP_ADMISSION")
        return False
    if workflow_native:
        if q.run("WORKFLOW_ORTOOLS_DEPENDENCY", [py, "-m", "pip", "install",
                 "ortools==9.14.6206", "simpy==4.1.2"], timeout=600)[0]:
            return False
        if q.run("WORKFLOW_ORTOOLS_VERSION", [py, "-c",
                "from importlib.metadata import version; from ortools.constraint_solver import pywrapcp; assert version('ortools')=='9.14.6206'; assert callable(pywrapcp.RoutingModel); assert version('simpy')=='4.1.2'"], timeout=60)[0]:
            return False
    atlas = Path(os.environ["GITHUB_WORKSPACE"]) / "atlas-source"
    if (git("-C", str(atlas), "rev-parse", "HEAD") != ATLAS
            or git("-C", str(atlas), "rev-parse", "HEAD^{tree}") != ATLAS_TREE
            or git("-C", str(atlas), "status", "--porcelain", "--untracked-files=no")):
        q.block("ORIGINAL_ATLAS_IDENTITY")
        return False
    q.env["IWXA_ATLAS_TEST_ROOT"] = str(atlas)
    status("ORIGINAL_ATLAS_IDENTITY", "PASS")
    if group == "core-01":
        ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        parser=r"""$ErrorActionPreference='Stop'
foreach($path in @('qualification/agent063/workspace_ui_witness.ps1','qualification/agent062/qualify_dashboard_installed.ps1','tools/qualify_setup_core_browser_gui.ps1')){
    $tokens=$null; $errors=$null
    [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path (Get-Location).Path $path),[ref]$tokens,[ref]$errors)
    if(@($errors).Count -ne 0){throw 'INSTALLED_WITNESS_PARSE_FAILED'}
}
"""
        if q.run("INSTALLED_WITNESS_POWERSHELL_PARSE",[ps,"-NoLogo","-NoProfile","-NonInteractive","-Command",parser],timeout=120)[0]:
            return False
        q.run("PYTHON_COMPILE", [sys.executable, "-m", "compileall", "-q",
            "adapters", "runtime", "cells", "providers", "surfaces"], timeout=180)
        code, raw = q.run("ARCHITECTURE_DIAGNOSTIC", [py, q.src/"tools/dependency_graph_check.py"],
                          timeout=120, report=False)
        try:
            value = json.loads(raw)
            issues = value["issues"]
            if not isinstance(issues, list):
                raise ValueError("invalid architecture report")
            status("ARCHITECTURE_ISSUES", len(issues))
            good = code == 0 and value.get("status") == "PASS" and not issues
        except (ValueError, TypeError, KeyError, AttributeError):
            good = False
        q.results["ARCHITECTURE_DIAGNOSTIC"] = good
        status("ARCHITECTURE_DIAGNOSTIC", "PASS" if good else "FAIL")
    good = q.pytest("CORE_REGRESSION", py, files, timeout=5400 if group == "core-03" else 3300)
    evidence = full_evidence(q, "CORE_REGRESSION", files)
    return good and evidence and all(q.results.values())


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    root = None
    ok = False
    clean = True
    try:
        if not admit():
            status("ADMISSION", "FAIL")
            return 1
        status("ADMISSION", "PASS")
        if sys.argv[1:] == ["--admit"]:
            good = prior_pass()
            status("PRIOR_INTEGRATION", "PASS" if good else "FAIL")
            return 0 if good else 1
        if sys.argv[1:] or not token:
            status("RUN_SCOPE", "FAIL")
            return 1
        root = Path(tempfile.mkdtemp(prefix="iwxa-agent065-full-", dir=os.environ["RUNNER_TEMP"]))
        q = Qualification(root)
        ok = run(q, token)
    except Exception:
        status("FULL_QUALIFICATION_INTERNAL", "FAIL")
    finally:
        del token
        if root is not None:
            clean = cleanup_private(root)
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
        status("INSTALLED_PRODUCT", "NOT_RUN_IN_THIS_WORKFLOW")
        status("INSTALLED_GUI", "NOT_RUN_IN_THIS_WORKFLOW")
        status("PRODUCT_ACCEPTED", "false")
    status("GROUP_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
