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

WORKFLOW = ".github/workflows/agent0615-native-owner-qualification.yml"
REQUEST = ".github/ci-requests/agent0615-native-owner-qualification.json"
PREFIX = "refs/heads/ci/once/agent0615-native-owner-qualification/"
BASE = json.loads(r'''{"agent":"af3a8dc515de55e071bc7139f97f8c9db86856d8","agentTree":"4827bb2e6ffbd6dc81157ecbb251f428fd43be07","sourceRun":49573258978,"sourceRequest":"e9aee47c39b660fb5fa3fd02f43b4206212aae62","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d","knowledge":"7e8a0e76172fba63f8079390da5b52897be06116","knowledgeTree":"7abcb779001742afdc370e6eb6f6c29c64c7df17","atlas":"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3","atlasTree":"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1","native":"98755b1214e6b0cf4ca775370c62805a505b60c7","nativeTree":"d33299f7c7b84d1a208863402286921e38dfdccc","platformSha":"9cc30f526d0ac4dd217a22fa9d5f735c1ff2a2bfbc7a0d97b869e3e64a83b0eb","officeSha":"c52af03d62f8b1dc471c4c9022d2e8b100586752ae19c82d0d99b42d7c827fe3","kernelArtifact":"iwxa-kernel-k036-security-20261204-qualified.1","version":"0.6.15","sourceCheckout":"fc02ea1fc19ae93bff650063660df008dee06e35","sourceCheckoutTree":"59e03ec4abeb28abc5940d6ccf92e124378f8401"}''')
# Exact one-time recipient. Persistent private chat readback verified independently.
# Only the public key and its fingerprint are present in this repository.
PIN = json.loads(r'''{"agent":"af3a8dc515de55e071bc7139f97f8c9db86856d8","agentTree":"4827bb2e6ffbd6dc81157ecbb251f428fd43be07","sourceRun":49573258978,"sourceRequest":"e9aee47c39b660fb5fa3fd02f43b4206212aae62","setup":"029c43c203cb2198e5ede8d482a3ffcdd9256c33","setupTree":"b41aa615f660acf319efe764197b9fa9197a266d","knowledge":"7e8a0e76172fba63f8079390da5b52897be06116","knowledgeTree":"7abcb779001742afdc370e6eb6f6c29c64c7df17","atlas":"6fa3389e1f3cac3fe23eaac851c25a0367aed7e3","atlasTree":"749fb5b07d5f5c73c9d0b4e120e3bf7131fb12e1","native":"98755b1214e6b0cf4ca775370c62805a505b60c7","nativeTree":"d33299f7c7b84d1a208863402286921e38dfdccc","platformSha":"9cc30f526d0ac4dd217a22fa9d5f735c1ff2a2bfbc7a0d97b869e3e64a83b0eb","officeSha":"c52af03d62f8b1dc471c4c9022d2e8b100586752ae19c82d0d99b42d7c827fe3","kernelArtifact":"iwxa-kernel-k036-security-20261204-qualified.1","version":"0.6.15","sourceCheckout":"fc02ea1fc19ae93bff650063660df008dee06e35","sourceCheckoutTree":"59e03ec4abeb28abc5940d6ccf92e124378f8401","schema":"iwxa.ci.once/1","scope":"AGENT0615_ORIGINAL_NATIVE_OWNER_ENGINEERING_ONLY","privateT3Checkout":true,"protectedWriteActivation":false,"publish":false,"productAccepted":false,"independentAccepted":false,"encryptedRetention":true,"recipientConfirmed":true,"retentionConfirmed":true,"recipient_spki_sha256":"00d6e73efa9c5a90d052d06f06438bdc6be03c94e4031b4b266f55852c2e0de3","recipient_spki_base64":"MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAlWDj2twDpVtlhk0HcxzkXOLhUnYr7msRxSigcPaHxq20bXljgGIQM/VV2h+bN5zLTrSeC62cgxt2dPIr7MQH5EljKkhOsbzIh8sjhr2cUKFg5TItOcroaJwnoav12ypx5eeYM6mNUjyT2DQCkHX2cge4S1l3DlT63515M+sGcsPsBYtQS/wu07CYWYtY69imvSC1IP72jFofHAxMtPv6d5gnO7fHxgYsu7HbmPx6qKBVuLzKjWWvL6UCpiNecjsUj6+r4VpMo4jmG+ez4D+eaS3T1t0VSbL6HVt4S5j+7RtycRJ1sXVBkmsPm35k/VGy9Abfe8lqVHaHsakGgVOHyD3vndQ78/4KP70xCjSZ2QYRn8AxzWi38oZcypMf2O85FUrmTSr4A2isprXSROi+NXP67a4MwdOIYWbv6HoOBwz5DcInvFyGVnoOfhIzY0rftbcj1w/9zh+nypHANFuEGATUWuvQY3zOK3/mQRBBVCid5ZfP/hD43jsj7Fx82H0BAgMBAAE="}''')
RETIRED_RECIPIENT_SHA256 = 'ad689ff0615bf86d361331f028f8097caae6c827068797653446044b99de31ac'
SOURCE_BRANCH = 'ci/once/agent0615-full-regression/9f7b8642c2cd47d11c0b9047274e05ef2b1b65af'
GROUP_IDS = json.loads(r'''{"full (core-01, windows-2022)":152644264216,"full (core-02, windows-2022)":152644264320,"full (core-03, windows-2022)":152644263504,"full (core-04, windows-2022)":152644264163,"full (core-05, windows-2022)":152644264270,"full (core-06, windows-2022)":152644264605,"full (core-07, windows-2022)":152644264086,"full (core-08, windows-2022)":152644264327,"full (core-09, windows-2022)":152644264356,"full (core-10, windows-2022)":152644264213,"full (desktop, windows-2022)":152644264214,"full (modeling, windows-2022)":152644264591,"full (ocr, ubuntu-24.04)":152644264391,"full (routing, windows-2022)":152644264501}''')
FLAGS = {"schema": "iwxa.ci.once/1",
         "scope": "AGENT0615_ORIGINAL_NATIVE_OWNER_ENGINEERING_ONLY",
         "privateT3Checkout": True, "protectedWriteActivation": False,
         "publish": False, "productAccepted": False,
         "independentAccepted": False, "encryptedRetention": True,
         "recipientConfirmed": True, "retentionConfirmed": True}
GROUPS = ({f"full (core-{i:02}, windows-2022)" for i in range(1, 11)}
          | {"full (desktop, windows-2022)", "full (modeling, windows-2022)",
             "full (routing, windows-2022)", "full (ocr, ubuntu-24.04)"})
SHA = re.compile(r"[a-f0-9]{40}")
SHA256 = re.compile(r"[a-f0-9]{64}")
# Public-only synthetic test fixture. Never a live delivery recipient.
TEST_RECIPIENT_SPKI = "MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEArAUeDB6EfwlFMrw8VD21Td14ULRaoTVB3jJn7eXgNuaLzRiSHbO+T6gd+5t5GxlVLa2WCrnueUZiXgAT174dMfH67X43LFeTBUk6TTGYhHkdXd9KUjT3wi44s40hnpw2Wl9ShCTOpl0ShAvCzXNFuG3GxcujgWjgqRymLLWqkjZBn7TyD1dePdzn7GKzaOQ1j4QnyW4sqYLU59nFQX5M+bcFaQsrtg24U584Io9L/Jq0KeBTDgdHlTt54JnVCsTA49L36Q7Pm1I8P2RXKcq83TDE9io4WiJjGHLeQERrt9ET0NVTZxAwtxCVuW9hlLUV9nI6qXT9z8QksYHITabvUJFGFtCZfZpYVKVDbX2ot08V5bEP1Rxb3f5F814+WxDf4AJlOcG9I3WzFRPDJATzYKiNgrt53KAWB6EoSPFBM6ZDwf0Liir+UHNAe3aCWPXEi21cExww4ndGdRZlN0NXJ+gIxu69EKM6icLI7j1W0d+ypqDY1s4Ro4iGnJGpacUlAgMBAAE="
TEST_RECIPIENT_SHA256 = hashlib.sha256(base64.b64decode(TEST_RECIPIENT_SPKI)).hexdigest()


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
            and pin["recipient_spki_sha256"] != RETIRED_RECIPIENT_SHA256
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
            and event.get("repository", {}).get("full_name") == "Faust-S/Center"
            and event.get("repository", {}).get("private") is False
            and env.get("GITHUB_REF") == event.get("ref") == ref
            and event.get("before") == parent and event.get("after") == head == env.get("GITHUB_SHA")
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and exact_dict(request, {**pin, "preparedSha": parent}))


def prior_valid(run, jobs):
    return (type(run) is dict and type(jobs) is list
            and run.get("id") == BASE["sourceRun"]
            and run.get("head_sha") == BASE["sourceRequest"]
            and run.get("path") == ".github/workflows/agent0615-full-regression.yml"
            and run.get("repository", {}).get("full_name") == "Faust-S/Center"
            and run.get("repository", {}).get("private") is False
            and run.get("event") == "push" and run.get("head_branch") == SOURCE_BRANCH
            and run.get("status") == "completed" and run.get("conclusion") == "success"
            and run.get("run_attempt") == 1
            and len(jobs) == len(GROUPS) and {j.get("name") for j in jobs} == GROUPS
            and {j.get("name"): j.get("id") for j in jobs} == GROUP_IDS
            and all(j.get("status") == "completed" and j.get("conclusion") == "success"
                    and j.get("run_id") == BASE["sourceRun"] and j.get("run_attempt") == 1
                    and j.get("head_sha") == BASE["sourceRequest"] for j in jobs))


def rsa3072_spki_shape(key):
    # Canonical 422-byte DER shape used by the original RSA3072 delivery format.
    # Check the RSA algorithm, BIT STRING and positive canonical INTEGERs.
    # This is structural validation, not proof of private-key custody.
    # The original Windows RSA import remains independently mandatory.
    prefix = bytes.fromhex("308201a2300d06092a864886f70d01010105000382018f003082018a0282018100")
    return (len(key) == 422 and key.startswith(prefix)
            and key[33] >= 128 and key[416] & 1 == 1
            and key[417:419] == b"\x02\x03"
            and 0 < key[419] < 128 and key[421] & 1 == 1)


def recipient_valid(public, digest):
    try:
        key = base64.b64decode(public, validate=True)
        return (rsa3072_spki_shape(key) and base64.b64encode(key).decode("ascii") == public
                and hashlib.sha256(key).hexdigest() == digest)
    except (ValueError, TypeError):
        return False


def live_pin_valid(pin):
    return valid_pin(pin) and pin["recipient_spki_sha256"] != TEST_RECIPIENT_SHA256


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, text=True).strip()


def api(path, token):
    req = urllib.request.Request("https://api.github.com/repos/Faust-S/Center/" + path,
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def main():
    require(os.name == "nt" and live_pin_valid(PIN))
    parent, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
    require(git("rev-list", "--parents", "-n", "1", "HEAD").split() == [head, parent])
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
                   path=".github/workflows/agent0615-full-regression.yml",
                   repository={"full_name": "Faust-S/Center", "private": False}, status="completed",
                   event="push", head_branch=SOURCE_BRANCH,
                   conclusion="success", run_attempt=1)
        jobs = [dict(name=n, id=GROUP_IDS[n], status="completed", conclusion="success", run_id=BASE["sourceRun"],
                     head_sha=BASE["sourceRequest"], run_attempt=1) for n in sorted(GROUPS)]
        return run, jobs

    def test_exact_appointed_public_recipient(self):
        self.assertTrue(live_pin_valid(PIN))
        self.assertEqual(PIN["recipient_spki_sha256"], "00d6e73efa9c5a90d052d06f06438bdc6be03c94e4031b4b266f55852c2e0de3")
        self.assertFalse(valid_pin(None))
        self.assertEqual(set(GROUP_IDS), GROUPS)
        self.assertEqual(len(set(GROUP_IDS.values())), 14)
        self.assertFalse(FLAGS["protectedWriteActivation"])
        self.assertFalse(FLAGS["publish"])
        self.assertFalse(FLAGS["productAccepted"])
        self.assertFalse(FLAGS["independentAccepted"])
        self.assertTrue(FLAGS["recipientConfirmed"])
        self.assertTrue(FLAGS["retentionConfirmed"])
        self.assertFalse(live_pin_valid(dict(PIN, retentionConfirmed=False)))
        self.assertFalse(live_pin_valid(dict(PIN, recipientConfirmed=False)))

    def test_exact_prior(self):
        run, jobs = self.fixtures()
        self.assertTrue(prior_valid(run, jobs))
        self.assertFalse(prior_valid(run, jobs[:-1]))
        self.assertFalse(prior_valid(run, jobs[:-1]+jobs[:1]))

    def test_prior_wrong_run(self):
        run, jobs = self.fixtures()
        for key,value in (("status","in_progress"),("conclusion","failure"),("run_attempt",2),
                          ("head_sha","a"*40),("id",1),("path","other"),("event","workflow_dispatch"),
                          ("head_branch","other"),("repository",{"full_name":"Faust-S/Center","private":True})):
            self.assertFalse(prior_valid(dict(run, **{key:value}), jobs))

    def test_prior_wrong_job(self):
        run, jobs = self.fixtures()
        for key,value in (("status","queued"),("conclusion","failure"),("run_attempt",2),
                          ("head_sha","a"*40),("run_id",1),("name","other"),("id",1)):
            self.assertFalse(prior_valid(run,[dict(jobs[0],**{key:value})]+jobs[1:]))

    def test_exact_request(self):
        parent, head = "a"*40, "b"*40
        ref = PREFIX + parent
        raw = base64.b64decode(TEST_RECIPIENT_SPKI)
        pin = {**BASE, **FLAGS, "recipient_spki_sha256": hashlib.sha256(raw).hexdigest(),
               "recipient_spki_base64": base64.b64encode(raw).decode("ascii")}
        env = dict(GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY="Faust-S/Center",
                   RUNNER_ENVIRONMENT="github-hosted", GITHUB_EVENT_NAME="push",
                   GITHUB_WORKFLOW_REF="Faust-S/Center/"+WORKFLOW+"@"+ref,
                   GITHUB_REF=ref, GITHUB_SHA=head)
        event = dict(ref=ref, before=parent, after=head, created=False, deleted=False, forced=False,
                     repository={"full_name": "Faust-S/Center", "private": False})
        request = {**pin, "preparedSha": parent}
        self.assertTrue(event_valid(env,event,parent,head,request,pin))
        self.assertFalse(event_valid(env,event,parent,head,request,None))
        for key in env:
            self.assertFalse(event_valid(dict(env,**{key:"wrong"}),event,parent,head,request,pin))
        for key in ("created","deleted","forced"):
            self.assertFalse(event_valid(env,dict(event,**{key:True}),parent,head,request,pin))
        self.assertFalse(event_valid(env,event,parent,head,dict(request,publish=0),pin))
        self.assertFalse(event_valid(env,event,parent,head,dict(request,agent="d"*40),pin))
        self.assertFalse(event_valid(env,event,parent,head,dict(request,sourceCheckout=BASE["agent"]),pin))
        self.assertFalse(event_valid(env,dict(event,repository={"full_name":"Faust-S/Center","private":True}),parent,head,request,pin))

    def test_live_request(self):
        parent, head = "a"*40, "b"*40
        ref = PREFIX + parent
        env = dict(GITHUB_RUN_ATTEMPT="1", GITHUB_REPOSITORY="Faust-S/Center",
                   RUNNER_ENVIRONMENT="github-hosted", GITHUB_EVENT_NAME="push",
                   GITHUB_WORKFLOW_REF="Faust-S/Center/"+WORKFLOW+"@"+ref,
                   GITHUB_REF=ref, GITHUB_SHA=head)
        event = dict(ref=ref, before=parent, after=head, created=False, deleted=False, forced=False,
                     repository={"full_name": "Faust-S/Center", "private": False})
        request = {**PIN, "preparedSha": parent}
        self.assertTrue(event_valid(env,event,parent,head,request,PIN))
        for key,value in (("recipient_spki_sha256","0"*64),
                          ("recipient_spki_base64",TEST_RECIPIENT_SPKI),
                          ("recipientConfirmed",False),("retentionConfirmed",False),
                          ("preparedSha",head),("publish",True),("productAccepted",True),
                          ("independentAccepted",True)):
            self.assertFalse(event_valid(env,event,parent,head,dict(request,**{key:value}),PIN))

    def test_recipient_pin_requires_exact_public_bytes(self):
        raw = base64.b64decode(TEST_RECIPIENT_SPKI)
        pin = {**BASE, **FLAGS, "recipient_spki_sha256": hashlib.sha256(raw).hexdigest(),
               "recipient_spki_base64": base64.b64encode(raw).decode("ascii")}
        self.assertTrue(valid_pin(pin))
        self.assertFalse(valid_pin(dict(pin, recipient_spki_sha256="0"*64)))
        self.assertFalse(valid_pin(dict(pin, recipient_spki_base64=base64.b64encode(b"y"*422).decode("ascii"))))
        self.assertFalse(valid_pin(dict(pin, recipient_spki_base64=pin["recipient_spki_base64"]+"\n")))
        self.assertFalse(valid_pin({k:v for k,v in pin.items() if k!="recipient_spki_base64"}))

    def test_retired_recipient_is_rejected(self):
        from unittest.mock import patch
        pin = {**BASE, **FLAGS, "recipient_spki_sha256": RETIRED_RECIPIENT_SHA256,
               "recipient_spki_base64": base64.b64encode(b"x"*422).decode("ascii")}
        with patch(__name__ + ".recipient_valid", return_value=True):
            self.assertFalse(valid_pin(pin))

    def test_recipient_rejects_malformed_der_with_matching_hash(self):
        raw = base64.b64decode(TEST_RECIPIENT_SPKI)
        corrupt = [b"x"*422, raw[:-1], raw + b"\x00"]
        for index, value in ((0, 0x31), (3, 0xa1), (16, 2), (23, 1),
                             (32, 1), (33, 127), (416, raw[416] & 0xfe),
                             (417, 3), (419, 0), (419, 128), (421, 2)):
            changed = bytearray(raw)
            changed[index] = value
            corrupt.append(bytes(changed))
        for key in corrupt:
            with self.subTest(key_length=len(key), digest=hashlib.sha256(key).hexdigest()):
                self.assertFalse(recipient_valid(base64.b64encode(key).decode("ascii"),
                                                 hashlib.sha256(key).hexdigest()))

    def test_public_test_fixture_never_accepted_for_live_delivery(self):
        pin = {**BASE, **FLAGS, "recipient_spki_sha256": TEST_RECIPIENT_SHA256,
               "recipient_spki_base64": TEST_RECIPIENT_SPKI}
        self.assertTrue(valid_pin(pin))
        self.assertFalse(live_pin_valid(pin))
        self.assertFalse(live_pin_valid(None))

    def test_recipient(self):
        raw = base64.b64decode(TEST_RECIPIENT_SPKI)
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
