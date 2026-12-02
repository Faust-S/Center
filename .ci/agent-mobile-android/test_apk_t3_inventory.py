import copy
import hashlib
import io
import unittest
import warnings
import zipfile
from apk_t3_inventory import PREFIX, REQUIRED, InventoryFailure, verify_apk_t3


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixture(chunks=1):
    files = {path: path.encode() for path in REQUIRED}
    files.update({"_iwxa/loader.js": b"original loader", "_iwxa/runtime/0.3.6/runtime.js": b"original runtime"})
    files.update({f"workspace/assets/chunk-{i}.js": str(i).encode() for i in range(chunks)})
    spec = {"revision": "a" * 40, "tree": "b" * 40, "origin": "https://localhost", "artifactId": "test",
            "files": {path: digest(data) for path, data in files.items() if path.startswith("_iwxa/")}}
    receipt = b"receipt"
    version = "0.5.0-dev.8"
    manifest = {"schema": "IWXA_MOBILE_T3_BUILD/1", "sourceRevision": spec["revision"], "sourceTree": spec["tree"],
                "productVersion": version, "origin": spec["origin"], "artifactId": spec["artifactId"],
                "receiptSha256": digest(receipt), "files": [
                    {"path": path, "bytes": len(data), "sha256": digest(data)} for path, data in files.items()]}
    return files, manifest, spec, version, receipt


def verify(files, manifest, spec, version, receipt, duplicate=None):
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(PREFIX + "app.js", b"unrelated")
            archive.writestr(PREFIX + "workspace/", b"")
            for path, data in files.items():
                archive.writestr(PREFIX + path, data)
            if duplicate:
                archive.writestr(PREFIX + duplicate, files[duplicate])
    with zipfile.ZipFile(buffer) as archive:
        return verify_apk_t3(archive, manifest, spec, version, receipt)


class InventoryTests(unittest.TestCase):
    def test_variable_inventory(self):
        for chunks in (1, 79, 80, 102):
            with self.subTest(chunks=chunks):
                self.assertEqual(verify(*fixture(chunks)), chunks + 6)

    def test_receipt_pin(self):
        for field in ("sourceRevision", "sourceTree", "productVersion", "origin", "artifactId", "receiptSha256"):
            with self.subTest(field=field):
                files, manifest, spec, version, receipt = fixture()
                manifest[field] = "wrong"
                with self.assertRaisesRegex(InventoryFailure, "APK_T3_RECEIPT"):
                    verify(files, manifest, spec, version, receipt)

    def test_missing(self):
        files, *rest = fixture()
        del files["workspace/assets/chunk-0.js"]
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_MISSING_ASSET"):
            verify(files, *rest)

    def test_extra(self):
        files, *rest = fixture()
        files["workspace/assets/extra.js"] = b"extra"
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_EXTRA_ASSET"):
            verify(files, *rest)

    def test_duplicate_zip_entry(self):
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_INVENTORY"):
            verify(*fixture(), duplicate="workspace/assets/chunk-0.js")

    def test_duplicate_manifest_entry(self):
        files, manifest, *rest = fixture()
        manifest["files"].append(copy.deepcopy(manifest["files"][0]))
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_INVENTORY"):
            verify(files, manifest, *rest)

    def test_altered_content(self):
        for value in (b"1", b"longer"):
            files, *rest = fixture()
            files["workspace/assets/chunk-0.js"] = value
            with self.assertRaisesRegex(InventoryFailure, "APK_T3_ASSET_IDENTITY"):
                verify(files, *rest)

    def test_required_page_even_if_both_inventories_omit_it(self):
        files, manifest, *rest = fixture()
        del files["workspace/index.html"]
        manifest["files"] = [row for row in manifest["files"] if row["path"] != "workspace/index.html"]
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_REQUIRED_ENTRY"):
            verify(files, manifest, *rest)

    def test_pinned_kernel_even_if_manifest_and_apk_agree(self):
        files, manifest, *rest = fixture()
        path = "_iwxa/loader.js"
        files[path] = b"changed loader"
        for row in manifest["files"]:
            if row["path"] == path:
                row.update(bytes=len(files[path]), sha256=digest(files[path]))
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_KERNEL_PIN"):
            verify(files, manifest, *rest)

    def test_invalid_path(self):
        files, manifest, *rest = fixture()
        manifest["files"][0]["path"] = "workspace/../bad.js"
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_INVENTORY"):
            verify(files, manifest, *rest)

    def test_invalid_size_type(self):
        files, manifest, *rest = fixture()
        manifest["files"][0]["bytes"] = True
        with self.assertRaisesRegex(InventoryFailure, "APK_T3_INVENTORY"):
            verify(files, manifest, *rest)


if __name__ == "__main__":
    unittest.main()
