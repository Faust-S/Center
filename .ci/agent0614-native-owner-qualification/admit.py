"""Original native owner admission. No execution until exact activation."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
import urllib.request

WORKFLOW = ".github/workflows/agent0614-native-owner-qualification.yml"
REQUEST = ".github/ci-requests/agent0614-native-owner-qualification.json"
PREFIX = "refs/heads/ci/once/agent0614-native-owner-qualification/"
BASE = json.loads(r'''{"agent":"db620cdce65b647c0d4588800d48dab628243a11","agentTree":"388e87737035d349ad45f55ec9dd6c9511f7ed6c","sourceRun":49323942893,"sourceRequest":"d692dfb43f50935018cafb7da09bd850ef976358","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d","knowledge":"7e8a0e76172fba63f8079390da5b52897be06116","knowledgeTree":"7abcb779001742afdc370e6eb6f6c29c64c7df17","atlas":"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3","atlasTree":"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1","native":"98755b1214e6b0cf4ca775370c62805a505b60c7","nativeTree":"d33299f7c7b84d1a208863402286921e38dfdccc","platformSha":"9cc30f526d0ac4dd217a22fa9d5f735c1ff2a2bfbc7a0d97b869e3e64a83b0eb","officeSha":"c52af03d62f8b1dc471c4c9022d2e8b100586752ae19c82d0d99b42d7c827fe3","kernelArtifact":"iwxa-kernel-k036-security-20261204-qualified.1","version":"0.6.14"}''')
# Exact 0.6.14 recipient verified by private custody readback and RSA challenge.
# Public SPKI only; no private key or storage reference in this repository.
PIN = json.loads(r'''{"agent":"db620cdce65b647c0d4588800d48dab628243a11","agentTree":"388e87737035d349ad45f55ec9dd6c9511f7ed6c","sourceRun":49323942893,"sourceRequest":"d692dfb43f50935018cafb7da09bd850ef976358","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d","knowledge":"7e8a0e76172fba63f8079390da5b52897be06116","knowledgeTree":"7abcb779001742afdc370e6eb6f6c29c64c7df17","atlas":"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3","atlasTree":"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1","native":"98755b1214e6b0cf4ca775370c62805a505b60c7","nativeTree":"d33299f7c7b84d1a208863402286921e38dfdccc","platformSha":"9cc30f526d0ac4dd217a22fa9d5f735c1ff2a2bfbc7a0d97b869e3e64a83b0eb","officeSha":"c52af03d62f8b1dc471c4c9022d2e8b100586752ae19c82d0d99b42d7c827fe3","kernelArtifact":"iwxa-kernel-k036-security-20261204-qualified.1","version":"0.6.14","schema":"iwxa.ci.once/1","scope":"AGENT0614_ORIGINAL_NATIVE_OWNER_ENGINEERING_ONLY","privateT3Checkout":true,"protectedWriteActivation":false,"publish":false,"productAccepted":false,"independentAccepted":false,"encryptedRetention":true,"recipientConfirmed":true,"retentionConfirmed":true,"recipient_spki_sha256":"ad689ff0615bf86d361331f028f8097caae6c827068797653446044b99de31ac","recipient_spki_base64":"MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAnJfwJF8yLBhBCVQVvHZxfNfuBrZ5Yj63Jp+vun/du0wFUU6EU/cyX0GoP2xWq9LJP8FPrarVIpaPB+EMojA5sclbwisRgjDCdKOJby9j/ZiuOgKBJ2FBOy1C3kWDRDGzpLtrZnImz2W3pCBYAEBSicdSGYE7W6/p1SDlp2YOF2+bZzghjbbWIsts+shpX7eUfV3oQo5kEPWGinj6Rdv8QfMrnDzs97/GnbEPp9HNLUX1+auLonvl3ZiwhWeLF8BNi+WjhyfEFVT5YQmNe8hklFJcCMyu3FTtMvISbSYcMQZYo2XyJoh/JYy+aO41MdJXW3/O7Yb4y6G+s1XLAEiFk7mQ8S0ICE29xyDO762/skqSHwOhuGfWcYlX+pRNyM9eQ0WqGg0Akc74gcvDbeXEkzK8vVnMQyg32tLO8n41uhOWWUWNBa+++9BjGh4ph+lA3QGF7YM5b2Fh4Clu0XX8JX4sW7/pZeNHPRHFq+n4Ebp7gdUlQs/EhgsbIuXTwD35AgMBAAE="}''')
FLAGS = {"schema": "iwxa.ci.once/1",
         "scope": "AGENT0614_ORIGINAL_NATIVE_OWNER_ENGINEERING_ONLY",
         "privateT3Checkout": True, "protectedWriteActivation": False,
         "publish": False, "productAccepted": False,
         "independentAccepted": False, "encryptedRetention": True,
         "recipientConfirmed": True, "retentionConfirmed": True}
GROUPS = ({f"full (core-{i:02}, windows-2022)" for i in range(1, 11)}
          | {"full (desktop, windows-2022)", "full (modeling, windows-2022)",
             "full (routing, windows-2022)", "full (ocr, ubuntu-24.04)"})
SHA = re.compile(r"[a-f0-9]{40}")
SHA256 = re.compile(r"[a-f0-9]{64}")


def require(condition):
    if not condition:
        raise ValueError("NATIVE_OWNER_ADMISSION")


def exact_dict(value, expected):
    return (type(value) is dict and set(value) == set(expected)
            and all(type(value[k]) is type(v) and value[k] == v for k,v in expected.items()))


def valid_pin(pin):
    return (type(pin) is dict and type(pin.get("recipient_spki_sha256")) is str
            and type(pin.get("recipient_spki_base64")) is str
            and SHA256.fullmatch(pin["recipient_spki_sha256"]) is not None
            and recipient_valid(pin["recipient_spki_base64"], pin["recipient_spki_sha256"])
            and exact_dict(pin, {**BASE, **FLAGS,
                                 "recipient_spki_sha256": pin["recipient_spki_sha256"],
                                 "recipient_spki_base64": pin["recipient_spki_base64"]}))


def event_valid(env, event, parent, head, request, pin):
    if not (type(event) is dict and valid_pin(pin)
            and SHA.fullmatch(parent) and SHA.fullmatch(head)):
        return False
    ref = PREFIX + parent
    return (env.get("GITHUB_RUN_ATTEMPT") == "1" and env.get("GITHUB_REPOSITORY") == "Faust-S/Center"
            and env.get("RUNNER_ENVIRONMENT") == "github-hosted" and env.get("GITHUB_EVENT_NAME") == "push"
            and env.get("GITHUB_WORKFLOW_REF") == "Faust-S/Center/" + WORKFLOW + "@" + ref
            and env.get("GITHUB_REF") == event.get("ref") == ref
            and event.get("before") == parent and event.get("after") == head == env.get("GITHUB_SHA")
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and exact_dict(request, {**pin, "preparedSha": parent}))


def prior_valid(run, jobs):
    return (type(run) is dict and type(jobs) is list
            and run.get("id") == BASE["sourceRun"]
            and run.get("head_sha") == BASE["sourceRequest"]
            and run.get("path") == ".github/workflows/agent0614-full-regression.yml"
            and run.get("repository", {}).get("full_name") == "Faust-S/Center"
            and run.get("status") == "completed" and run.get("conclusion") == "success"
            and run.get("run_attempt") == 1
            and len(jobs) == len(GROUPS) and {j.get("name") for j in jobs} == GROUPS
            and all(j.get("status") == "completed" and j.get("conclusion") == "success"
                    and j.get("run_id") == BASE["sourceRun"] and j.get("run_attempt") == 1
                    and j.get("head_sha") == BASE["sourceRequest"] for j in jobs))


def recipient_valid(public, digest):
    try:
        key = base64.b64decode(public, validate=True)
        # The original encryption step independently requires a real RSA3072 SPKI.
        return (len(key) == 422 and base64.b64encode(key).decode("ascii") == public
                and hashlib.sha256(key).hexdigest() == digest)
    except (ValueError, TypeError):
        return False


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, text=True).strip()


def api(path, token):
    req = urllib.request.Request("https://api.github.com/repos/Faust-S/Center/" + path,
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def main():
    require(os.name == "nt" and valid_pin(PIN))
    parent, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    request = json.loads(Path(REQUEST).read_text(encoding="utf-8"))
    require(event_valid(os.environ, event, parent, head, request, PIN))
    require(git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head) == "A\t" + REQUEST)
    require(not git("status", "--porcelain", "--untracked-files=all"))
    token = os.environ.get("QUALIFICATION_READ_TOKEN", "")
    require(bool(token))
    run = api("actions/runs/" + str(BASE["sourceRun"]), token)
    page = api("actions/runs/" + str(BASE["sourceRun"]) + "/attempts/1/jobs?per_page=100", token)
    require(page.get("total_count") == len(GROUPS) and prior_valid(run, page["jobs"]))
    require(recipient_valid(PIN["recipient_spki_base64"], PIN["recipient_spki_sha256"]))
    # Public SPKI is bound to the immutable request, not a mutable repository variable.
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as output:
        output.write("IWXA_NATIVE_RECIPIENT_SHA256=" + PIN["recipient_spki_sha256"] + "\n")
        output.write("IWXA_NATIVE_RECIPIENT_SPKI_BASE64=" + PIN["recipient_spki_base64"] + "\n")
    print("NATIVE_OWNER_ADMISSION=PASS")
    print("PRIOR_FULL_REGRESSION=PASS:14")
    return 0


class Tests(unittest.TestCase):
    def fixtures(self):
        run = dict(id=BASE["sourceRun"], head_sha=BASE["sourceRequest"],
                   path=".github/workflows/agent0614-full-regression.yml",
                   repository={"full_name": "Faust-S/Center"}, status="completed",
                   conclusion="success", run_attempt=1)
        jobs = [dict(name=n, status="completed", conclusion="success", run_id=BASE["sourceRun"],
                     head_sha=BASE["sourceRequest"], run_attempt=1) for n in sorted(GROUPS)]
        return run, jobs

    def test_appointed_public_recipient(self):
        self.assertTrue(valid_pin(PIN))
        self.assertEqual(PIN["recipient_spki_sha256"], "ad689ff0615bf86d361331f028f8097caae6c827068797653446044b99de31ac")
        self.assertFalse(PIN["protectedWriteActivation"])
        self.assertFalse(PIN["publish"])
        self.assertFalse(PIN["productAccepted"])

    def test_exact_prior(self):
        run, jobs = self.fixtures()
        self.assertTrue(prior_valid(run, jobs))
        self.assertFalse(prior_valid(run, jobs[:-1]))
        self.assertFalse(prior_valid(run, jobs[:-1]+jobs[:1]))

    def test_prior_wrong_run(self):
        run, jobs = self.fixtures()
        for key,value in (("status","in_progress"),("conclusion","failure"),("run_attempt",2),
                          ("head_sha","a"*40),("id",1),("path","other")):
            self.assertFalse(prior_valid(dict(run, **{key:value}), jobs))

    def test_prior_wrong_job(self):
        run, jobs = self.fixtures()
        for key,value in (("status","queued"),("conclusion","failure"),("run_attempt",2),
                          ("head_sha","a"*40),("run_id",1),("name","other")):
            self.assertFalse(prior_valid(run,[dict(jobs[0],**{key:value})]+jobs[1:]))

    def test_exact_request(self):
        parent, head = "a"*40, "b"*40
        ref = PREFIX + parent
        raw = b"x"*422
        pin = {**BASE, **FLAGS, "recipient_spki_sha256": hashlib.sha256(raw).hexdigest(),
               "recipient_spki_base64": base64.b64encode(raw).decode("ascii")}
        env = dict(GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY="Faust-S/Center",
                   RUNNER_ENVIRONMENT="github-hosted", GITHUB_EVENT_NAME="push",
                   GITHUB_WORKFLOW_REF="Faust-S/Center/"+WORKFLOW+"@"+ref,
                   GITHUB_REF=ref, GITHUB_SHA=head)
        event = dict(ref=ref, before=parent, after=head, created=False, deleted=False, forced=False)
        request = {**pin, "preparedSha": parent}
        self.assertTrue(event_valid(env,event,parent,head,request,pin))
        self.assertFalse(event_valid(env,event,parent,head,request,None))
        for key in env:
            self.assertFalse(event_valid(dict(env,**{key:"wrong"}),event,parent,head,request,pin))
        for key in ("created","deleted","forced"):
            self.assertFalse(event_valid(env,dict(event,**{key:True}),parent,head,request,pin))
        self.assertFalse(event_valid(env,event,parent,head,dict(request,publish=0),pin))
        self.assertFalse(event_valid(env,event,parent,head,dict(request,agent="d"*40),pin))

    def test_recipient_pin_requires_exact_public_bytes(self):
        raw = b"x"*422
        pin = {**BASE, **FLAGS, "recipient_spki_sha256": hashlib.sha256(raw).hexdigest(),
               "recipient_spki_base64": base64.b64encode(raw).decode("ascii")}
        self.assertTrue(valid_pin(pin))
        self.assertFalse(valid_pin(dict(pin, recipient_spki_sha256="0"*64)))
        self.assertFalse(valid_pin(dict(pin, recipient_spki_base64=base64.b64encode(b"y"*422).decode("ascii"))))
        self.assertFalse(valid_pin(dict(pin, recipient_spki_base64=pin["recipient_spki_base64"]+"\n")))
        self.assertFalse(valid_pin({k:v for k,v in pin.items() if k!="recipient_spki_base64"}))

    def test_recipient(self):
        raw = b"x"*422
        public = base64.b64encode(raw).decode("ascii")
        digest = hashlib.sha256(raw).hexdigest()
        self.assertTrue(recipient_valid(public,digest))
        self.assertFalse(recipient_valid(public,"0"*64))
        self.assertFalse(recipient_valid("bad!",digest))


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        try:
            require(not sys.argv[1:])
            raise SystemExit(main())
        except Exception:
            print("NATIVE_OWNER_ADMISSION=FAIL", file=sys.stderr)
            raise SystemExit(1)
