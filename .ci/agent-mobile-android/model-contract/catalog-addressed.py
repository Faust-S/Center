"""Addressed source verification, no weight downloads, Android or release acceptance."""
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import re
import diagnose as d

def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    d.require(bool(token),"TOKEN_UNAVAILABLE")
    env=dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1")
    with tempfile.TemporaryDirectory(prefix="iwxa-m34-",dir=env["RUNNER_TEMP"]) as tmp:
        root=Path(tmp);source=root/"source"
        auth=dict(env)
        auth.update(GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                    GIT_CONFIG_VALUE_0="AUTHORIZATION: basic "+base64.b64encode(("x-access-token:"+token).encode()).decode())
        d.checkout(source,"https://github.com/Faust-S/iwxa-personal-agent.git",env["PRIVATE_PIN"],env["PRIVATE_TREE"],env,auth)
        del auth,token
        mobile=source/"mobile"
        for name in ("main.mjs","local-model-state.mjs","model-catalog-view.mjs"):
            d.command("JS_SYNTAX",["node","--check",str(mobile/"product"/name)],root,env)
        raw=d.command("ADDRESSED_NODE",["node","--test",str(mobile/"qualification/model-state.test.mjs"),str(mobile/"qualification/model-catalog-view.test.mjs")],root,env)
        for key in ("tests","pass","fail","skipped"):
            value=re.findall(rb"(?m)^# "+key.encode()+rb" ([0-9]+)\r?$",raw)
            d.require(len(value)==1,"NODE_RECEIPT")
            d.status("NODE_"+key.upper(),int(value[0]))
        d.command("KOTLIN_COMPILE",["kotlinc",str(mobile/"native/android/RecommendedDownloadPolicy.kt"),str(mobile/"qualification/RecommendedDownloadPolicyTest.kt"),"-include-runtime","-d",str(root/"policy.jar")],root,env,180)
        kt=d.command("KOTLIN_POLICY",["java","-jar",str(root/"policy.jar")],root,env)
        d.require(b"RECOMMENDED_DOWNLOAD_POLICY=97/97" in kt,"KOTLIN_RECEIPT")
        d.status("KOTLIN_POLICY_COUNT","97/97")
        catalog=json.loads((mobile/"native/recommended-models.json").read_text())
        d.qwen.profile(catalog)
        d.balanced.profile(catalog)
        rows=catalog["profiles"]
        d.require(len(rows)==10 and len({p["id"] for p in rows})==10 and len({p["key"] for p in rows})==10,"CATALOG_COUNT")
        pinned=json.loads(Path(__file__).with_name("catalog-probes.json").read_text())
        new=[p for p in rows if p["key"] not in ("light","balanced","vision")]
        d.require(len(new)==7,"CATALOG_NEW_COUNT")
        for p in new:
            match=[v for v in pinned if v[0]==p["key"]]
            d.require(len(match)==1,"CATALOG_KEY")
            k,repo,rev,file,digest=match[0]
            d.require((p["repository"],p["revision"],p["file"])==(repo,rev,file) and (digest is None or p["sha256"]==digest)
                      and p["license"]=="Apache-2.0" and p["guide"]["qualification"]=="EXPERIMENTAL","CATALOG_NEW_PIN")
        from pathlib import Path as P
        code=Path(__file__).with_name("catalog-view-smoke.mjs")
        d.command("CATALOG_PROJECTION",["node",str(code),str(mobile)],root,env)
        d.status("CATALOG_PROFILES",len(rows))
        d.status("CATALOG_NEW_PROFILES",len(new))
        d.status("PRODUCT_ACCEPTANCE","NOT_RUN")
        d.status("ANDROID_NATIVE","NOT_RUN")
if __name__=="__main__":
    try:
        main()
    except d.StageFailure as exc:
        d.status("CATALOG_BLOCKED",str(exc))
        raise SystemExit(1)
    except Exception:
        d.status("CATALOG_BLOCKED","UNCLASSIFIED")
        raise SystemExit(1)
