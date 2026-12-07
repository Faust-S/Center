"""Read-only admission of the actual original One Dist, and finite log diagnostics.

No private bytes, path values, arbitrary error messages or credentials leave
the disposable runner. Source locations identify original private conditions.
"""
import ast
import hashlib
import json
import re
import sys
import traceback
from pathlib import Path

FILES = (
    "tools/build_explorer_package.py",
    "tools/t3_one_core_payload.py",
    "runtime/explorer_managed_runtime.py",
    "tools/k03_public_sources.py",
    "tools/u01_public_sources.py",
    "runtime/powerpoint_borrowed_bundle.py",
    "runtime/t3_candidate_identity.py",
    "tools/stage_browser_mcp.py",
    "tools/t3_kernel_candidate.py",
    "runtime/atlas_planning_tool.py",
    "runtime/explorer_bootstrap.py",
)
CLASSES = frozenset(("ValueError", "TypeError", "NameError", "AttributeError",
    "ImportError", "ModuleNotFoundError", "KeyError", "IndexError",
    "OSError", "FileNotFoundError", "PermissionError", "UnicodeDecodeError",
    "RuntimeError", "BadZipFile", "CalledProcessError", "InstalledT3PayloadError",
    "ExplorerPackageError", "AssertionError", "JSONDecodeError"))
CODE = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+){2,}(?::)?")

def report_exception(root, error):
    category = type(error).__name__
    print("PACKAGE_PROBE_EXCEPTION=" + (category if category in CLASSES else "OTHER"))
    for frame in traceback.extract_tb(error.__traceback__):
        try:
            rel = Path(frame.filename).resolve().relative_to(root).as_posix()
        except (OSError, ValueError):
            continue
        if rel in FILES:
            print("PACKAGE_PROBE_FRAME=" + str(FILES.index(rel)+1) + ":" + str(frame.lineno))
    match_codes(root, str(error))

def match_codes(root, content):
    # Restrict output to source coordinates. Codes are read only from pinned
    # source; no arbitrary text, source file contents, or values are printed.
    if len(content)>16*1024*1024:
        return
    compact = re.sub(r"\s+", "", content)
    hits = set()
    for index, rel in enumerate(FILES, 1):
        file = root / rel
        if not file.is_file():
            continue
        try:
            nodes = ast.walk(ast.parse(file.read_text(encoding="utf-8")))
            for n in nodes:
                if isinstance(n, ast.Constant) and isinstance(n.value,str) and CODE.fullmatch(n.value):
                    code=n.value
                    if len(code)>=16 and code in compact:
                        hits.add((index,n.lineno))
        except (OSError, UnicodeError, SyntaxError):
            print("PACKAGE_DIAGNOSTIC_SOURCE_UNREADABLE="+str(index))
    for i,line in sorted(hits):
        print("PACKAGE_FAILURE_SOURCE_COORDINATE="+str(i)+":"+str(line))
    for name in sorted(CLASSES):
        if re.search(r"\b"+re.escape(name)+r"\b",content):
            print("PACKAGE_FAILURE_CATEGORY="+name)
    for number, label in ((206,"WIN_PATH_LENGTH"),(267,"WIN_CWD_INVALID"),(3,"WIN_PATH_MISSING"),(5,"WIN_ACCESS_DENIED")):
        if re.search(r"\[WinError "+str(number)+r"\]",content):
            print("PACKAGE_FAILURE_OS="+label)
    print("PACKAGE_DIAGNOSTIC_MATCHES="+str(len(hits)))

def admit(root, core, dist, receipt, owner, atlas):
    sys.path.insert(0, str(root))
    try:
        from tools.t3_one_core_payload import (
            prepared_original_one_core_payload, prepared_original_native_employee_owner_payload)
        from runtime.atlas_planning_tool import original_files
        rows=prepared_original_one_core_payload(core, dist, root/"config/public-module-sources.json",receipt)
        native=prepared_original_native_employee_owner_payload(owner, stable_personal_workspace=True)
        atlas_rows=original_files(atlas)
        assert rows and native and len(atlas_rows)==28
        assert len({name for name,_ in rows})==len(rows)
        assert all(p.is_file() for _,p in rows+native+atlas_rows)
        print("ORIGINAL_T3_ADMITTED_FILES="+str(len(rows)))
        print("ORIGINAL_NATIVE_OWNER_ADMITTED_FILES="+str(len(native)))
        print("ORIGINAL_ATLAS_ADMITTED_FILES="+str(len(atlas_rows)))
        print("ORIGINAL_T3_PACKAGE_ADMISSION=PASS")
        return 0
    except Exception as error:
        report_exception(root,error)
        print("ORIGINAL_T3_PACKAGE_ADMISSION=FAIL")
        return 1

def logs(root, paths):
    observed=0
    for i, p in enumerate(paths, 1):
        if not p.is_file() or p.stat().st_size>16*1024*1024:
            continue
        raw=p.read_bytes()
        if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
            text=raw.decode("utf-16",errors="replace")
        else:
            text=raw.decode("utf-8-sig",errors="replace")
        if not text:
            continue
        # PowerShell can wrap the native stderr, so admit only the entire
        # finite log for matching, never its raw message.
        if "IWXA_EXPLORER_BUILD_FAIL" in text:
            observed+=1
            print("ORIGINAL_EXPLORER_ERROR_OBSERVED="+str(i))
        print("PACKAGE_DIAGNOSTIC_LOG_ORDINAL="+str(i))
        match_codes(root,text)
    print("ORIGINAL_EXPLORER_ERROR_LOGS="+str(observed))
    return 0

if __name__=="__main__":
    args=sys.argv[1:]
    root=Path(args[1]).resolve()
    if args[0]=="admit" and len(args)==7:
        sys.exit(admit(root,*[Path(x).resolve() for x in args[2:]]))
    if args[0]=="logs" and len(args)>=3:
        sys.exit(logs(root,[Path(x).resolve() for x in args[2:]]))
    sys.exit(2)
