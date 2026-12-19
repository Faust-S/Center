"""Synthetic functional smoke for the actual installed Android x86_64 wheel."""
import importlib.metadata as md
import platform
import sys
import os
if sys.platform != "android" or sys.version_info[:2] != (3,13) or platform.machine() != "x86_64":
    raise SystemExit("RPDS_ANDROID_RUNTIME=NOT_RUN; requires actual Android x86_64 CPython 3.13")
if os.sysconf("SC_PAGE_SIZE") != 16384:
    raise SystemExit("RPDS_ANDROID_RUNTIME=NOT_RUN; requires actual page size 16384")
for package,expected in {
    "rpds-py":"2026.5.1","jsonschema":"4.26.0","referencing":"0.37.0","attrs":"26.1.0",
    "jsonschema-specifications":"2025.9.1","pypdf":"6.21.4",
}.items():
    if md.version(package)!=expected:
        raise SystemExit("RPDS_ANDROID_RUNTIME=FAIL; package version mismatch")
import rpds
import jsonschema
import referencing
import pypdf
original=rpds.HashTrieMap({"a":1})
changed=original.insert("b",2)
if dict(original)!={"a":1} or dict(changed)!={"a":1,"b":2}:
    raise SystemExit("RPDS_ANDROID_RUNTIME=FAIL; immutable map result")
resource=referencing.Resource.from_contents({
    "$schema":"https://json-schema.org/draft/2020-12/schema","type":"integer","minimum":1
})
registry=referencing.Registry().with_resource("urn:iwxa:qa-wheel-probe",resource)
validator=jsonschema.Draft202012Validator({"$ref":"urn:iwxa:qa-wheel-probe"},registry=registry)
if not validator.is_valid(2) or validator.is_valid(0) or validator.is_valid("2"):
    raise SystemExit("RPDS_ANDROID_RUNTIME=FAIL; reference validation result")
# Android builds can route Python stdout to logcat. Record success only here,
# after all live assertions, in this run's newly-created private directory.
receipt = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runtime-receipt.txt")
with open(receipt, "x", encoding="ascii", newline="\n") as witness:
    witness.write("RPDS_ANDROID_RUNTIME=PASS\n")

