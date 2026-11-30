"""Only public HF metadata. Never downloads weights or reads private sources."""
import json
import re
import urllib.request
from pathlib import Path

def read(repo,rev):
    url=f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
    req=urllib.request.Request(url,headers={"User-Agent":"IWXA-catalog-verification/1"})
    with urllib.request.urlopen(req,timeout=30) as r:
        if not r.geturl().startswith("https://huggingface.co/"):
            raise ValueError("redirect")
        data=r.read(4194305)
        if len(data)>4194304:
            raise ValueError("metadata size")
    return json.loads(data)

def main():
    rows=json.loads(Path(__file__).with_name("catalog-probes.json").read_text())
    done=0
    for key,repo,rev,file,expected in rows:
        try:
            m=read(repo,rev)
            if m.get("sha")!=rev or m.get("private") is not False or m.get("gated") not in (False,None):
                raise ValueError("pin")
            parts=[s for s in m["siblings"] if s.get("rfilename")==file]
            if len(parts)!=1:
                raise ValueError("file")
            part=parts[0]
            lfs=part["lfs"]
            digest=lfs["sha256"]
            size=part["size"]
            if type(size) is not int or size!=lfs["size"] or not 4<size<=16*1024**3 or not re.fullmatch(r"[0-9a-f]{64}",digest) or expected and digest!=expected:
                raise ValueError("identity")
            license=(m.get("cardData") or {}).get("license")
            if license not in ("apache-2.0","mit"):
                license="UNSPECIFIED"
            print("CATALOG_PIN="+json.dumps({"key":key,"repo":repo,"revision":rev,"file":file,"bytes":size,"sha256":digest,"license":license},separators=(",",":")),flush=True)
            done+=1
        except Exception as e:
            print("CATALOG_UNVERIFIED="+key+":"+type(e).__name__,flush=True)
    print(f"CATALOG_PINS={done}/{len(rows)}",flush=True)
    return int(done!=len(rows))
if __name__=="__main__":
    raise SystemExit(main())
