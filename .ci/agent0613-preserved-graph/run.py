"""Qualify the exact non-promoting T3 0.4.4 product graph from preserved Git inputs. No production grants, no new assembly or private signer."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import zipfile

PIN = json.loads(r'''{"schema":"iwxa.ci.once/1","profile":"EXACT_AGENT0613_PRESERVED_GRAPH","source":"eb99da49e0b653cc6c457eba1af479d3c397638d","tree":"ffa57657197620701c7eac0ee141aba7a5682384","agent":"e928f2019dead68e5466ac863d88b97578ea4683","agentTree":"1862dd2f233e476c909ff1a4df24580471a4d754","kernelBlob":"c1fcaf252a965688cdb95f2e04def89bb4192a02","kernelSha":"fe04ed17c7f7caf3354e3e576224b8693df2df699e22b83e30643c665375365e","runtimeSha":"0428bdfeade544f3c962cb2913f3c48c98f1069b4928130a2bd225afa80c823e","bundleSha":"19ca64d6ac2fa7d5caf05db3124b97e2fc1a740e9df7699d6871f653f3bbe530","observationSha":"984b284b649a786007fcf4c9beed3fe2679790aa70d6f20bfc1a9e66af2fe78b","workspaceSha":"18b6acf7f9d64b122f24845879c78db66e340e8a8aa4e45f0c3f05cff1638518","oneDistSha":"b04e9a21a42f9a172cc0ae3d76b6a6d5562d8d6646b1f04eb9f04e1f35b60a0a","privateSigner":false,"productionActivation":false,"publish":false,"productAccepted":false,"nativeSource":"98755b1214e6b0cf4ca775370c62805a505b60c7","nativeTree":"d33299f7c7b84d1a208863402286921e38dfdccc","originalGraphAlgorithmBlob":"a812f5ef998cfc675ac6b3ffbce9a20583a4b3c8","originalSealAlgorithmBlob":"f8d7e76968f3e480e9ea7e0e09f90aaf799f4408","originalPredecessorBlob":"7d9e1af4e4a486cac693f337c85d03b5ffd5b056","originalPredecessorBinding":"98e9562c0b255274c467567b23f555bc703c4f25b99b4ae54f25ca654387f680","preservedAssemblyAgent":"ee719bfb37954d53b79f2fbccb895f194339264d"}''')
BASE = "1a5cf2258d04968b9d69b9ae504d7e74babdaa0f"
PREFIX = "refs/heads/ci/once/agent0613-preserved-graph/"
REQ = ".github/ci-requests/agent0613-preserved-graph.json"
WF = ".github/workflows/agent0613-preserved-graph.yml"
SCRIPT = ".ci/agent0613-preserved-graph/run.py"
WORK = Path(os.environ["GITHUB_WORKSPACE"])
REQUEST = WORK / "request"
OUT = Path(os.environ["RUNNER_TEMP"]) / "agent0613-preserved-graph"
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
            == {"A\t"+WF,"A\t"+SCRIPT,"A\t.ci/agent0613-preserved-graph/graph.mjs"}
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
            stderr=subprocess.STDOUT, check=False, timeout=timeout)
    if not allow_fail:
        need(proc.returncode==0, name+"_FAILED")
    return proc.returncode

def verify():
    admit()
    OUT.mkdir(mode=0o700)
    core_root=WORK/"core"
    agent=WORK/"private-agent"
    exact(core_root,PIN["source"],PIN["tree"])
    exact(agent,PIN["agent"],PIN["agentTree"])
    core=core_root/"packages/t3-core"
    receipt=read(agent/INPUTS/"original-k036-receipt.json")
    decision=read(core/"docs/K036_COMBINED_PROTECTED_COMPONENT_ACCEPTANCE_2026_12_09.json")
    need(decision["releaseAccepted"] is True and decision["productionActivation"] is False
        and receipt["files"]==decision["files"] and decision["archiveSha256"]==PIN["kernelSha"]
        and receipt["archiveGitBlob"]==PIN["kernelBlob"]
        and git(agent,"rev-parse","HEAD:"+ARCHIVE)==PIN["kernelBlob"],"COMPONENT_ACCEPTANCE")
    archive=agent/ARCHIVE
    raw=archive.read_bytes()
    need(len(raw)==1655637 and sha(raw)==PIN["kernelSha"],"ARCHIVE_IDENTITY")
    # Independently restore the preserved pair from exact Git objects, not Actions.
    restored=OUT/"restored"
    run([sys.executable,"-B",agent/"qualification/agent0613/restore-protected-prebinding.py",
        agent/INPUTS/"protected-prebinding/parts.json",restored],agent,"PRESERVED_PAIR_RESTORE")
    obs=read(restored/"observation.json")
    need(obs["observationSha256"]==PIN["observationSha"]
        and sha((restored/"protected-prebinding.zip").read_bytes())==PIN["bundleSha"]
        and sha((restored/"workspace.zip").read_bytes())==PIN["workspaceSha"]
        and sha((restored/"oneDist.zip").read_bytes())==PIN["oneDistSha"],"PAIR_IDENTITY")
    expected={row["path"]:row["sha256"] for row in decision["files"]}
    need(set(expected)=={"_iwxa/loader.js","_iwxa/validator.js","_iwxa/current.json","_iwxa/runtime/0.3.6/runtime.js"},
        "COMPONENT_INVENTORY")
    fixture=OUT/"fixture"
    fixture.mkdir(mode=0o700)
    (fixture/"kernel.zip").write_bytes(raw)
    with zipfile.ZipFile(archive) as z, zipfile.ZipFile(restored/"oneDist.zip") as dist:
        need(len(z.infolist())==4 and set(z.namelist())==set(expected) and z.testzip() is None,"KERNEL_ZIP")
        for row in z.infolist():
            data=z.read(row)
            need(stat.S_IFMT(row.external_attr>>16) in (0,stat.S_IFREG) and sha(data)==expected[row.filename]
                and data==dist.read(row.filename),"KERNEL_MEMBER_OR_DIST_MISMATCH")
            p=fixture/"dist"/row.filename
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(data)
    pointer=read(fixture/"dist/_iwxa/current.json")
    need(pointer["runtime_version"]=="0.3.6" and pointer["contract_version"]=="1.3.0"
        and expected["_iwxa/runtime/0.3.6/runtime.js"]==PIN["runtimeSha"],"RUNTIME_IDENTITY")
    print("PRESERVED_GIT_PAIR_AND_FOUR_KERNEL_FILES=PASS",flush=True)


    # Original module imports require the exact public dependency lock.
    run(["npm","ci","--ignore-scripts","--no-audit","--no-fund"],core,"CORE_NPM")
    script=REQUEST/".ci/agent0613-preserved-graph/graph.mjs"
    output=OUT/"graph.json"
    request=REQUEST/REQ
    run(["node",script,core,agent,restored,request,output],core,"ORIGINAL_GRAPH")
    graph=read(output)
    need(graph["status"]=="EXACT_GRAPH_CANDIDATE_QUALIFIED_NOT_AUTHORIZED"
        and graph["checks"]["sourceFiles"]==65 and graph["checks"]["negativeControls"]==13
        and graph["productionWriteActivation"] is False and graph["productAccepted"] is False
        and graph["stageDPassed"] is False,"GRAPH_EVIDENCE_SCOPE")
    need(not git(core_root,"diff","--name-only","HEAD","--")
        and not git(agent,"status","--porcelain","--untracked-files=all"),"SOURCE_CHANGED")
    # The normalized record consists only of source/byte identities, public
    # source file seals, check results and explicit non-promotion statuses.
    evidence=json.dumps(graph,sort_keys=True,separators=(",",":"))
    print("NORMALIZED_GRAPH_SHA256="+sha(evidence.encode()),flush=True)
    print("NORMALIZED_GRAPH="+evidence,flush=True)

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--admit"]: admit()
        elif sys.argv[1:]==["--qualify"]: verify()
        else: raise ValueError("MODE_REQUIRED")
    except Exception as error:
        code=str(error)
        print("QUALIFICATION_FAILURE="+(code if re.fullmatch("[A-Z0-9_]{1,100}",code) else type(error).__name__),flush=True)
        sys.exit(1)
