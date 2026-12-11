"""Original Club synthetic archive and real local Task, isolated read-only source checkout. Only fixed qualification statuses leave."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status

PIN=json.loads(r'''{"agent":"d0a71a60122124c90de6ce875a16956acc6f8dd8","agentTree":"d00e03ffd95dd6c045260a92bfa6cf90a12c191e","base":"0bf6fdac6f207d3c9a1de128761032377c5b5978","fixtureBlob":"1229b205c6fda35e2b1e49c7bb45831ad8e64043","testBlob":"1f6a4a2180277129f0595ac39e9cdbe45caf3dca","priorRun":48890104402,"scope":"AGENT0613_CLUB_ORIGINAL_ARCHIVE_REAL_LOCAL_TASK_REVIEW_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
PREFIX="refs/heads/ci/once/agent0613-club-real-task/"
REQUEST=".github/ci-requests/agent0613-club-real-task.json"
TEST="tests/test_t2_club_real_local_task.py"
FIXTURE="tests/fixtures/club-db8-owner/club-d02-db8-same-store-2026-10-20.iwxa"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL,
                                   encoding="utf-8").strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]
    head=git("rev-parse","HEAD")
    if (os.environ.get("GITHUB_REPOSITORY")!="Faust-S/Center"
        or os.environ.get("GITHUB_EVENT_NAME")!="push"
        or os.environ.get("GITHUB_RUN_ATTEMPT")!="1"
        or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted"
        or not ref.startswith(PREFIX)):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent))
        and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent
        and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})


def run(q,token):
    if os.name!="nt" or sys.version_info[:2]!=(3,12):
        return False
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):
        return False
    if (git("-C",str(q.src),"rev-parse","HEAD:"+FIXTURE)!=PIN["fixtureBlob"]
            or git("-C",str(q.src),"rev-parse","HEAD:"+TEST)!=PIN["testBlob"]):
        q.block("QA_INPUT_IDENTITY")
        return False
    status("QA_INPUT_IDENTITY","PASS")
    py=q.venv("agentqa",["requirements-ci.txt"])
    if py is None:
        return False
    q.env["IWXA_CLUB_REAL_LOCAL_TASK"]="1"
    if not q.pytest("CLUB_REAL_LOCAL_TASK",py,[TEST],native=True,timeout=1800):
        return False
    cases=list(ET.parse(q.logs/"CLUB_REAL_LOCAL_TASK.xml").iter("testcase"))
    good=len(cases)==1 and all(c.find("failure") is None and c.find("error") is None and c.find("skipped") is None for c in cases)
    status("REQUIRED_REAL_TASK_CASE","PASS" if good else "FAIL")
    return good and all(q.results.values())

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
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-club-task-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,ET.ParseError):
        status("CLUB_REAL_TASK_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("TASK_EXECUTION_REVIEW_RESULT","PASS" if ok else "NOT_CONFIRMED")
        status("CLUB_RETURN_IMPORT","NOT_RUN")
        status("LIVE_SITE_ACCEPTANCE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("CLUB_REAL_TASK_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
