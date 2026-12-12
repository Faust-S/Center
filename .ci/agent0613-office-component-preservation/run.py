"""Exact PowerPoint companion reproduction and ciphertext-only transport. No private T3 access or product activation."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import zipfile
import base64
import urllib.request
import xml.etree.ElementTree as ET

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_OFFICE_COMPONENT_PRESERVATION_ONLY","agent":"f5fc8dffeac5e5347d518df3a3c94eb96700be0b","agentTree":"0f8f8b745ea26af9d68f7603846b27095634f11f","donor":"336d827060dd217f27d6e750606329d141f39415","donorTree":"dda6517282371c820cae2fdfeb1ff433237434d2","historicalRun":48846614069,"originalWorkflow":"5f665d461b97b345213febb1323ea210afb55cc3","securityProbeBlob":"c7d89b26ff1b848d2d5f1577252d7d72e948e4b0","sdk":"10.0.405","runtime":"10.0.16","dependency":"System.Net.Http.WinHttpHandler/10.0.16","targetBytes":200928423,"targetSha":"3af83b63440d7213f8f3409168812ab8abc06cdcd7ff564984c2afac601654dc","deltaBytes":4252293,"deltaBlocks":12,"budget":4325376,"recipientSpkiSha256":"6a3d92a1aefe4d8d84298bcfe8fed1f434734810dc68af85d27df69e5c0b027f","privateT3Checkout":false,"privateSigner":false,"publish":false,"productionActivation":false,"productAccepted":false,"blobs":{"tools/prepare_agent0610_powerpoint_attach.py":"5b18c3fe43ddce469f3f588d75740b2f3266b3c1","tools/measure_agent0610_powerpoint_delta.py":"2c86ee5c6f10f99fb5d4dac5d664f16e93c0404d","runtime/powerpoint_borrowed_bundle.py":"48ee502d5d3bd88cd6586bd98789a30811966f49","config/office-powerpoint-mcp-release.json":"22b0dc8128b8c7da6c3931aea28013c410aeeec8","tests/test_agent0610_powerpoint_borrowed_bundle.py":"4c8d1a6efe74966ae1a328d728f1db890808c4cb"}}''')
BASE = "d23935657a05b8114f201dd2ddef8c1fc171188e"
PREFIX = "refs/heads/ci/once/agent0613-office-component-preservation/"
REQ = ".github/ci-requests/agent0613-office-component-preservation.json"
WF = ".github/workflows/agent0613-office-component-preservation.yml"
SCRIPT = ".ci/agent0613-office-component-preservation/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-office-component-preservation"
INPUTS = "qualification/agent0613/original-inputs"
ARCHIVE = INPUTS + "/iwxa-kernel-k036-protected-history-20261204-candidate.3.zip"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2)
        stream.write("\n")

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
        stderr=subprocess.DEVNULL, encoding="utf-8", timeout=30).strip()

def admit():
    env = os.environ
    ref = env["GITHUB_REF"]
    parent = ref[len(PREFIX):]
    head = git(REQUEST, "rev-parse", "HEAD")
    event = read(Path(env["GITHUB_EVENT_PATH"]))
    need(env.get("GITHUB_ACTIONS") == "true" and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and env.get("GITHUB_REPOSITORY") == "Faust-S/Center" and env.get("GITHUB_EVENT_NAME") == "push"
        and env.get("GITHUB_RUN_ATTEMPT") == "1" and sys.version_info[:2] == (3,12)
        and ref.startswith(PREFIX) and bool(re.fullmatch("[a-f0-9]{40}", parent))
        and event.get("before") == parent and event.get("after") == head == env["GITHUB_SHA"]
        and event.get("ref") == ref and all(event.get(k) is False for k in ("created","deleted","forced"))
        and git(REQUEST,"rev-list","--parents","-n","1","HEAD") == head+" "+parent
        and git(REQUEST,"rev-parse",parent+"^") == BASE
        and set(git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent).splitlines())
            == {"A\t"+WF,"A\t"+SCRIPT,"A\t.ci/agent0613-office-component-preservation/recipient.b64"}
        and git(REQUEST,"diff-tree","--no-commit-id","--name-status","-r",parent,head) == "A\t"+REQ
        and not git(REQUEST,"status","--porcelain","--untracked-files=all")
        and read(REQUEST/REQ) == dict(PIN,preparedSha=parent), "ADMISSION_REFUSED")
    print("ADMISSION=PASS", flush=True)

def exact(root, commit, tree):
    need(git(root,"rev-parse","HEAD")==commit and git(root,"rev-parse","HEAD^{tree}")==tree
        and not git(root,"status","--porcelain","--untracked-files=all"), "EXACT_CHECKOUT_REQUIRED")

def run(args, cwd, name, timeout=360, allow_fail=False):
    with (OUT/(name+".log")).open("xb") as log:
        proc = subprocess.run([str(a) for a in args], cwd=cwd, stdout=log,
            stderr=subprocess.STDOUT, check=False, timeout=timeout,
            env={k:v for k,v in os.environ.items() if k.lower()!="psmodulepath"} if str(args[0]).lower().endswith("powershell.exe") else None)
    if not allow_fail:
        need(proc.returncode==0, name+"_FAILED")
    return proc.returncode


def inputs():
    admit()
    agent=WORK/"private-agent"
    donor=WORK/"original-powerpoint"
    exact(agent,PIN["agent"],PIN["agentTree"])
    exact(donor,PIN["donor"],PIN["donorTree"])
    need(all(git(agent,"rev-parse","HEAD:"+k)==v for k,v in PIN["blobs"].items()),"OFFICE_AGENT_RECIPE_PIN")
    need(git(REQUEST,"rev-parse","HEAD:.ci/agent0612-powerpoint-security/probe.py")==PIN["securityProbeBlob"],"SECURITY_PROBE_PIN")
    public=base64.b64decode((REQUEST/".ci/agent0613-office-component-preservation/recipient.b64").read_text().strip(),validate=True)
    need(sha(public)==PIN["recipientSpkiSha256"],"RECIPIENT_PIN")
    print("ORIGINAL_OFFICE_INPUTS=PASS",flush=True)

def transport():
    admit()
    token=os.environ.pop("TRANSPORT_TOKEN","")
    need(bool(token),"TRANSPORT_TOKEN_REQUIRED")
    root=Path(os.environ["RUNNER_TEMP"])/"encrypted-input"
    sealed=root/"office.sealed"
    receipt=root/"receipt.json"
    need(set(root.iterdir())=={sealed,receipt} and all(p.is_file() and not p.is_symlink() for p in (sealed,receipt)),"SEALED_INVENTORY")
    r=read(receipt)
    raw=sealed.read_bytes()
    need(r["schema"]=="IWXA_AGENT0613_OFFICE_SEALED_V1" and r["agent"]==PIN["agent"] and r["request"]==os.environ["GITHUB_SHA"]
         and r["recipientSpkiSha256"]==PIN["recipientSpkiSha256"] and r["targetSha256"]==PIN["targetSha"]
         and r["targetBytes"]==PIN["targetBytes"] and r["bundleBytes"]+412==len(raw)
         and 0<r["bundleBytes"]<5*1024*1024 and r["sealedSha256"]==sha(raw)
         and r["productAccepted"] is False and r["productionWriteActivation"] is False
         and r["privateT3Checkout"] is False and r["securityAudit"]=="PASS","SEALED_SCOPE")
    def api(path,obj):
        request=urllib.request.Request("https://api.github.com/repos/Faust-S/Center"+path,
            data=json.dumps(obj).encode(),method="POST",headers={"Authorization":"Bearer "+token,
                "Accept":"application/vnd.github+json","Content-Type":"application/json","X-GitHub-Api-Version":"2022-11-28"})
        with urllib.request.urlopen(request,timeout=60) as response:
            return json.load(response)
    head=os.environ["GITHUB_SHA"]
    manifest=dict(schema="IWXA_AGENT0613_OFFICE_CIPHERTEXT_TRANSPORT_V1",request=head,receipt=r,parts=[])
    entries=[]
    for index,offset in enumerate(range(0,len(raw),524288)):
        part=raw[offset:offset+524288]
        name=f"ciphertext/part-{index:04d}.sealed"
        b=api("/git/blobs",dict(content=base64.b64encode(part).decode(),encoding="base64"))["sha"]
        need(b==hashlib.sha1(b"blob "+str(len(part)).encode()+bytes([0])+part).hexdigest(),"TRANSPORT_BLOB")
        entries.append(dict(path=name,mode="100644",type="blob",sha=b))
        manifest["parts"].append(dict(path=name,bytes=len(part),sha256=sha(part),blob=b))
    entries.append(dict(path="transport.json",mode="100644",type="blob",content=json.dumps(manifest,indent=2)+"\n"))
    tree=api("/git/trees",dict(tree=entries))["sha"]
    commit=api("/git/commits",dict(message="Temporary encrypted Office component transport only [skip ci]",tree=tree,parents=[head]))["sha"]
    branch="refs/heads/transport/agent0613-office-component-preservation/"+head
    result=api("/git/refs",dict(ref=branch,sha=commit))
    need(result["ref"]==branch and result["object"]["sha"]==commit,"TRANSPORT_REF")
    print("OFFICE_CIPHERTEXT_TRANSPORT_COMMIT="+commit,flush=True)
    print("OFFICE_CIPHERTEXT_SHA256="+sha(raw),flush=True)
    print("OFFICE_CIPHERTEXT_BYTES="+str(len(raw)),flush=True)
    print("OFFICE_CIPHERTEXT_PARTS="+str(len(manifest["parts"])),flush=True)
    print("PRIVATE_REPOSITORY_WRITE=false",flush=True)

if __name__=="__main__":
    try:
        {"--admit":admit,"--inputs":inputs,"--transport":transport}[sys.argv[1]]()
    except Exception as error:
        code=str(error)
        print("OFFICE_FAILURE="+(code if re.fullmatch("[A-Z_0-9]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
