"""Build the original source package, verify all manifest bytes, and exercise extracted T4.
No installer, no native Node bundle, no real provider or model. All scratch is disposable.
"""
import hashlib, json, os, re, shutil, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath

SUPPORT={
    "requirements.txt","config/runtime-bootstrap/windows-runtime-wheels.json",
    "tools/ensure_windows_python_runtime.ps1","runtime/daily_driver_engine.py",
    "runtime/personal_agent.py","runtime/browser_mcp_bundle.py",
    "runtime/web_research_materials.py","cells/interaction_surface.py",
}
def need(ok,stage):
    if not ok:raise RuntimeError(stage)
def emit(key,value="PASS"):print("T4_PACKAGE_"+key+"="+str(value),flush=True)
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.DEVNULL).decode("utf-8")
def blob(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode("ascii")+raw).hexdigest()
def safe_rel(rel):
    path=PurePosixPath(rel)
    return bool(rel and not path.is_absolute() and str(path)==rel and "\\" not in rel and ":" not in rel and all(p not in ("",".","..") for p in path.parts))
def check_extracted(root):
    sys.path.insert(0,str(root))
    from runtime import t4_quantities_tool as quantity
    from runtime import t4_combined_research as combined
    from runtime import t4_synthesis_bridge as bridge
    from runtime import t4_research_readiness as readiness
    from runtime import t4_research_task,t4_continuation_task,t4_gap_task,t4_research_assessment_task,t4_synthesis_task,t4_task_binding
    for module in (quantity,combined,bridge,readiness,t4_research_task,t4_continuation_task,t4_gap_task,t4_research_assessment_task,t4_synthesis_task,t4_task_binding):
        need(Path(module.__file__).resolve().is_relative_to(root),"IMPORT")
    quantity.original_files(root)
    combined.original_research_files(root)
    bridge.original_file(root)
    readiness.original_file(root)
    emit("EXTRACTED_PYTHON")
    # This is the original fail-closed capability gate, not a fake installed node.
    need(quantity.installed_available(root) is False and not (root/"desktop/browser-mcp/node.exe").exists(),"FAIL_CLOSED")
    emit("WITHOUT_PINNED_NODE_FAIL_CLOSED")
    node=shutil.which("node")
    need(bool(node),"NODE")
    scripts=[root/"runtime"/name for name in ("t4_quantity_worker.mjs","t4_combined_worker.mjs","t4_synthesis_worker.mjs")]
    run=subprocess.run([node,"--input-type=module","-e","import {pathToFileURL} from 'node:url'; for(const p of process.argv.slice(1)) await import(pathToFileURL(p).href);",*map(str,scripts)],cwd=root/"runtime",capture_output=True,timeout=45)
    need(run.returncode==0,"NODE")
    emit("EXTRACTED_NODE")
    context={"ownerId":"iwxa.personal-agent","contextId":"personal","revision":"a"*64}
    materials=[{"receipt_id":"TRR-first","url":"https://example.org/first","capturedAt":"2026-12-12T00:00:00Z","state":"READ","text":"Clock speed of 48 MHz."},
               {"receipt_id":"TRR-second","url":"https://example.org/second","capturedAt":"2026-12-12T00:00:00Z","state":"READ","text":"Clock speed of 20 MHz."},
               {"receipt_id":"TRR-unread","url":"https://example.org/unread","capturedAt":"2026-12-12T00:00:00Z","state":"UNAVAILABLE"}]
    request={"context":context,"materials":materials,"search":{"question":"clock speed","options":{"decimalMark":".","dimension":"frequency","fieldLabel":"clock speed of","fieldPosition":"BEFORE_VALUE","limit":12}}}
    first=quantity._invoke(root,Path(node).resolve(strict=True),request)
    candidates=first["preview"]["candidates"]
    need(first["preview"]["context"]==context and len(candidates)==2 and {v["quantity"] for v in candidates}=={"48 MHz","20 MHz"} and first["comparison"] is None,"QUANTITY")
    picks=sorted(candidates,key=lambda v:v["quantity"]!="48 MHz")
    request["interpretations"]=[{"id":v["id"],"metric":"declared clock","basis":"declared frequency","role":"SCALAR"} for v in picks]
    result=quantity._invoke(root,Path(node).resolve(strict=True),request)["comparison"]
    need(result["comparisons"]==[{"leftId":picks[0]["id"],"rightId":picks[1]["id"],"relation":"LEFT_GREATER","reason":None}] and result["requiresHumanReview"] is True and result["independentVerification"] is False,"QUANTITY")
    emit("QUANTITY_PREVIEW_COMPARISON")
def build(root,scratch,pin,tree):
    need(root.parent==scratch and scratch.name.startswith("iwxa-agent065-") and not root.is_symlink(),"BUILD")
    sys.path.insert(0,str(root))
    from tools import build_explorer_package as builder
    from runtime.explorer_bootstrap import validate_package_manifest
    need(builder.ROOT.resolve()==root and builder.source_identity()==(pin,tree),"BUILD")
    listing=git(root,"ls-tree","-r","HEAD").splitlines()
    tracked={}
    for line in listing:
        meta,rel=line.split("\t",1)
        mode,kind,sha=meta.split()
        if kind=="blob" and (rel.startswith("runtime/t4_") or rel.startswith("runtime/t4-original/") or rel in SUPPORT):
            need(mode=="100644" and safe_rel(rel) and re.fullmatch("[0-9a-f]{40}",sha),"INVENTORY")
            tracked[rel]=sha
    t4={rel for rel in tracked if rel not in SUPPORT}
    need(len(t4)==26 and SUPPORT<=tracked.keys(),"INVENTORY")
    package=scratch/"source-package.zip"
    result=builder.build_package(package)
    need(result["status"]=="BUILT" and result["production_materialization_performed"] is False and result["authorization_granted"] is False and result["personal_credentials_embedded"] is False,"BUILD")
    emit("PIN")
    dest=scratch/"extracted";dest.mkdir()
    prefix="IWXA_EXPLORER/"
    with zipfile.ZipFile(package) as archive:
        raw_manifest=archive.read(prefix+"package-manifest.json")
        manifest=json.loads(raw_manifest)
        validate_package_manifest(manifest)
        need(manifest["source_commit"]==pin and manifest["source_tree"]==tree and manifest["desktop_native_included"] is False and manifest["browser_mcp_included"] is False,"MANIFEST")
        rows=manifest["files"];relpaths=[r["path"] for r in rows]
        need(len(rows)==len(set(relpaths))==len({p.casefold() for p in relpaths}) and all(safe_rel(p) for p in relpaths),"MANIFEST")
        names=archive.namelist()
        need(len(names)==len(set(names)) and set(names)=={prefix+"package-manifest.json",*(prefix+r for r in relpaths)},"MANIFEST")
        need(set(tracked)<=set(relpaths),"INVENTORY")
        emit("MANIFEST")
        total=0
        for row in rows:
            rel=row["path"];target=dest.joinpath(*PurePosixPath(rel).parts)
            need(target.resolve().is_relative_to(dest),"MANIFEST")
            target.parent.mkdir(parents=True,exist_ok=True)
            digest=hashlib.sha256();size=0
            with archive.open(prefix+rel) as stream,target.open("xb") as out:
                for block in iter(lambda:stream.read(1024*1024),b""):
                    size+=len(block);digest.update(block);out.write(block)
            need(size==row["bytes"] and digest.hexdigest()==row["sha256"],"INTEGRITY")
            total+=size
            if rel in tracked:need(blob(target.read_bytes())==tracked[rel],"INTEGRITY")
        (dest/"package-manifest.json").write_bytes(raw_manifest)
        emit("CONTENT");emit("FILES",len(rows));emit("BYTES",total)
        emit("RUNTIME_FILES",len(t4));emit("SUPPORT_FILES",len(SUPPORT))
    need(builder.source_identity()==(pin,tree) and not git(root,"status","--porcelain","--untracked-files=all").strip(),"BUILD")
    run=subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),"--extracted",str(dest)],cwd=dest,capture_output=True,timeout=180)
    for line in run.stdout.decode("utf-8",errors="replace").splitlines():
        if line in {"T4_PACKAGE_EXTRACTED_PYTHON=PASS","T4_PACKAGE_EXTRACTED_NODE=PASS","T4_PACKAGE_QUANTITY_PREVIEW_COMPARISON=PASS","T4_PACKAGE_WITHOUT_PINNED_NODE_FAIL_CLOSED=PASS"} or re.fullmatch(r"T4_PACKAGE_FAILURE=(?:IMPORT|NODE|QUANTITY|FAIL_CLOSED|OTHER)",line):print(line,flush=True)
    need(run.returncode==0,"IMPORT")
def main():
    try:
        if len(sys.argv)==3 and sys.argv[1]=="--extracted":
            check_extracted(Path(sys.argv[2]).resolve(strict=True))
        elif len(sys.argv)==5:
            build(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve(strict=True),sys.argv[3],sys.argv[4])
        else:raise RuntimeError("OTHER")
        return 0
    except Exception as exc:
        stage=str(exc) if type(exc) is RuntimeError and str(exc) in {"BUILD","MANIFEST","INVENTORY","INTEGRITY","IMPORT","NODE","QUANTITY","FAIL_CLOSED"} else "OTHER"
        emit("FAILURE",stage);return 1
if __name__=="__main__":sys.exit(main())
