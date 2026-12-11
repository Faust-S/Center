"""Original Learn synthetic archive and real local Task, isolated read-only source checkout. Only fixed qualification statuses leave."""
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

PIN=json.loads(r'''{"agent":"0dd44adecf5721218b7c465f2f4f9e70b57a58a6","agentTree":"bfd7082a57ef7559356daa940eeb905318ea7bb9","base":"31bdf5b55ca8deab556c73e9e7211b226c8d241c","fixtureBlob":"7ff96115ccc51885e46b036e72aa57d60eb28113","testBlob":"bf44884337aa52c02ebfdd2d5c454df2359433f3","priorRun":48893040208,"scope":"AGENT0613_LEARN_ORIGINAL_ARCHIVE_REAL_LOCAL_TASK_REVIEW_ONLY","publish":false,"productAccepted":false,"independentAccepted":false}''')
PREFIX="refs/heads/ci/once/agent0613-learn-real-task/"
REQUEST=".github/ci-requests/agent0613-learn-real-task.json"
TEST="tests/test_t2_learn_real_local_task.py"
FIXTURE="tests/fixtures/learn-owner-archives/workspace-A.iwxa"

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
    q.env["IWXA_LEARN_REAL_LOCAL_TASK"]="1"
    if not q.pytest("LEARN_REAL_LOCAL_TASK",py,[TEST],native=True,timeout=1800):
        return False
    cases=list(ET.parse(q.logs/"LEARN_REAL_LOCAL_TASK.xml").iter("testcase"))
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
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-learn-task-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,ET.ParseError):
        status("LEARN_REAL_TASK_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("TASK_EXECUTION_REVIEW_RESULT","PASS" if ok else "NOT_CONFIRMED")
        status("LEARN_RETURN_IMPORT","NOT_RUN")
        status("LIVE_SITE_ACCEPTANCE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("LEARN_REAL_TASK_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
