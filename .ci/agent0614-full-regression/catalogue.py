"""Validate the private exact regression inventory without publishing it."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tomllib

PYTHON_TEST = re.compile(r"tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py")
DESKTOP_TEST = re.compile(r"desktop/.*(?:\.test\.[cm]?js|\.spec\.[cm]?js)")
MODELING = re.compile(r"tests/test_(?:modeling_.*|mesa_live_.*|mesa_ordinary_native_regression|agent065_modeling_.*)\.py")
SHA = re.compile(r"[0-9a-f]{40}")
CORE = tuple(f"core-{n:02}" for n in range(1, 11))
SIZES = dict(zip(CORE, [71]*6 + [70]*4)) | {"modeling": 24, "routing": 5, "ocr": 1}
OCR = "tests/test_agent06_pdf_ocr_direct_real_e2e.py"
WORKFLOW = "tests/test_agent067_workflow_program_dependency.py"
CATALOGUE = "qualification/agent0614/windows-regression-catalogue.json"
VERSION = "0.6.14"


def require(ok):
    if not ok:
        raise ValueError("FULL_CATALOGUE_ADMISSION")


def blob_id(raw):
    return hashlib.sha1(("blob " + str(len(raw)) + "\0").encode("ascii") + raw).hexdigest()


def manifest_digest(paths):
    return hashlib.sha256("\n".join(paths).encode("utf-8")).hexdigest()


def validate_catalogue(plan, blobs, subject, routing_digest):
    require(plan.get("schema") == "iwxa.agent0614.windows-regression-catalogue/1")
    require(plan.get("status") == "FINAL_SOURCE_INVENTORY_NOT_A_CI_REQUEST")
    require(plan.get("source") == {"commit": subject[0], "tree": subject[1],
            "version": VERSION, "targetVersion": VERSION, "finalBaseAppointed": True})
    groups = plan["pythonGroups"]
    require(type(groups) is dict and set(groups) == set(SIZES))
    require(all(type(groups[name]) is list and len(groups[name]) == size for name, size in SIZES.items()))

    def paths(rows, pattern):
        require(type(rows) is list)
        result = []
        for row in rows:
            require(type(row) is list and len(row) == 2)
            path, sha = row
            require(type(path) is str and type(sha) is str and bool(pattern.fullmatch(path))
                    and bool(SHA.fullmatch(sha)) and blobs.get(path) == sha)
            result.append(path)
        require(result == sorted(set(result)))
        return result

    result = {name: paths(groups[name], PYTHON_TEST) for name in SIZES}
    flat = [path for group in result.values() for path in group]
    require(len(flat) == len(set(flat)) == 736)
    require(set(flat) == {p for p in blobs if PYTHON_TEST.fullmatch(p)})
    require(set(result["modeling"]) == {p for p in flat if MODELING.fullmatch(p)})
    require(result["ocr"] == [OCR] and WORKFLOW in result["core-03"])
    require(manifest_digest(result["routing"]) == routing_digest)
    desktop = paths(plan["desktopNamedTests"], DESKTOP_TEST)
    require(len(desktop) == 244 and set(desktop) == {p for p in blobs if DESKTOP_TEST.fullmatch(p)})
    return result


def read_tree(root):
    raw = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "-z", "HEAD"],
                                  stderr=subprocess.DEVNULL)
    result = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        info, path = record.split(b"\t", 1)
        mode, kind, sha = info.decode("ascii").split()
        name = path.decode("utf-8")
        if kind == "blob" and mode in ("100644", "100755"):
            require(name not in result)
            result[name] = sha
        else:
            require(not PYTHON_TEST.fullmatch(name) and not DESKTOP_TEST.fullmatch(name))
    return result


def check_versions(root):
    desk = root / "desktop"
    package = json.loads((desk / "package.json").read_bytes())
    lock = json.loads((desk / "package-lock.json").read_bytes())
    tauri = json.loads((desk / "src-tauri/tauri.conf.json").read_bytes())
    cargo = tomllib.loads((desk / "src-tauri/Cargo.toml").read_text(encoding="utf-8"))
    cargo_lock = tomllib.loads((desk / "src-tauri/Cargo.lock").read_text(encoding="utf-8"))
    local = [p["version"] for p in cargo_lock["package"] if p["name"] == "iwxa-personal"]
    require(package["version"] == lock["version"] == lock["packages"][""]["version"]
            == tauri["version"] == cargo["package"]["version"] == VERSION)
    require(local == [VERSION] and cargo["package"]["name"] == "iwxa-personal")
    require(tauri["identifier"] == "ru.iwxa.personal")


def load_catalogue(root, pin):
    root = Path(root)
    blobs = read_tree(root)
    raw = (root / CATALOGUE).read_bytes()
    require(len(raw) <= 1_000_000 and blob_id(raw) == blobs.get(CATALOGUE) == pin["catalogueBlob"])
    result = validate_catalogue(json.loads(raw), blobs,
                                (pin["subject"], pin["subjectTree"]), pin["routingDigest"])
    check_versions(root)
    return result
