"""Exact full Agent 0.6.11 qualification using original disposable owners."""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification, cleanup_private, status, MODELING
PIN=json.loads("{\"agent\":\"26cb578e456b8f9ac07588325d1d65f61c696bb8\",\"agentTree\":\"a12448fc284c5cfb3560a8eeaaf7c83142f25293\",\"scope\":\"CONSOLIDATED_AGENT0611_FULL_SOURCE_AND_DESKTOP\",\"installedAccepted\":false,\"publish\":false}")
REQUEST=".github/ci-requests/agent0611-release-full.json"
PREFIX="refs/heads/ci/once/agent0611-release-full/"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**PIN,"prepared_sha":parent})

# All original tests are included in exactly one Python group. Native
# prerequisites are isolated from ordinary Core, not skipped or simulated.
ROUTING_ORDINALS = (103, 104, 105, 106, 111)
OCR_ORDINAL = 158

def run(q, token):
    if not q.checkout(token,PIN["agent"],PIN["agentTree"]):
        return False
    if sys.version_info[:2] != (3,12):
        q.block("PYTHON_BASELINE")
        return False
    catalogue = [p for p in q.files if re.fullmatch(r'tests/(?:[A-Za-z0-9_]+/)*test_[A-Za-z0-9_]+\.py',p)]
    core = [p for p in catalogue if not MODELING.fullmatch(p)]
    modeling = [p for p in catalogue if MODELING.fullmatch(p)]
    if (len(catalogue),len(core),len(modeling)) != (681,657,24):
        q.block("FULL_CATALOGUE_ADMISSION")
        return False
    from release_gate import OCR_MODULE, ocr_gate
    ocr = [core[OCR_ORDINAL-1]]
    routing = [core[i-1] for i in ROUTING_ORDINALS]
    ordinary = [p for p in core if p not in routing and p not in ocr]
    all_python = ordinary + routing + ocr + modeling
    if ocr != [OCR_MODULE] or len(ordinary)!=651 or len(all_python)!=681 or len(set(all_python))!=681 or set(all_python)!=set(catalogue):
        q.block("FULL_CATALOGUE_ADMISSION")
        return False
    status("FULL_CATALOGUE_ADMISSION","PASS")
    status("PYTHON_CATALOGUE",len(catalogue))
    group = os.environ.get("QUALIFICATION_GROUP","")
    # Retry only the unfinished Core partition of the same exact source.
    # Stable round-robin distribution: every ordinary module belongs to one
    # and only one shard. Prior native and Desktop results are not replaced.
    count = 10
    groups = [ordinary[i::count] for i in range(count)]
    flattened = [p for files in groups for p in files]
    if (len(flattened) != 651 or len(set(flattened)) != 651
            or set(flattened) != set(ordinary)
            or sorted(len(files) for files in groups) != [65]*9 + [66]):
        q.block("CORE_SHARD_ADMISSION")
        return False
    match = re.fullmatch(r"core-([0-9]{2})",group)
    if match is None:
        return False
    index = int(match.group(1))-1
    if not 0 <= index < count:
        return False
    files = groups[index]
    status("CORE_SHARD_ADMISSION","PASS")
    status("CORE_SHARD_INDEX",index+1)
    status("CORE_SHARD_COUNT",count)
    status("CORE_SHARD_MODULES",len(files))
    import hashlib
    status("CORE_SHARD_MANIFEST_SHA256",hashlib.sha256("\n".join(files).encode("utf-8")).hexdigest())
    status("CORE_COMPLETE_MANIFEST_SHA256",hashlib.sha256("\n".join(ordinary).encode("utf-8")).hexdigest())
    if index == 0:
        q.run("PYTHON_COMPILE",[sys.executable,"-m","compileall","-q","adapters","runtime","cells","providers","surfaces"],timeout=180)
    py=q.venv("coreqa",["requirements-ci.txt"])
    if py is None:
        return False
    if index == 0:
        code,raw=q.run("ARCHITECTURE_DIAGNOSTIC",[py,q.src/"tools/dependency_graph_check.py"],timeout=120,report=False)
        try:
            result=json.loads(raw)
            issues=result["issues"]
            if not isinstance(issues,list):
                raise ValueError("invalid architecture report")
            for item in issues:
                rule=item.get("rule")
                coordinate=q.coordinates.get(item.get("path"))
                if rule in {"FD-01","FD-02","FD-03","FD-04","FD-05","FD-06","FD-07","FD-08","CR-01"} and coordinate:
                    status("ARCHITECTURE_RULE_FILE",rule+":"+str(coordinate))
            status("ARCHITECTURE_ISSUES",len(issues))
            good=code==0 and result.get("status")=="PASS" and not issues
        except (ValueError,TypeError,KeyError,AttributeError):
            good=False
        q.results["ARCHITECTURE_DIAGNOSTIC"]=good
        status("ARCHITECTURE_DIAGNOSTIC","PASS" if good else "FAIL")
    q.pytest("CORE_REGRESSION",py,files,timeout=3300)

    status("INSTALLED_GUI","NOT_RUN")
    return all(q.results.values())

def main():
    if not admit():
        status("ADMISSION","FAIL")
        return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-full-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root)
        ok=run(q,token)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        status("FULL_QUALIFICATION_INTERNAL","FAIL")
    finally:
        del token
        clean=cleanup_private(root)
        status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("GROUP_QUALIFICATION","PASS" if ok and clean else "FAIL")
    status("PRODUCT_ACCEPTED","false")
    return 0 if ok and clean else 1

if __name__=="__main__":
    sys.exit(main())
