"""Separate installed engineering witness only. No delivery, retention or protected activation."""
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import unittest

OWNER = Path(__file__).resolve().parents[1] / "agent0614-native-owner-qualification" / "admit.py"
spec = importlib.util.spec_from_file_location("original_owner", OWNER)
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
WORKFLOW = ".github/workflows/agent0614-native-installed-only.yml"
REQUEST = ".github/ci-requests/agent0614-native-installed-only.json"
PREFIX = "refs/heads/ci/once/agent0614-native-installed-only/"
WORKFLOW_BLOB = "9b94aab4f7eecc2587e6181657a155aa4aae8777"
OWNER_BLOB = "135b0838ea45fca0ffcdebb7ae2728ab5c6f7847"
FLAGS = {
    "schema": "iwxa.ci.once/1",
    "scope": "AGENT0614_ORIGINAL_INSTALLED_WITNESS_NO_DELIVERY",
    "privateT3Checkout": True,
    "protectedWriteActivation": False,
    "publish": False,
    "productAccepted": False,
    "independentAccepted": False,
    "retainExe": False,
    "encryptedRetention": False,
    "finalDelivery": False,
}
PIN = {**original.BASE, **FLAGS}
SHA = re.compile("[a-f0-9]{40}")


def require(condition):
    if not condition:
        raise ValueError("INSTALLED_ONLY_ADMISSION")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def event_valid(env, event, parent, head, request):
    if not (type(event) is dict and SHA.fullmatch(parent) and SHA.fullmatch(head)):
        return False
    repo = event.get("repository")
    if type(repo) is not dict or repo.get("full_name") != "Faust-S/Center" or repo.get("private") is not False:
        return False
    ref = PREFIX + parent
    return (env.get("GITHUB_RUN_ATTEMPT") == "1"
            and env.get("GITHUB_REPOSITORY") == "Faust-S/Center"
            and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and env.get("GITHUB_EVENT_NAME") == "push"
            and env.get("GITHUB_WORKFLOW_REF") == "Faust-S/Center/" + WORKFLOW + "@" + ref
            and env.get("GITHUB_REF") == event.get("ref") == ref
            and event.get("before") == parent
            and event.get("after") == head == env.get("GITHUB_SHA")
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and original.exact_dict(request, {**PIN, "preparedSha": parent}))


def main():
    require(os.name == "nt" and original.PIN is None)
    git = original.git
    require(git("hash-object", str(OWNER)) == OWNER_BLOB)
    require(git("hash-object", WORKFLOW) == WORKFLOW_BLOB)
    parent, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"), object_pairs_hook=unique)
    request = json.loads(Path(REQUEST).read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(event_valid(os.environ, event, parent, head, request))
    require(git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST)
    require(not git("status", "--porcelain", "--untracked-files=all"))
    token = os.environ.get("QUALIFICATION_READ_TOKEN", "")
    require(bool(token))
    run = original.api("actions/runs/" + str(original.BASE["sourceRun"]), token)
    page = original.api("actions/runs/" + str(original.BASE["sourceRun"]) + "/attempts/1/jobs?per_page=100", token)
    require(page.get("total_count") == len(original.GROUPS) and original.prior_valid(run, page["jobs"]))
    print("PUBLIC_CENTER_ONLY_ADMISSION=PASS")
    print("INSTALLED_ONLY_ADMISSION=PASS")
    print("PRIOR_FULL_REGRESSION=PASS:14")
    print("DELIVERY_ACTIVATED=false")
    return 0


class Tests(unittest.TestCase):
    def setUp(self):
        self.parent, self.head = "a"*40, "b"*40
        ref = PREFIX + self.parent
        self.env = dict(GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY="Faust-S/Center",
                        RUNNER_ENVIRONMENT="github-hosted", GITHUB_EVENT_NAME="push",
                        GITHUB_WORKFLOW_REF="Faust-S/Center/" + WORKFLOW + "@" + ref,
                        GITHUB_REF=ref, GITHUB_SHA=self.head)
        self.event = dict(repository=dict(full_name="Faust-S/Center", private=False),
                          ref=ref, before=self.parent, after=self.head,
                          created=False, deleted=False, forced=False)
        self.request = {**PIN, "preparedSha": self.parent}

    def valid(self, env=None, event=None, request=None):
        return event_valid(self.env if env is None else env, self.event if event is None else event,
                           self.parent, self.head, self.request if request is None else request)

    def test_exact(self):
        self.assertTrue(self.valid())
        self.assertIsNone(original.PIN)

    def test_private_or_foreign_or_untyped(self):
        for repo in (None, {}, dict(full_name="Faust-S/Center", private=True),
                     dict(full_name="Faust-S/Center", private="false"),
                     dict(full_name="Faust-S/iwxa-personal-agent", private=False)):
            with self.subTest(repo=repo):
                self.assertFalse(self.valid(event=dict(self.event, repository=repo)))

    def test_environment(self):
        for field in self.env:
            with self.subTest(field=field):
                self.assertFalse(self.valid(env=dict(self.env, **{field:"wrong"})))

    def test_event(self):
        for field in ("created", "deleted", "forced"):
            self.assertFalse(self.valid(event=dict(self.event, **{field:True})))
        self.assertFalse(self.valid(event=dict(self.event, before="c"*40)))

    def test_forbid_delivery(self):
        for field in ("retainExe", "encryptedRetention", "finalDelivery", "publish", "protectedWriteActivation", "productAccepted", "independentAccepted"):
            with self.subTest(field=field):
                self.assertFalse(self.valid(request=dict(self.request, **{field:True})))
        self.assertFalse(self.valid(request=dict(self.request, publish=0)))
        self.assertFalse(self.valid(request=dict(self.request, recipient_spki_base64="unused")))
        self.assertFalse(self.valid(request=dict(self.request, agent="c"*40)))

    def test_duplicate_request(self):
        with self.assertRaises(ValueError):
            json.loads('{"scope":"x","scope":"y"}', object_pairs_hook=unique)

    def test_prior(self):
        run, jobs = original.Tests().fixtures()
        self.assertTrue(original.prior_valid(run, jobs))
        self.assertFalse(original.prior_valid(run, jobs[:-1]))
        self.assertFalse(original.prior_valid(dict(run, conclusion="failure"), jobs))


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        try:
            require(not sys.argv[1:])
            raise SystemExit(main())
        except Exception:
            print("INSTALLED_ONLY_ADMISSION=FAIL", file=sys.stderr)
            raise SystemExit(1)
