"""Remaining original Linux OCR and static/negative local Windows coordinator gate."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent065-modeling"))
from qualify import Qualification, cleanup_private, status
from release_gate import OCR_MODULE, ocr_gate

PIN = json.loads(r'''{"agent":"7127b06c2c46ef4fa158d8ddbbf5184f5a243bd9","agentTree":"7c1c356e2079e25c5a8947b93a003630c22749d7","coordinatorBlob":"6a44a1933aece16b1e34715e5b49b6c88509cfea","fullRun":48990638967,"fullRequest":"561d8d65222de0b7d99e402eeeab309252e42abe","correctionRun":48994323760,"correctionRequest":"5e05b5e86bef81df01d06063c889e3ce1fe22b46","correctedAgent":"c03e176be3b169eb4fbd9545098291dd56ca4cb9","scope":"AGENT0613_REMAINING_OCR_AND_LOCAL_COORDINATOR_PREFLIGHT_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
REQUEST = ".github/ci-requests/agent0613-final-source-gate.json"
PREFIX = "refs/heads/ci/once/agent0613-final-source-gate/"

def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL,
                                   encoding="utf-8").strip()


def admit():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref = os.environ["GITHUB_REF"]
    head = git("rev-parse", "HEAD")
    if (os.environ.get("GITHUB_REPOSITORY") != "Faust-S/Center"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or not ref.startswith(PREFIX)):
        return False
    parent = ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}", parent))
            and all(event.get(k) is False for k in ("created", "deleted", "forced"))
            and event.get("ref") == ref and event.get("before") == parent
            and event.get("after") == head == os.environ["GITHUB_SHA"]
            and git("rev-list", "--parents", "-n", "1", head).split() == [head, parent]
            and git("diff-tree", "--no-commit-id", "--name-status", "-r", parent, head)
                == "A\t" + REQUEST
            and json.loads(Path(REQUEST).read_text(encoding="utf-8"))
                == {**PIN, "prepared_sha": parent})



def run(q, token):
    if not q.checkout(token, PIN["agent"], PIN["agentTree"]):
        return False
    if sys.version_info[:2] != (3, 12):
        q.block("PYTHON_BASELINE")
        return False
    path = "qualification/agent0613/qualify-native-local.ps1"
    if git("-C",str(q.src),"rev-parse","HEAD:"+path) != PIN["coordinatorBlob"]:
        q.block("LOCAL_COORDINATOR_IDENTITY")
        return False
    status("LOCAL_COORDINATOR_IDENTITY","PASS")
    group = os.environ.get("QUALIFICATION_GROUP","")
    if group == "ocr":
        if not sys.platform.startswith("linux") or OCR_MODULE not in q.files:
            q.block("ORIGINAL_OCR_SCOPE")
            return False
        return ocr_gate(q)
    if group != "coordinator" or os.name != "nt":
        q.block("COORDINATOR_GROUP_SCOPE")
        return False
    ps=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    witness=Path(__file__).resolve().with_name("probe.ps1")
    code,raw=q.run("LOCAL_COORDINATOR_PREFLIGHT",
        [ps,"-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass",
         "-File",witness,"-SourceRoot",q.src,"-Scratch",q.root],
        timeout=120,report=False)
    markers=("LOCAL_COORDINATOR_PARSE","LOCAL_COORDINATOR_PARAMETER_CONTRACT",
             "LOCAL_COORDINATOR_HOSTED_REFUSAL")
    good=code==0 and all(raw.splitlines().count(marker+"=PASS")==1 for marker in markers)
    for marker in markers:
        status(marker,"PASS" if marker+"=PASS" in raw.splitlines() else "NOT_CONFIRMED")
    if not good:
        for line in raw.splitlines():
            if re.fullmatch(r"COORDINATOR_PARSE_LINE=[0-9]{1,4}",line):
                print(line,flush=True)
        for reason in ("PREFLIGHT_HOSTED_SCOPE","COORDINATOR_PARSE_FAILED",
                       "COORDINATOR_PARAMETER_CONTRACT","COORDINATOR_NEGATIVE_FIXTURE_EXISTS",
                       "COORDINATOR_HOSTED_REFUSAL"):
            if reason in raw:status("COORDINATOR_FAILURE",reason)
    return good

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None
    ok=False
    clean=True
    try:
        if not admit():
            status("ADMISSION","FAIL")
            return 1
        status("ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-final-source-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        status("FINAL_SOURCE_GATE_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("PRIVATE_T3_OWNER_CHECKOUT","NOT_PERFORMED")
        status("NATIVE_SETUP","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("GROUP_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
