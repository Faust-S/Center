"""Public upstream-only restore/publish experiment. Never deliver a binary."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

SOURCE = "336d827060dd217f27d6e750606329d141f39415"
TREE = "dda6517282371c820cae2fdfeb1ff433237434d2"
PROPS_BLOB = "e40e6b3da426eeeabea2590e62e10a376af80438"
PACKAGE = "System.Net.Http.WinHttpHandler"
ADVISORY = "https://github.com/advisories/GHSA-8965-ccpx-x224"
SDK = "10.0.405"
RUNTIME = "10.0.16"
PROJECT = "src/PowerPointMcp.McpServer/PowerPointMcp.McpServer.csproj"
FLAGS = ["-p:SelfContained=true", "-p:PublishSingleFile=true",
         "-p:IncludeNativeLibrariesForSelfExtract=true",
         "-p:PublishReadyToRun=false", "-p:PublishTrimmed=false",
         "-p:Version=0.3.4", "-p:AssemblyVersion=0.3.4.0",
         "-p:FileVersion=0.3.4.0", "-p:PowerPointMcpSkipCleanup=true",
         "-p:RuntimeFrameworkVersion=" + RUNTIME, "-p:TargetLatestRuntimePatch=false",
         "-p:NuGetAudit=true", "-p:NuGetAuditMode=all", "-p:NuGetAuditLevel=low"]
FINDING = re.compile(
    r"\b(NU190[1-4]):\s*(?:Warning As Error:\s*)?Package\s+"
    r"""['"]([A-Za-z0-9_.-]+)['"]\s+([0-9A-Za-z.+-]+)\s+"""
    r"has a known [a-z]+ severity vulnerability,\s*"
    r"(https://github\.com/advisories/GHSA-[a-z0-9-]+)", re.I)
CODE = re.compile(r"\b(?:NU|NETSDK|MSB|CS|CA|IL|SYSLIB)[0-9]{4}\b", re.I)
ASSET_VERSION = re.compile(r"\bPackage\s+['\"][A-Za-z0-9_.-]+['\"]\s+([0-9A-Za-z.+-]+)")
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,160}")
SAFE_VERSION = re.compile(r"[0-9][A-Za-z0-9.+-]{0,60}")
SAFE_ADVISORY = re.compile(r"https://github\.com/advisories/GHSA-[a-z0-9-]+", re.I)


def findings(raw):
    return {tuple(m.groups()) for m in FINDING.finditer(raw)}


def safe_fix(rows):
    return bool(rows) and all(
        code.upper() == "NU1902" and package.casefold() == PACKAGE.casefold()
        and re.fullmatch(r"10\.0\.(?:[0-9]|1[0-5])", version)
        and url.casefold() == ADVISORY.casefold()
        for code, package, version, url in rows
    )


def patch_props(raw):
    # Preserve every original byte except the added exact central pin.
    if PACKAGE.encode() in raw or raw.count(b"  </ItemGroup>") != 1:
        raise ValueError("CENTRAL_PIN_CONTEXT_CHANGED")
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    pin = (b'    <PackageVersion Include="System.Net.Http.WinHttpHandler"'
           b' Version="10.0.16" />' + newline)
    return raw.replace(b"  </ItemGroup>", pin + b"  </ItemGroup>")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.DEVNULL, text=True).strip()


def run_dotnet(root, args, label):
    env = dict(os.environ, DOTNET_CLI_UI_LANGUAGE="en-US",
               DOTNET_NOLOGO="1", DOTNET_CLI_TELEMETRY_OPTOUT="1")
    proc = subprocess.run(["dotnet", *args], cwd=root, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace", timeout=900)
    raw = proc.stdout
    rows = findings(raw)
    # Restore produces structured logs even when a warning is elevated.
    # Read only known fields and public package/advisory identifiers.
    for path in (root / "src").glob("*/obj/project.assets.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        for entry in data.get("logs", []):
            code = str(entry.get("code", "")).upper()
            if code not in {"NU1901", "NU1902", "NU1903", "NU1904"}:
                continue
            msg = str(entry.get("message", ""))
            rows.update(findings(code + ": " + msg))
            name = str(entry.get("libraryId", ""))
            version = ASSET_VERSION.search(msg)
            url = SAFE_ADVISORY.search(msg)
            if SAFE_NAME.fullmatch(name) and version and url and SAFE_VERSION.fullmatch(version[1]):
                rows.add((code, name, version[1], url[0]))
    normalized = {(c.upper(), n, v, u) for c, n, v, u in rows}
    for row in sorted(normalized):
        print("SECURITY_FINDING=" + label + ":" + ":".join(row), flush=True)
    # Public-only fallback: keep the code and the separately validated
    # package/version/advisory tokens when NuGet changes message syntax.
    for code in sorted({x.upper() for x in CODE.findall(raw)}):
        print("SECURITY_CODE=" + label + ":" + code, flush=True)
    if not rows and re.search(r"\bNU190[1-4]\b", raw):
        for line in raw.splitlines():
            if re.search(r"\bNU190[1-4]\b", line):
                for token in SAFE_ADVISORY.findall(line):
                    print("SECURITY_ADVISORY_ONLY=" + label + ":" + token, flush=True)
        print("SECURITY_FINDING_UNPARSED=" + label, flush=True)
    print(f"SECURITY_EXIT={label}:{proc.returncode}", flush=True)
    return proc.returncode, normalized


def resolved(root):
    data = json.loads((root / PROJECT).parent.joinpath("obj/project.assets.json").read_text(encoding="utf-8-sig"))
    return sorted(key.split("/", 1)[1] for key in data["libraries"]
                  if key.split("/", 1)[0].casefold() == PACKAGE.casefold())


class Tests(unittest.TestCase):
    def test_warning_as_error(self):
        row = f"NU1902: Warning As Error: Package '{PACKAGE}' 10.0.13 has a known moderate severity vulnerability, {ADVISORY}"
        self.assertTrue(safe_fix(findings(row)))
        self.assertTrue(safe_fix(findings(row.replace("Warning As Error: ", ""))))

    def test_unknown_not_patched(self):
        self.assertFalse(safe_fix(set()))
        for version in ("10.0.16", "9.0.15", "11.0.0", "10.0.13-beta"):
            self.assertFalse(safe_fix({("NU1902", PACKAGE, version, ADVISORY)}))
        self.assertFalse(safe_fix({("NU1902", "Other.Package", "10.0.13", ADVISORY)}))
        self.assertFalse(safe_fix({("NU1902", PACKAGE, "10.0.13", ADVISORY + "-other")}))
        self.assertFalse(safe_fix({("NU1903", PACKAGE, "10.0.13", ADVISORY)}))

    def test_pin_preserves_original_bytes(self):
        raw = b"<Project>\r\n  <ItemGroup>\r\n  </ItemGroup>\r\n</Project>"
        pinned = patch_props(raw)
        self.assertEqual(pinned.count(PACKAGE.encode()), 1)
        self.assertEqual(pinned.replace(
            b'    <PackageVersion Include="System.Net.Http.WinHttpHandler" Version="10.0.16" />\r\n', b""), raw)
        with self.assertRaises(ValueError):
            patch_props(pinned)


def main(root):
    if git(root, "rev-parse", "HEAD") != SOURCE or git(root, "rev-parse", "HEAD^{tree}") != TREE:
        raise ValueError("OFFICE_IDENTITY")
    if git(root, "status", "--porcelain") or git(root, "hash-object", "Directory.Packages.props") != PROPS_BLOB:
        raise ValueError("OFFICE_CLEANLINESS")
    sdk, props = root / "global.json", root / "Directory.Packages.props"
    old_sdk, old_props = sdk.read_bytes(), props.read_bytes()
    try:
        sdk.write_text(json.dumps({"sdk": {"version": SDK, "rollForward": "disable"}}), encoding="utf-8")
        if subprocess.check_output(["dotnet", "--version"], cwd=root, text=True).strip() != SDK:
            raise ValueError("SDK_IDENTITY")
        restore = ["restore", PROJECT, "--runtime", "win-x64", "--force", "--no-cache",
                   "--verbosity", "normal", *FLAGS]
        rc, rows = run_dotnet(root, restore, "BASELINE")
        if rc == 0 or not safe_fix(rows):
            print("SECURITY_PATCH=NOT_ADMITTED", flush=True)
            return 1
        props.write_bytes(patch_props(old_props))
        print("SECURITY_PATCH=ADMITTED", flush=True)
        rc, rows = run_dotnet(root, restore, "PATCHED")
        if rc != 0 or rows or resolved(root) != [RUNTIME]:
            print("SECURITY_RESTORE=FAIL", flush=True)
            return 1
        print("SECURITY_RESTORE=PASS", flush=True)
        print("SECURITY_RESOLVED=" + PACKAGE + ":" + RUNTIME, flush=True)
        with tempfile.TemporaryDirectory(prefix="iwxa-ppt-public-") as out:
            rc, rows = run_dotnet(root, ["publish", PROJECT, "--configuration", "Release",
                "--runtime", "win-x64", "--no-restore", "--output", out, *FLAGS], "PUBLISH")
            exe = Path(out) / "Sbroenne.PowerPointMcp.McpServer.exe"
            if rc != 0 or rows or not exe.is_file():
                print("SECURITY_PUBLIC_PUBLISH=FAIL", flush=True)
                return 1
            print("SECURITY_PUBLIC_PUBLISH=PASS", flush=True)
            print("SECURITY_PUBLIC_EXE_BYTES=" + str(exe.stat().st_size), flush=True)
            print("SECURITY_PUBLIC_EXE_SHA256=" + hashlib.file_digest(exe.open("rb"), "sha256").hexdigest(), flush=True)
        return 0
    finally:
        props.write_bytes(old_props)
        sdk.write_bytes(old_sdk)
        print("SECURITY_SOURCE_RESTORED=" + ("PASS" if not git(root, "diff", "--name-only") else "FAIL"), flush=True)
        print("PRODUCT_ACCEPTED=false", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        try:
            raise SystemExit(main(Path(sys.argv[1]).resolve()))
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            print("SECURITY_PROBE=FAIL", flush=True)
            raise SystemExit(1)
