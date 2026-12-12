"""Source-only original builder qualification. No native artifacts or install."""
import hashlib,json,re,sys,zipfile
from pathlib import Path

def require(ok,reason):
    if not ok:raise ValueError(reason)

def blob(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode("ascii")+raw).hexdigest()

def main():
    root=Path(sys.argv[1]).resolve(strict=True)
    output=Path(sys.argv[2]).absolute()
    pin=json.loads(sys.argv[3])
    require(not output.exists() and not output.is_relative_to(root),"OUTPUT_SCOPE")
    sys.path.insert(0,str(root))
    require(blob((root/"tools/build_explorer_package.py").read_bytes())==pin["builderBlob"],"BUILDER_PIN")
    from tools import build_explorer_package as builder
    from runtime.explorer_bootstrap import validate_package_manifest
    from runtime.browser_mcp_bundle import NODE_VERSION,NODE_EXE_SHA256
    require(builder.ROOT==root and builder.source_identity()==(pin["agent"],pin["agentTree"]),"SOURCE_PIN")
    require(NODE_VERSION==pin["nodeVersion"] and NODE_EXE_SHA256==pin["nodeSHA256"],"INSTALLED_NODE_POLICY")
    print("T4_PAYLOAD_NODE_POLICY=PASS",flush=True)
    expected=pin["payloadPins"]
    require(len(expected)==37 and all(blob((root/path).read_bytes())==digest for path,digest in expected.items()),"RAW_SOURCE_BLOBS")
    print("T4_PAYLOAD_SOURCE_BLOBS=37",flush=True)
    result=builder.build_package(output)
    require(result["status"]=="BUILT" and result["production_materialization_performed"] is False and result["authorization_granted"] is False,"BUILDER_SCOPE")
    with output.open("rb") as stream:
        require(hashlib.file_digest(stream,"sha256").hexdigest()==result["package_sha256"],"ARCHIVE_SHA")
    prefix="IWXA_EXPLORER/"
    with zipfile.ZipFile(output) as z:
        raw=z.read(prefix+"package-manifest.json")
        manifest=json.loads(raw)
        validate_package_manifest(manifest)
        require(manifest==result["manifest"] and manifest["source_commit"]==pin["agent"] and manifest["source_tree"]==pin["agentTree"],"MANIFEST_IDENTITY")
        require(manifest["runtime_mode"]=="EXPLICIT_EXTERNAL_RUNTIME" and not manifest["managed_runtime_artifacts"] and all(manifest[k] is False for k in ("desktop_native_included","browser_mcp_included","t3_original_one_dist_included","t3_original_signer_included","powerpoint_borrowed_bundle_included","personal_credentials_embedded","owner_specific_paths_embedded")),"SOURCE_ONLY_SCOPE")
        files=manifest["files"]
        rows={row["path"]:row for row in files}
        require(len(rows)==len(files) and set(expected)<=rows.keys(),"REQUIRED_ROWS")
        require({p for p in rows if p.startswith(("runtime/t4_","runtime/t4-original/"))}=={p for p in expected if p.startswith(("runtime/t4_","runtime/t4-original/"))},"T4_INVENTORY")
        names=z.namelist()
        require(len(names)==len(set(names)) and set(names)=={prefix+"package-manifest.json"}|{prefix+p for p in rows},"ZIP_INVENTORY")
        h=hashlib.sha256()
        for rel in sorted(rows):
            row=rows[rel]
            require(type(row["bytes"]) is int and row["bytes"]>=0 and re.fullmatch("[a-f0-9]{64}",row["sha256"]) is not None,"ROW_SHAPE")
            info=z.getinfo(prefix+rel)
            require(info.file_size==row["bytes"] and not info.is_dir(),"MEMBER_SIZE")
            with z.open(info) as stream:
                require(hashlib.file_digest(stream,"sha256").hexdigest()==row["sha256"],"MEMBER_HASH")
            h.update(rel.encode("utf-8")+bytes((0,))+bytes.fromhex(row["sha256"]))
        require(h.hexdigest()==manifest["source_sha256"],"SOURCE_DIGEST")
        for rel,sha in expected.items():
            require(blob(z.read(prefix+rel))==sha,"PACKAGED_GIT_BLOB")
        print("T4_PAYLOAD_ARCHIVE_MEMBERS="+str(len(rows)),flush=True)
        print("T4_PAYLOAD_MANIFEST_BYTES="+str(len(raw)),flush=True)
        print("T4_PAYLOAD_PINNED_ROWS=37",flush=True)
        print("T4_PAYLOAD_ORIGINAL_ROWS=11",flush=True)
        print("T4_PAYLOAD_NATIVE_NODE=NOT_RUN",flush=True)
    require(builder.source_identity()==(pin["agent"],pin["agentTree"]),"FINAL_SOURCE_PIN")
    builder.assert_source_tree_clean_and_tracked(builder.payload_files())
    print("T4_PAYLOAD_COMPLETE=PASS",flush=True)

if __name__=="__main__":
    main()
