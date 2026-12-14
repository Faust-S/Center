"""Draft exact historical-binary 0.6.13 -> 0.6.14 upgrade witness.

Reuses the original Setup Core and existing Agent cold-draft owner.
Disabled until exact full source qualification and authorized one-time
installed workflow are established. No package or private output publication.
"""
import argparse
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path
import subprocess
import sys
import unittest

OLD = "403db7f095b9b4089f447b1a80ab324ee3ace424"
OLD_TREE = "f1cc2a14e82bff9f2698fc6df0d9251a1ae8a894"
NEW = "db620cdce65b647c0d4588800d48dab628243a11"
NEW_TREE = "388e87737035d349ad45f55ec9dd6c9511f7ed6c"
SETUP = "029c43c203cb2198e5ede8d482a3ffcdd9256c33"
OLD_RUN = 49106042372
NEW_SOURCE_RUN = 49323942893
NEW_SOURCE_REQUEST = "d692dfb43f50935018cafb7da09bd850ef976358"
# This preparation is intentionally non-executable on an installed runner.
# Arm only in the later exact admitted workflow after source PASS.
ARMED = False
WORKFLOW = ".github/workflows/agent0614-native-installed.yml"
OLD_BYTES = 94230528
OLD_SHA = "1b04ea305a666ee8196f810c41b27c35dc3bbadcce92702e572a519e44d76f0b"
OWNER = "tools/qualify_setup_core_upgrade_064_to_065.py"
OWNER_BLOB = "19acc28b8e94af0f4dcc08de30fd15c82a98ee54"
OWNER_BLOBS = {
    OWNER: OWNER_BLOB,
    "tools/qualify_setup_core_upgrade_04_to_05.py": "5d086f81c5d3be6c00f501618f49cf16fa285deb",
    "tools/qualify_setup_core_installed_draft.py": "af0c0a6f9974841c1c06f7ad62a62caba9f2fc98",
}
PRODUCT = "iwxa.personal-agent"


def need(condition, code):
    if not condition:
        raise RuntimeError(code)


def baseline_kind(digest, size):
    need(digest == OLD_SHA, "HISTORICAL_BASELINE_SHA256")
    need(type(size) is int and size == OLD_BYTES, "HISTORICAL_BASELINE_SIZE")
    return "ORIGINAL_HISTORICAL_BINARY"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def admitted_env(env, platform, armed):
    ref = env.get("GITHUB_REF", "")
    return (armed is True and platform == "nt" and
            env.get("GITHUB_ACTIONS") == "true" and
            env.get("GITHUB_REPOSITORY") == "Faust-S/Center" and
            env.get("RUNNER_ENVIRONMENT") == "github-hosted" and
            env.get("GITHUB_EVENT_NAME") == "push" and
            env.get("GITHUB_RUN_ATTEMPT") == "1" and
            re.fullmatch(r"refs/heads/ci/once/agent0614-native-installed/[a-f0-9]{40}", ref) is not None and
            env.get("GITHUB_WORKFLOW_REF") == "Faust-S/Center/" + WORKFLOW + "@" + ref)


def admitted():
    return admitted_env(os.environ, os.name, ARMED)


def prior_run_valid(row):
    return (type(row) is dict and row.get("id") == NEW_SOURCE_RUN and
            row.get("head_sha") == NEW_SOURCE_REQUEST and
            row.get("path") == ".github/workflows/agent0614-full-regression.yml" and
            row.get("repository", {}).get("full_name") == "Faust-S/Center" and
            row.get("status") == "completed" and row.get("conclusion") == "success" and
            row.get("run_attempt") == 1)


def verify_prior_run():
    token = os.environ.get("QUALIFICATION_READ_TOKEN", "")
    need(bool(token), "UPGRADE_PRIOR_READ_TOKEN_REQUIRED")
    request = urllib.request.Request(
        "https://api.github.com/repos/Faust-S/Center/actions/runs/" + str(NEW_SOURCE_RUN),
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        row = json.load(response)
    need(prior_run_valid(row), "UPGRADE_PRIOR_SOURCE_NOT_PASSED")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.DEVNULL, text=True).strip()


def verify_checkout(root):
    need(git(root, "rev-parse", "HEAD") == NEW and
         git(root, "rev-parse", "HEAD^{tree}") == NEW_TREE and
         all(git(root, "rev-parse", "HEAD:" + path) == blob and
             git(root, "hash-object", "--path=" + path, path) == blob
             for path, blob in OWNER_BLOBS.items()) and
         not git(root, "status", "--porcelain", "--untracked-files=all"),
         "UPGRADE_AGENT_SOURCE_IDENTITY")


def outcome(row, status, version, program):
    need(row.get("status") == status and row.get("product") == PRODUCT
         and row.get("version") == version and row.get("installRoot") == str(program),
         "UPGRADE_OUTCOME_INVALID")


def read_protected_state(program, sandbox, native):
    stores = {k: sandbox / name for k, name in (
        ("data", "Personal data Agent"), ("software", "Shared software"),
        ("models", "Personal models Agent"), ("cache", "Local cache Agent"))}
    files = [folder / ("upgrade-" + key + ".fixture") for key, folder in stores.items()]
    files += [sandbox / "draft-proof.json", native.programs_folder() / "IWXA Personal.lnk"]
    return stores, {p: sha(p) for p in files}


def rollback_cycle(program, sandbox, owner, native, old_setup, new_setup):
    """Run real rollback before the original owner confirms the upgrade."""
    stores, before = read_protected_state(program, sandbox, native)
    backup = Path(str(program) + ".iwxa-previous")
    need(backup.is_dir(), "UPGRADE_ROLLBACK_COPY_MISSING")

    def call(setup, stage, command):
        return native.invoke(setup, stage, command, sandbox / (stage + ".json"))

    def verify(setup, stage, version):
        row = call(setup, stage + "_files", "--verify-installed-file")
        need(row.get("status") == "OWNED_FILES_VERIFIED"
             and row.get("product") == PRODUCT and row.get("version") == version,
             "UPGRADE_OWNED_FILES_INVALID")
        owner.verify_locations(call(setup, stage + "_locations", "--locations-file"),
                               program, stores)
        native.upgraded_core_ready(
            program, sandbox, control_python=owner.managed_python(program),
            on_ready=lambda: owner.draft_probe(program, sandbox / "draft-proof.json", "readback"))
        need(all(sha(p) == digest for p, digest in before.items()), "UPGRADE_PROTECTED_STATE_CHANGED")

    outcome(call(new_setup, "cross_rollback", "--rollback-upgrade-file"),
            "ROLLBACK_RESTORED_PREVIOUS", "0.6.13", program)
    need(not backup.exists(), "UPGRADE_ROLLBACK_COPY_NOT_REMOVED")
    verify(old_setup, "rolled_back_0613", "0.6.13")
    outcome(call(new_setup, "cross_reupgrade", "--upgrade-file"),
            "UPGRADED_BACKUP_RETAINED", "0.6.14", program)
    need(backup.is_dir(), "UPGRADE_REUPGRADE_COPY_MISSING")
    verify(new_setup, "reupgraded_0614", "0.6.14")
    return {"status": "PASS", "cross_version_rollback_verified": True,
            "old_core_cold_draft_readback": True, "reupgrade_verified": True,
            "new_core_cold_draft_readback": True, "protected_state_preserved": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("agent", "old-setup", "new-setup", "new-receipt", "qualification-root"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--old-receipt", type=Path)
    args = p.parse_args()
    phase = "ADMISSION"
    progress = {}
    owner = spec = None
    final_witness = None
    completed = False
    try:
        need(admitted(), "UPGRADE_RUNNER_NOT_ADMITTED")
        verify_prior_run()
        runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        root = args.agent.resolve(strict=True)
        verify_checkout(root)
        args.qualification_root = args.qualification_root.resolve()
        need(args.qualification_root != runner and args.qualification_root.is_relative_to(runner)
             and not args.qualification_root.exists(), "UPGRADE_SANDBOX_INVALID")
        final_witness = args.qualification_root / "upgrade-witness.json"
        # Both installers and build receipts must remain local to this runner.
        for key in ("old_setup", "new_setup", "new_receipt", "old_receipt"):
            val = getattr(args, key)
            if val is not None:
                val = val.resolve(strict=True)
                need(val.is_file() and val.is_relative_to(runner), "UPGRADE_INPUT_OUTSIDE_RUNNER")
                setattr(args, key, val)
        old_digest = sha(args.old_setup)
        kind = baseline_kind(old_digest, args.old_setup.stat().st_size)
        need(kind == "ORIGINAL_HISTORICAL_BINARY", "HISTORICAL_BASELINE_REQUIRED")
        sys.path.insert(0, str(root / "tools"))
        sys.path.insert(0, str(root))
        import qualify_setup_core_upgrade_064_to_065 as owner
        import qualify_setup_core_upgrade_04_to_05 as native
        spec = owner.UpgradeSpec("0.6.13", "0.6.14", OLD, OLD_TREE, "AGENT0614")
        need(owner.admitted_runner(spec, os.environ, os.name), "UPGRADE_OWNER_ADMISSION")
        args.new_source, args.new_tree = NEW, NEW_TREE

        original_verify, original_center = owner.verify_build, owner.CENTER_SOURCE
        owner.CENTER_SOURCE = SETUP
        def verify_build(setup, receipt, version, source, tree):
            if version == "0.6.13" and kind == "ORIGINAL_HISTORICAL_BINARY":
                need(source == OLD and tree == OLD_TREE and setup == args.old_setup
                     and sha(setup) == OLD_SHA and setup.stat().st_size == OLD_BYTES,
                     "HISTORICAL_BASELINE_IDENTITY")
                if receipt is not None:
                    need(original_verify(setup, receipt, version, source, tree) == OLD_SHA,
                         "HISTORICAL_RECEIPT_IDENTITY")
                return OLD_SHA
            return original_verify(setup, receipt, version, source, tree)

        phase = "OWNER_WITNESS"
        owner.verify_build = verify_build
        try:
            result = owner.run(args, progress, spec=spec, verify_new_install=lambda program, sandbox:
                rollback_cycle(program, sandbox, owner, native, args.old_setup, args.new_setup))
        finally:
            owner.verify_build, owner.CENTER_SOURCE = original_verify, original_center
        # The original owner's PASS is intermediate, not this migration's
        # final result. Remove it before admitting the combined evidence.
        intermediate = final_witness.with_name("owner-witness.json")
        final_witness.rename(intermediate)
        need(json.loads(intermediate.read_text(encoding="utf-8")) == result,
             "UPGRADE_OWNER_RECEIPT_CHANGED")
        need(result.get("status") == "PASS"
             and result.get("old_setup_sha256") == old_digest
             and result.get("new_setup_sha256") == sha(args.new_setup)
             and result.get("preserved_storage_roots") == 4
             and all(result.get(k) is True for k in ("old_native_core_draft_created",
                 "new_native_core_draft_readback", "start_menu_shortcut_preserved",
                 "upgrade_confirmed", "uninstall_preserved_user_data"))
             and result.get("new_install_witness", {}).get("cross_version_rollback_verified") is True,
             "UPGRADE_WITNESS_INCOMPLETE")
        need(sha(args.old_setup) == OLD_SHA and args.old_setup.stat().st_size == OLD_BYTES,
             "HISTORICAL_BASELINE_CHANGED")
        result.update(schema="IWXA_AGENT0614_EXACT_HISTORICAL_UPGRADE/1",
                      baseline_kind=kind, historical_run=OLD_RUN,
                      candidate_source_run=NEW_SOURCE_RUN,
                      historical_setup_sha256=OLD_SHA, old_version="0.6.13",
                      new_version="0.6.14", setup_core_commit=SETUP,
                      productAccepted=False, independentAccepted=False)
        pending = final_witness.with_suffix(".tmp")
        with pending.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True)
        pending.replace(final_witness)
        completed = True
        print("UPGRADE_BASELINE_KIND=" + kind)
        print("UPGRADE_BASELINE_SHA256=" + old_digest)
        print("UPGRADE_CANDIDATE_SHA256=" + result["new_setup_sha256"])
        print("UPGRADE_0613_TO_0614_WITH_ROLLBACK=PASS")
        print("PRODUCT_ACCEPTED=false")
        return 0
    except Exception as exc:
        if owner is not None and spec is not None:
            stage, code = owner.public_upgrade_failure(progress, exc, spec=spec)
            print("UPGRADE_OWNER_PHASE=" + stage, file=sys.stderr)
            print("UPGRADE_OWNER_FAILURE=" + code, file=sys.stderr)
        print("UPGRADE_PHASE=" + phase, file=sys.stderr)
        print("UPGRADE_0613_TO_0614_WITH_ROLLBACK=FAIL", file=sys.stderr)
        return 1
    finally:
        if final_witness is not None and not completed:
            final_witness.unlink(missing_ok=True)
            final_witness.with_suffix(".tmp").unlink(missing_ok=True)


class Tests(unittest.TestCase):
    def test_baseline_distinction(self):
        self.assertEqual(baseline_kind(OLD_SHA, OLD_BYTES), "ORIGINAL_HISTORICAL_BINARY")
        with self.assertRaisesRegex(RuntimeError, "HISTORICAL_BASELINE_SHA256"):
            baseline_kind("0" * 64, OLD_BYTES)
        with self.assertRaisesRegex(RuntimeError, "HISTORICAL_BASELINE_SIZE"):
            baseline_kind(OLD_SHA, OLD_BYTES + 1)

    def test_prepared_witness_is_not_armed(self):
        self.assertIs(ARMED, False)

    def test_exact_admission(self):
        ref = "refs/heads/ci/once/agent0614-native-installed/" + "a" * 40
        env = {"GITHUB_REF": ref, "GITHUB_ACTIONS": "true",
               "GITHUB_REPOSITORY": "Faust-S/Center", "RUNNER_ENVIRONMENT": "github-hosted",
               "GITHUB_EVENT_NAME": "push", "GITHUB_RUN_ATTEMPT": "1",
               "GITHUB_WORKFLOW_REF": "Faust-S/Center/" + WORKFLOW + "@" + ref}
        self.assertTrue(admitted_env(env, "nt", True))
        self.assertFalse(admitted_env(env, "nt", False))
        self.assertFalse(admitted_env(env, "posix", True))
        for key in env:
            self.assertFalse(admitted_env(dict(env, **{key: "wrong"}), "nt", True))

    def test_exact_prior_source_pass_required(self):
        row = {"id": NEW_SOURCE_RUN, "head_sha": NEW_SOURCE_REQUEST,
               "path": ".github/workflows/agent0614-full-regression.yml",
               "repository": {"full_name": "Faust-S/Center"},
               "status": "completed", "conclusion": "success", "run_attempt": 1}
        self.assertTrue(prior_run_valid(row))
        for key, wrong in (("status", "in_progress"), ("conclusion", "failure"),
                           ("head_sha", "a" * 40), ("id", 1), ("run_attempt", 2),
                           ("path", "other"), ("repository", {"full_name": "other"})):
            self.assertFalse(prior_run_valid(dict(row, **{key: wrong})))

    def test_outcome_rejects_wrong_version_or_path(self):
        path = Path("program")
        good = {"status": "ROLLBACK_RESTORED_PREVIOUS", "product": PRODUCT,
                "version": "0.6.13", "installRoot": str(path)}
        outcome(good, good["status"], "0.6.13", path)
        for key, value in (("version", "0.6.14"), ("installRoot", "other"),
                           ("status", "PASS"), ("product", "other")):
            with self.assertRaisesRegex(RuntimeError, "UPGRADE_OUTCOME_INVALID"):
                outcome(dict(good, **{key: value}), good["status"], "0.6.13", path)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        raise SystemExit(main())
