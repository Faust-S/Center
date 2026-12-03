"""Verify the single intentional push before any private checkout."""
import json
import os
import pathlib
import re
import subprocess
import sys

WORKFLOW = "agent-mobile-llama-vulkan"
REQUEST = ".github/ci-requests/" + WORKFLOW + ".json"
PREPARED = ".ci/" + WORKFLOW + "/prepared.json"
SHA = re.compile(r"[0-9a-f]{40}\Z")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL).decode().strip()


def read_json(path):
    p = pathlib.Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 8192, "REQUEST_FILE")
    def unique(pairs):
        result = {}
        for k, v in pairs:
            require(k not in result, "REQUEST_DUPLICATE_KEY")
            result[k] = v
        return result
    return json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique)


def admit(env):
    require(env.get("GITHUB_REPOSITORY") == "Faust-S/Center", "REPOSITORY")
    require(env.get("GITHUB_EVENT_NAME") == "push", "EVENT")
    prepared = read_json(PREPARED)
    require(set(prepared) == {"candidate", "tree", "scope", "reason", "physical"}, "PREPARED_FIELDS")
    require(all(isinstance(prepared[k], str) and SHA.fullmatch(prepared[k]) for k in ("candidate", "tree")), "PINS")
    require(prepared["scope"] == "ANDROID_VULKAN_AAR_AND_INSTRUMENTATION_BUILD" and
            prepared["reason"] == "ANDROID_SDK_AND_PINNED_VULKAN_SDK_UNAVAILABLE_LOCALLY" and
            prepared["physical"] == "NOT_RUN", "PROFILE")
    event = read_json(env["GITHUB_EVENT_PATH"]) if pathlib.Path(env["GITHUB_EVENT_PATH"]).stat().st_size <= 8192 else json.loads(pathlib.Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    head = git("rev-parse", "HEAD")
    ref = env.get("GITHUB_REF", "")
    prefix = "refs/heads/ci/once/" + WORKFLOW + "/"
    require(head == env.get("GITHUB_SHA") and SHA.fullmatch(head) and ref.startswith(prefix), "HEAD")
    parent = ref[len(prefix):]
    require(SHA.fullmatch(parent) and event.get("ref") == ref and event.get("before") == parent and event.get("after") == head, "EVENT_PINS")
    require(all(event.get(k) is False for k in ("created", "deleted", "forced")), "PUSH_FLAGS")
    require(git("rev-list", "--parents", "-n", "1", head).split() == [head, parent], "PARENT")
    require(git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST, "DIFF")
    require(git("ls-tree", head, "--", REQUEST).split(" ", 1)[0] == "100644", "MODE")
    require(read_json(REQUEST) == {**prepared, "workflow": WORKFLOW, "prepared_sha": parent}, "REQUEST_PINS")
    return prepared


if __name__ == "__main__":
    try:
        admit(os.environ)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("CI_REQUEST_ADMISSION=FAIL", flush=True)
        sys.exit(1)
    print("CI_REQUEST_ADMISSION=PASS", flush=True)
