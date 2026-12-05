"""Preflight the exact sender before starting the native build (no private key)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from seal import NAME, PIN, TREE, sha, HEADER, MAGIC

def run():
    with tempfile.TemporaryDirectory(prefix="iwxa-seal-test-") as temp:
        root = Path(temp)
        setup, receipt, accepted, bundle = (root / n for n in ("fixture.exe", "receipt.json", "accepted.json", "bundle.zip"))
        setup.write_bytes(b"fixture-not-an-installer\x00" * 100000)
        bundle.write_bytes(b"fixture-bundle")
        digest = sha(setup)
        build = dict(status="BUILT_UNQUALIFIED", private_source_commit=PIN, private_source_tree=TREE, version="0.6.10", setup_sha256=digest, setup_bytes=setup.stat().st_size)
        proof = dict(status="PRIVATE_NATIVE_WINDOW_CORE_REPAIR_UNINSTALL_PASS", source_commit=PIN, source_tree=TREE, setup_sha256=digest, private_artifacts_uploaded_to_public=False)
        env = dict(os.environ, GITHUB_RUN_ID="1")
        def invoke(a,b,out):
            receipt.write_bytes(a)
            accepted.write_bytes(b)
            return subprocess.run([sys.executable, str(Path(__file__).with_name("seal.py")), str(setup), str(receipt), str(accepted), str(bundle), str(out)], env=env, capture_output=True, text=True)
        enc = lambda x,e: json.dumps(x,ensure_ascii=False).encode(e)
        for i,(a,b) in enumerate((("utf-16","utf-8"),("utf-8-sig","utf-16"),("utf-8","utf-8-sig"),("utf-16","utf-16"))):
            out=root/str(i)
            r=invoke(enc(build,a),enc(proof,b),out)
            assert r.returncode==0, r.stderr
            assert r.stdout.strip()=="ENCRYPTED_CANDIDATE_DELIVERY=PASS"
            sealed=out/NAME
            m=json.loads((out/"metadata.json").read_bytes())
            assert m["setup_sha256"]==digest and m["encrypted_sha256"]==sha(sealed)
            assert m["powerpoint_bundle_sha256"]==sha(bundle) and m["qualification_run"]==1
            with sealed.open("rb") as f:
                magic,pin,tree,size,plain,*_=HEADER.unpack(f.read(HEADER.size))
            assert (magic,pin.decode(),tree.decode(),size,plain.hex())==(MAGIC,PIN,TREE,setup.stat().st_size,digest)
            assert sealed.stat().st_size==HEADER.size+size+16
        bad=((enc({**build,"private_source_commit":"0"*40},"utf-16"),enc(proof,"utf-8")),
             (enc(build,"utf-8"),enc({**proof,"status":"FAIL"},"utf-16")),
             (enc({**build,"setup_sha256":"0"*64},"utf-16"),enc(proof,"utf-8")),
             (enc(build,"utf-16"),enc({**proof,"private_artifacts_uploaded_to_public":True},"utf-8")),
             (b"\xff\xfe\xff",enc(proof,"utf-8")),
             (b"[]",enc(proof,"utf-8")))
        for i,(a,b) in enumerate(bad):
            out=root/f"bad{i}"
            r=invoke(a,b,out)
            assert r.returncode!=0 and not out.exists()
        out=root/"0"
        old=sha(out/NAME)
        r=invoke(enc(build,"utf-16"),enc(proof,"utf-8"),out)
        assert r.returncode!=0 and sha(out/NAME)==old
    print("DELIVERY_SEAL_PREFLIGHT=PASS 11/11")

if __name__=="__main__":
    run()
