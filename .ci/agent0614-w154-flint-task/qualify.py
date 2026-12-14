"""Bounded original Exchange source qualification. No private output publication."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PIN = {
    "agent": "0b15ec2a21cbcde7a58419a4ef616701e99b6a7b",
    "agentTree": "2d02506e23c66a85432bf47e4a6a574b2c611e72",
    "scope": "AGENT0614_W154_FLINT_TASK_SOURCE_ONLY",
    "publish": False,
    "productAccepted": False,
    "independentAccepted": False,
}
REQUEST = ".github/ci-requests/agent0614-w154-flint-task.json"
PREFIX = "refs/heads/ci/once/agent0614-w154-flint-task/"
HELPERS = {
    "qualify.py": "3fe0f376b6cffbf8705113b12005e96d75991833",
    "public_lock.py": "8024b3ed6442ea87adb7656f28f4c3994f2c5e7b",
    "failure_coordinates.py": "8f45754fdb2d7b4a448373fa055028e2c7db23f1",
    "report_evidence.py": "12016a7c57b55ec7827cea95509b05fe28c647f9",
}
PYTHON_GROUPS = [
    ("W15_WITNESS", ["tests/test_iwxa_working_package_preview.py",
        "tests/test_iwxa_working_package_interaction.py"], 41),
    ("W152_REFERENCES", ["tests/test_iwxa_working_package_references.py"], 24),
    ("W153_SCHEMA", ["tests/test_iwxa_schema_dependency_readback.py"], 27),
    ("W153_PROGRAM_READBACK", ["tests/test_w153_program_dependency_readback.py"], 26),
    ("U01_SURFACE_REGRESSION", ["tests/test_public_program_composition.py"], 44),
    ("U01_OWNER_REGRESSION", ["tests/test_u01_u03_host_integration.py"], 29),
    ("FLINT_OWNER_REGRESSION", ["tests/test_flint_u01_route.py"], 7),
    ("W153_RESOURCE_READBACK", ["tests/test_w153_flint_resources.py"], 30),
    ("FLINT_SUPPLY_REGRESSION", ["tests/test_flint_chart_supply.py", "tests/test_flint_professional_lifecycle.py"], 21),
    ("W153_MESA_READBACK", ["tests/test_w153_mesa_resources.py"], 29),
    ("MESA_OWNER_PROBE_REGRESSION", ["tests/test_mesa_live_dependency_probe.py"], 6),
    ("W153_VERSION_API_READBACK", ["tests/test_w153_modeling_version_resources.py"], 100),
    ("W153_GRAPHICS_ENGINE_READBACK", ["tests/test_w153_graphics_engine_resources.py"], 24),
    ("W153_GRAPHICS_MODEL_READBACK", ["tests/test_w153_graphics_model_resources.py"], 63),
    ("W154_PACKAGE_MATERIAL", ["tests/test_w154_working_package_material.py"], 27),
    ("W154_OPERATION_PREVIEW", ["tests/test_w154_package_operation_preview.py"], 55),
    ("W155_MODELING_PREVIEW", ["tests/test_w155_package_modeling_preview.py"], 136),
    ("RUST4PM_CONFORMANCE_OWNER", ["tests/test_agent065_modeling_conformance.py"], 10),
    ("P03_REGRESSION", ["tests/test_p03_iwxa_exchange.py",
        "tests/test_p03_real_core_session.py", "tests/test_meta_harness_acp_exchange.py"], 44),
    ("P02_REGRESSION", ["tests/test_t2_domain_exchange_v1.py",
        "tests/test_t2_domain_file_bridge.py", "tests/test_t2_domain_atomic_workspace.py",
        "tests/test_t2_domain_receipt_match.py"], 52),
    ("INTERACTION_REGRESSION", ["tests/cells/test_interaction_surface.py"], 108),
    ("WORKSPACE_SESSION_REGRESSION", ["tests/test_work_areas_interaction.py",
        "tests/test_workspace_composer_integration.py", "tests/test_session_runtime_state_transaction.py",
        "tests/test_session_runtime_long_paths.py", "tests/test_state_bundle_journal.py"], 137),
    ("W16_ATLAS_REGRESSION", ["tests/test_workspace_context_bridge.py"], 15),
    ("W16_PROMPT_REGRESSION", ["tests/test_prompt_assembly_bounded_source_reads.py"], 12),
    ("T4_PREPARATION_REGRESSION", ["tests/test_t4_research_catalog.py","tests/test_t4_readback_packets.py","tests/test_t4_verified_prefix.py"], 45),
    ("T4_SCHEMA_READBACK_REGRESSION", ["tests/test_t4_automation_task_readback.py","tests/test_t4_latest_projection_schema_readback.py"], 20),
    ("T4_SHORT_QUANTITIES", ["tests/test_t4_quantities_tool.py"], 9),
    ("T4_DISCOVERY_REGRESSION", ["tests/test_freeserp_agent_preview.py","tests/test_crossref_agent_tool_runtime.py"], 47),
    ("CORE_TASK_SCHEMA_REGRESSION", ["tests/test_agent069_task_schema_memo.py"], 10),
    ("CORE_AUDIT_SCOPE_REGRESSION", ["tests/test_agent069_audit_scope.py"], 18),
    ("NATIVE_OWNER_BYTE_REGRESSION", ["tests/test_agent0613_native_owner_exact_bytes.py"], 7),
]
NODE_FILES = ["tests/iwxa-working-package-preview.test.mjs",
    "tests/meta-harness-exchange-readback.test.mjs",
    "tests/t2-domain-composer-readback.test.mjs",
    "tests/interaction-response-deadline.test.mjs",
    "tests/working-package-material-editor.test.mjs",
    "tests/public-program-result-readback.test.mjs"]
T4_UI_FILES = ["tests/research-followup-control.test.mjs","tests/combined-research-control.test.mjs","tests/web-research-entry.test.mjs","tests/tools-read-execution-route.test.mjs","tests/task-composer-workspace.test.mjs","tests/browser-pane-model.test.mjs","tests/research-quantity-control.test.mjs","tests/workbench-workspace-refresh.test.mjs","tests/workspace-navigation-integration.test.mjs","tests/workspace-navigation.test.mjs","tests/preview-dock-model.test.mjs","tests/agent062-v8-progressive-ux.test.mjs"]
GRAPH_CATALOGUE = re.compile(r"tests/test_(?:graph_[A-Za-z0-9_]+|fc6_graph_[A-Za-z0-9_]+|fc6_daily_driver_graph_binding_m10)\.py\Z")
DESKTOP_PINS = {"package.json": "777e29e6760c61b51a1c54bda0fcd190458e4ce4",
    "package-lock.json": "a698c870571ac6ea9cc4091e764b8763e5baaf23"}


def status(key, value):
    print(key + "=" + str(value), flush=True)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, encoding="utf-8").strip()


def admit():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref = os.environ["GITHUB_REF"]
    if (os.environ.get("GITHUB_REPOSITORY") != "Faust-S/Center"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or not ref.startswith(PREFIX)):
        return False
    parent = ref[len(PREFIX):]
    head = git("rev-parse", "HEAD")
    return (bool(re.fullmatch("[0-9a-f]{40}", parent))
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ["GITHUB_SHA"]
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST
            and not git("status", "--porcelain", "--untracked-files=no")
            and json.loads(Path(REQUEST).read_text(encoding="utf-8")) == {**PIN, "prepared_sha": parent}
            and all(git("rev-parse", "HEAD:.ci/agent065-modeling/" + path) == sha
                    for path, sha in HELPERS.items()))


def groups(files):
    graph = sorted(p for p in files if GRAPH_CATALOGUE.fullmatch(p))
    history = [p for p in graph if p.endswith("/test_graph_history_persistent_cycle.py")]
    continuation = [p for p in graph if p.endswith("/test_graph_saved_result_real_cycle.py")]
    rest = [p for p in graph if p not in history and p not in continuation]
    if (len(graph), len(set(graph)), len(history), len(continuation), len(rest)) != (47, 47, 1, 1, 45):
        raise ValueError("GRAPH_CATALOGUE_SCOPE")
    stages = PYTHON_GROUPS + [("HISTORY_PERSISTENT", history, 1),
                             ("CONTINUATION_CYCLE", continuation, 2),
                             ("GRAPH_REGRESSION", rest, 821)]
    catalogue = [p for _, paths, _ in stages for p in paths]
    catalogue += ["desktop/" + p for p in NODE_FILES + T4_UI_FILES]
    if len(catalogue) != 111 or len(set(catalogue)) != 111 or any(files.count(p) != 1 for p in catalogue):
        raise ValueError("CATALOGUE_SCOPE")
    return stages


def strict_count(report, expected):
    cases = list(ET.parse(report).iter("testcase"))
    return bool(cases) and (expected is None or len(cases) == expected) and all(
        c.find(k) is None for c in cases for k in ("failure", "error", "skipped"))


def desktop_identity(desktop):
    for path, expected in DESKTOP_PINS.items():
        raw = (desktop / path).read_bytes()
        actual = hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest()
        if actual != expected:
            return False
    lock = json.loads((desktop / "package-lock.json").read_bytes())
    return all(not key or (isinstance(value.get("resolved"), str)
        and value["resolved"].startswith("https://registry.npmjs.org/")
        and isinstance(value.get("integrity"), str) and value["integrity"])
        for key, value in lock["packages"].items())



# Fixed numeric evidence only, from the synthetic source workload. Never
# print XML, test identities, paths, messages, or arbitrary property names.
def scaled_workspace_evidence(report):
    pages = ("first_page", "warm_first_page", "second_page", "last_page",
             "no_match", "other_area", "restart_first_page")
    bounds = {key: (1, 10**13) for key in
              ("session_reopen_ns", "cold_catalog_ns", "area_switch_ns")}
    for page, count in zip(pages, (25, 25, 25, 10, 50, 5, 25)):
        bounds[page + "_ns"] = (1, 10**13)
        bounds[page + "_task_reads"] = (count, count)
        bounds[page + "_result_file_bytes"] = (1, 10**7)
        bounds[page + "_response_bytes"] = (1, 16000)
    allowed = {"w16_source_" + key: (key, low, high)
               for key, (low, high) in bounds.items()}
    observed = {}
    witnesses = []
    for case in ET.parse(report).iter("testcase"):
        props = [p for p in case.findall("./properties/property")
                 if p.get("name", "").startswith("w16_source_")]
        if props:
            if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
                return False
            witnesses.append(props)
    if len(witnesses) != 1:
        return False
    for prop in witnesses[0]:
        name, value = prop.get("name", ""), prop.get("value", "")
        if name not in allowed or name in observed or not re.fullmatch(r"[0-9]{1,14}", value):
            return False
        key, low, high = allowed[name]
        number = int(value)
        if not low <= number <= high:
            return False
        observed[name] = number
    if set(observed) != set(allowed):
        return False
    for name, (key, _, _) in allowed.items():
        status("W16_SOURCE_" + key.upper(), observed[name])
    return True


def atlas_portfolio_evidence(report):
    # Only fixed numeric evidence from the synthetic portfolio is public.
    bounds = {
        "projects": (20, 20), "work_items": (10000, 10000),
        "archive_bytes": (1, 32 * 1024**2), "preview_rows": (640, 640),
        "context_bytes": (1, 2048), "blocked_owner_reads": (0, 0),
        "peak_traced_bytes": (1, 2**31),
    }
    for label in ("preview", "search", "select", "observe"):
        bounds[label + "_ns"] = (1, 10**13)
        bounds[label + "_response_bytes"] = (1, 200000 if label == "preview" else 16384)
    allowed = {"w16_atlas_" + key: (key, low, high)
               for key, (low, high) in bounds.items()}
    witnesses = []
    for case in ET.parse(report).iter("testcase"):
        props = [p for p in case.findall("./properties/property")
                 if p.get("name", "").startswith("w16_atlas_")]
        if props:
            if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
                return False
            witnesses.append(props)
    if len(witnesses) != 1:
        return False
    observed = {}
    for prop in witnesses[0]:
        name, value = prop.get("name", ""), prop.get("value", "")
        if name not in allowed or name in observed or not re.fullmatch(r"[0-9]{1,14}", value):
            return False
        key, low, high = allowed[name]
        number = int(value)
        if not low <= number <= high:
            return False
        observed[name] = number
    if set(observed) != set(allowed):
        return False
    for name, (key, _, _) in allowed.items():
        status("W16_ATLAS_" + key.upper(), observed[name])
    return True


def prompt_source_evidence(report):
    # Fixed numeric evidence from the synthetic prompt-read workload only.
    bounds = {
        "budget_chars": (70000, 70000), "source_chars": (70000, 70000),
        "source_files": (10, 10), "opened_sources": (2, 2),
        "corpus_bytes": (9441280, 9441280), "read_bytes": (70000, 524287),
        "bytes": (70000, 200000), "assemble_ns": (1, 10**13),
    }
    allowed = {"w16_prompt_" + key: (key, low, high)
               for key, (low, high) in bounds.items()}
    witnesses = []
    for case in ET.parse(report).iter("testcase"):
        props = [p for p in case.findall("./properties/property")
                 if p.get("name", "").startswith("w16_prompt_")]
        if props:
            if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
                return False
            witnesses.append(props)
    if len(witnesses) != 1:
        return False
    observed = {}
    for prop in witnesses[0]:
        name, value = prop.get("name", ""), prop.get("value", "")
        if name not in allowed or name in observed or not re.fullmatch(r"[0-9]{1,14}", value):
            return False
        key, low, high = allowed[name]
        number = int(value)
        if not low <= number <= high:
            return False
        observed[name] = number
    if set(observed) != set(allowed):
        return False
    for name, (key, _, _) in allowed.items():
        status("W16_PROMPT_" + key.upper(), observed[name])
    return True


def retained_history_evidence(report):
    # Only fixed numeric properties of the synthetic history witness.
    bounds = {
        "revisions": (50, 50), "archive_bytes": (1, 50 * 32 * 1024**2),
        "catalog_ns": (1, 10**13), "catalog_bytes": (1, 256000),
        "catalog_owner_reads": (0, 0), "read_all_ns": (1, 10**13),
        "read_all_owner_reads": (50, 50), "attest_ns": (1, 10**13),
        "attest_owner_reads": (2, 2), "selected_material_bytes": (72, 72),
    }
    allowed = {"w16_history_" + key: (key, low, high)
               for key, (low, high) in bounds.items()}
    witnesses = []
    for case in ET.parse(report).iter("testcase"):
        props = [p for p in case.findall("./properties/property")
                 if p.get("name", "").startswith("w16_history_")]
        if props:
            if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")):
                return False
            witnesses.append(props)
    if len(witnesses) != 1:
        return False
    observed = {}
    for prop in witnesses[0]:
        name, value = prop.get("name", ""), prop.get("value", "")
        if name not in allowed or name in observed or not re.fullmatch(r"[0-9]{1,14}", value):
            return False
        key, low, high = allowed[name]
        number = int(value)
        if not low <= number <= high:
            return False
        observed[name] = number
    if set(observed) != set(allowed):
        return False
    for name, (key, _, _) in allowed.items():
        status("W16_HISTORY_" + key.upper(), observed[name])
    return True


def desktop_check(q):
    from report_evidence import node_counts, node_accepted
    desktop = q.src / "desktop"
    node, npm = shutil.which("node"), shutil.which("npm.cmd")
    if not node or not npm:
        status("NODE_TOOLCHAIN", "FAIL")
        return False
    npmcli = Path(npm).parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
    version, value = q.run("NODE_VERSION", [node, "--version"], report=False)
    ready = version == 0 and value.strip() == "v22.16.0" and npmcli.is_file()
    status("NODE_TOOLCHAIN", "PASS" if ready else "FAIL")
    if not ready or not desktop_identity(desktop):
        status("DESKTOP_LOCK_IDENTITY", "FAIL")
        return False
    status("DESKTOP_LOCK_IDENTITY", "PASS")
    if q.run("DESKTOP_NPM_CI", [node, npmcli, "ci", "--ignore-scripts", "--no-audit", "--no-fund",
            "--registry=https://registry.npmjs.org"], cwd=desktop, timeout=900)[0] != 0:
        return False
    locked = desktop_identity(desktop)
    status("DESKTOP_LOCK_AFTER_CI", "PASS" if locked else "FAIL")
    if not locked:
        return False
    tsc = desktop / "node_modules" / "typescript" / "bin" / "tsc"
    types = q.run("EXCHANGE_TYPECHECK", [node, tsc, "--noEmit", "--strict", "--skipLibCheck",
        "--target", "ES2022", "--lib", "DOM,ES2022", "--module", "ESNext", "--moduleResolution", "Bundler",
        "--jsx", "react-jsx", "--allowSyntheticDefaultImports", "src/iwxa-exchange-control.tsx",
        "src/runtime-client/interaction.ts", "src/workbench.tsx",
        "src/modeling-native-build.d.ts", "src/modeling-native-css.d.ts"], cwd=desktop, timeout=600)[0] == 0
    code, out = q.run("EXCHANGE_NODE", [node, "--test", "--test-reporter=tap", *NODE_FILES],
        cwd=desktop, timeout=600, report=False)
    counts = node_counts(out)
    if counts is not None:
        for k, v in counts.items():
            status("EXCHANGE_NODE_" + k.upper(), v)
    ok = node_accepted(code, True, counts) and counts["tests"] == 488
    status("EXCHANGE_NODE_EXACT", "PASS" if ok else "FAIL")
    if not ok:
        # Publish only TAP ordinal, case name hash and pinned source coordinates.
        # Never publish private test names, messages, raw paths or source.
        from failure_coordinates import coordinate
        active = False
        emitted = 0
        for line in out.splitlines():
            case = re.fullmatch(r"not ok ([0-9]{1,8}) - (.{1,4096})", line)
            if case:
                active = True
                if emitted < 64:
                    status("EXCHANGE_NODE_FAILED_ORDINAL", case[1])
                    status("EXCHANGE_NODE_FAILED_CASE_SHA256", hashlib.sha256(case[2].encode("utf-8")).hexdigest())
                    emitted += 1
                continue
            if re.match(r"^(?:ok |not ok |# Subtest:)", line):
                active = False
            if active and emitted < 64:
                match = re.fullmatch(r"\s*location: ['\"]?(.+?):([0-9]{1,8}):([0-9]{1,8})['\"]?\s*", line)
                if not match:
                    match = re.fullmatch(r"\s*at .*?\((.+?):([0-9]{1,8}):([0-9]{1,8})\)\s*", line)
                if match:
                    value = coordinate(match[1], match[2], match[3], q.src, q.coordinates, cwd="desktop")
                    if value:
                        status("EXCHANGE_NODE_FAILED_COORDINATE", value)
                        emitted += 1
        q.diagnostics("EXCHANGE_NODE", out)
    t4_code, t4_out = q.run("T4_UI_NODE", [node, "--test", "--test-reporter=tap", *T4_UI_FILES],
        cwd=desktop, timeout=600, report=False)
    t4_counts = node_counts(t4_out)
    if t4_counts is not None:
        for key, value in t4_counts.items():
            status("T4_UI_NODE_" + key.upper(), value)
    t4_ok = node_accepted(t4_code, True, t4_counts) and t4_counts["tests"] == 188
    status("T4_UI_NODE_EXACT", "PASS" if t4_ok else "FAIL")
    if not t4_ok:
        q.node_locations(t4_out)
        q.diagnostics("T4_UI_NODE", t4_out)
    full_code, full_output = q.run("INTEGRATED_DESKTOP_TYPECHECK", [node, tsc, "--noEmit", "--pretty", "false"],
        cwd=desktop, timeout=600)
    if full_code:
        for match in re.finditer(r"(?m)^([^\r\n]+)\((\d{1,7}),(\d{1,5})\): error (TS[0-9]{4,5}):", full_output):
            location = q.coordinate(match[1], match[2], match[3], cwd="desktop")
            if location:
                status("INTEGRATED_TYPECHECK_LOCATION", match[4] + ":" + location)
    build = q.run("INTEGRATED_CORE_VITE", [node, desktop / "node_modules" / "vite" / "bin" / "vite.js",
        "build", "--mode", "core-only"], cwd=desktop, timeout=600)[0] == 0
    final_lock = desktop_identity(desktop)
    status("DESKTOP_LOCK_FINAL", "PASS" if final_lock else "FAIL")
    tracked = q.run("INTEGRATED_TRACKED_CLEAN", ["git", "diff", "--quiet", "HEAD", "--"])[0] == 0
    return types and ok and t4_ok and full_code == 0 and build and final_lock and tracked


DIAGNOSTIC = "qualification/agent0614/test_graphics_weight_stability_diagnostic.py"
BLOBS = {
    "tests/test_w153_graphics_model_resources.py": "33b21d486b47203d06ef643677404e30077f0e80",
    DIAGNOSTIC: "54526b16c26356dd88a726ed0e79c98eac027721",
    "runtime/graphics_weight_readback.py": "7d344f27850c40952279ffccb78da530df3759c7",
}
BOUNDS = {
    "profile": (1, 4), "sample": (0, 63), "state": (0, 3),
    "reason": (0, 99), "line": (0, 180), "winerror": (0, 4390),
    "role": (0, 8), "identity_mask": (0, 31), "same_view_mask": (0, 31),
}
REASONS = set(range(14)) | {99}
WINERRORS = {0, 2, 3, 5, 32, 33, 80, 87, 122, 123, 206, 267, 999, 4390}


def diagnostic_evidence(report):
    cases = list(ET.parse(report).iter("testcase"))
    if len(cases) != 256:
        return False
    seen = set()
    failed = []
    histogram = {}
    stable_ctime_view_differences = 0
    for case in cases:
        values = {}
        for prop in case.findall("./properties/property"):
            name = prop.get("name", "")
            if not name.startswith("gfx_diag_"):
                continue
            key = name[len("gfx_diag_"):]
            raw = prop.get("value", "")
            if key not in BOUNDS or key in values or not re.fullmatch(r"[0-9]{1,4}", raw):
                return False
            n = int(raw)
            low, high = BOUNDS[key]
            if not low <= n <= high:
                return False
            values[key] = n
        if set(values) != set(BOUNDS) or values["reason"] not in REASONS or values["winerror"] not in WINERRORS:
            return False
        pair = (values["profile"], values["sample"])
        if pair in seen or case.find("skipped") is not None:
            return False
        seen.add(pair)
        bad = case.find("failure") is not None or case.find("error") is not None
        if not bad:
            if (values["state"] != 1 or any(values[k] for k in (
                    "reason", "line", "winerror", "role", "same_view_mask"))
                    or values["identity_mask"] not in (0, 16)):
                return False
            stable_ctime_view_differences += values["identity_mask"] == 16
        if bad:
            failed.append(values)
            key = (values["state"], values["reason"], values["line"], values["winerror"],
                   values["role"], values["identity_mask"], values["same_view_mask"])
            histogram[key] = histogram.get(key, 0) + 1
    if seen != {(p, s) for p in range(1, 5) for s in range(64)}:
        return False
    status("GRAPHICS_DIAGNOSTIC_SAMPLES", len(seen))
    status("GRAPHICS_DIAGNOSTIC_FAILURES", len(failed))
    status("GRAPHICS_STABLE_CTIME_VIEW_DIFFERENCES", stable_ctime_view_differences)
    for profile in range(1, 5):
        status("GRAPHICS_DIAGNOSTIC_PROFILE_" + str(profile) + "_FAIL", sum(
            v["profile"] == profile for v in failed))
    for key, n in sorted(histogram.items()):
        status("GRAPHICS_DIAGNOSTIC_CLASS", ":".join(map(str, (*key, n))))
    # Bounded individual examples; every outcome contributes to counts/classes.
    for values in failed[:32]:
        status("GRAPHICS_DIAGNOSTIC_SAMPLE", ":".join(str(values[k]) for k in BOUNDS))
    return True


def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    del token
    for path, blob in BLOBS.items():
        if path not in q.files or git("-C", str(q.src), "rev-parse", "HEAD:" + path) != blob:
            status("GRAPHICS_DIAGNOSTIC_SOURCE_IDENTITY", "FAIL")
            return False
    status("GRAPHICS_DIAGNOSTIC_SOURCE_IDENTITY", "PASS")
    stages = groups(q.files)
    status("PYTHON_MODULES", sum(len(files) for _, files, _ in stages))
    status("NODE_MODULES", len(NODE_FILES) + len(T4_UI_FILES))
    catalogue = [p for _, files, _ in stages for p in files] + ["desktop/" + p for p in NODE_FILES + T4_UI_FILES]
    status("CATALOGUE_SHA256", hashlib.sha256("\n".join(catalogue).encode()).hexdigest())
    py = q.venv("exchangeqa", ["requirements-ci.txt"])
    ok = py is not None
    if py is not None:
        for i, (label, files, expected) in enumerate(stages):
            base = q.root / ("p" + str(i))
            q.env["PYTEST_ADDOPTS"] = '--basetemp="' + str(base) + '"'
            if label == "T4_SHORT_QUANTITIES":
                q.env["PYTEST_ADDOPTS"] += ' -k "not test_extended_core_research_history_restart"'
            passed = q.pytest(label, py, files, timeout=1500)
            try:
                exact = strict_count(q.logs / (label + ".xml"), expected)
            except (OSError, ET.ParseError):
                exact = False
            status(label + "_ALL_PASS", "PASS" if exact else "FAIL")
            ok = ok and passed and exact
            if label == "W154_PACKAGE_MATERIAL":
                try:
                    measured = passed and exact and retained_history_evidence(q.logs / (label + ".xml"))
                except (OSError, ET.ParseError, ValueError):
                    measured = False
                status("W16_HISTORY_METRICS", "PASS" if measured else "FAIL")
                ok = ok and measured
            if label == "WORKSPACE_SESSION_REGRESSION":
                try:
                    measured = passed and exact and scaled_workspace_evidence(q.logs / (label + ".xml"))
                except (OSError, ET.ParseError, ValueError):
                    measured = False
                status("W16_SOURCE_METRICS", "PASS" if measured else "FAIL")
                ok = ok and measured
            if label == "W16_ATLAS_REGRESSION":
                try:
                    measured = passed and exact and atlas_portfolio_evidence(q.logs / (label + ".xml"))
                except (OSError, ET.ParseError, ValueError):
                    measured = False
                status("W16_ATLAS_METRICS", "PASS" if measured else "FAIL")
                ok = ok and measured
            if label == "W16_PROMPT_REGRESSION":
                try:
                    measured = passed and exact and prompt_source_evidence(q.logs / (label + ".xml"))
                except (OSError, ET.ParseError, ValueError):
                    measured = False
                status("W16_PROMPT_METRICS", "PASS" if measured else "FAIL")
                ok = ok and measured
        q.env["PYTEST_ADDOPTS"] = '--basetemp="' + str(q.root / "p-gfx") + '"'
        repeated = q.pytest("GRAPHICS_STABILITY_DIAGNOSTIC", py, [DIAGNOSTIC], timeout=1200)
        try:
            evidence = diagnostic_evidence(q.logs / "GRAPHICS_STABILITY_DIAGNOSTIC.xml")
        except (OSError, ET.ParseError, ValueError, TypeError):
            evidence = False
        status("GRAPHICS_DIAGNOSTIC_EVIDENCE", "PASS" if evidence else "FAIL")
        ok = ok and repeated and evidence
    desktop_ok = desktop_check(q)
    return ok and desktop_ok


def main():
    token = os.environ.pop("IWXA_TEMP_READ_TOKEN", "")
    root = None
    cleanup = None
    ok = False
    clean = True
    try:
        if not admit() or os.name != "nt" or sys.version_info[:2] != (3, 12):
            status("ADMISSION", "FAIL")
            return 1
        status("ADMISSION", "PASS")
        if sys.argv[1:] == ["--admit"]:
            return 0
        if sys.argv[1:] or not token:
            status("RUN_SCOPE", "FAIL")
            return 1
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent065-modeling"))
        from qualify import Qualification, cleanup_private
        cleanup = cleanup_private
        root = Path(tempfile.mkdtemp(prefix="iwxa-agent065-w154ft-", dir=os.environ["RUNNER_TEMP"]))
        ok = run(Qualification(root), token)
    except Exception:
        status("QUALIFICATION_INTERNAL", "FAIL")
    finally:
        del token
        if root is not None:
            try:
                clean = cleanup(root) if cleanup is not None else False
            except Exception:
                clean = False
            status("PRIVATE_CLEANUP", "PASS" if clean else "FAIL")
        status("NATIVE_EXCHANGE", "NOT_RUN")
        status("REAL_INFERENCE", "NOT_RUN")
        status("INSTALLED", "NOT_RUN")
        status("PRODUCT_ACCEPTED", "false")
    status("W154_FLINT_TASK_SOURCE_QUALIFICATION", "PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1


if __name__ == "__main__":
    sys.exit(main())
