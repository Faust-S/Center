import test from "node:test";
import assert from "node:assert/strict";
import {qualifyOwnerEvidence,IMAGE_STAGES,IMAGE_MARKERS} from "./qualified-owner-receipt.mjs";
const expected={runId:47537248282,head:"c5562f903c0d283982a155ff0bc9e3c089e74fb4",candidate:"d5b62674a21327a0b18d7b358a6830169a5e5f2f",tree:"4144b89489cba25c8bfb16a565d7af0fbc344018",original_t3:"70596406435db66d6fda82ea735906f43fa1025d",original_t3_tree:"0455a845e88a334a75aaa2e60d87569aff652959",minimumNodeTests:1352};
function fixture(){const run={id:expected.runId,head_sha:expected.head,event:"push",path:".github/workflows/agent-mobile-android.yml",repository:{full_name:"Faust-S/Center"},status:"completed",conclusion:"success"};
 const request={candidate:expected.candidate,tree:expected.tree,original_t3:expected.original_t3,original_t3_tree:expected.original_t3_tree,scope:"MOBILE_0_5_2_PERSISTENT_MODELS",reason:"REPEAT_EXACT_IMG2IMG_MEDIASTORE_CANDIDATE_AFTER_MAVEN_429",physical:"NOT_RUN"};
 const keys=["FULL_MOBILE_SOURCE_REGRESSION","GRAPHICS_EDIT_SOURCE","GRAPHICS_LOCATION_TEST","GRAPHICS_MOVE_TEST","GRAPHICS_RECEIPT_POLICY","ORIGINAL_T3_BUILD","GRAPHICS_APK_IDENTITY","MODEL_ROUTE_INSTALLED","SHARED_STORAGE_REINSTALL_QUALIFICATION","NATIVE_REAL_IMG2IMG_AFTER_REINSTALL","MODEL_ROUTE_APK",...IMAGE_MARKERS];
 const lines=[...keys.map(k=>k+"=PASS"),"FULL_MOBILE_SOURCE_REGRESSION_TESTS=1352","FULL_MOBILE_SOURCE_REGRESSION_PASS=1352","FULL_MOBILE_SOURCE_REGRESSION_FAIL=0","FULL_MOBILE_SOURCE_REGRESSION_SKIPPED=0","GRAPHICS_RECEIPT_POLICY_TESTS=19/19","APK_T3_VERIFIED_FILES=92","PHYSICAL_ARM64=NOT_RUN",...IMAGE_STAGES.map(v=>"IMG2IMG_STAGE="+v),"IMG2IMG_GENERATION_MS=340000"];
 return {run,request,expected:{...expected},log:lines.join("\n")};}
function reject(code,edit){const f=fixture();edit(f);assert.throws(()=>qualifyOwnerEvidence(f),new RegExp(code));}
test("valid evidence binds exact source, counts, stages and scope",()=>{const r=qualifyOwnerEvidence(fixture());assert.equal(r.nodeTests,1352);assert.equal(r.t3Files,92);assert.equal(r.imageStages,20);assert.equal(r.imageMarkers,16);assert.equal(r.generationMs,340000);assert.equal(r.physical,"NOT_RUN");});
test("timestamped runner logs are equivalent",()=>{const f=fixture();f.log=f.log.split("\n").map(l=>"2026-12-05T14:10:18.5737542Z "+l).join("\r\n");assert.equal(qualifyOwnerEvidence(f).nodeTests,1352);});
test("failed or pending qualification cannot admit delivery",()=>{for(const status of ["pending","in_progress","queued"])reject("OWNER_INSTALLED_QUALIFICATION",f=>{f.run.status=status;});reject("OWNER_INSTALLED_QUALIFICATION",f=>{f.run.conclusion="failure";});});
test("other run, commit, workflow, repository or event is rejected",()=>{for(const [k,v] of [["id",1],["head_sha","f".repeat(40)],["path","other.yml"],["repository",{full_name:"Other/Center"}],["event","workflow_dispatch"]])reject("OWNER_INSTALLED_QUALIFICATION",f=>{f.run[k]=v;});});
test("all four private and T3 pins must match",()=>{for(const k of ["candidate","tree","original_t3","original_t3_tree"])reject("OWNER_QUALIFICATION_REQUEST",f=>{f.request[k]="f".repeat(40);});});
test("ordinary image qualification cannot substitute for reinstall",()=>{reject("OWNER_QUALIFICATION_REQUEST",f=>{f.request.reason="QUALIFY_REAL_OFFLINE_MOBILE_IMG2IMG_AND_PERSISTENT_STORAGE";});reject("OWNER_RECEIPT_NATIVE_REAL_IMG2IMG_AFTER_REINSTALL",f=>{f.log=f.log.replace("NATIVE_REAL_IMG2IMG_AFTER_REINSTALL=PASS","NATIVE_REAL_IMG2IMG=PASS");});});
test("every required image and file receipt is mandatory",()=>{for(const key of IMAGE_MARKERS){reject("OWNER_RECEIPT_"+key,f=>{f.log=f.log.replace(key+"=PASS",key+"=FAIL");});reject("OWNER_RECEIPT_"+key,f=>{f.log=f.log.replace(key+"=PASS","");});reject("OWNER_RECEIPT_"+key,f=>{f.log+="\n"+key+"=PASS";});}});
test("ordered stages cannot be omitted or repeated",()=>{for(const stage of IMAGE_STAGES){reject("OWNER_IMG2IMG_STAGES",f=>{f.log=f.log.replace("IMG2IMG_STAGE="+stage+"\n","");});reject("OWNER_IMG2IMG_STAGES",f=>{f.log+="\nIMG2IMG_STAGE="+stage;});}reject("OWNER_IMG2IMG_STAGES",f=>{f.log=f.log.replace("IMG2IMG_STAGE=UI_EDIT_BOUND\nIMG2IMG_STAGE=UI_EDIT_PIXELS_CHANGED","IMG2IMG_STAGE=UI_EDIT_PIXELS_CHANGED\nIMG2IMG_STAGE=UI_EDIT_BOUND");});});
test("regression counts cannot decrease, fail, skip or disagree",()=>{reject("OWNER_RECEIPT_FULL_MOBILE_SOURCE_REGRESSION_TESTS",f=>{f.log=f.log.replace("TESTS=1352","TESTS=1349");});reject("OWNER_SOURCE_REGRESSION",f=>{f.log=f.log.replace("REGRESSION_PASS=1352","REGRESSION_PASS=1351");});for(const k of ["FAIL","SKIPPED"])reject("OWNER_RECEIPT_FULL_MOBILE_SOURCE_REGRESSION_"+k,f=>{f.log=f.log.replace("REGRESSION_"+k+"=0","REGRESSION_"+k+"=1");});});
test("T3 count is variable but exact within bounds",()=>{for(const n of [1,87,113,6000]){const f=fixture();f.log=f.log.replace("APK_T3_VERIFIED_FILES=92","APK_T3_VERIFIED_FILES="+n);assert.equal(qualifyOwnerEvidence(f).t3Files,n);}for(const n of [0,6001])reject("OWNER_RECEIPT_APK_T3_VERIFIED_FILES",f=>{f.log=f.log.replace("APK_T3_VERIFIED_FILES=92","APK_T3_VERIFIED_FILES="+n);});});
test("missing timing, altered receipt policy or physical scope is rejected",()=>{reject("OWNER_RECEIPT_IMG2IMG_GENERATION_MS",f=>{f.log=f.log.replace("IMG2IMG_GENERATION_MS=340000","");});reject("OWNER_GRAPHICS_POLICY",f=>{f.log=f.log.replace("19/19","18/19");});reject("OWNER_PHYSICAL_SCOPE",f=>{f.log=f.log.replace("PHYSICAL_ARM64=NOT_RUN","PHYSICAL_ARM64=PASS");});});

test("terminal control sequences in unrelated log lines are inert",()=>{
  const f=fixture();
  f.log="\x1b[31mCompiler notice\x1b[0m\n\x1b]0;terminal title\x07\n"+f.log+"\n\x1b[32mFinished\x1b[0m";
  assert.equal(qualifyOwnerEvidence(f).imageStages,20);
});
test("decorated or rewritten mandatory receipts are not accepted",()=>{
  for(const text of ["\x1b[32mFULL_MOBILE_SOURCE_REGRESSION=PASS\x1b[0m",
    "FULL_MOBILE_SOURCE_REGRESSION=FAIL\rFULL_MOBILE_SOURCE_REGRESSION=PASS",
    "FULL_MOBILE_SOURCE_REGRESSION=PASS\x1b[K",
    "\x1b]0;FULL_MOBILE_SOURCE_REGRESSION=PASS\x07"]){
    reject("OWNER_RECEIPT_FULL_MOBILE_SOURCE_REGRESSION",f=>{
      f.log=f.log.replace("FULL_MOBILE_SOURCE_REGRESSION=PASS",text);
    });
  }
});
