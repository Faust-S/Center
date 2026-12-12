"""Exact owner archives and P02 regression; no private output or publication."""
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

PIN=json.loads(r'''{"agent":"4d06d650288ba37b9c8a0708a1cb20d409ab7c06","agentTree":"35bc7aa384b940c113297e77f17356e749676acb","base":"8b725f362ecca4c6ee3d8c9bd7aaf98018326eb5","adapterBlob":"efea9ef08c1774e0579ebac586b491b7647363b6","regressionTestBlob":"42060289f5a83ff65a622d561dba1399e2a9b345","learnTestBlob":"a96611f360a2cb9fe6585fc13f955128937d5384","learnSmallBlob":"fa4e1fe5e70f32b85168a9b0813c413c88212ce6","learnLargeBlob":"7ff96115ccc51885e46b036e72aa57d60eb28113","clubTestBlob":"910f204dfb49a6e73e30390680e9f50d3b651351","clubFixtureBlob":"1229b205c6fda35e2b1e49c7bb45831ad8e64043","priorRun":48946630289,"priorArchiveRun":48893040208,"scope":"AGENT0613_P02_SINGLE_SNAPSHOT_WINDOWS_STAT_REGRESSION_ONLY","publish":false,"productAccepted":false,"independentAccepted":false,"failedRun":48947720960}''')
PREFIX="refs/heads/ci/once/agent0613-p02-snapshot-identity/"
REQUEST=".github/ci-requests/agent0613-p02-snapshot-identity.json"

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
    for path,key in (
        ("adapters/t2_domain_exchange_v1.py","adapterBlob"),
        ("tests/test_t2_domain_exchange_v1.py","regressionTestBlob"),
        ("tests/test_t2_learn_owner_archives.py","learnTestBlob"),
        ("tests/fixtures/learn-owner-archives/browser-export-workspace.iwxa","learnSmallBlob"),
        ("tests/fixtures/learn-owner-archives/workspace-A.iwxa","learnLargeBlob"),
        ("tests/test_t2_club_db8_owner_archive.py","clubTestBlob"),
        ("tests/fixtures/club-db8-owner/club-d02-db8-same-store-2026-10-20.iwxa","clubFixtureBlob"),
    ):
        if git("-C",str(q.src),"rev-parse","HEAD:"+path)!=PIN[key]:
            q.block("QA_INPUT_IDENTITY")
            return False
    status("QA_INPUT_IDENTITY","PASS")
    py=q.venv("agentqa",["requirements-ci.txt"])
    if py is None:
        return False
    all_good=True
    for label,files,count in (
        ("P02_REGRESSION",["tests/test_t2_domain_exchange_v1.py","tests/test_t2_domain_atomic_workspace.py","tests/test_t2_domain_file_bridge.py","tests/test_t2_domain_receipt_match.py"],52),
        ("CLUB_ARCHIVE_REGRESSION",["tests/test_t2_club_db8_owner_archive.py"],6),
        ("LEARN_OWNER_ARCHIVES",["tests/test_t2_learn_owner_archives.py"],3),
    ):
        good=q.pytest(label,py,files,native=True,timeout=900)
        if count is not None:
            try:
                cases=list(ET.parse(q.logs/(label+".xml")).iter("testcase"))
                exact=len(cases)==count and all(c.find("failure") is None and c.find("error") is None and c.find("skipped") is None for c in cases)
            except (OSError,ET.ParseError):
                exact=False
            status(label+"_EXACT_CASES","PASS" if exact else "FAIL")
            good=good and exact
        all_good=all_good and good
    return all_good and all(q.results.values())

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
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-0613-p02-snapshot-",dir=os.environ["RUNNER_TEMP"]))
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,ET.ParseError):
        status("P02_SNAPSHOT_INTERNAL","FAIL")
    finally:
        del token
        if root is not None:
            clean=cleanup_private(root)
            status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
        status("REAL_TASK_NEW_REVISION","NOT_RUN")
        status("LIVE_SITE_ACCEPTANCE","NOT_RUN")
        status("INSTALLED_GUI","NOT_RUN")
        status("PRODUCT_ACCEPTED","false")
    status("P02_SNAPSHOT_QUALIFICATION","PASS" if ok and clean else "FAIL")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
