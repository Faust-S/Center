import hashlib
import json
import subprocess
from pathlib import Path

PINS = {
    "exact-platform": "d055952b2fb56371dcf36559187d2afb9b70db89",
    "exact-core": "74efdca457d5ec7b5c79c19e8edefaea022e02fb",
    "exact-overlay": "29729fe5575a95b26709cbef7c1d33e4bb85c39e",
    "exact-t2": "2a85af7bb28c84eba3e2a69f4191707d3347c107",
    "exact-native": "98755b1214e6b0cf4ca775370c62805a505b60c7",
    "exact-agent": "8c21a8f4f848913438ceaa320de093f50c969504",
}
SUBJECT = "14fa21323caaffa725eaa887df1798209521c10e83692c3f7ad6018b38723059"
EXECUTION = "e43f936cb05543e84d74471bacdf7ca86682224b47c3420471b818639a7e7f3b"


def require(check, code):
    if not check:
        raise ValueError(code)


def verify_checkout_heads(workspace, get_head):
    for name, pin in PINS.items():
        folder = workspace / name
        require(folder.is_dir() and not folder.is_symlink(), "D4_SOURCE_NOT_AN_ISOLATED_CHECKOUT")
        require(get_head(folder) == pin, "D4_SOURCE_PIN_MISMATCH")


def verify_prebind_result(path):
    require(path.is_file() and not path.is_symlink(), "D4_PRE_BIND_RECORD_MISSING")
    raw = path.read_bytes()
    require(0 < len(raw) < 256_000, "D4_PRE_BIND_RECORD_SIZE")
    row = json.loads(raw)
    require(row.get("currentT3SubjectSha256") == SUBJECT and
            row.get("executionSubjectSha256") == EXECUTION,
            "D4_PRE_BIND_IDENTITY_MISMATCH")
    require(all(row.get(flag) is False for flag in (
        "stageDPassed", "productionWriteActivation", "productAccepted", "qualificationHarnessPersistent")),
        "D4_PRE_BIND_MUST_NOT_ALREADY_PROMOTE")
    return hashlib.sha256(raw).hexdigest()


def current_head(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"],
                                   text=True, stderr=subprocess.DEVNULL).strip()


if __name__ == "__main__":
    import sys

    try:
        if len(sys.argv) != 3:
            raise ValueError("D4_PRE_BIND_USAGE")
        verify_checkout_heads(Path(sys.argv[1]), current_head)
        verify_prebind_result(Path(sys.argv[2]))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        msg = str(error)
        raise SystemExit(msg if msg.startswith("D4_") else "D4_PREFLIGHT_FAILED")
    print("D4_EXACT_INPUT_PREFLIGHT=PASS")
    print("D4=NOT_RUN")
    print("PRODUCTION_WRITE_ACTIVATED=false")
