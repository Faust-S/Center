"""One focused T4 source qualification using the established ephemeral Agent checkout."""
import base64,json,os,re,subprocess,sys,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P={"agent":"480dd59f535f0be5a4c04b49624e84d6c037ffb7","agentTree":"148de7789a442a39b6f99c9257e6daa41f222f6b","priorSourceRun":49275330513,"priorUIRun":49275330513,"builderBlob":"28c40d7b219b66340830b90d51f364c8a030d459","nodeVersion":"22.23.5","nodeSHA256":"247e9693d316da9857e44990e5e11709f596f18112251b8026ec6eed80bdf38a","payloadPins":{"cells/interaction_surface.py":"2d8bb7b4cc2033e850088a78ec4437114b04d4d4","config/runtime-bootstrap/windows-runtime-wheels.json":"9e8853cf62fb9515926e6d6532349fd5074fe397","requirements.txt":"fd09c5c906c6f8bd6813f050c3f4f97469162bf6","runtime/browser_mcp_bundle.py":"77163a84b055c2c8b8228b25d45c862c908141d0","runtime/daily_driver_engine.py":"de87b53241048b1e699ce5ebe0e667b1e4495dd9","runtime/explorer_bootstrap.py":"005a893aa65d8afe637bda4aa85df43db35efcca","runtime/personal_agent.py":"d834a1ddd2e16005120ebecf60eae0235837ed10","runtime/t4-original/RESEARCH_SOURCE.json":"054977816066e05543ed3202c2fa977dc82bae97","runtime/t4-original/SOURCE.json":"de48a82647f9e8e89365ca60d353f89bf1250d41","runtime/t4-original/crossref.mjs":"34ebaf21a345640e41d835826c7191b3f558ec24","runtime/t4-original/evidence-model.mjs":"063a9edf1363c2fc120a3228c2a724372328e68c","runtime/t4-original/research-lineage-readiness.mjs":"a1cb1be0b29dd462cb249ebb39b69f1d77ae138a","runtime/t4-original/research-next-actions.mjs":"2fefbac041ac2ff50fb600d57455f623c133da6d","runtime/t4-original/research-readiness.mjs":"5f2ef008167cacf6d7265a571d30bcea6acf9f06","runtime/t4-original/research-synthesis-references.mjs":"59eceb7cb1fe80d53ec7b53e8d2fcdf8f6b922e2","runtime/t4-original/research-synthesis.mjs":"24038d736d5387282ca696302c444a2ba0118d96","runtime/t4-original/research.mjs":"d4a8f7532cc896a7c94d1aa995e76276a52c4ff2","runtime/t4-original/review.mjs":"eb06a31c8d6fa024b1a268d8c9cb11e56db1d469","runtime/t4_combined_research.py":"b916908b63e3c0011a1bf07bbf4073f2bc580256","runtime/t4_combined_worker.mjs":"3ef1b4b2e6aaf4e7b0462bffecf5f351141ba8ed","runtime/t4_continuation_task.py":"477184d33e2bbfe8305e903bc28809be4e9ef1bd","runtime/t4_gap_task.py":"41db0daa0fbf727026cc3b00653030ef23f1bb73","runtime/t4_quantities_tool.py":"ccbbc2cb4ae4048e8bb6ce525c00b625a1ddf04a","runtime/t4_quantity_contract.py":"61dabe0d8e8e0b30c6a7242ca43aac32ea3951ea","runtime/t4_quantity_entry.mjs":"62a74c332dd5e709053a022359672b1de2192897","runtime/t4_quantity_worker.mjs":"db841cc01f27d73a78c89d9c87275cb9afa918ee","runtime/t4_research_assessment_task.py":"57bdb5e72ef587e12600ea837bba6f2a23907afc","runtime/t4_research_readiness.py":"49b8c7fdc97da35fe0c341faeea701c1b3f93b6c","runtime/t4_research_task.py":"bdc58d3c8970880df67c25ef4b1baa6cf9164207","runtime/t4_result_projection.py":"5fd464f29ef260e03c0a608442fffc460b379f31","runtime/t4_synthesis_bridge.py":"8464e4f431aeb0f3fd30b34c29d23a8cb654377e","runtime/t4_synthesis_task.py":"ec4e7293cb6d3908bde0be008b9e87f144dd0163","runtime/t4_synthesis_worker.mjs":"709ff4101dde2c691d08a03e012df217203bdbbf","runtime/t4_task_binding.py":"3ccd1c071f560a4ca084eac8999808bdfd1c8dd5","runtime/web_research_materials.py":"412e1b29fef78aa4fe5d9da7260b8887434282ba","schemas/causal-binding.schema.json":"d1bd1c808b9e20e0ad9462982e195d9ca6330fa6","schemas/typed-ref.schema.json":"cc2f4b34dc73081496b988769b81010c4eadea5b","runtime/durable_automation.py":"a3772f60ef0826e5293ea7aa60b667e92c419933","schemas/automation-job.schema.json":"e47c3e430cd9ee448ba44e2e32b54b0dbef61e35"},"scope":"T4_FINAL_EXACT_SOURCE_ONLY_PACKAGE_ZIP_BYTE_IDENTITY","installed_accepted":False,"priorOwnerIntegrityRun":49275330513,"priorHistoricalPackageRun":49023117089,"guardBlob":"3528cdea62b6d07dabf34146e22bfd6c4de17676","ownerTestBlob":"a6a61d2962ec101fbc2c29c5333752dcb74cdafd","priorFullPerformanceRun":49250855405,"priorHardenedPackageRun":49113269450}
REQUEST=".github/ci-requests/t4-final-source-package.json"
PREFIX="refs/heads/ci/once/t4-final-source-package/"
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
        and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})
def exact_hardening(q):
    import hashlib
    for rel,expected in (("tools/t3_one_core_payload.py",P["guardBlob"]),
                         ("tests/test_agent0613_native_owner_exact_bytes.py",P["ownerTestBlob"])):
        raw=(q.src/rel).read_bytes()
        c,out=q.run("HARDENED_EXACT_BLOB",["git","rev-parse","HEAD:"+rel],report=False)
        if c or out.strip()!=expected or hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()!=expected:
            status("T4_HARDENED_GUARD_IDENTITY","FAIL")
            return False
    status("T4_HARDENED_GUARD_IDENTITY","PASS")
    return True

def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    if not exact_hardening(q):return False
    token=""
    py=q.venv("payloadqa",["requirements-ci.txt"])
    if py is None:return False
    script=Path(__file__).resolve().with_name("package_probe.py")
    result,out=q.run("T4_SOURCE_PACKAGE",[py,"-B",script,q.src,q.root/"private-source-only.zip",json.dumps(P,separators=(",",":"))],timeout=1200,report=False)
    expected={"NODE_POLICY":"PASS","SOURCE_BLOBS":"39","PINNED_ROWS":"39","ORIGINAL_ROWS":"11","NATIVE_NODE":"NOT_RUN","COMPLETE":"PASS"}
    got={}
    for line in out.splitlines():
        m=re.fullmatch(r"T4_PAYLOAD_(NODE_POLICY|SOURCE_BLOBS|PINNED_ROWS|ORIGINAL_ROWS|NATIVE_NODE|COMPLETE|ARCHIVE_MEMBERS|MANIFEST_BYTES)=(PASS|NOT_RUN|[0-9]{1,9})",line)
        if m:
            if m[1] in got:return False
            got[m[1]]=m[2]
    good=result==0 and all(got.get(k)==v for k,v in expected.items()) and int(got.get("ARCHIVE_MEMBERS","0"))>=39 and int(got.get("MANIFEST_BYTES","0"))>0
    if good:
        for key,value in got.items():status("T4_PAYLOAD_"+key,value)
    status("T4_SOURCE_PACKAGE_BYTE_IDENTITY","PASS" if good else "FAIL")
    status("INSTALLED_WINDOWS_GUI","NOT_RUN")
    final=exact_hardening(q)
    return good and final
def main():
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=None;good=False
    try:
        if not admit():
            status("EXACT_ADMISSION","FAIL");return 1
        status("EXACT_ADMISSION","PASS")
        root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-",dir=os.environ["RUNNER_TEMP"]))
        good=run(Qualification(root),token)
    except Exception:
        status("SOURCE_QUALIFICATION_INTERNAL","FAIL")
    finally:
        if root is not None:
            clean=cleanup_private(root);status("PRIVATE_CLEANUP","PASS" if clean else "FAIL");good=good and clean
    status("T4_FINAL_SOURCE_PACKAGE_QUALIFICATION","PASS" if good else "FAIL")
    return 0 if good else 1
if __name__=="__main__":sys.exit(main())
