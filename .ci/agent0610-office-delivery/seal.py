"""Seal only the exact native-qualified installer using the existing envelope."""
import hashlib
import json
import os
from pathlib import Path
import sys
from delivery_crypto import encrypt_file, PIN, TREE, HEADER, MAGIC, digest_stream

KEY_SHA = "a385bf25e487093c40163fb138c79d3e0506742e52fe003e70d49b0ccaf9f8c2"
NAME = "IWXA-Personal-Agent-0.6.10-97613a14.iwxae"

def sha(path):
    with path.open("rb") as stream:
        return digest_stream(stream)

def require(ok, code):
    if not ok:
        raise SystemExit(code)

def read_receipt(path):
    # Windows PowerShell 5.1 can write UTF-16LE BOM; pwsh writes UTF-8.
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"))
    require(isinstance(value, dict), "DELIVERY_RECEIPT_TYPE")
    return value

def main():
    setup, receipt_file, accepted_file, bundle, output = map(Path, sys.argv[1:])
    key = Path(__file__).with_name("recipient.pub.pem").read_bytes()
    require(hashlib.sha256(key).hexdigest() == KEY_SHA, "RECIPIENT_PIN")
    receipt = read_receipt(receipt_file)
    accepted = read_receipt(accepted_file)
    expected = sha(setup)
    require(receipt.get("status") == "BUILT_UNQUALIFIED"
            and receipt.get("private_source_commit") == PIN
            and receipt.get("private_source_tree") == TREE
            and receipt.get("version") == "0.6.10"
            and receipt.get("setup_sha256") == expected
            and receipt.get("setup_bytes") == setup.stat().st_size
            and accepted.get("status") == "PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS"
            and accepted.get("source_commit") == PIN
            and accepted.get("source_tree") == TREE
            and accepted.get("setup_sha256") == expected
            and accepted.get("private_artifacts_uploaded_to_public") is False,
            "DELIVERY_NATIVE_IDENTITY")
    output.mkdir(exist_ok=False)
    sealed = output / NAME
    plain_sha, encrypted_sha = encrypt_file(setup, sealed, key)
    with sealed.open("rb") as stream:
        magic, pin, tree, size, digest, nonce, wrapped = HEADER.unpack(stream.read(HEADER.size))
    require(magic == MAGIC and pin.decode() == PIN and tree.decode() == TREE
            and size == setup.stat().st_size and digest.hex() == plain_sha == expected
            and sealed.stat().st_size == HEADER.size + size + 16
            and sha(sealed) == encrypted_sha, "DELIVERY_ENVELOPE")
    (output / (NAME + ".sha256")).write_text(encrypted_sha + "\n", encoding="ascii")
    metadata = {
        "schema": "IWXA_AGENT0610_TEMPORARY_ENCRYPTED_INSTALLER_V1",
        "version": "0.6.10",
        "source_commit": PIN, "source_tree": TREE,
        "setup_sha256": expected, "setup_bytes": size,
        "powerpoint_bundle_sha256": sha(bundle),
        "encrypted_sha256": encrypted_sha, "encrypted_bytes": sealed.stat().st_size,
        "qualification_run": int(os.environ["GITHUB_RUN_ID"]),
        "recipient_public_key_sha256": KEY_SHA,
        "native_qualification": "PASS",
        "live_office_com": "NOT_RUN",
        "independent_final_acceptance": "NOT_RUN",
        "product_accepted": False
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    require({p.name for p in output.iterdir()} == {NAME, NAME + ".sha256", "metadata.json"}, "DELIVERY_CONTENTS")
    print("ENCRYPTED_CANDIDATE_DELIVERY=PASS")

if __name__ == "__main__":
    main()
