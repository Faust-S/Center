"""Public, pinned QA model input; never packages model weights or private logs."""
import hashlib
import re
import shlex
from pathlib import Path

PUBLIC = {
    "key": "light",
    "repository": "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
    "revision": "6dd44a1fb35d11b5d1b28902876ce3cc9e882d0e",
    "file": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
    "bytes": 491400032,
    "sha256": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
    "license": "Apache-2.0",
    "ramGiB": 4,
}
PACKAGE = "ru.iwxa.agent.mobile"
MODEL_ID = re.compile(r"[a-f0-9-]{36}_" + re.escape(PUBLIC["file"]) + r"\Z")


def profile(catalog):
    if type(catalog) is not dict or catalog.get("schema") != 1 or type(catalog.get("profiles")) is not list:
        raise ValueError("QWEN_CATALOG")
    rows = [r for r in catalog["profiles"] if type(r) is dict and r.get("key") == PUBLIC["key"]]
    if len(rows) != 1:
        raise ValueError("QWEN_CATALOG")
    row = rows[0]
    if any(type(row.get(k)) is not type(v) or row.get(k) != v for k, v in PUBLIC.items()) or "projector" in row:
        raise ValueError("QWEN_PROFILE")
    model_id = row.get("id")
    if type(model_id) is not str or not MODEL_ID.fullmatch(model_id):
        raise ValueError("QWEN_ID")
    return model_id


def download_args(path):
    url = "https://huggingface.co/{repository}/resolve/{revision}/{file}".format(**PUBLIC)
    return ["curl", "--disable", "--fail", "--silent", "--show-error", "--location",
            "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "30",
            "--max-time", "600", "--max-filesize", str(PUBLIC["bytes"]),
            "--output", str(path), url]


def verify_file(path, size, sha256):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as stream:
        if stream.read(4) != b"GGUF":
            return False
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest() == sha256


def remote_commands(model_id):
    if type(model_id) is not str or not MODEL_ID.fullmatch(model_id):
        raise ValueError("QWEN_ID")
    folder = "no_backup/gguf"
    final = folder + "/" + model_id
    partial = final + ".partial"
    def as_app(*args):
        return shlex.join(("run-as", PACKAGE, *args))
    return {
        "receive": as_app("sh", "-c", "set -e; umask 077; mkdir -p " + folder +
                          "; test ! -e " + final + "; test ! -e " + partial + "; cat > " + partial),
        "hash": as_app("sha256sum", partial),
        "size": as_app("wc", "-c", partial),
        "publish": as_app("mv", partial, final),
    }
