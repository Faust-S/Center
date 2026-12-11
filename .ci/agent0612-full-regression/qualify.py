"""Accumulated qualification, no installer release or private artefacts."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING
from release_gate import OCR_MODULE, ocr_gate

PIN = json.loads(r'''{"agent":"a97b64bd5e878b9605a6fd3d285feb9bdb87d4e2","agentTree":"f825cea67dc3a75335d5b053ae7b539310c7f9d2","source_run":48821295534,"native_run":48825481437,"scope":"AGENT0612_FULL_ACCUMULATED_REGRESSION_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
REQUEST = ".github/ci-requests/agent0612-full-regression.json"
PREFIX = "refs/heads/ci/once/agent0612-full-regression/"
ATLAS = "6fa3389e1f3cac3fe23eaac851c25a0367aed7e3"
ATLAS_TREE = "749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1"
ROUTING_ORDINALS = (108, 109, 110, 111, 116)
OCR_ORDINAL = 163
SHARDS = 10


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL,
                                   encoding="utf-8").strip()


def admit():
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
                == {**PIN, "prepared_sha": parent})


def partition(files):
    catalogue = [p for p in files if re.fullmatch(
        r"tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py", p)]
    core = [p for p in catalogue if not MODELING.fullmatch(p)]
    modeling = [p for p in catalogue if MODELING.fullmatch(p)]
    if (len(catalogue), len(core), len(modeling)) != (687, 663, 24):
        raise ValueError("FULL_CATALOGUE_ADMISSION")
    routing = [core[i - 1] for i in ROUTING_ORDINALS]
    ocr = [core[OCR_ORDINAL - 1]]
    if ocr != [OCR_MODULE]:
        raise ValueError("OCR_ORDINAL_CHANGED")
    ordinary = [p for p in core if p not in routing and p not in ocr]
    result = {f"core-{i+1:02}": ordinary[i::SHARDS] for i in range(SHARDS)}
    result.update(modeling=modeling, routing=routing, ocr=ocr)
    flattened = [p for group in result.values() for p in group]
    if (len(ordinary) != 657 or len(flattened) != 687
            or len(set(flattened)) != 687 or set(flattened) != set(catalogue)
            or sorted(len(result[f"core-{i+1:02}"]) for i in range(SHARDS)) != [65]*3+[66]*7):
        raise ValueError("FULL_PARTITION_ADMISSION")
    return result


def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    if sys.version_info[:2] != (3, 12):
        q.block("PYTHON_BASELINE")
        return False
    groups = partition(q.files)
    status("FULL_CATALOGUE_ADMISSION", "PASS")
    status("PYTHON_CATALOGUE", sum(map(len, groups.values())))
    manifest = "\n".join(f"{name}:{p}" for name, group in groups.items() for p in group)
    status("FULL_PARTITION_SHA256", hashlib.sha256(manifest.encode()).hexdigest())
    group = os.environ.get("QUALIFICATION_GROUP", "")
    if group == "desktop":
        return q.desktop()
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
    if group == "ocr":
        return ocr_gate(q)
    if group == "modeling":
        py = q.venv("modelqa", ["requirements-ci.txt", "qualification/modeling-preparation/requirements.txt"])
        if py is None:
            return False
        code, _ = q.run("NATIVE_VERSION_CHECK", [py, "-c",
            "from importlib.metadata import version; from tempfile import TemporaryDirectory; from adapters.modeling.mesa_live_dependencies import prepare_native_environment,require_native_dependencies; scratch=TemporaryDirectory(); prepare_native_environment(scratch.name); require_native_dependencies(scratch.name); import mesa,simpy,r4pm,solara; pins={'mesa':'3.5.2','simpy':'4.1.2','r4pm':'0.6.2','solara':'1.66.3','solara-ui':'1.66.3','solara-server':'1.66.3','solara-assets2':'1.1.0'}; assert all(version(k)==v for k,v in pins.items()); scratch.cleanup()"], timeout=120)
        if code:
            return False
        q.pytest("MODELING_NATIVE_REGRESSION", py, files, native=True, timeout=2400)
        return all(q.results.values())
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
        q.pytest("ROUTING_NATIVE_REGRESSION", py, files, native=True, timeout=1800)
        return all(q.results.values())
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
    q.pytest("CORE_REGRESSION", py, files, timeout=3300)
    return all(q.results.values())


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
        root = Path(tempfile.mkdtemp(prefix="iwxa-agent065-full-", dir=os.environ["RUNNER_TEMP"]))
        q = Qualification(root)
        ok = run(q, token)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        status("FULL_QUALIFICATION_INTERNAL", "FAIL")
    finally:
        del token
        if root is not None:
            clean = cleanup_private(root)
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
        status("INSTALLED_GUI", "NOT_RUN_IN_THIS_WORKFLOW")
        status("PRODUCT_ACCEPTED", "false")
    status("GROUP_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
