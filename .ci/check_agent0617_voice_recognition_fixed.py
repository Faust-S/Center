"""One scoped Windows CPU qualification; public output contains fixed states only."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ID="agent0617-voice-recognition-fixed"
REQ=f".github/ci-requests/{ID}.json"
COMMIT="e58463cab55ec3dc412a8720cdfa16ad86be5a1b"
TREE="883747a3694d4a8c53abbec34032e8e1d428abde"
ZIP="753a44d0817f2f2d3585a6240d5e359d8334407a78ba45855645e050a755d7dd"
REV="180301a192bb45bc2b2ca122e0d4aab24ffe7a96"
WAV="e037e1c40496079b172cf8fb4042b4ce5b12dfc8002aaab8b8b3edf1a6ce3aad"
WHEEL="antlr4_python3_runtime-4.9.3-py3-none-any.whl"
INPUTS = (
    (WHEEL,"27fb54512c46ff5e78a44f108fab91097052853c",144590,
     "0f2fde8fa509c7b3aa251345bc0b72613eba814fdd90261eaf3d53ba71a1a80d"),
    ("negation.wav","5ecf38e020a756bec3ca19c6fe149e516ddfcf44",169516,WAV),
)
EXPECTED={"schema":"IWXA_VOICE_WINDOWS_CPU/1","commit":COMMIT,"tree":TREE,
          "zip_sha256":ZIP,"gigaam_revision":REV,"wav_sha256":WAV,
          "scope":"isolated_offline_windows_cpu_strict_synthetic_only","publish":False,"desktop_gui":False}


def require(condition):
    if not condition:
        raise ValueError("qualification condition")


def say(code):
    print("VOICE_WINDOWS_"+code,flush=True)


def git(*args,cwd=None):
    return subprocess.check_output(["git",*args],cwd=cwd,encoding="utf-8",stderr=subprocess.DEVNULL).strip()


def admit():
    head=git("rev-parse","HEAD")
    parent=git("rev-parse","HEAD^")
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    require(os.name=="nt" and event["repository"]["full_name"]=="Faust-S/Center" and event["repository"]["private"] is False)
    require(os.environ["RUNNER_ENVIRONMENT"]=="github-hosted" and os.environ["GITHUB_RUN_ATTEMPT"]=="1")
    require(all(event[k] is False for k in ("created","deleted","forced")))
    require(event["ref"]==f"refs/heads/ci/once/{ID}/{parent}")
    require(event["before"]==parent and event["after"]==head==os.environ["GITHUB_SHA"])
    require(git("rev-list","--parents","-n","1",head).split()==[head,parent])
    require(git("diff","--name-status","--no-renames",parent,head)=="A\t"+REQ)
    require(json.loads(Path(REQ).read_bytes())=={**EXPECTED,"prepared_sha":parent})
    say("ADMISSION=PASS")


def temp_root():
    run_id=os.environ["GITHUB_RUN_ID"]
    require(re.fullmatch(r"[0-9]+",run_id) is not None)
    return Path(os.environ["RUNNER_TEMP"])/("iwxa-voice-"+run_id)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("redirect refused")


def fetch_inputs():
    admit()
    root=temp_root()
    root.mkdir()
    token=os.environ["IWXA_VOICE_FIXTURE_READ_TOKEN"]
    require(bool(token))
    for name,blob,size,pin in INPUTS:
        url=f"https://api.github.com/repos/Faust-S/iwxa-personal-agent/git/blobs/{blob}"
        req=Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
                                 "User-Agent":"IWXA voice qualification"})
        with build_opener(NoRedirect()).open(req,timeout=70) as f:
            require(f.geturl()==url)
            document=f.read(300001)
            require(len(document)<=300000)
        record=json.loads(document)
        require(record.get("sha")==blob and record.get("size")==size and record.get("encoding")=="base64")
        data=base64.b64decode("".join(record["content"].split()),validate=True)
        require(len(data)==size and hashlib.sha256(data).hexdigest()==pin)
        require(hashlib.sha1(b"blob "+str(size).encode()+b"\0"+data,usedforsecurity=False).hexdigest()==blob)
        with (root/name).open("xb") as f:
            f.write(data)
    say("FIXTURE_INPUTS=PASS")


LAB_MARKERS={f"VOICE_LAB_{stage}={status}" for stage in (
    "ARCHIVE","PLATFORM","FIXTURE","DESTINATION","EXTRACT","BOOTSTRAP","OFFLINE_INSTALL",
    "CPU_IMPORT","WORKER_FILES","MODEL_INFERENCE","TRANSCRIPT","SEAL","PYTHON_IDENTITY","IMPORT_TORCH","IMPORT_TORCHAUDIO","IMPORT_TRANSFORMERS","IMPORT_OMEGACONF","IMPORT_SOUNDFILE","IMPORT_SENTENCEPIECE") for status in ("PASS","FAIL")}
DLL_STATUSES={"LOAD_OK","MODULE_NOT_FOUND","PROCEDURE_NOT_FOUND","WRONG_ARCHITECTURE",
              "INITIALIZATION_FAILED","LOAD_FAILED"}


def phase_markers(lines):
    return [line for line in lines if line in LAB_MARKERS]


def run_script(root, script, args, limit, failure, show_phases=False):
    try:
        environment={k:v for k,v in os.environ.items() if not k.upper().startswith(("IWXA_","PIP_","HF_","TRANSFORMERS_"))}
        environment.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1",
                           HF_HOME=str(root/"hf"),PIP_CONFIG_FILE=os.devnull)
        with (root/(failure+".log")).open("xb") as log:
            p=subprocess.run([sys.executable,"-B","-X","utf8",str(script),*map(str,args)],
                             cwd=script.parent,env=environment,stdin=subprocess.DEVNULL,
                             stdout=log,stderr=subprocess.STDOUT,timeout=limit)
        lines=(root/(failure+".log")).read_text(encoding="utf-8",errors="replace").splitlines()
        if show_phases:
            for marker in dict.fromkeys(phase_markers(lines)):
                print(marker,flush=True)
        if p.returncode:
            raise ValueError("child failed")
        return lines[-1]
    except Exception:
        say(failure+"=FAIL")
        raise SystemExit(1) from None


def boot_pip(src,root,wheelhouse):
    pins=json.loads((src/"config/runtime-bootstrap/windows-python.json").read_bytes())["pip"]
    url=pins["wheel_url"]
    p=urlsplit(url)
    require(p.scheme=="https" and p.netloc=="files.pythonhosted.org")
    name=p.path.rsplit("/",1)[-1]
    require(re.fullmatch(r"pip-[0-9.]+-py3-none-any\.whl",name))
    req=Request(url,headers={"User-Agent":"IWXA voice qualification","Accept-Encoding":"identity"})
    with build_opener(NoRedirect()).open(req,timeout=90) as f:
        data=f.read(8_000_001)
    require(0<len(data)<=8_000_000 and hashlib.sha256(data).hexdigest()==pins["wheel_sha256"])
    with (wheelhouse/name).open("xb") as out:
        out.write(data)


def qualify():
    admit()
    src=Path("private-voice").resolve()
    require(git("rev-parse","HEAD",cwd=src)==COMMIT)
    require(git("rev-parse","HEAD^{tree}",cwd=src)==TREE)
    require(not git("status","--porcelain","--untracked-files=no",cwd=src))
    root=temp_root()
    q=src/"qualification/agent0617"
    runtime=json.loads(run_script(root,q/"probe_windows_voice_cpp_runtime.py",[],60,"SYSTEM_RUNTIME"))
    require(runtime["state"]=="WINDOWS_RUNTIME_CHECK" and set(runtime["dlls"])=={"msvcp140.dll","vcomp140.dll"})
    for name,result in runtime["dlls"].items():
        require(result in DLL_STATUSES)
        say(name.upper().split(".")[0]+"="+result)
    wheelhouse=root/"wheelhouse"
    candidates=q/"windows-voice-package-candidate.json"
    pin=src/"config/runtime-bootstrap/windows-python.json"
    archive=root/"offline.zip"
    run_script(root,q/"stage_windows_voice_files.py",
               [candidates,wheelhouse,root/"wheels.json","--python-lock",pin],1200,"PUBLISHER_WHEELS")
    boot_pip(src,root,wheelhouse)
    packaged=json.loads(run_script(root,q/"build_voice_runtime_input_zip.py",
        [candidates,root/"wheels.json",q/"antlr4-wheel-linux-build.json",pin,wheelhouse,
         root/WHEEL,archive,root/"archive.json"],420,"EXACT_ZIP"))
    require(packaged["sha256"]==ZIP and packaged["bytes"]==681836571 and packaged["archive_members_read_back"]==38)
    say("EXACT_ZIP=PASS")
    model=root/"model"
    model_info=json.loads(run_script(root,q/"stage_pinned_gigaam_inputs.py",[model],900,"PUBLISHER_MODEL"))
    require(model_info["revision"]==REV and model_info["asset_count"]==8 and model_info["asset_bytes"]==491866743)
    say("PUBLISHER_MODEL=PASS")
    args=[archive,ZIP,"--model",model,"--wav",root/"negation.wav","--status-only"]
    inputs=json.loads(run_script(root,q/"qualify_windows_voice_runtime.py",[*args,"--check-only"],300,"FULL_INPUT",show_phases=True))
    require(inputs["state"]=="ARTIFACT_CHECK_PASS" and inputs["synthetic_wav_verified"] and inputs["hashed_files"]==35)
    say("FULL_INPUT=PASS")
    result=json.loads(run_script(root,q/"qualify_windows_voice_runtime.py",
        [*args,"--destination",root/"standalone"],1550,"ISOLATED_INFERENCE",show_phases=True))
    require(result["state"]=="ISOLATED_WINDOWS_VOICE_PASS_NOT_AGENT_ACCEPTANCE")
    require(result["synthetic_negation_preserved"] is True and result["agent_installed_tested"] is False)
    require(result["runtime"]["cpu"] is True and re.fullmatch("[0-9a-f]{64}",result["runtime_manifest_sha256"]))
    say("ISOLATED_INFERENCE=PASS")


if __name__=="__main__":
    try:
        {"admit":admit,"fixtures":fetch_inputs,"qualify":qualify}[sys.argv[1]]()
    except Exception:
        say({"admit":"ADMISSION","fixtures":"FIXTURE_INPUTS","qualify":"QUALIFICATION"}.get(sys.argv[1],"UNKNOWN")+"=FAIL")
        raise SystemExit(1) from None
