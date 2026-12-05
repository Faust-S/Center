// Public acceptance evidence for the owner ARM64 candidate, not a build or release.
export const IMAGE_STAGES=Object.freeze([
  "OFFLINE_START","ENGINE_PRESENT","SHARED_MODELS_REDISCOVERED","SHARED_MODELS_VERIFIED",
  "UI_EDIT_SOURCE_SELECTED","UI_EDIT_BOUND","UI_EDIT_PIXELS_CHANGED","UI_GENERATED",
  "UI_PREVIEW","STALE_REJECTED","UI_EXPORT_CANCEL","UI_EXPORT","UI_EXPORT_EXPECTED",
  "UI_CANCEL_REPLACEMENT","UI_CLEAR","MODEL_REMOVED","SHARED_ADAPTER_RETAINED",
  "SHARED_ADAPTER_REMOVED","UI_EDIT_ORIGINAL_UNCHANGED","OFFLINE_END"
]);
export const IMAGE_MARKERS=Object.freeze([
  "IMAGE_DEVICE_FIXTURE_HOST","IMAGE_DEVICE_FIXTURE_READBACK","IMAGE_DEVICE_LCM_FIXTURE_HOST",
  "IMAGE_DEVICE_LCM_FIXTURE_READBACK","IMAGE_STORAGE_SEED","IMAGE_STORAGE_MOVE",
  "IMAGE_STORAGE_UNINSTALL","IMAGE_STORAGE_SURVIVED_UNINSTALL","IMAGE_STORAGE_REINSTALL",
  "IMAGE_STORAGE_DELETE","IMAGE_EDIT_SOURCE_READBACK","IMAGE_EDIT_SOURCE_UNCHANGED","IMAGE_EDIT_MEDIA_SOURCE_UNCHANGED",
  "IMAGE_DEVICE_EXPORT_READBACK","IMAGE_DEVICE_CLEANUP","IMAGE_DEVICE_ROUTE"
].map(x=>"IMG2IMG_"+x));
const PASS=Object.freeze([
  "FULL_MOBILE_SOURCE_REGRESSION","GRAPHICS_EDIT_SOURCE","GRAPHICS_LOCATION_TEST",
  "GRAPHICS_MOVE_TEST","GRAPHICS_RECEIPT_POLICY","ORIGINAL_T3_BUILD",
  "GRAPHICS_APK_IDENTITY","MODEL_ROUTE_INSTALLED","SHARED_STORAGE_REINSTALL_QUALIFICATION",
  "NATIVE_REAL_IMG2IMG_AFTER_REINSTALL","MODEL_ROUTE_APK",...IMAGE_MARKERS
]);
const PIN_FIELDS=["candidate","tree","original_t3","original_t3_tree"];
function require(ok,code){if(!ok)throw Error(code);}
function markers(log){
  require(typeof log==="string"&&log.length<=20*1024*1024,"OWNER_LOG_INVALID");
  const out=new Map();
  for(const raw of log.split(/\r?\n/)){
    const line=raw.replace(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\s+/,"");
    const m=/^([A-Z][A-Z0-9_]+)=([A-Z0-9_./:-]+)$/.exec(line);
    if(m){const a=out.get(m[1])??[];a.push(m[2]);out.set(m[1],a);}
  }
  return out;
}
export function qualifyOwnerEvidence({run,request,log,expected}){
  require(expected&&Number.isSafeInteger(expected.runId)&&expected.runId>0&&
    /^[a-f0-9]{40}$/.test(expected.head??"")&&Number.isSafeInteger(expected.minimumNodeTests)&&
    expected.minimumNodeTests>0&&PIN_FIELDS.every(k=>/^[a-f0-9]{40}$/.test(expected[k]??"")),
    "OWNER_EXPECTED_PINS");
  require(run?.id===expected.runId&&run.head_sha===expected.head&&run.event==="push"&&
    run.path===".github/workflows/agent-mobile-android.yml"&&run.repository?.full_name==="Faust-S/Center"&&
    run.status==="completed"&&run.conclusion==="success","OWNER_INSTALLED_QUALIFICATION");
  require(request&&PIN_FIELDS.every(k=>request[k]===expected[k])&&
    request.scope==="MOBILE_0_5_2_PERSISTENT_MODELS"&&
    request.reason==="REPEAT_EXACT_IMG2IMG_MEDIASTORE_CANDIDATE_AFTER_MAVEN_429"&&
    request.physical==="NOT_RUN","OWNER_QUALIFICATION_REQUEST");
  const seen=markers(log);
  const one=key=>{const values=seen.get(key)??[];require(values.length===1,"OWNER_RECEIPT_"+key);return values[0];};
  for(const key of PASS)require(one(key)==="PASS","OWNER_RECEIPT_"+key);
  const count=(key,min,max)=>{const v=one(key);require(/^(0|[1-9][0-9]*)$/.test(v)&&
    Number.isSafeInteger(Number(v))&&Number(v)>=min&&Number(v)<=max,"OWNER_RECEIPT_"+key);return Number(v);};
  const nodeTests=count("FULL_MOBILE_SOURCE_REGRESSION_TESTS",expected.minimumNodeTests,100000);
  require(count("FULL_MOBILE_SOURCE_REGRESSION_PASS",0,100000)===nodeTests&&
    count("FULL_MOBILE_SOURCE_REGRESSION_FAIL",0,0)===0&&
    count("FULL_MOBILE_SOURCE_REGRESSION_SKIPPED",0,0)===0,"OWNER_SOURCE_REGRESSION");
  require(one("GRAPHICS_RECEIPT_POLICY_TESTS")==="19/19","OWNER_GRAPHICS_POLICY");
  const t3Files=count("APK_T3_VERIFIED_FILES",1,6000);
  require(one("PHYSICAL_ARM64")==="NOT_RUN","OWNER_PHYSICAL_SCOPE");
  const stages=seen.get("IMG2IMG_STAGE")??[];
  require(stages.length===IMAGE_STAGES.length&&stages.every((v,i)=>v===IMAGE_STAGES[i]),"OWNER_IMG2IMG_STAGES");
  const generationMs=count("IMG2IMG_GENERATION_MS",1,1300000);
  return Object.freeze({schema:"IWXA_MOBILE_OWNER_QUALIFICATION/1",runId:run.id,head:run.head_sha,
    ...Object.fromEntries(PIN_FIELDS.map(k=>[k,expected[k]])),nodeTests,t3Files,imagePolicyTests:19,
    imageStages:stages.length,imageMarkers:IMAGE_MARKERS.length,generationMs,physical:"NOT_RUN"});
}
