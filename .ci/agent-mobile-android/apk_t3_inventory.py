"""Verify the exact T3 asset closure in an APK against its pinned build receipt."""
import hashlib
import re

PREFIX = "assets/public/"
ROOTS = ("_iwxa/", "workspace/")
REQUIRED = {"workspace/index.html", "workspace/exchange/index.html",
            "workspace/lifecycle/index.html", "workspace/studio/index.html"}
MAX_FILE = 128 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024


class InventoryFailure(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise InventoryFailure(code)


def valid_path(path):
    return (isinstance(path, str) and
            re.fullmatch(r"(?:_iwxa|workspace)/[A-Za-z0-9_./-]+", path) is not None and
            all(part not in {"", ".", "..", ".git", "node_modules", "tests", "__tests__"}
                and not part.startswith(".env") for part in path.split("/")) and
            not path.endswith((".map", ".log")) and
            path.rsplit("/", 1)[-1] not in {"package.json", "package-lock.json", "credentials.json", "secrets.json"})


def verify_apk_t3(archive, manifest, spec, version, receipt):
    require(isinstance(manifest, dict) and manifest.get("schema") == "IWXA_MOBILE_T3_BUILD/1" and
            manifest.get("sourceRevision") == spec["revision"] and manifest.get("sourceTree") == spec["tree"] and
            manifest.get("productVersion") == version and manifest.get("origin") == spec["origin"] and
            manifest.get("artifactId") == spec["artifactId"] and
            manifest.get("receiptSha256") == hashlib.sha256(receipt).hexdigest(), "APK_T3_RECEIPT")
    rows = manifest.get("files")
    require(isinstance(rows, list) and 0 < len(rows) <= 6000, "APK_T3_INVENTORY")
    expected = {}
    total = 0
    for row in rows:
        require(isinstance(row, dict), "APK_T3_INVENTORY")
        path, size, digest = row.get("path"), row.get("bytes"), row.get("sha256")
        require(valid_path(path) and path not in expected and type(size) is int and 0 <= size <= MAX_FILE and
                isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) is not None, "APK_T3_INVENTORY")
        total += size
        require(total <= MAX_TOTAL, "APK_T3_INVENTORY")
        expected[path] = (size, digest)
    require(REQUIRED <= expected.keys(), "APK_T3_REQUIRED_ENTRY")
    require(isinstance(spec.get("files"), dict) and bool(spec["files"]) and
            all(path in expected and expected[path][1] == digest for path, digest in spec["files"].items()),
            "APK_T3_KERNEL_PIN")
    actual = {}
    for info in archive.infolist():
        if info.is_dir() or not info.filename.startswith(PREFIX):
            continue
        path = info.filename[len(PREFIX):]
        if not path.startswith(ROOTS):
            continue
        require(valid_path(path) and path not in actual, "APK_T3_INVENTORY")
        actual[path] = info
    require(expected.keys() <= actual.keys(), "APK_T3_MISSING_ASSET")
    require(actual.keys() <= expected.keys(), "APK_T3_EXTRA_ASSET")
    for path, (size, digest) in expected.items():
        info = actual[path]
        require(info.file_size == size, "APK_T3_ASSET_IDENTITY")
        observed = hashlib.sha256()
        read = 0
        with archive.open(info) as stream:
            while chunk := stream.read(1024 * 1024):
                read += len(chunk)
                require(read <= size, "APK_T3_ASSET_IDENTITY")
                observed.update(chunk)
        require(read == size and observed.hexdigest() == digest, "APK_T3_ASSET_IDENTITY")
    return len(expected)
