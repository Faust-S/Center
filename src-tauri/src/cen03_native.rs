// Native corporate port for the ORIGINAL, privately packaged T3 owner.
// It does not implement Reconciliation, D1 IAM, signatures, Store or Kernel.
// There is one trusted executable already owned by the T3 distribution;
// absent original provisioning means NOT_CONNECTED, never a test fallback.
use serde_json::{json,Value};
 use std::{fs::{self,OpenOptions},io::{BufRead,BufReader,Read,Write},
    path::{Path,PathBuf},process::{Child,ChildStdin},
    sync::{mpsc::{self,Receiver},Mutex,TryLockError,atomic::{AtomicBool,Ordering}},time::{Duration,Instant}};
use tauri::{AppHandle,Emitter,Manager};
use uuid::Uuid;
use crate::t3_product_component as t3;
use crate::t3_age_transport as age;

const MAX_REQUEST:usize=256*1024;
const MAX_HOST_REPLY:usize=1024*1024;
const MAX_TASK_CATALOG_COUNT:u64=512;
// The installed original private T3 IWXA parser has a 32 MiB carrier
// limit. The public D3 Host supports larger transfers, but this Windows
// original-owner integration must reject unsupported carriers up front.
const MAX_IWXA:u64=32*1024*1024;
const SCHEMA:&str="IWXA_T3_ADMIN_D3_NATIVE/1";
const SHA_LEN:usize=64;
// Exact original group cardinality. Broad and assigned observation are mutually exclusive.
const MANAGEMENT_GROUP_SIZES:[(&str,usize);7]=[
    ("observe",2),("observeAssigned",1),("issue",1),("review",1),("apply",1),("provision",1),("receive",2)
];
const MAX_MANAGEMENT_GRANTS:usize=8;
fn task_observation_active(groups:&Value)->bool{
    groups["issue"]=="SIGNED_ACTIVE"&&
      (groups["observe"]=="SIGNED_ACTIVE"||groups["observeAssigned"]=="SIGNED_ACTIVE")
}

// Match the original T3 JavaScript .length contract (UTF-16 code units).
// UTF-8 bytes would reject ordinary Russian Task text at half the UI limit.
fn original_text_len(value:&str)->usize{value.encode_utf16().count()}
fn valid_enrollment_details(workspace_id:&str,organization_name:&str)->bool{
    t3::valid_identifier(workspace_id)&&
    !organization_name.trim().is_empty()&&
    original_text_len(organization_name)<=120
}

fn check_org(organization_id:&str)->Result<(),String>{
    if !t3::valid_organization_scope_id(organization_id){
        return Err("CEN_D3_ORGANIZATION_REQUIRED".into());
    }
    Ok(())
}
fn validate_hex(value:Option<&str>)->bool{
    value.is_some_and(|s|s.len()==SHA_LEN &&
        s.bytes().all(|b|b.is_ascii_hexdigit()&&!b.is_ascii_uppercase()))
}
// The original signed publication remains in T3. Only disposable handoff
// copies owned by this product may be removed; ordinary user exports are
// never placed here. Do not let interrupted local openings accumulate.
fn atlas_handoff_directory(app:&AppHandle)->Result<PathBuf,String>{
    let directory=crate::center_product_data_root(app)?.join("atlas-handoff");
    fs::create_dir_all(&directory).map_err(|_|"CEN_D3_ATLAS_HANDOFF_DIRECTORY_FAILED")?;
    let metadata=fs::symlink_metadata(&directory)
        .map_err(|_|"CEN_D3_ATLAS_HANDOFF_DIRECTORY_FAILED")?;
    if !metadata.is_dir()||metadata.file_type().is_symlink(){
        return Err("CEN_D3_ATLAS_HANDOFF_DIRECTORY_INVALID".into());
    }
    // This is a best-effort cleanup, not a transport or reconciliation
    // decision. Fresh copies may be open in Atlas; leave them untouched.
    if let Ok(entries)=fs::read_dir(&directory){
        for entry in entries.flatten(){
            let path=entry.path();
            if path.extension().and_then(|v|v.to_str())!=Some("iwxa")||
               !path.file_stem().and_then(|v|v.to_str()).is_some_and(|v|
                   Uuid::parse_str(v).is_ok_and(|id|id.to_string()==v)){
                continue;
            }
            if let Ok(meta)=fs::symlink_metadata(&path){
                if meta.is_file()&&!meta.file_type().is_symlink()&&
                   meta.modified().ok().and_then(|t|t.elapsed().ok())
                       .is_some_and(|age|age>=Duration::from_secs(24*60*60)){
                    let _=fs::remove_file(&path);
                }
            }
        }
    }
    Ok(directory)
}
fn atlas_publication_operation(value:&Value)->bool{
    value.as_str().and_then(|s|s.strip_prefix("admin:t3:atlas:"))
        .is_some_and(|s|validate_hex(Some(s)))
}
fn valid_management_department_plan(plan:&Value)->bool{
    let label=|v:&Value|v.as_str().is_some_and(|s|!s.is_empty()&&s.trim()==s&&
        s.encode_utf16().count()<=160&&!s.chars().any(|c|c<='\u{1f}'||c=='\u{7f}'));
    if !plan.as_object().is_some_and(|m|m.len()==1){return false;}
    let Some(units)=plan["units"].as_array() else{return false;};
    if units.len()>64{return false;}
    let mut unit_ids=std::collections::HashSet::new();
    let mut total=0usize;
    for unit in units{
        if !unit.as_object().is_some_and(|m|m.len()==3)||
           !unit["id"].as_str().is_some_and(|v|t3::valid_identifier(v)&&unit_ids.insert(v))||
           !label(&unit["name"]){return false;}
        let Some(members)=unit["members"].as_array() else{return false;};
        total+=members.len();if total>256{return false;}
        let mut people=std::collections::HashSet::new();
        if !members.iter().all(|m|m.as_object().is_some_and(|x|x.len()==3)&&
            m["personId"].as_str().is_some_and(|v|t3::valid_identifier(v)&&people.insert(v))&&
            m["enrollmentId"].as_str().is_some_and(t3::valid_identifier)&&label(&m["name"])){
            return false;
        }
    }
    true
}

const DOCUMENT_SELECTION_FIELDS:[&str;8]=["employeePersonId","enrollmentId","assignerPersonId",
    "assignerEnrollmentId","taskId","taskRevisionId","taskPackageSha256","delegationGrantId"];
fn valid_document_selection(input:&Value,write:bool)->bool{
    input.as_object().is_some_and(|m|m.len()==(if write{11}else{8})&&
        DOCUMENT_SELECTION_FIELDS.iter().all(|k|m.contains_key(*k)))&&
    ["employeePersonId","enrollmentId","assignerPersonId","assignerEnrollmentId","delegationGrantId"]
        .iter().all(|k|input[*k].as_str().is_some_and(t3::valid_identifier))&&
    input["employeePersonId"]!=input["assignerPersonId"]&&
    input["taskId"].as_str().is_some_and(|s|s.len()>5&&s.len()<=105&&s.starts_with("task:")&&
        s[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'))&&
    validate_hex(input["taskRevisionId"].as_str())&&validate_hex(input["taskPackageSha256"].as_str())&&
    (!write||(input["confirmed"]==true&&validate_hex(input["expectedRegistryDigest"].as_str())&&
        input["ttlSeconds"].as_u64().is_some_and(|n|n>0&&n<=315360000)))
}
fn verify_document_grant_view(view:&Value,selection:&Value,observed:&Value)->bool{
    let scope=&observed["snapshot"];
    let active=view["recordState"]=="SIGNED_ACTIVE";
    valid_document_selection(selection,false)&&
    view["organizationId"]==scope["organizationId"]&&view["workspaceId"]==scope["workspaceId"]&&
    view["executorId"]==selection["employeePersonId"]&&view["recipientId"]==selection["assignerPersonId"]&&
    view["executorId"]!=scope["actorId"]&&view["recipientId"]!=scope["actorId"]&&
    ["taskId","taskRevisionId","taskPackageSha256","delegationGrantId"].iter().all(|k|view[*k]==selection[*k])&&
    view["originalReadback"]==true&&view["safeToReissue"]==false&&view["documentSigned"]==false&&
    view["documentDelivered"]==false&&validate_hex(view["registryDigest"].as_str())&&
    view["statusSequence"].as_u64().is_some_and(|n|n>0)&&
    view["maxTtlSeconds"].as_u64().is_some_and(|n|n<=315360000)&&
    matches!(view["recordState"].as_str(),Some("NOT_ISSUED"|"POLICY_UNAVAILABLE"|"HOLD"|"SIGNED_ACTIVE"))&&
    (if active{view["grantId"].as_str().is_some_and(t3::valid_identifier)&&
        view["expiresAt"].as_str().is_some_and(|s|s.len()==24&&s.ends_with('Z'))}
      else{view["grantId"].is_null()&&view["expiresAt"].is_null()})
}
fn verify_document_authority_readback(result:&Value,input:&Value,operation:&str,observed:&Value)->bool{
    match operation{
      "d3EmployeeDocumentPolicyReadback"|"d3EmployeeDocumentPolicyEnable"=>{
        result["organizationId"]==observed["snapshot"]["organizationId"]&&
        result["workspaceId"]==observed["snapshot"]["workspaceId"]&&
        result["originalReadback"]==true&&result["grantIssued"]==false&&
        result["enabled"].is_boolean()&&validate_hex(result["registryDigest"].as_str())&&
        result["statusSequence"].as_u64().is_some_and(|n|n>0)&&
        (operation!="d3EmployeeDocumentPolicyEnable"||
         (result["enabled"]==true&&result["registryDigest"]!=input["expectedRegistryDigest"]))
      },
      "d3EmployeeDocumentTaskSelect"=>{
        result.as_object().is_some_and(|m|m.len()==4)&&result["signatureVerified"]==true&&
        result["taskSummary"].as_str().is_some_and(|s|!s.trim().is_empty()&&original_text_len(s)<=240)&&
        verify_document_grant_view(&result["view"],&result["selection"],observed)
      },
      "d3EmployeeDocumentGrantIssue"=>{
        let mut selected=serde_json::Map::new();
        for field in DOCUMENT_SELECTION_FIELDS{selected.insert(field.to_owned(),input[field].clone());}
        verify_document_grant_view(result,&Value::Object(selected),observed)&&
        result["recordState"]=="SIGNED_ACTIVE"&&result["registryDigest"]!=input["expectedRegistryDigest"]
      },
      _=>false
    }
}
fn check_bound_request(input:&Value,operation:&str)->Result<(),String>{
    if !input.is_object(){return Err("CEN_D3_INPUT_INVALID".into());}
    let sha=input["packageSha256"].as_str();
    match operation {
      "d3Inbox"|"d3Receive"|"d3ReceiveAge"|"d3ExportInvitation"=>{},
      "d2ActivityReadback"=>{
          // Only original Host-selected workspace and original D1 DATA
          // authorization may determine the scope. Never accept a public
          // caller's schema bindings, workspace list or resource selector.
          if !input.as_object().is_some_and(|map|map.is_empty()){
              return Err("CEN_D2_ORIGINAL_READ_ONLY_INPUT_REQUIRED".into());
          }
      },
      "d3EmployeeDocumentPolicyReadback"|"d3EmployeeDocumentTaskSelect"=>{
          if !input.as_object().is_some_and(|m|m.is_empty()){
              return Err("CEN_D3_DOCUMENT_SELECTION_INPUT_INVALID".into());
          }
      },
      "d3EmployeeDocumentPolicyEnable"=>{
          if !input.as_object().is_some_and(|m|m.len()==2)||input["confirmed"]!=true||
             !validate_hex(input["expectedRegistryDigest"].as_str()){
              return Err("CEN_D3_DOCUMENT_POLICY_CONFIRMATION_REQUIRED".into());
          }
      },
      "d3EmployeeDocumentGrantIssue"=>{
          if !valid_document_selection(input,true){
              return Err("CEN_D3_DOCUMENT_GRANT_SELECTION_INVALID".into());
          }
      },
      "d3EmployeeSeatView"=>{
          if !input.as_object().is_some_and(|m|m.iter().all(|(k,v)|
             matches!(k.as_str(),"offset"|"employeeOffset")&&
             v.as_u64().is_some_and(|n|n<=9_007_199_254_740_991))){
              return Err("CEN_D3_CORPORATE_SEAT_VIEW_INPUT_INVALID".into());
          }
      },
      "d3EmployeeSeatPolicyEnable"=>{
          if !input.as_object().is_some_and(|m|m.len()==2)||
             input["confirmed"]!=true||!validate_hex(input["expectedRegistryDigest"].as_str()){
              return Err("CEN_D3_CORPORATE_SEAT_POLICY_CONFIRMATION_REQUIRED".into());
          }
      },
      "d3EmployeeSeatChange"|"d3EmployeeSeatCommandReadback"=>{
          let mut fields=vec!["kind","commandId","expectedRegistryDigest",
             "expectedLicenseDigest","employeePersonId","enrollmentId","fromGrantId"];
          if operation=="d3EmployeeSeatChange"{fields.push("confirmed");}
          if !input.as_object().is_some_and(|m|m.len()==fields.len()&&
             fields.iter().all(|k|m.contains_key(*k)))||
             (operation=="d3EmployeeSeatChange"&&input["confirmed"]!=true)||
             !input["commandId"].as_str().is_some_and(t3::valid_identifier)||
             !validate_hex(input["expectedRegistryDigest"].as_str())||
             !(input["expectedLicenseDigest"].is_null()||validate_hex(input["expectedLicenseDigest"].as_str())){
              return Err("CEN_D3_CORPORATE_SEAT_COMMAND_INVALID".into());
          }
          let target=input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)&&
             input["enrollmentId"].as_str().is_some_and(t3::valid_identifier);
          let no_target=input["employeePersonId"].is_null()&&input["enrollmentId"].is_null();
          let source=input["fromGrantId"].as_str().is_some_and(t3::valid_identifier);
          let commercial=validate_hex(input["expectedLicenseDigest"].as_str());
          let valid=match input["kind"].as_str(){
             Some("ASSIGN")=>target&&commercial&&input["fromGrantId"].is_null(),
             Some("RELEASE")=>no_target&&source,
             Some("TRANSFER")=>target&&source&&commercial,
             _=>false
          };
          if !valid{return Err("CEN_D3_CORPORATE_SEAT_COMMAND_SCOPE_INVALID".into());}
      },
      "d3EmployeeBootstrapProfile"=>{
          if !input.as_object().is_some_and(|m|m.is_empty()){
              return Err("CEN_D3_EMPLOYEE_BOOTSTRAP_INPUT_INVALID".into());
          }
      },
      "d3EmployeeRegistryReadback"=>{},
      "d3EmployeeRegistryInitialize"=>{
          if input["confirmed"]!=true{
              return Err("CEN_D3_EMPLOYEE_ORIGINAL_REGISTRY_CONFIRMATION_REQUIRED".into());
          }
      },
      "d3EmployeeCredentialBegin"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["credentialKeyId"].as_str().is_some_and(t3::valid_identifier)||
             !input["keyRecord"].as_object().is_some_and(|record|
                 record.len()==7&&
                 ["subjectId","environment","publicKey","status",
                  "uses","notBefore","expiresAt"].iter().all(|k|record.contains_key(*k)))||
             input["keyRecord"]["subjectId"]!=input["employeePersonId"]||
             input["keyRecord"]["uses"]!=json!(["PROOF"])||
             input["keyRecord"]["status"]!="ACTIVE"||
             !input["keyRecord"]["publicKey"].as_str().is_some_and(|v|
                 v.len()<8192&&v.contains("PUBLIC KEY")) {
              return Err("CEN_D3_EMPLOYEE_PUBLIC_CREDENTIAL_REQUIRED".into());
          }
      },
      "d3EmployeeCredentialCancel"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["credentialKeyId"].as_str().is_some_and(t3::valid_identifier)||
             !input["admissionId"].as_str().is_some_and(t3::valid_identifier) {
              return Err("CEN_D3_EMPLOYEE_CREDENTIAL_CANCEL_ID_REQUIRED".into());
          }
      },
      "d3EmployeeCredentialAdmit"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["credentialKeyId"].as_str().is_some_and(t3::valid_identifier)||
             !input["admissionId"].as_str().is_some_and(t3::valid_identifier)||
             input["employeeProof"]["schema"]!="IWXA_T3_ACCESS_SIGNED/1"||
             input["employeeProof"]["payload"]["kind"]!="PROOF"||
             input["employeeProof"]["keyId"]!=input["credentialKeyId"] {
              return Err("CEN_D3_EMPLOYEE_ORIGINAL_PROOF_REQUIRED".into());
          }
      },
      "d3EmployeeSouProfile"=>{
          if input["confirmed"]!=true{return Err("SOU_PROFILE_CONFIRM_REQUIRED".into());}
      },
      "d3EmployeeCredentialRead"|"d3EmployeeSouBinding"|"d3EmployeeBegin"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["credentialKeyId"].as_str().is_some_and(t3::valid_identifier) {
              return Err("CEN_D3_EMPLOYEE_KEY_IDENTIFIERS_REQUIRED".into());
          }
      },
      "d3EmployeeCancel"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier) {
              return Err("CEN_D3_EMPLOYEE_CANCEL_ID_REQUIRED".into());
          }
      },
      "d3EmployeeComplete"=>{
          if !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier)||
             !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["credentialKeyId"].as_str().is_some_and(t3::valid_identifier)||
             input["employeeProof"]["schema"]!="IWXA_T3_ACCESS_SIGNED/1"||
             input["employeeProof"]["payload"]["kind"]!="PROOF"||
             input["employeeProof"]["keyId"]!=input["credentialKeyId"] {
              return Err("CEN_D3_EMPLOYEE_SIGNED_PROOF_REQUIRED".into());
          }
      },
      "d3EmployeeManagementRightsIssue"=>{
          if !input.as_object().is_some_and(|m|m.len()==6)||
             !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier)||
             input["confirmed"]!=true||
             !validate_hex(input["expectedRegistryDigest"].as_str())||
             !input["ttlSeconds"].as_u64().is_some_and(|n|n>0&&n<=9_007_199_254_740_991)||
             !input["groups"].as_array().is_some_and(|items|{
                 let mut seen=std::collections::HashSet::new();
                 !items.is_empty()&&items.len()<=MANAGEMENT_GROUP_SIZES.len()&&items.iter().all(|row|
                     row.as_str().is_some_and(|g|MANAGEMENT_GROUP_SIZES.iter().any(|(name,_)|*name==g)&&seen.insert(g)))&&
                 !(seen.contains("observe")&&seen.contains("observeAssigned"))
             }){
              return Err("CEN_D3_MANAGEMENT_GRANT_SET_INTENT_INVALID".into());
          }
      },
      "d3EmployeeManagementGrantReadback"|"d3EmployeeManagementRightsReadback"=>{
          if !input.as_object().is_some_and(|m|m.len()==2)||
             !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier){
              return Err("CEN_D3_MANAGEMENT_READBACK_SCOPE_REQUIRED".into());
          }
      },
      "d3EmployeeRead"|"d3EmployeeExportInvite"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier) {
              return Err("CEN_D3_EMPLOYEE_ENROLLMENT_IDENTIFIERS_REQUIRED".into());
          }
          if operation=="d3EmployeeExportInvite"{
              let extended=input["includeManagementRights"]==true;
              let plan=input.get("managementDepartmentPlan");
              if !input.as_object().is_some_and(|m|m.len()==if extended{4+usize::from(plan.is_some())}else{2})||
                 (extended&&!validate_hex(input["expectedManagementRegistryDigest"].as_str()))||
                 plan.is_some_and(|p|!extended||!valid_management_department_plan(p)){
                  return Err("CEN_D3_MANAGEMENT_INVITATION_INTENT_INVALID".into());
              }
          }
      },
      "d3EmployeeWorkspaceGrantIssue"|"d3EmployeeWorkspaceGrantReadback"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier){
              return Err("CEN_D3_EMPLOYEE_WORKSPACE_RIGHTS_SCOPE_REQUIRED".into());
          }
          if operation=="d3EmployeeWorkspaceGrantIssue"&&input["confirmed"]!=true{
              return Err("CEN_D3_EMPLOYEE_WORKSPACE_RIGHTS_CONFIRMATION_REQUIRED".into());
          }
          if let Some(value)=input.get("returnExport"){
              if operation!="d3EmployeeWorkspaceGrantIssue"||!value.is_boolean(){
                  return Err("CEN_D3_EMPLOYEE_WORKSPACE_RETURN_EXPORT_OPTION_INVALID".into());
              }
          }
      },
      "d3EmployeeDelegatedTaskGrantIssue"|"d3EmployeeDelegatedTaskGrantReadback"=>{
          let write=operation=="d3EmployeeDelegatedTaskGrantIssue";
          if !input.as_object().is_some_and(|m|m.len()==if write{6}else{4})||
             !["assignerPersonId","assignerEnrollmentId","employeePersonId","enrollmentId"].iter()
               .all(|k|input[*k].as_str().is_some_and(t3::valid_identifier))||
             input["assignerPersonId"]==input["employeePersonId"]||
             (write&&(input["confirmed"]!=true||!validate_hex(input["expectedRegistryDigest"].as_str()))){
              return Err("CEN_D3_DELEGATED_TASK_DATA_INTENT_INVALID".into());
          }
      },
      "d3EmployeeTaskGrantIssue"|"d3EmployeeTaskGrantReadback"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier){
              return Err("CEN_D3_EMPLOYEE_TASK_DATA_SCOPE_REQUIRED".into());
          }
          if operation=="d3EmployeeTaskGrantIssue"&&input["confirmed"]!=true{
              return Err("CEN_D3_EMPLOYEE_TASK_DATA_CONFIRMATION_REQUIRED".into());
          }
      },
      "d3EmployeeCreateTask"=>{
          if input["confirmed"]!=true||
             !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier)||
             !input["taskId"].as_str().is_some_and(|s|
                s.len()>5&&s.len()<=105&&s.starts_with("task:")&&
                s[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'))||
             !input["task"].as_str().is_some_and(|s|
                !s.trim().is_empty()&&original_text_len(s)<=10000) {
              return Err("CEN_D3_EMPLOYEE_SIGNED_TASK_INVALID".into());
          }
      },
      "d3EmployeeTaskReadback"|"d3EmployeeExportTask"|
      "d3EmployeeRecoverOrphanTask"=>{
          if !input["employeePersonId"].as_str().is_some_and(t3::valid_identifier)||
             !input["enrollmentId"].as_str().is_some_and(t3::valid_identifier)||
             !input["taskId"].as_str().is_some_and(|id|
                id.len()>5&&id.len()<=105&&id.starts_with("task:")&&
                id[5..].bytes().all(|b|
                    b.is_ascii_alphanumeric()||b==b'-')) {
              return Err("CEN_D3_EMPLOYEE_TASK_READBACK_INVALID".into());
          }
          if operation=="d3EmployeeRecoverOrphanTask"&&input["confirmed"]!=true{
              return Err("CEN_D3_EMPLOYEE_TASK_RECOVERY_CONFIRMATION_REQUIRED".into());
          }
      },
      "d3CreateTask"=>{
          if !input["task"].as_str().is_some_and(|s|
              !s.trim().is_empty()&&original_text_len(s)<=10000) {
              return Err("CEN_D3_SIGNED_TASK_TEXT_REQUIRED".into());
          }
          if !input["taskId"].as_str().is_some_and(|s|
              s.len()>5&&s.len()<=105&&s.starts_with("task:")&&
              s[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-')){
              return Err("CEN_D3_ORIGINAL_TASK_OPERATION_ID_REQUIRED".into());
          }
      },
      "d3TaskReadback"=>{
          if !input["taskId"].as_str().is_some_and(|s|
              s.len()>5&&s.len()<=105&&s.starts_with("task:")&&
              s[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-')){
              return Err("CEN_D3_ORIGINAL_TASK_OPERATION_ID_REQUIRED".into());
          }
      },
      "d3ExportTask"=>{
          if !input["taskId"].as_str().is_some_and(t3::valid_identifier) {
              return Err("CEN_D3_ORIGINAL_TASK_SELECTION_REQUIRED".into());
          }
      },
      "d3Preview"=>{
          if !validate_hex(sha){
              return Err("CEN_D3_PACKAGE_SHA_REQUIRED".into());
          }
          if !input["resultOffset"].is_null() &&
             !input["resultOffset"].as_u64().is_some_and(|n|n<=100000){
              return Err("CEN_D3_RESULT_REVIEW_OFFSET_INVALID".into());
          }
      },
      "d3Receipt"=>if !validate_hex(sha) ||
          !input["operationId"].as_str().is_some_and(t3::valid_identifier){
          return Err("CEN_D3_RECEIPT_QUERY_REQUIRED".into());
      },
      "d3Decide"=>if !validate_hex(sha)||
          !validate_hex(input["previewDigest"].as_str())||
          !input["operationId"].as_str().is_some_and(t3::valid_identifier)||
          !matches!(input["decision"].as_str(),Some("ACCEPT"|"REJECT"))||
          (input["decision"]=="REJECT" &&
           !input["reason"].as_str().is_some_and(|s|!s.trim().is_empty()&&original_text_len(s)<=1000)) {
          return Err("CEN_D3_EXPLICIT_DECISION_REQUIRED".into());
      },
      "d3AtlasWorkspaceResultReadback"=>{
          if !input.as_object().is_some_and(|m|m.keys().all(|k|
              matches!(k.as_str(),"taskId"|"offset"|"resultObjectId")))||
             !input["taskId"].as_str().is_some_and(|id|
                id.len()>5&&id.len()<=105&&id.starts_with("task:")&&
                id[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'))||
             input.get("offset").is_some_and(|v|!v.as_u64().is_some_and(|n|n<=9_007_199_254_740_991))||
             input.get("resultObjectId").is_some_and(|v|
                !v.as_str().and_then(|id|id.strip_prefix("company:work:"))
                    .is_some_and(|h|validate_hex(Some(h)))){
              return Err("CEN_D3_ATLAS_WORKSPACE_TASK_SELECTION_REQUIRED".into());
          }
      },
      "d3AtlasWorkspaceResultPreview"|"d3AtlasWorkspaceResultRecover"|"d3AtlasWorkspaceResultExport"=>{
          if !input.as_object().is_some_and(|m|m.len()==3)||
             !input["taskId"].as_str().is_some_and(|id|
                id.len()>5&&id.len()<=105&&id.starts_with("task:")&&
                id[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'))||
             !input["resultObjectId"].as_str().and_then(|id|id.strip_prefix("company:work:"))
                .is_some_and(|h|validate_hex(Some(h)))||
             !validate_hex(input["resultSha256"].as_str()){
              return Err("CEN_D3_ATLAS_WORKSPACE_TASK_SELECTION_REQUIRED".into());
          }
      },
      "d3AtlasGrantReadback"|"d3AtlasGrantIssue"=>{
          if !input.as_object().is_some_and(|m|m.is_empty()){
              return Err("CEN_D3_ATLAS_GRANT_INPUT_INVALID".into());
          }
      },
      "d3AtlasResultPreview"|"d3AtlasResultRecover"|"d3AtlasResultExport"=>{
          if !input.as_object().is_some_and(|m|m.keys().all(|k|
              matches!(k.as_str(),"acceptanceId"|"resultRevisionId"|"applicationRevisionIds")))||
             !validate_hex(input["acceptanceId"].as_str())||
             !validate_hex(input["resultRevisionId"].as_str()){
              return Err("CEN_D3_ATLAS_EXACT_RESULT_SELECTION_REQUIRED".into());
          }
          if let Some(group)=input.get("applicationRevisionIds"){
              let rows=group.as_array().ok_or("CEN_D3_ATLAS_EXACT_RESULT_SELECTION_REQUIRED")?;
              let mut unique=std::collections::HashSet::new();
              if rows.is_empty()||rows.len()>32||
                 rows.iter().any(|v|!validate_hex(v.as_str())||!unique.insert(v.as_str().unwrap_or("")))||
                 !rows.contains(&input["resultRevisionId"]){
                  return Err("CEN_D3_ATLAS_EXACT_RESULT_SELECTION_REQUIRED".into());
              }
          }
      },
      "d3AtlasResultPublish"|"d3AtlasWorkspaceResultPublish"=>{
          if !input.as_object().is_some_and(|m|m.len()==3)||
             !input["previewId"].as_str().is_some_and(t3::valid_identifier)||
             !validate_hex(input["previewDigest"].as_str())||
             !atlas_publication_operation(&input["operationId"]){
              return Err("CEN_D3_ATLAS_PREVIEW_REQUIRED".into());
          }
      },
      "d3InspectAccepted"|"d3ApplyAccepted"|"d3RecoverApplied"=>{
          let revisions=input["revisionIds"].as_array()
              .ok_or("CEN_D3_ACCEPTED_SOURCE_INVALID")?;
          if !validate_hex(input["acceptanceId"].as_str())||
              revisions.is_empty()||revisions.len()>32||
              revisions.iter().any(|r|!validate_hex(r.as_str())) {
              return Err("CEN_D3_ACCEPTED_SOURCE_INVALID".into());
          }
          let mut distinct=std::collections::HashSet::new();
          if revisions.iter().any(|r|!distinct.insert(r.as_str().unwrap())) {
              return Err("CEN_D3_ACCEPTED_SOURCE_INVALID".into());
          }
      },
      _=>return Err("CEN_D3_OPERATION_NOT_SUPPORTED".into())
    }
    Ok(())
}
fn supported_state(result:&Value,organization_id:&str,
    expected_operation:&str)->Result<Value,String>{
    if result["schema"]!=SCHEMA||result["operation"]!=expected_operation||
       result["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||
       result["productionActivation"]!=false||
       result["T3_READY"]!=false||
       result["activeSeats"]!=0||
       result["organizationId"]!=organization_id {
        return Err("CEN_D3_ORIGINAL_OWNER_STATE_INVALID".into());
    }
    let view=&result["view"];
    if view["status"]!="D3_OWNER_READY"||
       view["snapshot"]["product"]!="admin"||
       view["snapshot"]["organizationId"]!=organization_id||
       view["snapshot"]["d3RecipientAvailable"]!=true||
       view["snapshot"]["productionActivation"]!=false||
       view["snapshot"]["T3_READY"]!=false||
       !view["snapshot"]["workspaceId"].as_str().is_some_and(t3::valid_identifier)||
       !view["snapshot"]["actorId"].as_str().is_some_and(t3::valid_identifier)||
       !view["snapshot"]["contextId"].as_str().is_some_and(t3::valid_identifier)||
       !view["snapshot"]["contextEpoch"].as_u64().is_some_and(|x|x>0&&x<=9_007_199_254_740_991)||
       !view["snapshot"]["d3ApplyAvailable"].is_boolean()||
       (view["snapshot"]["d3ApplyRecoverAvailable"]!=Value::Null&&
        !view["snapshot"]["d3ApplyRecoverAvailable"].is_boolean())||
       (view["snapshot"]["d3ApplyRecoverAvailable"]==true&&
        view["snapshot"]["d3ApplyAvailable"]!=true&&
        !valid_admin_receipt_partition(&view["snapshot"]))||
       (!view["snapshot"]["d3ApplicationReceiptWorkspaceId"].is_null()&&
        (!valid_admin_receipt_partition(&view["snapshot"])||
         (view["snapshot"]["d3ApplyAvailable"]==true&&
          view["snapshot"]["d3ApplicationReceiptWorkspaceReady"]!=true)))||
       !view["snapshot"]["d3TaskIssueAvailable"].is_boolean()||
       (view["snapshot"]["d3EmployeeEnrollmentAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeEnrollmentAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeRegistryBootstrapAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeRegistryBootstrapAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeRegistryReadbackAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeRegistryReadbackAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeTaskIssueAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeTaskIssueAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeWorkspaceRightsAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeWorkspaceRightsAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeCorporateSeatsAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeCorporateSeatsAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeManagementGrantReadbackAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeManagementGrantReadbackAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeManagementRightsAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeManagementRightsAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeDelegatedTaskDataAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeDelegatedTaskDataAvailable"].is_boolean())||
       (view["snapshot"]["d3EmployeeDocumentAuthorityAvailable"]!=Value::Null&&
        !view["snapshot"]["d3EmployeeDocumentAuthorityAvailable"].is_boolean())||
       !view["snapshot"]["tasks"].is_array()||
       !view["snapshot"]["totalTasks"].as_u64().is_some_and(|n|n<=MAX_TASK_CATALOG_COUNT&&
           view["snapshot"]["tasks"].as_array().is_some_and(|rows|rows.len() as u64==n)){

        return Err("CEN_D3_SIGNED_SESSION_READBACK_INVALID".into());
    }
    // Legacy originals do not advertise Kernel recovery. Never turn an
    // absent port into a UI action just because Center supports the command.
    let mut projected=view.clone();
    if projected["snapshot"]["d3ApplyRecoverAvailable"]==Value::Null {
        projected["snapshot"]["d3ApplyRecoverAvailable"]=Value::Bool(false);
    }
    if projected["snapshot"]["d3EmployeeEnrollmentAvailable"]==Value::Null {
        projected["snapshot"]["d3EmployeeEnrollmentAvailable"]=Value::Bool(false);
    }
    for name in ["d3EmployeeRegistryBootstrapAvailable",
                 "d3EmployeeRegistryReadbackAvailable",
                 "d3EmployeeTaskIssueAvailable",
                 "d3EmployeeWorkspaceRightsAvailable",
                 "d3EmployeeCorporateSeatsAvailable",
                 "d3EmployeeManagementGrantReadbackAvailable",
                 "d3EmployeeManagementRightsAvailable",
                 "d3EmployeeDelegatedTaskDataAvailable",
                 "d3EmployeeDocumentAuthorityAvailable"] {
        if projected["snapshot"][name]==Value::Null {
            projected["snapshot"][name]=Value::Bool(false);
        }
    }
    Ok(projected)
}
// A physical receipt destination is advertised only by the original native
// owner. Never accept an arbitrary Workspace prefix or a caller-supplied ID.
fn valid_admin_receipt_partition(snapshot:&Value)->bool{
    let Some(id)=snapshot["d3ApplicationReceiptWorkspaceId"].as_str() else{return false;};
    id.strip_prefix("workspace:registry:").is_some_and(|s|validate_hex(Some(s)))&&
      snapshot["workspaceId"].as_str()!=Some(id)&&
      snapshot["d3ApplicationReceiptWorkspaceReady"].is_boolean()
}
fn valid_admin_receipt_location(view:&Value,physical:&Value,allow_legacy:bool)->bool{
    let snapshot=&view["snapshot"];
    let business=&snapshot["workspaceId"];
    if snapshot["d3ApplicationReceiptWorkspaceId"].is_null(){
        return physical==business;
    }
    valid_admin_receipt_partition(snapshot)&&
      ((allow_legacy&&physical==business)||
        (physical==&snapshot["d3ApplicationReceiptWorkspaceId"]&&
          (allow_legacy||snapshot["d3ApplicationReceiptWorkspaceReady"]==true)))
}

fn verify_management_grant_readback(result:&Value,input:&Value,observed:&Value)->Result<(),String>{
    let snapshot=&observed["snapshot"];
    let top=["schema","organizationId","workspaceId","actorId","contextId","contextEpoch",
      "employeePersonId","enrollmentId","credentialKeyId","membershipRoleId","registryDigest",
      "statusSequence","observedAt","statusValidUntil","total","unverifiedCount","truncated","grants",
      "originalReadback","authorizationEstablished","independentManagementSession","grantIssued","productionActivation"];
    let exact=|value:&Value,fields:&[&str]|value.as_object().is_some_and(|m|
        m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k)));
    let id=|value:&Value|value.as_str().is_some_and(t3::valid_identifier);
    let utc=|value:&Value|value.as_str().is_some_and(|s|s.len()==24&&s.ends_with('Z')&&
        s.bytes().all(|c|c.is_ascii_digit()||matches!(c,b'-'|b'T'|b':'|b'.'|b'Z')));
    let count=|value:&Value|value.as_u64().filter(|v|*v<=4096);
    let valid_list=|value:&Value|value.as_array().is_some_and(|rows|{
        let mut seen=std::collections::HashSet::new();
        !rows.is_empty()&&rows.len()<=128&&rows.iter().all(|row|id(row)&&seen.insert(row.as_str().unwrap()))
    });
    let invalid=||"CEN_D3_MANAGEMENT_ORIGINAL_READBACK_INVALID".to_owned();
    if !exact(result,&top)||result["schema"]!="IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_VIEW/1"||
       result["organizationId"]!=snapshot["organizationId"]||result["workspaceId"]!=snapshot["workspaceId"]||
       result["actorId"]!=snapshot["actorId"]||result["contextId"]!=snapshot["contextId"]||
       result["contextEpoch"]!=snapshot["contextEpoch"]||result["employeePersonId"]!=input["employeePersonId"]||
       result["employeePersonId"]==result["actorId"]||result["enrollmentId"]!=input["enrollmentId"]||
       !id(&result["credentialKeyId"])||!id(&result["membershipRoleId"])||
       !validate_hex(result["registryDigest"].as_str())||
       !result["statusSequence"].as_u64().is_some_and(|n|n>0&&n<=9_007_199_254_740_991)||
       !utc(&result["observedAt"])||!utc(&result["statusValidUntil"])||
       result["originalReadback"]!=true||result["authorizationEstablished"]!=false||
       result["independentManagementSession"]!=false||result["grantIssued"]!=false||
       result["productionActivation"]!=false{
        return Err(invalid());
    }
    let total=count(&result["total"]).ok_or_else(invalid)?;
    let unknown=count(&result["unverifiedCount"]).ok_or_else(invalid)?;
    let rows=result["grants"].as_array().ok_or_else(invalid)?;
    if total+unknown>4096||rows.len() as u64!=total.min(64)||
       result["truncated"]!=json!(total>64){
        return Err(invalid());
    }
    let fields=["grantId","roleId","rightClass","actions","resources","purposes","expiresAt","remainingDepth","recordState"];
    let mut seen=std::collections::HashSet::new();
    for row in rows{
        if !exact(row,&fields)||!id(&row["grantId"])||!id(&row["roleId"])||
           !seen.insert(row["grantId"].as_str().unwrap())||
           !matches!(row["rightClass"].as_str(),Some("ENTITLEMENT"|"DATA"|"ACTION"|"ACCEPTANCE"|"ADMINISTRATION"))||
           !valid_list(&row["actions"])||!valid_list(&row["resources"])||!valid_list(&row["purposes"])||
           !utc(&row["expiresAt"])||!row["remainingDepth"].as_u64().is_some_and(|n|n<=8)||
           !matches!(row["recordState"].as_str(),Some("SIGNED_ACTIVE"|"SUSPENDED"|"REVOKED"|"SUPERSEDED"|"EXPIRED")){
            return Err(invalid());
        }
    }
    Ok(())
}


fn verify_management_set_readback(result:&Value,input:&Value,observed:&Value,write:bool)->Result<(),String>{
    let invalid=||"CEN_D3_MANAGEMENT_GRANT_SET_READBACK_INVALID".to_owned();
    if result["schema"]!="IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_SET_VIEW/1"||
       result["grantIssued"]!=json!(write)||
       !result["maxTtlSeconds"].as_u64().is_some_and(|n|n<=9_007_199_254_740_991){
        return Err(invalid());
    }
    let groups=result["groupStates"].as_object().ok_or_else(invalid)?;
    let present=MANAGEMENT_GROUP_SIZES.iter().filter(|(name,_)|!matches!(*name,"provision"|"receive"|"observeAssigned")||groups.contains_key(*name));
    if groups.len()!=present.clone().count()||!present.clone().all(|(name,_)|groups.get(*name)
        .and_then(Value::as_str).is_some_and(|s|matches!(s,"NOT_ISSUED"|"POLICY_UNAVAILABLE"|"HOLD"|"SIGNED_ACTIVE"))){
        return Err(invalid());
    }
    if groups.get("observe")==Some(&json!("SIGNED_ACTIVE"))&&groups.get("observeAssigned")==Some(&json!("SIGNED_ACTIVE")){return Err(invalid());}
    let expected:usize=present.filter(|(name,_)|groups[*name]=="SIGNED_ACTIVE").map(|(_,n)|*n).sum();
    let ids=result["managementGrantIds"].as_array().ok_or_else(invalid)?;
    let mut seen=std::collections::HashSet::new();
    if ids.len()!=expected||!ids.iter().all(|row|row.as_str().is_some_and(|id|
        t3::valid_identifier(id)&&seen.insert(id))){
        return Err(invalid());
    }
    if write&&(result["registryDigest"]==input["expectedRegistryDigest"]||
        !input["groups"].as_array().is_some_and(|rows|rows.iter().all(|row|row.as_str().is_some_and(|name|
            groups.get(name).is_some_and(|state|state=="SIGNED_ACTIVE"))))){
        return Err(invalid());
    }
    let mut base=result.clone();
    let map=base.as_object_mut().ok_or_else(invalid)?;
    for name in ["groupStates","managementGrantIds","maxTtlSeconds"]{map.remove(name);}
    map.insert("schema".to_owned(),json!("IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_VIEW/1"));
    map.insert("grantIssued".to_owned(),json!(false));
    verify_management_grant_readback(&base,input,observed)
}

fn verify_management_invitation_readback(result:&Value,input:&Value,observed:&Value)->Result<(),String>{
    let mut seen=std::collections::HashSet::new();
    if result["schema"]!="IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1"||
       result["state"]!="SIGNED_INVITATION_EXPORTED_NOT_DELIVERED"||
       result["employeePersonId"]!=input["employeePersonId"]||result["recipientId"]!=input["employeePersonId"]||
       result["enrollmentId"]!=input["enrollmentId"]||
       result["workspaceId"]!=observed["snapshot"]["workspaceId"]||
       result["managementRegistryDigest"]!=input["expectedManagementRegistryDigest"]||
       (if input.get("managementDepartmentPlan").is_some(){!validate_hex(result["managementDepartmentContextDigest"].as_str())}
         else{result.get("managementDepartmentContextDigest").is_some()})||
       result["managementRightsIncluded"]!=true||result["independentManagementSession"]!=false||
       result["originalSigned"]!=true||result["originalKernelReadback"]!=true||
       result["invitationDelivered"]!=false||result["automaticTransfer"]!=false||
       !validate_hex(result["packageSha256"].as_str())||
       !result["bytes"].as_u64().is_some_and(|n|n>0&&n<=MAX_IWXA)||
       !result["statusSequence"].as_u64().is_some_and(|n|n>0)||
       !result["managementGrantIds"].as_array().is_some_and(|ids|ids.len()<=MAX_MANAGEMENT_GRANTS&&ids.iter().all(|v|
           v.as_str().is_some_and(|id|t3::valid_identifier(id)&&seen.insert(id)))){
        return Err("CEN_D3_MANAGEMENT_INVITATION_READBACK_INVALID".into());
    }
    Ok(())
}

fn exact_kernel_apply_capability(view:&Value,operation:&str)->bool{
    let snapshot=&view["snapshot"];
    match operation{
        "d3EmployeeRegistryInitialize"=>
            snapshot["d3EmployeeRegistryBootstrapAvailable"]==true,
        "d3EmployeeRegistryReadback"=>
            snapshot["d3EmployeeRegistryReadbackAvailable"]==true,
        "d3EmployeeCreateTask"|"d3EmployeeTaskReadback"|
        "d3EmployeeExportTask"|"d3EmployeeRecoverOrphanTask"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeTaskIssueAvailable"]==true,
        "d3EmployeeSeatView"|"d3EmployeeSeatPolicyEnable"|"d3EmployeeSeatChange"|
        "d3EmployeeSeatCommandReadback"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeCorporateSeatsAvailable"]==true,
        "d3EmployeeManagementGrantReadback"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeManagementGrantReadbackAvailable"]==true,
        "d3EmployeeManagementRightsReadback"|"d3EmployeeManagementRightsIssue"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeManagementRightsAvailable"]==true,
        "d3EmployeeDelegatedTaskGrantIssue"|"d3EmployeeDelegatedTaskGrantReadback"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeDelegatedTaskDataAvailable"]==true,
        "d3EmployeeDocumentPolicyReadback"|"d3EmployeeDocumentPolicyEnable"|
        "d3EmployeeDocumentTaskSelect"|"d3EmployeeDocumentGrantIssue"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeDocumentAuthorityAvailable"]==true,
        "d3EmployeeTaskGrantIssue"|"d3EmployeeTaskGrantReadback"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true,
        "d3EmployeeWorkspaceGrantIssue"|"d3EmployeeWorkspaceGrantReadback"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true&&
            snapshot["d3EmployeeWorkspaceRightsAvailable"]==true,
        "d3EmployeeSouProfile"=>snapshot["d3EmployeeRegistryReadbackAvailable"]==true&&
          snapshot["organizationId"]=="iwxa"&&snapshot["workspaceId"]=="iwxa-sou-test",
        "d3EmployeeBootstrapProfile"|
        "d3EmployeeCredentialBegin"|"d3EmployeeCredentialCancel"|
        "d3EmployeeCredentialAdmit"|
        "d3EmployeeCredentialRead"|"d3EmployeeSouBinding"|"d3EmployeeBegin"|
        "d3EmployeeCancel"|"d3EmployeeComplete"|
        "d3EmployeeRead"|"d3EmployeeExportInvite"=>
            snapshot["d3EmployeeEnrollmentAvailable"]==true,
        "d3AtlasWorkspaceResultReadback"=>snapshot["d3AtlasWorkspaceResultReadbackAvailable"]==true,
        "d3AtlasWorkspaceResultPreview"|"d3AtlasWorkspaceResultPublish"|
        "d3AtlasWorkspaceResultRecover"|"d3AtlasWorkspaceResultExport"=>
            snapshot["d3AtlasWorkspacePublicationAvailable"]==true,
        "d3AtlasGrantReadback"|"d3AtlasGrantIssue"|"d3AtlasResultPreview"|
        "d3AtlasResultPublish"|"d3AtlasResultRecover"|"d3AtlasResultExport"=>
            snapshot["d3AtlasPublicationAvailable"]==true,
        "d2ActivityReadback"=>snapshot["d2ActivityReaderConnected"]==true,
        "d3ApplyAccepted"=>snapshot["d3ApplyAvailable"]==true,
        "d3RecoverApplied"=>snapshot["d3ApplyRecoverAvailable"]==true&&
            (snapshot["d3ApplyAvailable"]==true||valid_admin_receipt_partition(snapshot)),
        _=>true,
    }
}
fn verify_corporate_seat_readback(result:&Value,input:&Value,operation:&str,
    organization_id:&str,observed:&Value)->Result<(),String>{
    let view=if operation=="d3EmployeeSeatView"{result}else{&result["view"]};
    if view["schema"]!="IWXA_T3_ORIGINAL_CORPORATE_SEAT_VIEW/1"||
       view["organizationId"]!=organization_id||
       view["workspaceId"]!=observed["snapshot"]["workspaceId"]||
       view["originalReadback"]!=true||view["productionActivation"]!=false||
       !validate_hex(view["registryDigest"].as_str())||
       !view["seatPolicyReady"].is_boolean()||
       !view["reservedSeats"].as_u64().is_some_and(|n|n<=9_007_199_254_740_991)||
       !view["assignments"].as_array().is_some_and(|rows|rows.len()<=64)||
       !view["eligibleEmployees"].as_array().is_some_and(|rows|rows.len()<=64){
        return Err("CEN_D3_CORPORATE_SEAT_READBACK_INVALID".into());
    }
    match operation{
        "d3EmployeeSeatView"=>{
            if view["assignmentOffset"].as_u64()!=Some(input["offset"].as_u64().unwrap_or(0))||
               view["employeeOffset"].as_u64()!=Some(input["employeeOffset"].as_u64().unwrap_or(0)){
                return Err("CEN_D3_CORPORATE_SEAT_PAGE_INVALID".into());
            }
        },
        "d3EmployeeSeatPolicyEnable"=>{
            if result["originalReadback"]!=true||
               !matches!(result["outcome"].as_str(),Some("ENABLED"|"ALREADY_ENABLED"))||
               view["seatPolicyReady"]!=true{
                return Err("CEN_D3_CORPORATE_SEAT_POLICY_OUTCOME_UNKNOWN".into());
            }
        },
        "d3EmployeeSeatChange"=>{
            if result["originalReadback"]!=true||result["commandId"]!=input["commandId"]||
               !matches!(result["outcome"].as_str(),Some("COMMITTED"|"ALREADY_COMMITTED"))||
               result["releasedGrantId"]!=input["fromGrantId"]||
               (if input["kind"]=="RELEASE"{!result["grantId"].is_null()}else{
                   !result["grantId"].as_str().is_some_and(t3::valid_identifier)}){
                return Err("CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN".into());
            }
        },
        "d3EmployeeSeatCommandReadback"=>{
            if result["originalReadback"]!=true||result["automaticRetryAllowed"]!=false||
               result["commandId"]!=input["commandId"]{
                return Err("CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN".into());
            }
            match result["outcome"].as_str(){
                Some("ALREADY_COMMITTED")=>{
                    verify_corporate_seat_readback(result,input,"d3EmployeeSeatChange",organization_id,observed)?;
                },
                Some("NOT_COMMITTED"|"OUTCOME_UNKNOWN")=>{
                    if !result["grantId"].is_null()||!result["releasedGrantId"].is_null()||
                       (result["outcome"]=="NOT_COMMITTED"&&view["registryDigest"]!=input["expectedRegistryDigest"]){
                        return Err("CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN".into());
                    }
                },
                _=>return Err("CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN".into())
            }
        },
        _=>return Err("CEN_D3_CORPORATE_SEAT_OPERATION_INVALID".into())
    }
    Ok(())
}
fn exact_binding(view:&Value,organization_id:&str,binding:&Value)->bool{
    let s=&view["snapshot"];
    binding["organizationId"]==organization_id&&
      binding["workspaceId"]==s["workspaceId"]&&
      binding["actorId"]==s["actorId"]&&
      binding["contextId"]==s["contextId"]&&
      binding["contextEpoch"]==s["contextEpoch"]
}
// The first APPLY and both cold-restart recoveries must prove the SAME
// original T2 object, event and signed Result selection. A matching event
// alone is not proof that the expected Result was stored.
fn valid_original_applied_graph(
    object:&Value,event:&Value,input:&Value,view:&Value,allow_legacy:bool
)->bool{
    let Some(effect)=event["idempotency_key"].as_str() else{return false;};
    let Some(acceptance)=input["acceptanceId"].as_str() else{return false;};
    let Some(wanted)=input["revisionIds"].as_array() else{return false;};
    let Some(actual)=event["payload"]["reconciliation_revision_ids"].as_array()
        else{return false;};
    let Some(records)=object["data"]["records"].as_array() else{return false;};
    if !validate_hex(Some(effect))||!validate_hex(Some(acceptance))||
       wanted.is_empty()||wanted.len()>32||
       wanted.len()!=actual.len()||records.len()!=wanted.len()||
       wanted.iter().any(|x|!validate_hex(x.as_str()))||
       actual.iter().any(|x|!validate_hex(x.as_str())){
        return false;
    }
    let mut expected:Vec<_>=wanted.iter().filter_map(Value::as_str).collect();
    let mut observed:Vec<_>=actual.iter().filter_map(Value::as_str).collect();
    if expected.len()!=wanted.len()||observed.len()!=actual.len(){return false;}
    expected.sort_unstable();
    observed.sort_unstable();
    if expected!=observed||
       expected.windows(2).any(|pair|pair[0]==pair[1]){
        return false;
    }
    let workspace=&view["snapshot"]["workspaceId"];
    let organization=&view["snapshot"]["organizationId"];
    if !workspace.as_str().is_some_and(t3::valid_identifier)||
       !organization.as_str().is_some_and(t3::valid_identifier)||
       !valid_admin_receipt_location(view,&object["workspace_id"],allow_legacy)||
       object["object_id"]!=format!("result:applied:{effect}")||
       object["schema_id"]!="iwxa.admin.applied-results"||
       object["schema_version"]!="1.0.0"||
       object["revision"].as_u64()!=Some(1)||
       object["data"]["schema"]!="IWXA_T3_ADMIN_APPLIED_RESULTS/1"||
       event["workspace_id"]!=object["workspace_id"]||
       event["event_type"]!="iwxa.admin.result.applied"||
       !event["event_id"].as_str().is_some_and(t3::valid_identifier)||
       (!event["object_id"].is_null()&&event["object_id"]!=object["object_id"])||
       (!event["revision"].is_null()&&event["revision"]!=object["revision"])||
       event["payload"]["reconciliation_acceptance_id"]!=acceptance {
        return false;
    }
    expected.iter().all(|revision|
       records.iter().filter(|record|
          record["acceptanceId"]==acceptance&&
          record["resultRevisionId"]==*revision&&
          record["workspaceId"]==*workspace&&
          record["organizationId"]==*organization&&
          record["result"].as_str().is_some()
       ).count()==1
    )
}
fn verify_kernel_recovery(result:&Value,input:&Value,view:&Value)->Result<(),String>{
    let bad=||"CEN_D3_KERNEL_RECOVERY_READBACK_INVALID".to_string();
    let confirmed=result["status"]=="ORIGINAL_KERNEL_APPLY_READBACK_CONFIRMED";
    if !confirmed && result["status"]!="OUTCOME_UNKNOWN" {
        return Err(bad());
    }
    let effect=result["effectKey"].as_str();
    if !validate_hex(effect)||result["automaticRetryAllowed"]!=false||
       result["kernelWriteReadback"]!=if confirmed {"CONFIRMED"} else {"NOT_CONFIRMED"}{
        return Err(bad());
    }
    if !confirmed{
        return if result["originalKernelReadback"].is_null()&&
            result["originalEventReadback"].is_null(){Ok(())}else{Err(bad())};
    }
    let object=&result["originalKernelReadback"]["object"];
    let event=&result["originalEventReadback"];
    if result["externalProductAcceptance"]!="NOT_ACCEPTED"||
       !valid_admin_receipt_location(view,&object["workspace_id"],true)||
       event["workspace_id"]!=object["workspace_id"]||
       !object["object_id"].as_str().is_some_and(t3::valid_identifier)||
       !object["revision"].as_u64().is_some_and(|n|n>0&&n<=9_007_199_254_740_991)||
       !event["event_id"].as_str().is_some_and(t3::valid_identifier)||
       event["idempotency_key"]!=effect.unwrap()||
       (!event["object_id"].is_null()&&event["object_id"]!=object["object_id"])||
       (!event["revision"].is_null()&&event["revision"]!=object["revision"])||
       event["payload"]["reconciliation_acceptance_id"]!=input["acceptanceId"]{
        return Err(bad());
    }
    let expected=input["revisionIds"].as_array().ok_or_else(bad)?;
    let observed=event["payload"]["reconciliation_revision_ids"]
        .as_array().ok_or_else(bad)?;
    if observed.len()!=expected.len()||
       observed.iter().any(|id|!validate_hex(id.as_str())){
        return Err(bad());
    }
    let mut a:Vec<_>=expected.iter().filter_map(Value::as_str).collect();
    let mut b:Vec<_>=observed.iter().filter_map(Value::as_str).collect();
    if a.len()!=expected.len()||b.len()!=observed.len(){return Err(bad());}
    a.sort_unstable();b.sort_unstable();
    if a!=b||!valid_original_applied_graph(object,event,input,view,true){
        return Err(bad());
    }
    Ok(())
}
// Verify the ACTUAL first Kernel Apply result as strictly as recovery.
// A failed post-dispatch receipt check is OUTCOME_UNKNOWN, never a definite
// non-write: the separate recovery path must read original Object + Event.
fn verify_kernel_apply(result:&Value,input:&Value,view:&Value)->Result<(),String>{
    let bad=||"CEN_D3_KERNEL_WRITE_MAY_HAVE_COMMITTED".to_owned();
    let workspace=&view["snapshot"]["workspaceId"];
    let accepted=&input["acceptanceId"];
    let wanted=input["revisionIds"].as_array().ok_or_else(bad)?;
    let receipt=&result["originalKernelReceipt"];
    let committed=&receipt["object"];
    let event=&receipt["event"];
    // One Core independently re-reads the committed event from the same T2
    // Kernel. The commit receipt alone must never qualify Human APPLY.
    let witnessed=&result["originalEventReadback"];
    let read=&result["originalKernelReadback"]["object"];
    let effect=event["idempotency_key"].as_str().ok_or_else(bad)?;
    if result["kernelWriteReadback"]!="CONFIRMED"||
       result["reconciliationLedgerSync"]!="OWNER_FOLLOWUP_REQUIRED"||
       result["externalProductAcceptance"]!="NOT_ACCEPTED"||
       !validate_hex(Some(effect))||
       !valid_admin_receipt_location(view,&read["workspace_id"],false)||
       receipt["workspace_id"]!=read["workspace_id"]||
       committed["workspace_id"]!=read["workspace_id"]||
       !read["object_id"].as_str().is_some_and(t3::valid_identifier)||
       read["object_id"]!=format!("result:applied:{effect}")||
       committed["object_id"]!=read["object_id"]||
       committed["revision"]!=read["revision"]||
       !read["revision"].as_u64().is_some_and(|x|x>0&&x<=9_007_199_254_740_991)||
       read["schema_id"]!="iwxa.admin.applied-results"||
       committed["schema_id"]!=read["schema_id"]||
       read["schema_version"]!="1.0.0"||
       event["workspace_id"]!=read["workspace_id"]||
       !event["event_id"].as_str().is_some_and(t3::valid_identifier)||
       event["event_type"]!="iwxa.admin.result.applied"||
       (!event["object_id"].is_null()&&event["object_id"]!=read["object_id"])||
       (!event["revision"].is_null()&&event["revision"]!=read["revision"])||
       event["payload"]["reconciliation_acceptance_id"]!=*accepted||
       read["data"]["schema"]!="IWXA_T3_ADMIN_APPLIED_RESULTS/1"{
        return Err(bad());
    }
    if !valid_original_applied_graph(read,event,input,view,false)||
       !valid_original_applied_graph(read,witnessed,input,view,false)||
       witnessed["event_id"]!=event["event_id"]||
       witnessed["event_type"]!=event["event_type"]||
       witnessed["idempotency_key"]!=event["idempotency_key"]{
        // A missing or different independent Event readback means the write
        // MAY have committed. Recovery is read-only, never a second APPLY.
        return Err(bad());
    }
    let actual=event["payload"]["reconciliation_revision_ids"]
        .as_array().ok_or_else(bad)?;
    let records=read["data"]["records"].as_array().ok_or_else(bad)?;
    if actual.len()!=wanted.len()||records.len()!=wanted.len()||
       actual.iter().any(|id|!validate_hex(id.as_str())) {
        return Err(bad());
    }
    let mut requested:Vec<_>=wanted.iter().filter_map(Value::as_str).collect();
    let mut observed:Vec<_>=actual.iter().filter_map(Value::as_str).collect();
    if requested.len()!=wanted.len()||observed.len()!=actual.len(){
        return Err(bad());
    }
    requested.sort_unstable();
    observed.sort_unstable();
    if requested!=observed{return Err(bad());}
    for revision in &requested{
        if records.iter().filter(|record|
            record["acceptanceId"]==*accepted&&
            record["resultRevisionId"]==*revision&&
            record["workspaceId"]==*workspace&&
            record["organizationId"]==view["snapshot"]["organizationId"]&&
            record["result"].as_str().is_some()
        ).count()!=1{return Err(bad());}
    }
    Ok(())
}
fn source_file(path:&Path)->Result<(),String>{
    let meta=fs::symlink_metadata(path).map_err(|_|"CEN_D3_FILE_UNREADABLE")?;
    if meta.file_type().is_symlink()||!meta.is_file()||meta.len()==0||meta.len()>MAX_IWXA||
       !path.extension().and_then(|e|e.to_str())
          .is_some_and(|e|e.eq_ignore_ascii_case("iwxa")){
        return Err("CEN_D3_CARRIER_INVALID".into());
    }
    Ok(())
}
struct EphemeralRequest(PathBuf);
impl Drop for EphemeralRequest{fn drop(&mut self){let _=fs::remove_file(&self.0);}}
fn store_request(app:&AppHandle,data:&Value)->Result<EphemeralRequest,String>{
    let bytes=serde_json::to_vec(data).map_err(|_|"CEN_D3_REQUEST_INVALID")?;
    if bytes.is_empty()||bytes.len()>MAX_REQUEST{
        return Err("CEN_D3_REQUEST_TOO_LARGE".into());
    }
    // The file is ONLY a transient command carrier, NOT a Result Store.
    // The original private T3 owner validates all content and signed scope.
    let root=crate::center_product_data_root(app)?.join("t3-d3-ipc");
    fs::create_dir_all(&root).map_err(|_|"CEN_D3_IPC_FOLDER_UNAVAILABLE")?;
    let path=root.join(format!("request-{}.json",Uuid::new_v4()));
    let mut file=OpenOptions::new().write(true).create_new(true)
        .open(&path).map_err(|_|"CEN_D3_IPC_WRITE_FAILED")?;
    let cleanup=EphemeralRequest(path);
    file.write_all(&bytes).and_then(|_|file.sync_all())
        .map_err(|_|"CEN_D3_IPC_WRITE_FAILED")?;
    drop(file);
    Ok(cleanup)
}
// CEN03 owns only the lifetime of the EXACT private signed D3 executable
// already shipped by the original T3 product owner. Its stdin calls use the
// original runtime, one product.lock and one signed DPAPI owner; no new
// Kernel, Store, issuer, Reconciliation or external sidecar is created.
const D3_HOST_CALL:&str="IWXA_T3_D3_NATIVE_OWNER_CALL/1";
const D3_HOST_REPLY:&str="IWXA_T3_D3_NATIVE_OWNER_REPLY/1";
#[derive(Default)]
pub struct Session{owner:Option<OriginalOwner>,signed_workspace_visible:bool}

// Only native window lifecycle, not a new authority or persistent Store.
// The event loop must stay alive while an in-flight original-owner command
// drains; that worker can be waiting for an operation on the WebView thread.
#[derive(Default)]
pub struct NativeClose {
    closing:AtomicBool,
    ui_ready:AtomicBool,
    fallback_pending:AtomicBool,
}
impl NativeClose{
    pub fn begin(&self)->bool{!self.closing.swap(true,Ordering::AcqRel)}
    pub fn closing(&self)->bool{self.closing.load(Ordering::Acquire)}
    pub fn mark_ui_ready(&self){self.ui_ready.store(true,Ordering::Release);}
    pub fn ui_ready(&self)->bool{self.ui_ready.load(Ordering::Acquire)}
    pub fn begin_fallback(&self)->bool{
        !self.closing()&&!self.fallback_pending.swap(true,Ordering::AcqRel)
    }
    pub fn end_fallback(&self){self.fallback_pending.store(false,Ordering::Release);}
}
fn refuse_while_closing(app:&AppHandle)->Result<(),String>{
    if app.state::<NativeClose>().closing(){
        Err("CEN_D3_NATIVE_WINDOW_CLOSING".into())
    }else{Ok(())}
}
struct OriginalOwner{
    organization_id:String,
    holder_mode:bool,
    child:Child,
    input:Option<ChildStdin>,
    responses:Receiver<Result<Vec<u8>,String>>,
    next_id:u64,
    shutdown_available:bool,
    reply_confirmed:bool,
}
impl Drop for OriginalOwner{
    fn drop(&mut self){
        // Windows can retain an inherited anonymous-pipe writer. EOF
        // alone did not release the actual original T3 product.lock.
        // On the negotiated private stdin protocol, explicitly request a
        // close only when the previous response was confirmed.
        if self.shutdown_available&&self.reply_confirmed{
            let _=self.call_with_timeout("shutdown",&Value::Null,Duration::from_secs(8))
                .and_then(|reply|{
                    if reply["operation"]=="D3_SHUTDOWN"&&
                       reply["organizationId"]==self.organization_id&&
                       reply["originalOwnerClosed"]==true {Ok(reply)}
                    else {Err("CEN_D3_ORIGINAL_HOST_SHUTDOWN_UNCONFIRMED".into())}
                });
        }
        // Old qualified owners retain their previous EOF compatibility.
        // No caller removes or edits a lock or replays a possibly committed action.
        drop(self.input.take());
        let deadline=Instant::now()+Duration::from_secs(2);
        loop{
            match self.child.try_wait(){
                Ok(Some(_))=>return,
                Ok(None) if Instant::now()<deadline=>
                    std::thread::sleep(Duration::from_millis(25)),
                _=>break,
            }
        }
        // An unresponsive child still cannot outlive this native session.
        // A possible pending write remains uncertain; no operation is retried.
        let _=self.child.kill();
        let _=self.child.wait();
    }
}
fn host_reply(reply:&Value,id:u64)->Result<Value,String>{
    if reply["schema"]!=D3_HOST_REPLY||reply["id"]!=id{
        return Err("CEN_D3_ORIGINAL_HOST_REPLY_INVALID".into());
    }
    match reply["ok"].as_bool(){
        Some(false)=>{
            let code=reply["code"].as_str().unwrap_or("");
            if code.len()<5||code.len()>100||
               !code.bytes().all(|b|b.is_ascii_uppercase()||
                   b.is_ascii_digit()||b==b'_'){
                return Err("CEN_D3_ORIGINAL_HOST_REJECTED".into());
            }
            Err(code.to_owned())
        },
        Some(true)=>{
            let value=&reply["result"];
            if value["schema"]!=SCHEMA||
               value["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||
               value["productionActivation"]!=false||
               value["T3_READY"]!=false||value["activeSeats"]!=0{
                return Err("CEN_D3_ORIGINAL_HOST_RESULT_INVALID".into());
            }
            Ok(value.clone())
        },
        None=>Err("CEN_D3_ORIGINAL_HOST_REPLY_INVALID".into()),
    }
}
impl OriginalOwner{
    fn open(app:&AppHandle,organization_id:&str)->Result<Self,String>{
        let child=t3::spawn_admin_d3_host(app,organization_id)?;
        Self::from_child(child,organization_id)
    }
    fn from_child(mut child:Child,organization_id:&str)->Result<Self,String>{
        let input=match child.stdin.take(){
            Some(input)=>input,
            None=>{
                // std::process::Child drop does NOT terminate a process.
                // Without cleanup this orphan could hold product.lock.
                let _=child.kill();let _=child.wait();
                return Err("CEN_D3_ORIGINAL_HOST_STDIN_UNAVAILABLE".into());
            }
        };
        let output=match child.stdout.take(){
            Some(output)=>output,
            None=>{
                let _=child.kill();let _=child.wait();
                return Err("CEN_D3_ORIGINAL_HOST_STDOUT_UNAVAILABLE".into());
            }
        };
        // Read only the SAME pinned owner's line-delimited native receipts.
        // A bounded channel avoids unbounded queued responses. A timeout
        // kills this owner; callers must use original read-only recovery
        // instead of redispatching a possibly committed action.
        let (sender,responses)=mpsc::sync_channel(1);
        std::thread::spawn(move||{
            let mut reader=BufReader::new(output);
            loop{
                let mut line=Vec::new();
                // Bounded read prevents a malformed native response from
                // allocating an unlimited line before the size check.
                let read=reader.by_ref().take((MAX_HOST_REPLY+1) as u64)
                    .read_until(b'\n',&mut line);
                let result=match read{
                    Ok(0)=>Err("CEN_D3_ORIGINAL_HOST_EOF".to_owned()),
                    Ok(_) if line.len()>MAX_HOST_REPLY=>
                        Err("CEN_D3_ORIGINAL_HOST_OUTPUT_TOO_LARGE".to_owned()),
                    Ok(_)=>Ok(line),
                    Err(_)=>Err("CEN_D3_ORIGINAL_HOST_READ_FAILED".to_owned()),
                };
                let stop=result.is_err();
                if sender.send(result).is_err()||stop{break;}
            }
        });
        Ok(Self{organization_id:organization_id.into(),holder_mode:false,
            child,input:Some(input),responses,next_id:0,
            shutdown_available:false,reply_confirmed:false})
    }
    fn call(&mut self,verb:&str,body:&Value)->Result<Value,String>{
        self.call_with_timeout(verb,body,Duration::from_secs(90))
    }
    fn call_with_timeout(&mut self,verb:&str,body:&Value,timeout:Duration)->Result<Value,String>{
        if self.child.try_wait().map_err(|_|"CEN_D3_ORIGINAL_HOST_WAIT_FAILED")?
            .is_some(){
            return Err("CEN_D3_ORIGINAL_HOST_EXITED".into());
        }
        let id=self.next_id.checked_add(1)
            .filter(|id|*id<=9_007_199_254_740_991)
            .ok_or("CEN_D3_ORIGINAL_HOST_REQUEST_ID_EXHAUSTED")?;
        self.next_id=id;
        self.reply_confirmed=false;
        let request=json!({"schema":D3_HOST_CALL,"id":id,"verb":verb,
            "body":body});
        let mut bytes=serde_json::to_vec(&request)
            .map_err(|_|"CEN_D3_ORIGINAL_HOST_INPUT_INVALID")?;
        if bytes.len()+1>MAX_REQUEST{
            return Err("CEN_D3_ORIGINAL_HOST_INPUT_TOO_LARGE".into());
        }
        bytes.push(b'\n');
        let input=self.input.as_mut()
            .ok_or("CEN_D3_ORIGINAL_HOST_STDIN_UNAVAILABLE")?;
        input.write_all(&bytes).and_then(|_|input.flush())
            .map_err(|_|"CEN_D3_ORIGINAL_HOST_SEND_FAILED")?;
        let line=self.responses.recv_timeout(timeout)
            .map_err(|_|"CEN_D3_ORIGINAL_HOST_OUTCOME_UNKNOWN")??;
        let reply:Value=serde_json::from_slice(&line)
            .map_err(|_|"CEN_D3_ORIGINAL_HOST_JSON_INVALID")?;
        let result=host_reply(&reply,id);
        if definite_d3_employee_task_capacity_refusal(verb,body,&result){
            self.reply_confirmed=true;
            return result;
        }
        let result=result?;
        if verb=="state"{
            self.shutdown_available=result["snapshot"]["nativeShutdownAvailable"]==true||
                result["view"]["snapshot"]["nativeShutdownAvailable"]==true;
        }
        self.reply_confirmed=true;
        Ok(result)
    }
}
// These errors originate ONLY in the existing One Core D3 read-only
// Workspace preflight, before Human APPLY and before commitObjectGraph.
// The installed owner keeps its signed Context and browser Kernel alive so
// the manager can provision the same original Workspace and retry a NEW
// explicit Human decision. All unknown/post-dispatch failures still close
// this native owner and require original cold readback.
fn definite_d3_pre_apply_workspace_refusal(
    verb:&str,body:&Value,result:&Result<Value,String>
)->bool{
    verb=="action"&&body["operation"]=="d3ApplyAccepted"&&
    matches!(result,Err(code) if matches!(code.as_str(),
        "T3_D3_ORIGINAL_WORKSPACE_PROVISION_REQUIRED"|
        "T3_D3_ORIGINAL_WORKSPACE_DELETED"|
        "T3_D3_ORIGINAL_WORKSPACE_READ_ONLY"|
        "T3_D3_ADMIN_RECEIPT_WORKSPACE_REQUIRED"|
        "T3_D3_ADMIN_RECEIPT_WORKSPACE_CHANGED"))
}
fn definite_d3_employee_task_capacity_refusal(
    verb:&str,body:&Value,result:&Result<Value,String>
)->bool{
    verb=="action"&&body["operation"]=="d3EmployeeCreateTask"&&
    matches!(result,Err(code) if code=="T3_D3_EMPLOYEE_TASK_CATALOG_CAPACITY")
}
fn original_owner_call(app:&AppHandle,organization_id:&str,verb:&str,
    body:Value)->Result<Value,String>{
    refuse_while_closing(app)?;
    let state=app.state::<Mutex<Session>>();
    let mut guard=state.lock()
        .map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
    // A command queued before close may have acquired the mutex later.
    // Reject it before opening a new signer or dispatching any operation.
    refuse_while_closing(app)?;
    if guard.owner.as_ref().is_some_and(|owner|owner.holder_mode){
        return Err("CEN_D3_MANAGEMENT_HOLDER_MODE_ACTIVE".into());
    }
    if guard.owner.as_ref()
        .map(|owner|owner.organization_id.as_str())!=Some(organization_id){
        // A signed Workspace must never survive a switch to another
        // organization while the old DPAPI owner is released.
        close_original_signed_workspace(app)?;
        guard.owner.take();
        guard.signed_workspace_visible=false;
        guard.owner=Some(OriginalOwner::open(app,organization_id)?);
    }
    let result=guard.owner.as_mut()
        .ok_or("CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?
        .call(verb,&body);
    if result.is_err()&&
        !definite_d3_pre_apply_workspace_refusal(verb,&body,&result)&&
        !definite_d3_employee_task_capacity_refusal(verb,&body,&result){
        // Unknown or post-dispatch error: original T2 may have committed
        // before ACK was lost. Revoke the browser and require cold readback.
        let _=close_original_signed_workspace(app);
        guard.owner.take();
        guard.signed_workspace_visible=false;
    }
    result
}
fn release_original_owner_in_session(session:&mut Session){
    // OriginalOwner Drop closes the ONE native signer through its
    // negotiated native pipe, then waits for the process. No lock-file
    // unlink or new owner.
    session.owner.take();
    session.signed_workspace_visible=false;
}
pub fn release_original_owner_on_native_close(app:&AppHandle){
    // Called on a blocking worker BEFORE the main window is destroyed.
    // The event loop remains available for the original WebView operation
    // that may own this mutex. No new owner call can pass NativeClose.
    let state=app.state::<Mutex<Session>>();
    let mut guard=match state.lock(){
        Ok(guard)=>guard,
        Err(poisoned)=>poisoned.into_inner(),
    };
    release_original_owner_in_session(&mut guard);
}
pub fn release_original_owner_on_native_exit(app:&AppHandle){
    // Fallback for non-window exit routes. Never wait for a Session mutex
    // on the UI thread at teardown: it can be held by a worker that needs
    // that same thread. The ordinary CloseRequested path already drained.
    let state=app.state::<Mutex<Session>>();
    let mut guard=match state.try_lock(){
        Ok(guard)=>guard,
        Err(TryLockError::Poisoned(poisoned))=>poisoned.into_inner(),
        Err(TryLockError::WouldBlock)=>return,
    };
    release_original_owner_in_session(&mut guard);
}
fn close_original_owner(app:&AppHandle)->Result<(),String>{
    let state=app.state::<Mutex<Session>>();
    let mut guard=state.lock()
        .map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
    close_original_signed_workspace(app)?;
    release_original_owner_in_session(&mut guard);
    Ok(())
}
fn private_owner_state(app:&AppHandle,organization_id:&str)->Result<Value,String>{
    let result=original_owner_call(app,organization_id,"state",Value::Null)?;
    supported_state(&result,organization_id,"D3_STATE")
}
// The original signed Workspace is a child WebView of Admin Center's ONE
// desktop window. Never open an external browser, another Tauri window, or a
// caller-supplied URL. The signed D3 owner supplies its two loopback origins.
const SIGNED_WORKSPACE_WEBVIEW:&str="iwxa-t3-signed-workspace";
// These are ONLY UI-navigation bits about the existing child, never signed
// authority, persisted rights, a Kernel capability or a bearer projection.
fn signed_workspace_ui_state(
    owner_org:Option<&str>,exists:bool,visible:bool,selected:&str
)->Value{
    let current=exists&&owner_org==Some(selected);
    json!({"schema":"IWXA_CEN_D3_SIGNED_WORKSPACE_UI/1",
        "open":current,"visible":current&&visible,
        "foreignOrOrphaned":exists&&!current})
}
fn record_signed_workspace_visible(
    app:&AppHandle,visible:bool
)->Result<(),String>{
    let state=app.state::<Mutex<Session>>();
    let mut guard=state.lock()
        .map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
    guard.signed_workspace_visible=visible;
    Ok(())
}
fn original_signed_workspace_origins(view:&Value)
    ->Result<(tauri::Url,String,String),String>{
    let s=&view["snapshot"];
    let holder=view["status"]=="D3_HOLDER_READY"&&s["holderMode"]==true&&
        (s["managementWorkspaceAvailable"]==true||s["managementApplicationConnectAvailable"]==true||
         s["managementProvisionConnectAvailable"]==true||s["managementTaskScopedConnectAvailable"]==true)&&
        s["d3RecipientAvailable"]==false;
    if s["product"]!="admin"||(!holder&&s["d3RecipientAvailable"]!=true)||
        s["T3_READY"]!=false||
        !s["originalControlEpoch"].as_u64().is_some_and(|n|n>0) {
        return Err("CEN_D3_ORIGINAL_CONTROL_NOT_CONNECTED".into());
    }
    let expected=s["originalControlOrigin"].as_str()
        .ok_or("CEN_D3_ORIGINAL_CONTROL_NOT_CONNECTED")?;
    let selected=s["originalIsolatedWorkspaceUrl"].as_str()
        .ok_or("CEN_D3_ORIGINAL_CONTROL_NOT_CONNECTED")?;
    let trusted=tauri::Url::parse(expected)
        .map_err(|_|"CEN_D3_ORIGINAL_CONTROL_ORIGIN_INVALID")?;
    let url=tauri::Url::parse(selected)
        .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_URL_INVALID")?;
    let local=|u:&tauri::Url|u.scheme()=="http"&&
        u.host_str()==Some("127.0.0.1")&&
        u.port().is_some()&&u.username().is_empty()&&
        u.password().is_none()&&u.query().is_none();
    if !local(&trusted)||!local(&url)||trusted.path()!="/"||
        trusted.fragment().is_some()||
        url.path()!="/workspace/isolated-signed-workspace.html"||
        trusted.origin()==url.origin(){
        return Err("CEN_D3_ORIGINAL_WORKSPACE_ORIGIN_INVALID".into());
    }
    let token=url.fragment().unwrap_or("");
    if !(40..=128).contains(&token.len())||
        !token.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'_'||b==b'-'){
        return Err("CEN_D3_ORIGINAL_WORKSPACE_BEARER_INVALID".into());
    }
    let ui_origin=url.origin().ascii_serialization();
    let kernel_origin=trusted.origin().ascii_serialization();
    Ok((url,ui_origin,kernel_origin))
}
// Projection for the ordinary React frontend. The bearer and pinned
// Control address remain in the native process; React only gets a capability
// presence bit and never receives the signed Workspace fragment credential.
fn public_signed_workspace_projection(mut view:Value)->Value{
    let available=original_signed_workspace_origins(&view).is_ok();
    if let Some(snapshot)=view.get_mut("snapshot")
        .and_then(Value::as_object_mut){
        snapshot.remove("originalIsolatedWorkspaceUrl");
        snapshot.remove("originalControlOrigin");
        snapshot.remove("originalControlEpoch");
        snapshot.insert("originalSignedWorkspaceAvailable".into(),
            Value::Bool(available));
    }
    view
}
fn signed_workspace_navigation_allowed(
    candidate:&tauri::Url,ui_origin:&str,kernel_origin:&str
)->bool{
    let origin=candidate.origin().ascii_serialization();
    if candidate.scheme()!="http"||candidate.host_str()!=Some("127.0.0.1")||
        candidate.username()!=""||candidate.password().is_some()||
        candidate.query().is_some(){return false;}
    if origin==ui_origin{
        return matches!(candidate.path(),
            "/workspace/isolated-signed-workspace.html"|"/workspace/");
    }
    // Only the existing signed iframe may use the original trusted origin.
    // Never allow top-level arbitrary Control, loader or API navigation.
    origin==kernel_origin&&
        candidate.path()=="/workspace/trusted-kernel-realm.html"&&
        candidate.fragment().is_none()
}
// Preserve the one original T2 browser Kernel as a render-active native
// child when Admin Center switches back to its manager/Review surface.
// WebView2 may deprioritize a hidden HWND even though its KernelStatus
// previously reported READY. A 1px parked child has no useful UI surface,
// and the original signed owner/Store/Control remain exactly the same.
// Closing is still the ONLY action that releases the signed owner.
fn restore_original_signed_workspace_view(
    app:&AppHandle,webview:&tauri::Webview
)->Result<(),String>{
    let window=app.get_window("main")
        .ok_or("CEN_D3_ORIGINAL_MAIN_WINDOW_REQUIRED")?;
    let physical=window.inner_size()
        .map_err(|_|"CEN_D3_ORIGINAL_WINDOW_BOUNDS_REQUIRED")?;
    let scale=window.scale_factor()
        .map_err(|_|"CEN_D3_ORIGINAL_WINDOW_SCALE_REQUIRED")?;
    let logical=physical.to_logical::<f64>(scale);
    if logical.width<720.0||logical.height<500.0{
        return Err("CEN_D3_ORIGINAL_WORKSPACE_WINDOW_TOO_SMALL".into());
    }
    webview.set_size(tauri::LogicalSize::new(
        logical.width-219.0,logical.height-91.0))
        .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_RESTORE_BOUNDS_FAILED".to_owned())?;
    webview.set_auto_resize(true)
        .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_RESTORE_RESIZE_FAILED".to_owned())?;
    webview.show()
        .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_SHOW_FAILED".to_owned())?;
    Ok(())
}
fn close_original_signed_workspace(app:&AppHandle)->Result<(),String>{
    if let Some(webview)=app.get_webview(SIGNED_WORKSPACE_WEBVIEW){
        webview.close()
            .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_CLOSE_FAILED".to_owned())?;
        // Keep the existing React navigation in sync with the ONE native
        // child, including revocation initiated by a signed Task mutation.
        let _=app.emit_to("main","iwxa:d3-signed-workspace-closed",());
    }
    Ok(())
}
// A React reload discards its UI-only state without closing the original
// signed native child. Read its exact presence/visibility from the SAME
// Tauri process so the manager can return to Review rather than being
// stranded behind an overlay without navigation.
#[tauri::command]
pub async fn center_corporate_signed_workspace_status(
    app:AppHandle,organization_id:String
)->Result<Value,String>{
    check_org(&organization_id)?;
    tauri::async_runtime::spawn_blocking(move||{
        let exists=app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_some();
        let state=app.state::<Mutex<Session>>();
        let guard=state.lock()
            .map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        Ok(signed_workspace_ui_state(
            guard.owner.as_ref().map(|o|o.organization_id.as_str()),
            exists,guard.signed_workspace_visible,&organization_id))
    }).await.map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_close_signed_workspace(
    app:AppHandle
)->Result<(),String>{
    // Closing the native child also releases the ORIGINAL DPAPI D3 Host.
    // Otherwise a detached WebView leaves d3ApplyAvailable=true while the
    // trusted browser Kernel is gone: the next Human APPLY would hang and
    // incorrectly become OUTCOME_UNKNOWN. The next state/open command
    // cold-opens the SAME signed original owner with a fresh bearer/epoch.
    tauri::async_runtime::spawn_blocking(move||
        close_original_owner(&app)
    ).await.map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_WORKER_FAILED".to_owned())?
}
// The signed Kernel MUST remain alive while the manager returns to the
// native Center Review/Apply controls in the same window. WebView2 can
// throttle a hidden child HWND, preventing its original T2 Kernel iframe
// from servicing DATA/Apply. Park the SAME child at 1px instead of hide().
// Use close_signed_workspace to release its original signed owner.
#[tauri::command]
pub async fn center_corporate_hide_signed_workspace(
    app:AppHandle
)->Result<(),String>{
    tauri::async_runtime::spawn_blocking(move||{
        let webview=app.get_webview(SIGNED_WORKSPACE_WEBVIEW)
            .ok_or("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING")?;
        webview.set_auto_resize(false)
            .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_PARK_RESIZE_FAILED".to_owned())?;
        webview.set_size(tauri::LogicalSize::new(1.0,1.0))
            .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_PARK_BOUNDS_FAILED".to_owned())?;
        record_signed_workspace_visible(&app,false)?;
        // The native Review controls live in the original main WebView.
        // Recover keyboard focus after hiding the child; focus failure
        // cannot turn a successful hide into a misleading UI error.
        if let Some(main)=app.get_webview("main"){
            let _=main.set_focus();
        }
        Ok(())
    }).await.map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_show_signed_workspace(
    app:AppHandle,organization_id:String
)->Result<(),String>{
    check_org(&organization_id)?;
    tauri::async_runtime::spawn_blocking(move||{
        // Revalidate the ORIGINAL installed signer and Control epoch before
        // showing a previously hidden child, never revive a foreign owner.
        let view=private_owner_state(&app,&organization_id)?;
        original_signed_workspace_origins(&view)?;
        let webview=app.get_webview(SIGNED_WORKSPACE_WEBVIEW)
            .ok_or("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING")?;
        restore_original_signed_workspace_view(&app,&webview)?;
        record_signed_workspace_visible(&app,true)?;
        let _=webview.set_focus();
        Ok(())
    }).await.map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_open_signed_workspace(
    app:AppHandle,organization_id:String
)->Result<(),String>{
    check_org(&organization_id)?;
    tauri::async_runtime::spawn_blocking(move||{
        if !t3::admin_d3_availability(&app,&organization_id){
            return Err("CEN_D3_ORIGINAL_OWNER_NOT_BUNDLED".into());
        }
        // The URL is taken ONLY from the same installed DPAPI/Ed25519 owner
        // that Center uses for Task/Result. No WebView input can select a URL.
        let view=private_owner_state(&app,&organization_id)?;
        mount_existing_signed_workspace(&app,&view,true)
    }).await.map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_WORKER_FAILED".to_owned())?
}


fn mount_existing_signed_workspace(app:&AppHandle,view:&Value,visible:bool)->Result<(),String>{
        let (url,ui_origin,kernel_origin)=
            original_signed_workspace_origins(view)?;
        // Keep a single WebView. The separate browser Kernel realm remains
        // an iframe at the pinned Control origin, not a second native window.
        if let Some(existing)=app.get_webview(SIGNED_WORKSPACE_WEBVIEW){
            // The React main WebView may be reloaded independently while
            // the signed T3 child and original Kernel stay alive. Reuse that
            // SAME child under the already revalidated native owner instead
            // of marooning the user behind an ALREADY_OPEN error.
            if visible{
                restore_original_signed_workspace_view(app,&existing)?;
                let _=existing.set_focus();
            }else{
                existing.set_auto_resize(false)
                    .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_PARK_RESIZE_FAILED")?;
                existing.set_size(tauri::LogicalSize::new(1.0,1.0))
                    .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_PARK_BOUNDS_FAILED")?;
                if let Some(main)=app.get_webview("main"){let _=main.set_focus();}
            }
            record_signed_workspace_visible(app,visible)?;
            return Ok(());
        }
        let window=app.get_window("main")
            .ok_or("CEN_D3_ORIGINAL_MAIN_WINDOW_REQUIRED")?;
        let physical=window.inner_size()
            .map_err(|_|"CEN_D3_ORIGINAL_WINDOW_BOUNDS_REQUIRED")?;
        let scale=window.scale_factor()
            .map_err(|_|"CEN_D3_ORIGINAL_WINDOW_SCALE_REQUIRED")?;
        let logical=physical.to_logical::<f64>(scale);
        if logical.width<720.0||logical.height<500.0{
            return Err("CEN_D3_ORIGINAL_WORKSPACE_WINDOW_TOO_SMALL".into());
        }
        // Preserve the existing 219px sidebar and main 45px toolbar for
        // native close/navigation. The one-window child occupies only the
        // content surface; native dpi/logical sizing follows Tauri.
        let x=219.0;
        let y=91.0;
        let builder=tauri::webview::WebviewBuilder::new(
            SIGNED_WORKSPACE_WEBVIEW,tauri::WebviewUrl::External(url)
        )
        .on_navigation(move|candidate|
            signed_workspace_navigation_allowed(
                &candidate,&ui_origin,&kernel_origin))
        .on_new_window(|_,_|tauri::webview::NewWindowResponse::Deny);
        let builder=if visible{builder.auto_resize()}else{builder};
        let (width,height)=if visible{(logical.width-x,logical.height-y)}else{(1.0,1.0)};
        window.add_child(builder,tauri::LogicalPosition::new(x,y),
            tauri::LogicalSize::new(width,height))
            .map_err(|_|"CEN_D3_ORIGINAL_WORKSPACE_CREATE_FAILED")?;
        record_signed_workspace_visible(app,visible)?;
        if !visible{if let Some(main)=app.get_webview("main"){let _=main.set_focus();}}
        Ok(())
}

fn management_holder_view(result:&Value,organization_id:&str)->Result<Value,String>{
    let invalid=||"CEN_D3_MANAGEMENT_HOLDER_READBACK_INVALID".to_owned();
    let view=&result["view"];let s=&view["snapshot"];let h=&s["managementHolder"];
    if result["schema"]!=SCHEMA||result["operation"]!="D3_STATE"||
       result["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||result["organizationId"]!=organization_id||
       result["productionActivation"]!=false||result["T3_READY"]!=false||result["activeSeats"]!=0||
       view["status"]!="D3_HOLDER_READY"||s["holderMode"]!=true||s["product"]!="admin"||
       s["organizationId"]!=organization_id||s["d3RecipientAvailable"]!=false||
       s["d3TaskIssueAvailable"]!=false||s["d3InspectAvailable"]!=false||
       s["d3ApplyAvailable"]!=false||s["d3ApplyRecoverAvailable"]!=false||
       s["productionActivation"]!=false||s["T3_READY"]!=false||
       h["schema"]!="IWXA_T3_ORIGINAL_MANAGEMENT_HOLDER_SESSION/1"||
       h["organizationId"]!=organization_id||h["workspaceId"]!=s["workspaceId"]||
       h["personId"]!=s["actorId"]||h["contextId"]!=s["contextId"]||h["contextEpoch"]!=s["contextEpoch"]||
       h["originalReadback"]!=true||h["independentHolder"]!=true||h["holderProofVerified"]!=true||
       h["authorizationEstablished"]!=false||h["productionActivation"]!=false||
       !s["originalKernelAttached"].is_boolean()||
       !s["managementInvitationReceived"].is_boolean()||
       (!s["managementApplicationConnectAvailable"].is_null()&&
          s["managementApplicationConnectAvailable"]!=json!(h["groupStates"]["apply"]=="SIGNED_ACTIVE"&&
            h["groupStates"]["review"]=="SIGNED_ACTIVE"))||
       (!s["managementApplicationAvailable"].is_null()&&!s["managementApplicationAvailable"].is_boolean())||
       (s["managementApplicationAvailable"]==true&&
           (s["originalKernelAttached"]!=true||h["groupStates"]["apply"]!="SIGNED_ACTIVE"||
            h["groupStates"]["review"]!="SIGNED_ACTIVE"||s["managementResultAvailable"]!=true))||
       (!s["managementProvisionConnectAvailable"].is_null()&&
          s["managementProvisionConnectAvailable"]!=json!(h["groupStates"]["provision"]=="SIGNED_ACTIVE"))||
       (!s["managementProvisionAvailable"].is_null()&&!s["managementProvisionAvailable"].is_boolean())||
       (s["managementProvisionAvailable"]==true&&
          (s["originalKernelAttached"]!=true||s["managementProvisionConnectAvailable"]!=true||
           h["groupStates"]["provision"]!="SIGNED_ACTIVE"))||
       (!s["managementDecisionExportAvailable"].is_null()&&!s["managementDecisionExportAvailable"].is_boolean())||
       (s["managementDecisionExportAvailable"]==true&&s["managementResultAvailable"]!=true)||
       (!s["managementResultAvailable"].is_null()&&!s["managementResultAvailable"].is_boolean())||
       (s["managementResultAvailable"]==true&&h["groupStates"]["review"]!="SIGNED_ACTIVE")||
       (!s["managementBusinessReceiveAvailable"].is_null()&&
          s["managementBusinessReceiveAvailable"]!=json!(h["groupStates"]["observe"]=="SIGNED_ACTIVE"&&
            h["groupStates"]["receive"]=="SIGNED_ACTIVE"))||
       (!s["managementWorkspaceResultAvailable"].is_null()&&!s["managementWorkspaceResultAvailable"].is_boolean())||
       (s["managementWorkspaceResultAvailable"]==true&&
          (s["originalKernelAttached"]!=true||(h["groupStates"]["observe"]!="SIGNED_ACTIVE"&&
           !task_observation_active(&h["groupStates"]))||
           h["groupStates"]["review"]!="SIGNED_ACTIVE"||s["managementResultAvailable"]!=true))||
       (!s["managementDocumentAvailable"].is_null()&&!s["managementDocumentAvailable"].is_boolean())||
       (s["managementDocumentAvailable"]==true&&
          (!task_observation_active(&h["groupStates"])||s["managementTaskAvailable"]!=true))||
       (!s["managementTaskInventoryAvailable"].is_null()&&!s["managementTaskInventoryAvailable"].is_boolean())||
       (s["managementTaskInventoryAvailable"]==true&&s["managementTaskAvailable"]!=true)||
       (!s["managementTaskAvailable"].is_null()&&!s["managementTaskAvailable"].is_boolean())||
       (s["managementTaskAvailable"]==true&&h["groupStates"]["issue"]!="SIGNED_ACTIVE")||
       (!s["managementTaskScopedConnectAvailable"].is_null()&&
          s["managementTaskScopedConnectAvailable"]!=json!(h["groupStates"]["observeAssigned"]=="SIGNED_ACTIVE"&&task_observation_active(&h["groupStates"])))||
       (!s["managementTaskScopedQueueAvailable"].is_null()&&!s["managementTaskScopedQueueAvailable"].is_boolean())||
       (s["managementTaskScopedQueueAvailable"]==true&&
          (s["originalKernelAttached"]!=true||!task_observation_active(&h["groupStates"])))||
       (!s["managementQueueAvailable"].is_null()&&!s["managementQueueAvailable"].is_boolean())||
       (s["managementQueueAvailable"]==true&&
          (s["originalKernelAttached"]!=true||s["managementWorkspaceAvailable"]!=true))||
       !h["contextEpoch"].as_u64().is_some_and(|n|n>0&&n<=9_007_199_254_740_991)||
       !["organizationId","workspaceId","personId","contextId","credentialKeyId"].iter()
           .all(|key|h[*key].as_str().is_some_and(t3::valid_identifier))||
       !["organizationName","personName"].iter().all(|key|h[*key].as_str()
           .is_some_and(|v|!v.is_empty()&&original_text_len(v)<=160))||
       !h["holderProofValidUntil"].as_str().is_some_and(|s|s.len()==24&&s.ends_with('Z')){
        return Err(invalid());
    }
    let exact=["schema","organizationId","organizationName","workspaceId","personId","personName",
        "credentialKeyId","contextId","contextEpoch","groupStates","grants","originalReadback",
        "independentHolder","authorizationEstablished","productionActivation","holderProofVerified","holderProofValidUntil"];
    if !h.as_object().is_some_and(|m|m.len()==exact.len()&&exact.iter().all(|k|m.contains_key(*k))){
        return Err(invalid());
    }
    let groups=h["groupStates"].as_object().ok_or_else(invalid)?;
    let present=MANAGEMENT_GROUP_SIZES.iter().filter(|(name,_)|!matches!(*name,"provision"|"receive"|"observeAssigned")||groups.contains_key(*name));
    if groups.len()!=present.clone().count()||!present.clone().all(|(k,_)|groups.get(*k).and_then(Value::as_str)
       .is_some_and(|v|matches!(v,"NOT_RECEIVED"|"SIGNED_ACTIVE"|"HOLD")))||
       s["managementWorkspaceAvailable"]!=json!(groups["observe"]=="SIGNED_ACTIVE"){
        return Err(invalid());
    }
    if groups.get("observe")==Some(&json!("SIGNED_ACTIVE"))&&groups.get("observeAssigned")==Some(&json!("SIGNED_ACTIVE")){return Err(invalid());}
    let expected:usize=present.filter(|(key,_)|groups[*key]=="SIGNED_ACTIVE").map(|(_,n)|*n).sum();
    let rows=h["grants"].as_array().ok_or_else(invalid)?;
    let mut seen=std::collections::HashSet::new();
    let mut kinds=std::collections::HashSet::new();
    if expected==0||rows.len()!=expected{return Err(invalid());}
    for row in rows{
        let fields=["kind","grantId","actions","resources","purposes","expiresAt"];
        let kind=row["kind"].as_str().ok_or_else(invalid)?;
        let (group,actions,purpose,resource)=match kind{
            "management-workspace-read"=>("observe",json!(["workspace.read"]),"workspace.read",h["workspaceId"].clone()),
            "management-activity-read"=>("observe",json!(["activity.read"]),"activity.read",h["workspaceId"].clone()),
            "management-assigned-task-read"=>("observeAssigned",json!(["workspace.read"]),"assignment",h["workspaceId"].clone()),
            "management-task-assign"=>("issue",json!(["task.assign"]),"assignment",h["workspaceId"].clone()),
            "management-review"=>("review",json!(["package.accept","package.reject"]),"package-reconciliation",
              json!(format!("workspace:{}",h["workspaceId"].as_str().unwrap_or("")))),
            "management-apply"=>("apply",json!(["application.apply"]),"application",h["workspaceId"].clone()),
            "management-provision"=>("provision",json!(["workspace.create"]),"workspace.onboarding",h["workspaceId"].clone()),
            "management-business-create"=>("receive",json!(["workspace.create"]),"workspace.onboarding",h["workspaceId"].clone()),
            "management-workspace-import"=>("receive",json!(["workspace.exchange.import"]),"workspace.exchange.import",h["workspaceId"].clone()),
            _=>return Err(invalid())
        };
        if !row.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k)))||
           !row["grantId"].as_str().is_some_and(|v|t3::valid_identifier(v)&&seen.insert(v))||
           !kinds.insert(kind)||groups[group]!="SIGNED_ACTIVE"||row["actions"]!=actions||
           row["resources"]!=json!([resource])||row["purposes"]!=json!([purpose])||
           !row["expiresAt"].as_str().is_some_and(|v|v.len()==24&&v.ends_with('Z')){
            return Err(invalid());
        }
    }
    Ok(view.clone())
}

fn read_management_holder_locked(app:&AppHandle,guard:&mut Session)->Result<Value,String>{
    refuse_while_closing(app)?;
    let owner=guard.owner.as_mut().filter(|o|o.holder_mode)
        .ok_or("CEN_D3_MANAGEMENT_HOLDER_NOT_SELECTED")?;
    let organization_id=owner.organization_id.clone();
    let reply=owner.call("state",&Value::Null);
    let view=reply.and_then(|result|management_holder_view(&result,&organization_id));
    if view.is_err(){
        let _=close_original_signed_workspace(app);
        release_original_owner_in_session(guard);
    }
    view
}
fn public_management_holder_state(view:Value,visible:bool)->Value{
    let projected=public_signed_workspace_projection(view);
    json!({"status":"D3_HOLDER_READY","holder":projected["snapshot"]["managementHolder"],
        "workspaceAvailable":projected["snapshot"]["originalSignedWorkspaceAvailable"]==true&&
            projected["snapshot"]["managementWorkspaceAvailable"]==true,
        "businessReceiveAvailable":projected["snapshot"]["originalSignedWorkspaceAvailable"]==true&&
            projected["snapshot"]["managementBusinessReceiveAvailable"]==true,
        "applicationConnectAvailable":projected["snapshot"]["originalSignedWorkspaceAvailable"]==true&&
            projected["snapshot"]["managementApplicationConnectAvailable"]==true,
        "workspaceVisible":visible,"kernelAttached":projected["snapshot"]["originalKernelAttached"],
        "invitationReceived":projected["snapshot"]["managementInvitationReceived"],
        "queueSupported":projected["snapshot"]["managementQueueAvailable"].is_boolean(),
        "queueAvailable":projected["snapshot"]["managementQueueAvailable"]==true,
        "taskScopedConnectAvailable":projected["snapshot"]["originalSignedWorkspaceAvailable"]==true&&
            projected["snapshot"]["managementTaskScopedConnectAvailable"]==true,
        "taskScopedQueueSupported":projected["snapshot"]["managementTaskScopedQueueAvailable"].is_boolean(),
        "taskScopedQueueAvailable":projected["snapshot"]["managementTaskScopedQueueAvailable"]==true,
        "taskAvailable":projected["snapshot"]["managementTaskAvailable"]==true,
        "taskInventoryAvailable":projected["snapshot"]["managementTaskInventoryAvailable"]==true,
        "documentAvailable":projected["snapshot"]["managementDocumentAvailable"]==true,
        "resultAvailable":projected["snapshot"]["managementResultAvailable"]==true,
        "workspaceResultAvailable":projected["snapshot"]["managementWorkspaceResultAvailable"]==true,
        "decisionExportAvailable":projected["snapshot"]["managementDecisionExportAvailable"]==true,
        "applicationAvailable":projected["snapshot"]["managementApplicationAvailable"]==true,
        "provisionConnectAvailable":projected["snapshot"]["originalSignedWorkspaceAvailable"]==true&&
            projected["snapshot"]["managementProvisionConnectAvailable"]==true,
        "provisionAvailable":projected["snapshot"]["managementProvisionAvailable"]==true})
}

#[tauri::command]
pub async fn center_management_holder_open(app:AppHandle,receive_invitation:Option<bool>)->Result<Value,String>{
    refuse_while_closing(&app)?;
    // Explicit OS selection of the EXISTING original employee root. No
    // WebView path, account password, key selection or new enrollment.
    let Some(folder)=rfd::FileDialog::new()
        .set_title("Выберите папку существующего корпоративного подключения IWXA")
        .pick_folder() else{return Ok(json!({"status":"CANCELLED"}));};
    let invitation=if receive_invitation==Some(true){
        let Some(file)=rfd::FileDialog::new().set_title("Получить подписанное управленческое приглашение")
            .add_filter("IWXA", &["iwxa"]).pick_file() else{return Ok(json!({"status":"CANCELLED"}));};
        Some(file)
    }else{None};
    tauri::async_runtime::spawn_blocking(move||{
        refuse_while_closing(&app)?;
        let root=folder;
        if !root.is_absolute()||!root.is_dir(){
            return Err("CEN_D3_MANAGEMENT_HOLDER_FOLDER_INVALID".into());
        }
        let identity_path=root.join("identity.json");
        let metadata=fs::symlink_metadata(&identity_path).map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_FOLDER_INVALID")?;
        if !metadata.is_file()||metadata.file_type().is_symlink()||metadata.len()>MAX_REQUEST as u64{
            return Err("CEN_D3_MANAGEMENT_HOLDER_FOLDER_INVALID".into());
        }
        // A local identifier is only the requested organization. The
        // original owner independently verifies it against signed identity.
        let bytes=fs::read(identity_path).map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_FOLDER_INVALID")?;
        let identity:Value=serde_json::from_slice(&bytes).map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_FOLDER_INVALID")?;
        let org=identity["org"].as_str().filter(|v|t3::valid_identifier(v))
            .ok_or("CEN_D3_MANAGEMENT_HOLDER_FOLDER_INVALID")?.to_owned();
        let state=app.state::<Mutex<Session>>();
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        refuse_while_closing(&app)?;
        close_original_signed_workspace(&app)?;
        release_original_owner_in_session(&mut guard);
        let child=t3::spawn_management_holder_d3_host(&app,&root,&org,invitation.as_deref())?;
        let mut owner=OriginalOwner::from_child(child,&org)?;
        owner.holder_mode=true;
        guard.owner=Some(owner);
        let view=read_management_holder_locked(&app,&mut guard)?;
        Ok(public_management_holder_state(view,false))
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_management_holder_state(app:AppHandle)->Result<Value,String>{
    tauri::async_runtime::spawn_blocking(move||{
        let state=app.state::<Mutex<Session>>();
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        if !guard.owner.as_ref().is_some_and(|o|o.holder_mode){return Ok(json!({"status":"NOT_SELECTED"}));}
        let view=match read_management_holder_locked(&app,&mut guard){
            Ok(view)=>view,
            Err(_)=>return Ok(json!({"status":"HOLDER_RECONNECT_REQUIRED"}))
        };
        Ok(public_management_holder_state(view,guard.signed_workspace_visible&&
            app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_some()))
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_management_holder_workspace(app:AppHandle,application_only:Option<bool>)->Result<(),String>{
    tauri::async_runtime::spawn_blocking(move||{
        let view={
            let state=app.state::<Mutex<Session>>();
            let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
            read_management_holder_locked(&app,&mut guard)?
        };
        let application=application_only==Some(true);
        if application{
            if view["snapshot"]["managementApplicationConnectAvailable"]!=true&&
               view["snapshot"]["managementProvisionConnectAvailable"]!=true&&
               view["snapshot"]["managementTaskScopedConnectAvailable"]!=true{
                return Err("CEN_D3_MANAGEMENT_HOLDER_APPLICATION_REQUIRED".into());
            }
        }else if view["snapshot"]["managementWorkspaceAvailable"]!=true{
            return Err("CEN_D3_MANAGEMENT_HOLDER_OBSERVE_REQUIRED".into());
        }
        // The same original realm may be render-active at 1px without
        // authorizing or displaying the corporate Workspace to this holder.
        mount_existing_signed_workspace(&app,&view,!application)
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}

fn management_queue_query_valid(query:&Value)->bool{
    let keys=["offset","filter","executorId","executorOffset","taskId","recordOffset","analysisOffset","expectedSourceDigest","readScope"];
    query.as_object().is_some_and(|m|m.keys().all(|k|keys.contains(&k.as_str())))&&
    ["offset","executorOffset","recordOffset","analysisOffset"].iter().all(|k|
        query[*k].is_null()||query[*k].as_u64().is_some_and(|v|v<=9_007_199_254_740_991))&&
    query["analysisOffset"].as_u64().unwrap_or(0)%12==0&&
    (query["readScope"].is_null()||
      (query["readScope"]=="ASSIGNED_TASKS"&&query["analysisOffset"].is_null()))&&
    (query["filter"].is_null()||matches!(query["filter"].as_str(),
        Some("ALL"|"REVISION_REVIEW"|"TASK_MISSING"|"RESULT_PRESENT"|"TASK_PRESENT")))&&
    ["executorId","taskId"].iter().all(|k|query[*k].is_null()||query[*k].as_str().is_some_and(t3::valid_identifier))&&
    (query["expectedSourceDigest"].is_null()||validate_hex(query["expectedSourceDigest"].as_str()))&&
    (!query["taskId"].is_null()||query["recordOffset"].as_u64().unwrap_or(0)==0)
}
fn management_queue_count(v:&Value)->Option<u64>{
    v.as_u64().filter(|n|*n<=9_007_199_254_740_991)
}
fn management_queue_result(reply:&Value,binding:&Value,query:&Value)->Result<Value,String>{
    let invalid=||"CEN_D3_MANAGEMENT_QUEUE_READBACK_INVALID".to_owned();
    let r=&reply["result"];
    if reply["schema"]!=SCHEMA||reply["operation"]!="D3_ACTION"||
       reply["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||
       reply["organizationId"]!=binding["organizationId"]||reply["productionActivation"]!=false||
       reply["T3_READY"]!=false||reply["activeSeats"]!=0||
       r["schema"]!="IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1"||
       !["organizationId","workspaceId","actorId","contextId","contextEpoch"].iter().all(|k|r[*k]==binding[*k])||
       r["signedReceiptVerified"]!=false||r["completeOrganizationInventory"]!=false||
       r["executionStateVerified"]!=false||
       !r["observedAt"].as_str().is_some_and(|v|v.len()==24&&v.ends_with('Z')){
        return Err(invalid());
    }
    let scoped=query["readScope"]=="ASSIGNED_TASKS";
    let status=r["status"].as_str().ok_or_else(invalid)?;
    if matches!(status,"ACCESS_REQUIRED"|"WORKSPACE_NOT_CONNECTED"|"WORKSPACE_NOT_PRESENT"|"SOURCE_READ_HOLD"){
        if r["originalKernelReadback"]!=false||
           ["counts","rows","executors","selected","sourceDigest","managementAnalyses","taskScopeDigest"].iter().any(|k|r.get(*k).is_some()){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if r["originalKernelReadback"]!=true||!validate_hex(r["sourceDigest"].as_str())||
       (scoped&&!validate_hex(r["taskScopeDigest"].as_str()))||
       (!scoped&&r.get("taskScopeDigest").is_some()){
        return Err(invalid());
    }
    if status=="SOURCE_CHANGED"{
        if query["expectedSourceDigest"].is_null()||query["expectedSourceDigest"]==r["sourceDigest"]||
           ["counts","rows","executors","selected","managementAnalyses"].iter().any(|k|r.get(*k).is_some()){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if status!="CURRENT_LOCAL_READBACK"||
       (!query["expectedSourceDigest"].is_null()&&query["expectedSourceDigest"]!=r["sourceDigest"])||
       r["filter"]!=query["filter"].as_str().unwrap_or("ALL")||r["executorId"]!=query["executorId"]||
       r["offset"]!=query["offset"].as_u64().unwrap_or(0)||
       r["executorOffset"]!=query["executorOffset"].as_u64().unwrap_or(0)||r["pageSize"]!=16{
        return Err(invalid());
    }
    if scoped&&(r["managementAnalyses"]["total"]!=0||r["managementAnalyses"]["offset"]!=0||
        !r["managementAnalyses"]["rows"].as_array().is_some_and(|rows|rows.is_empty())){
        return Err(invalid());
    }
    let count=|name:&str|management_queue_count(&r["counts"][name]).ok_or_else(invalid);
    let total=count("tasks")?;
    let records=count("records")?;
    let executors=count("executors")?;
    let ambiguous=count("ambiguousExecutorTasks")?;
    let keys=["REVISION_REVIEW","TASK_MISSING","RESULT_PRESENT","TASK_PRESENT"];
    let mut sum=0u64;
    for k in keys{sum=sum.checked_add(count(k)?).ok_or_else(invalid)?;}
    let matching=management_queue_count(&r["matchingTasks"]).ok_or_else(invalid)?;
    let offset=r["offset"].as_u64().ok_or_else(invalid)?;
    let executor_offset=r["executorOffset"].as_u64().ok_or_else(invalid)?;
    let rows=r["rows"].as_array().ok_or_else(invalid)?;
    let people=r["executors"].as_array().ok_or_else(invalid)?;
    if sum!=total||records<total||ambiguous>total||executors>total-ambiguous||matching>total||
       r["executorTotal"]!=executors||
       (offset!=0&&offset>=matching)||(executor_offset!=0&&executor_offset>=executors)||
       rows.len() as u64!=matching.saturating_sub(offset).min(16)||
       people.len() as u64!=executors.saturating_sub(executor_offset).min(16){
        return Err(invalid());
    }
    let mut seen=std::collections::HashSet::new();
    for row in rows{
        let key=row["status"].as_str().ok_or_else(invalid)?;
        let n=management_queue_count(&row["recordCount"]).ok_or_else(invalid)?;
        let tasks=management_queue_count(&row["taskCount"]).ok_or_else(invalid)?;
        let results=management_queue_count(&row["resultCount"]).ok_or_else(invalid)?;
        let variants=management_queue_count(&row["variantCount"]).ok_or_else(invalid)?;
        if !keys.contains(&key)||n==0||n>records||variants==0||variants>n||
           tasks.checked_add(results).is_none_or(|v|v>n)||
           !row["taskId"].as_str().is_some_and(|v|t3::valid_identifier(v)&&seen.insert(v))||
           (!row["executorId"].is_null()&&!row["executorId"].as_str().is_some_and(t3::valid_identifier))||
           (!query["executorId"].is_null()&&query["executorId"]!=row["executorId"])||
           (r["filter"]!="ALL"&&r["filter"]!=row["status"])||
           !row["title"].as_str().is_some_and(|v|original_text_len(v)<=160)||
           (variants==1&&(!validate_hex(row["taskRevisionId"].as_str())||!validate_hex(row["taskPackageSha256"].as_str())))||
           (variants>1&&(!row["taskRevisionId"].is_null()||!row["taskPackageSha256"].is_null()))||
           key!=(if variants>1||tasks>1{"REVISION_REVIEW"}else if tasks==0{"TASK_MISSING"}
             else if results>0{"RESULT_PRESENT"}else{"TASK_PRESENT"}){
            return Err(invalid());
        }
    }
    let mut person_ids=std::collections::HashSet::new();
    for row in people{
        let n=management_queue_count(&row["observedTasks"]).ok_or_else(invalid)?;
        let results=management_queue_count(&row["resultPresent"]).ok_or_else(invalid)?;
        let review=management_queue_count(&row["needsEvidenceReview"]).ok_or_else(invalid)?;
        if n==0||n>total||results.checked_add(review).is_none_or(|v|v>n)||
           !row["executorId"].as_str().is_some_and(|v|t3::valid_identifier(v)&&person_ids.insert(v)){
            return Err(invalid());
        }
    }
    // Only bounded verified document references cross this native read port.
    // Legacy first-page replies remain readable; explicit page queries require
    // an offset from the matching original One Core projection.
    if let Some(analyses)=r.get("managementAnalyses"){
        let offset=query["analysisOffset"].as_u64().unwrap_or(0);
        let total=management_queue_count(&analyses["total"]).ok_or_else(invalid)?;
        let page=analyses["rows"].as_array().ok_or_else(invalid)?;
        let expected_fields=if analyses.get("offset").is_some(){3}else{2};
        if !analyses.as_object().is_some_and(|m|m.len()==expected_fields)||
           (analyses.get("offset").is_some()&&analyses["offset"]!=offset)||
           (query.get("analysisOffset").is_some()&&analyses["offset"]!=offset)||
           (offset!=0&&offset>=total)||page.len() as u64!=total.saturating_sub(offset).min(12){
            return Err(invalid());
        }
        let mut seen_analyses=std::collections::HashSet::new();
        for row in page{
            let object=row["objectId"].as_str().ok_or_else(invalid)?;
            if !row.as_object().is_some_and(|m|m.len()==9)||
               !object.strip_prefix("company:analysis:").is_some_and(|v|validate_hex(Some(v)))||
               !seen_analyses.insert(object)||
               !["eventId","personId","agentTaskId","resultId"].iter().all(|k|row[*k].as_str().is_some_and(t3::valid_identifier))||
               !validate_hex(row["contentSha256"].as_str())||
               !management_queue_count(&row["sourceCount"]).is_some_and(|v|v<=8)||
               !row["title"].as_str().is_some_and(|v|!v.trim().is_empty()&&original_text_len(v)<=240)||
               !row["titleTruncated"].is_boolean(){
                return Err(invalid());
            }
        }
    }else if query.get("analysisOffset").is_some(){return Err(invalid());}
    if query["taskId"].is_null(){
        if !r["selected"].is_null(){return Err(invalid());}
    }else{
        let s=&r["selected"];
        let n=management_queue_count(&s["totalRecords"]).ok_or_else(invalid)?;
        let offset=query["recordOffset"].as_u64().unwrap_or(0);
        let details=s["records"].as_array().ok_or_else(invalid)?;
        if s["taskId"]!=query["taskId"]||s["recordOffset"]!=offset||n==0||n>records||
           offset>=n||details.len() as u64!=n.saturating_sub(offset).min(12){return Err(invalid());}
        let mut ids=std::collections::HashSet::new();
        for d in details{
            if !["objectId","eventId","executorId","artifactId"].iter().all(|k|d[*k].as_str().is_some_and(t3::valid_identifier))||
               !d["objectId"].as_str().is_some_and(|v|ids.insert(v))||
               !["taskRevisionId","taskPackageSha256","sha256"].iter().all(|k|validate_hex(d[*k].as_str()))||
               !matches!(d["kind"].as_str(),Some("TASK"|"DRAFT"|"DOCUMENT"|"RESULT"|"HISTORY"))||
               !d["excerpt"].as_str().is_some_and(|v|original_text_len(v)<=600)||
               !d["textTruncated"].is_boolean(){return Err(invalid());}
        }
    }
    Ok(r.clone())
}
#[tauri::command]
pub async fn center_management_holder_queue(app:AppHandle,binding:Value,query:Value)->Result<Value,String>{
    if !management_queue_query_valid(&query){return Err("CEN_D3_MANAGEMENT_QUEUE_INPUT_INVALID".into());}
    // Default omitted fields in the original Core projection. Keep all
    // non-null exact filters and the observed digest supplied by the UI.
    let mut query=query;
    if let Some(m)=query.as_object_mut(){m.retain(|_,v|!v.is_null());}
    tauri::async_runtime::spawn_blocking(move||{
        let state=app.state::<Mutex<Session>>();
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        let view=read_management_holder_locked(&app,&mut guard)?;
        let s=&view["snapshot"];
        let expected=json!({"organizationId":s["organizationId"],"workspaceId":s["workspaceId"],
            "actorId":s["actorId"],"contextId":s["contextId"],"contextEpoch":s["contextEpoch"]});
        if binding!=expected||
            (query["readScope"]=="ASSIGNED_TASKS"&&!s["managementTaskScopedQueueAvailable"].is_boolean())||
            (query["readScope"].is_null()&&!s["managementQueueAvailable"].is_boolean()){
            return Err("CEN_D3_MANAGEMENT_QUEUE_CONTEXT_CHANGED".into());
        }
        let owner=guard.owner.as_mut().filter(|o|o.holder_mode).ok_or("CEN_D3_MANAGEMENT_HOLDER_NOT_SELECTED")?;
        let reply=owner.call("action",&json!({"operation":"d3ManagementQueueReadback",
            "organizationId":s["organizationId"],"binding":expected,"input":query}));
        let result=reply.and_then(|r|management_queue_result(&r,&binding,&query));
        if result.is_err(){
            let _=close_original_signed_workspace(&app);
            release_original_owner_in_session(&mut guard);
        }
        result
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}


fn management_task_id(v:&Value)->bool{
    v.as_str().is_some_and(|s|s.starts_with("task:")&&s.len()>5&&s.len()<=105&&
        s[5..].bytes().all(|b|b.is_ascii_alphanumeric()||b==b'-'))
}
fn management_task_input(operation:&str,input:&Value)->bool{
    let fields:&[&str]=match operation{
        "d3ManagementTaskTargets" if input.get("offset").is_some()=>&["offset","expectedRosterDigest"],
        "d3ManagementTaskTargets" if input.get("recipientId").is_some()=>&["recipientId"],
        "d3ManagementTaskTargets"=>&[],
        "d3ManagementTaskInventory"=>&["offset","expectedCatalogDigest"],
        "d3ManagementTaskReadback"=>&["taskId"],
        "d3ManagementTaskIssue"=>&["taskId","task","recipientId","grantId","expectedRegistryDigest","confirmed"],
        "d3ManagementTaskExport"=>&["taskId","recipientId","packageSha256","expectedRegistryDigest","confirmed"],
        _=>return false
    };
    if !input.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k))){return false;}
    if operation=="d3ManagementTaskTargets"{
        if input.get("offset").is_some(){
            return management_queue_count(&input["offset"]).is_some_and(|n|n>0&&n%256==0)&&
              validate_hex(input["expectedRosterDigest"].as_str());
        }
        return input.get("recipientId").is_none()||
          input["recipientId"].as_str().is_some_and(t3::valid_identifier);
    }
    if operation=="d3ManagementTaskInventory"{
        return management_queue_count(&input["offset"]).is_some()&&
          (input["expectedCatalogDigest"].is_null()||validate_hex(input["expectedCatalogDigest"].as_str()));
    }
    if !management_task_id(&input["taskId"]){return false;}
    if operation=="d3ManagementTaskReadback"{return true;}
    if input["confirmed"]!=true||!input["recipientId"].as_str().is_some_and(t3::valid_identifier)||
       !validate_hex(input["expectedRegistryDigest"].as_str()){return false;}
    if operation=="d3ManagementTaskExport"{return validate_hex(input["packageSha256"].as_str());}
    input["grantId"].as_str().is_some_and(t3::valid_identifier)&&
      input["task"].as_str().is_some_and(|v|!v.trim().is_empty()&&original_text_len(v)<=10000)
}
fn management_task_result(reply:&Value,binding:&Value,operation:&str,input:&Value)->Result<Value,String>{
    let invalid=||"CEN_D3_MANAGEMENT_TASK_READBACK_INVALID".to_owned();
    let r=&reply["result"];
    if reply["schema"]!=SCHEMA||reply["operation"]!="D3_ACTION"||
       reply["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||
       reply["organizationId"]!=binding["organizationId"]||reply["productionActivation"]!=false||
       reply["T3_READY"]!=false||reply["activeSeats"]!=0||
       !["organizationId","workspaceId","actorId","contextId","contextEpoch"].iter().all(|k|r[*k]==binding[*k])||
       r["taskDelivered"]!=false{return Err(invalid());}
    if operation=="d3ManagementTaskTargets"{
        let rows=r["rows"].as_array().ok_or_else(invalid)?;
        let total=management_queue_count(&r["total"]).ok_or_else(invalid)?;
        if r.get("issueCapacityAvailable").is_some_and(|value|!value.is_boolean()){return Err(invalid());}
        let requested=input.get("recipientId");
        let offset=input.get("offset").and_then(management_queue_count).unwrap_or(0);
        if offset>0{
            if !validate_hex(r["rosterDigest"].as_str())||r["offset"]!=input["offset"]||
               r.get("requestedRecipientId").is_some(){return Err(invalid());}
            if r["status"]=="SOURCE_CHANGED"{
                if r["schema"]!="IWXA_T3_MANAGEMENT_TASK_TARGETS/1"||r["originalReadback"]!=true||
                   r["taskSigned"]!=false||!validate_hex(r["registryDigest"].as_str())||
                   total!=0||!rows.is_empty()||r["truncated"]!=false||!r.get("nextOffset").is_some_and(Value::is_null){
                    return Err(invalid());
                }
                return Ok(r.clone());
            }
            let end=offset+(rows.len() as u64);
            if r["status"]!="CURRENT_LOCAL_READBACK"||r["rosterDigest"]!=input["expectedRosterDigest"]||
               offset>=total||r.get("nextOffset")!=Some(&(if end<total{json!(end)}else{Value::Null})){
                return Err(invalid());
            }
        }else if r.get("offset").is_some()||r.get("nextOffset").is_some()||r.get("status").is_some(){
            return Err(invalid());
        }
        if let Some(recipient)=requested{
            if r["exactRecipientLookup"]!=true||r.get("requestedRecipientId")!=Some(recipient)||
               total>1||rows.iter().any(|row|&row["recipientId"]!=recipient){
                return Err(invalid());
            }
        }else if r.get("requestedRecipientId").is_some(){return Err(invalid());}
        let mut seen=std::collections::HashSet::new();
        if r["schema"]!="IWXA_T3_MANAGEMENT_TASK_TARGETS/1"||r["originalReadback"]!=true||
           r["taskSigned"]!=false||!validate_hex(r["registryDigest"].as_str())||
           rows.len() as u64!=total.saturating_sub(offset).min(256)||r["truncated"]!=json!(total>256)||
           !rows.iter().all(|row|{
               row.as_object().is_some_and(|m|m.len()==5)&&
               ["recipientId","enrollmentId","grantId","assignmentGrantId"].iter().all(|k|row[*k].as_str().is_some_and(t3::valid_identifier))&&
               row["recipientId"]!=binding["actorId"]&&
               row["recipientId"].as_str().is_some_and(|v|seen.insert(v))&&
               row["expiresAt"].as_str().is_some_and(|v|v.len()==24&&v.ends_with('Z'))
           }){return Err(invalid());}
        return Ok(r.clone());
    }
    if operation=="d3ManagementTaskInventory"{
        let fields=["schema","catalogDigest","offset","total","originalReadback","taskDelivered",
            "executionStateVerified","status","rows","nextOffset","organizationId","workspaceId","actorId","contextId","contextEpoch"];
        let rows=r["rows"].as_array().ok_or_else(invalid)?;
        let total=management_queue_count(&r["total"]).ok_or_else(invalid)?;
        let offset=management_queue_count(&r["offset"]).ok_or_else(invalid)?;
        if r["schema"]!="IWXA_T3_MANAGEMENT_TASK_INVENTORY/1"||r["originalReadback"]!=true||
           r["executionStateVerified"]!=false||r["offset"]!=input["offset"]||
           !validate_hex(r["catalogDigest"].as_str())||
           !r.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k))){
            return Err(invalid());
        }
        if r["status"]=="SOURCE_CHANGED"{
            if !rows.is_empty()||!r["nextOffset"].is_null(){return Err(invalid());}
            return Ok(r.clone());
        }
        let mut seen=std::collections::HashSet::new();
        if r["status"]!="CURRENT_LOCAL_READBACK"||(offset!=0&&offset>=total)||
           (!input["expectedCatalogDigest"].is_null()&&r["catalogDigest"]!=input["expectedCatalogDigest"])||
           rows.len() as u64!=total.saturating_sub(offset).min(16)||
           r["nextOffset"]!=if offset+(rows.len() as u64)<total{json!(offset+rows.len() as u64)}else{Value::Null}||
           !rows.iter().all(|row|{
             management_task_id(&row["taskId"])&&row["taskId"].as_str().is_some_and(|v|seen.insert(v))&&
             (if row["status"]=="HOLD"{row.as_object().is_some_and(|m|m.len()==2)}else{
               row["status"]=="SIGNED_TASK_PERSISTED_NOT_DELIVERED"&&row.as_object().is_some_and(|m|m.len()==6)&&
               row["recipientId"].as_str().is_some_and(t3::valid_identifier)&&row["recipientId"]!=binding["actorId"]&&
               row["title"].as_str().is_some_and(|s|!s.trim().is_empty()&&original_text_len(s)<=160)&&
               ["taskRevisionId","packageSha256"].iter().all(|k|validate_hex(row[*k].as_str()))
             })
           }){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if r["taskId"]!=input["taskId"]{return Err(invalid());}
    if r["status"]=="TASK_CAPACITY_HOLD"{
        if operation!="d3ManagementTaskIssue"||r["found"]!=false||r["originalReadback"]!=true||
           r["taskSigned"]!=false||r["issueCapacityAvailable"]!=false||
           !r.as_object().is_some_and(|m|m.len()==12){return Err(invalid());}
        return Ok(r.clone());
    }
    if r["found"]==false{
        if operation!="d3ManagementTaskReadback"||
           !matches!(r["status"].as_str(),Some("ORIGINAL_SIGNED_CARRIER_WITHOUT_INVENTORY_HOLD"|"NOT_IN_ORIGINAL_TASK_INVENTORY"))||
           r.get("packageSha256").is_some(){return Err(invalid());}
        return Ok(r.clone());
    }
    if r["found"]!=true||r["originalReadback"]!=true||
       !["recipientId","grantId","assignmentGrantId"].iter().all(|k|r[*k].as_str().is_some_and(t3::valid_identifier))||
       r["recipientId"]==binding["actorId"]||!validate_hex(r["taskRevisionId"].as_str())||
       !validate_hex(r["packageSha256"].as_str())||
       !r["statusSequence"].as_u64().is_some_and(|n|n>0)||
       (operation=="d3ManagementTaskIssue"&&(r["recipientId"]!=input["recipientId"]||r["grantId"]!=input["grantId"]))||
       (operation=="d3ManagementTaskExport"&&(r["recipientId"]!=input["recipientId"]||
         r["packageSha256"]!=input["packageSha256"]||r["status"]!="SIGNED_TASK_EXPORTED_NOT_DELIVERED"||
         !r["bytes"].as_u64().is_some_and(|n|n>0&&n<=MAX_IWXA)))||
       (operation!="d3ManagementTaskExport"&&r["status"]!="SIGNED_TASK_PERSISTED_NOT_DELIVERED")||
       (operation=="d3ManagementTaskReadback"&&!r["taskText"].is_null()&&
           !r["taskText"].as_str().is_some_and(|v|!v.trim().is_empty()&&original_text_len(v)<=10000)){
        return Err(invalid());
    }
    Ok(r.clone())
}
#[tauri::command]
pub async fn center_management_holder_task(app:AppHandle,binding:Value,operation:String,input:Value)->Result<Value,String>{
    if !management_task_input(&operation,&input){return Err("CEN_D3_MANAGEMENT_TASK_INTENT_INVALID".into());}
    tauri::async_runtime::spawn_blocking(move||{
        let state=app.state::<Mutex<Session>>();
        let matches=|view:&Value|{
            let s=&view["snapshot"];
            binding==json!({"organizationId":s["organizationId"],"workspaceId":s["workspaceId"],
                "actorId":s["actorId"],"contextId":s["contextId"],"contextEpoch":s["contextEpoch"]})&&
              s["managementTaskAvailable"]==true&&
              (operation!="d3ManagementTaskInventory"||s["managementTaskInventoryAvailable"]==true)
        };
        {
            let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
            if !matches(&read_management_holder_locked(&app,&mut guard)?){
                return Err("CEN_D3_MANAGEMENT_TASK_CONTEXT_CHANGED".into());
            }
        }
        let path=if operation=="d3ManagementTaskIssue"{
            let answer=rfd::MessageDialog::new().set_title("IWXA: новое поручение")
                .set_description(&format!("Подписать поручение сотруднику {} под вашей корпоративной идентичностью?\n\n{}",
                  input["recipientId"].as_str().unwrap_or(""),input["task"].as_str().unwrap_or("")))
                .set_buttons(rfd::MessageButtons::YesNo).set_level(rfd::MessageLevel::Info).show();
            if answer!=rfd::MessageDialogResult::Yes{return Ok(json!({"status":"CANCELLED"}));}
            None
        }else if operation=="d3ManagementTaskExport"{
            let Some(path)=rfd::FileDialog::new().set_title("Сохранить подписанное поручение IWXA")
                .set_file_name("iwxa-task.iwxa").add_filter("IWXA",&["iwxa"]).save_file()
                else{return Ok(json!({"status":"CANCELLED"}));};
            Some(path)
        }else{None};
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        let view=read_management_holder_locked(&app,&mut guard)?;
        if !matches(&view){return Err("CEN_D3_MANAGEMENT_TASK_CONTEXT_CHANGED".into());}
        let owner=guard.owner.as_mut().filter(|o|o.holder_mode).ok_or("CEN_D3_MANAGEMENT_HOLDER_NOT_SELECTED")?;
        let reply=owner.call("action",&json!({"operation":operation,"organizationId":binding["organizationId"],
            "binding":binding,"input":input,"archivePath":path.as_ref().map(|p|p.to_string_lossy().to_string())}));
        let result=reply.and_then(|r|management_task_result(&r,&binding,&operation,&input));
        if result.is_err(){
            let _=close_original_signed_workspace(&app);
            release_original_owner_in_session(&mut guard);
        }
        result
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}


fn management_result_input(operation:&str,input:&Value)->bool{
    let fields:&[&str]=match operation{
        "d3ManagementResultInbox"=>&["offset"],
        "d3ManagementResultReceive"|"d3ManagementResultWorkspaceReadback"=>&[],
        "d3ManagementResultWorkspaceInitialize"=>&["confirmed"],
        "d3ManagementResultWorkspaceReceive"=>&["taskId","taskRevisionId","taskPackageSha256","executorId","objectId","artifactSha256"],
        "d3ManagementResultReadback"=>&["packageSha256","offset"],
        "d3ManagementResultDecisionExport"=>&["packageSha256","acceptanceId","resultRevisionId","decisionState","confirmed"],
        "d3ManagementResultApplicationReadback"|"d3ManagementResultRecover"=>&["packageSha256","acceptanceId","resultRevisionId"],
        "d3ManagementResultApply"=>&["packageSha256","acceptanceId","resultRevisionId","grantId","effectKey",
            "payloadDigest","sourceLedgerDigest","sourceLedgerSequence","confirmed"],
        "d3ManagementResultDecide" if input["decision"]=="REJECT"=>
            &["packageSha256","previewDigest","operationId","decision","confirmed","reason"],
        "d3ManagementResultDecide"=>&["packageSha256","previewDigest","operationId","decision","confirmed"],
        _=>return false
    };
    if !input.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k))){return false;}
    if matches!(operation,"d3ManagementResultReceive"|"d3ManagementResultWorkspaceReadback"){return true;}
    if operation=="d3ManagementResultWorkspaceInitialize"{return input["confirmed"]==true;}
    if operation=="d3ManagementResultWorkspaceReceive"{
        return management_task_id(&input["taskId"])&&input["executorId"].as_str().is_some_and(t3::valid_identifier)&&
          ["taskRevisionId","taskPackageSha256","artifactSha256"].iter().all(|k|validate_hex(input[*k].as_str()))&&
          validate_hex(input["objectId"].as_str().and_then(|v|v.strip_prefix("company:work:")));
    }
    if operation=="d3ManagementResultDecisionExport"{
        return input["confirmed"]==true&&matches!(input["decisionState"].as_str(),Some("ACCEPTED"|"REJECTED"))&&
          ["packageSha256","acceptanceId","resultRevisionId"].iter().all(|k|validate_hex(input[*k].as_str()));
    }
    if matches!(operation,"d3ManagementResultApplicationReadback"|"d3ManagementResultRecover"|"d3ManagementResultApply"){
        return ["packageSha256","acceptanceId","resultRevisionId"].iter().all(|k|validate_hex(input[*k].as_str()))&&
          (operation!="d3ManagementResultApply"||
            (input["confirmed"]==true&&input["grantId"].as_str().is_some_and(t3::valid_identifier)&&
             ["effectKey","payloadDigest","sourceLedgerDigest"].iter().all(|k|validate_hex(input[*k].as_str()))&&
             input["sourceLedgerSequence"].as_u64().is_some_and(|v|v>0&&v<=9_007_199_254_740_991)));
    }
    if operation!="d3ManagementResultInbox"&&!validate_hex(input["packageSha256"].as_str()){return false;}
    if operation!="d3ManagementResultDecide"{return management_queue_count(&input["offset"]).is_some();}
    input["confirmed"]==true&&validate_hex(input["previewDigest"].as_str())&&
      input["operationId"].as_str().is_some_and(t3::valid_identifier)&&
      (input["decision"]=="ACCEPT"||
        (input["decision"]=="REJECT"&&input["reason"].as_str().is_some_and(|v|
          !v.trim().is_empty()&&original_text_len(v)<=1000)))
}
fn management_result_readback(reply:&Value,binding:&Value,operation:&str,input:&Value)->Result<Value,String>{
    let invalid=||"CEN_D3_MANAGEMENT_RESULT_READBACK_INVALID".to_owned();
    let r=&reply["result"];
    if reply["schema"]!=SCHEMA||reply["operation"]!="D3_ACTION"||
       reply["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||
       reply["organizationId"]!=binding["organizationId"]||reply["productionActivation"]!=false||
       reply["T3_READY"]!=false||reply["activeSeats"]!=0||
       !["organizationId","workspaceId","actorId","contextId","contextEpoch"].iter().all(|k|r[*k]==binding[*k])||
       (!matches!(operation,"d3ManagementResultApply"|"d3ManagementResultRecover")&&
          r["externalContextCoreApplied"]!=false)||
       r["companyWideDecisionVerified"]!=false{return Err(invalid());}
    if matches!(operation,"d3ManagementResultWorkspaceReadback"|"d3ManagementResultWorkspaceInitialize"){
        let write=operation=="d3ManagementResultWorkspaceInitialize";
        let status=r["status"].as_str().unwrap_or("");
        let unknown=status=="OUTCOME_UNKNOWN";
        let storage=r["receiptWorkspaceId"].as_str().and_then(|v|v.strip_prefix("workspace:registry:"));
        let fields=["schema","status","workspaceId","receiptWorkspaceId","originalKernelReadback",
            "createDispatched","automaticRetryAllowed","registryInitialized","resultApplied",
            "companyWideDecisionVerified","externalContextCoreApplied",
            "organizationId","actorId","contextId","contextEpoch"];
        if r["schema"]!="IWXA_T3_MANAGEMENT_PROVISION_READBACK/1"||
           !validate_hex(storage)||r["receiptWorkspaceId"]==binding["workspaceId"]||
           r["registryInitialized"]!=false||r["resultApplied"]!=false||r["automaticRetryAllowed"]!=false||
           r["originalKernelReadback"]!=json!(!unknown)||!r["createDispatched"].is_boolean()||
           (!write&&(r["createDispatched"]!=false||!matches!(status,"READY"|"NOT_CREATED")))||
           (write&&(!matches!(status,"READY"|"OUTCOME_UNKNOWN")||
             (unknown&&r["createDispatched"]!=true)))||
           !r.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k))){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if r["schema"]=="IWXA_T3_MANAGEMENT_RESULT_HOLD/1"{
        let fields=["schema","status","originalReadback","companyWideDecisionVerified","externalContextCoreApplied",
            "organizationId","workspaceId","actorId","contextId","contextEpoch"];
        if !matches!(operation,"d3ManagementResultReceive"|"d3ManagementResultReadback"|"d3ManagementResultWorkspaceReceive")||
           r["status"]!="SOURCE_HOLD"||r["originalReadback"]!=false||
           !r.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k))){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if matches!(operation,"d3ManagementResultApplicationReadback"|"d3ManagementResultApply"|"d3ManagementResultRecover"){
        let applying=operation=="d3ManagementResultApply";
        let recovering=operation=="d3ManagementResultRecover";
        let status=r["status"].as_str().unwrap_or("");
        let confirmed=status=="KERNEL_CONFIRMED";
        if r["schema"]!="IWXA_T3_MANAGEMENT_APPLICATION_READBACK/1"||
           !["packageSha256","acceptanceId","resultRevisionId"].iter().all(|k|r[*k]==input[*k])||
           r["applicationAuthorized"]!=false||r["applicationAttempted"]!=json!(applying&&confirmed)||
           r["targetKernelReadback"]!=json!(confirmed)||r["externalContextCoreApplied"]!=json!(confirmed)||
           r["originalReadback"]!=json!(status=="SOURCE_READY"||confirmed){
            return Err(invalid());
        }
        let common=["schema","packageSha256","acceptanceId","resultRevisionId","applicationAuthorized",
            "applicationAttempted","externalContextCoreApplied","companyWideDecisionVerified","targetKernelReadback",
            "status","originalReadback","organizationId","workspaceId","actorId","contextId","contextEpoch"];
        let ready=["taskId","taskRevisionId","executorId","grantId","sourceLedgerDigest",
            "sourceLedgerSequence","effectKey","payloadDigest","accessValidUntil"];
        let hold=matches!(status,"ACCESS_REQUIRED"|"SOURCE_HOLD"|"TARGET_AUTHORITY_HOLD");
        if hold{
            if !r.as_object().is_some_and(|m|m.len()==common.len()&&common.iter().all(|k|m.contains_key(*k))){
                return Err(invalid());
            }
            return Ok(r.clone());
        }
        if !match status {
            "SOURCE_READY"=>!applying&&!recovering,
            "SOURCE_CHANGED"=>applying,
            "WORKSPACE_REQUIRED"|"RECOVERY_REQUIRED"|"KERNEL_CONFIRMED"=>applying||recovering,
            "OUTCOME_UNKNOWN"=>recovering,
            _=>false
        }{return Err(invalid());}
        let extra:&[&str]=match status{
            "KERNEL_CONFIRMED"=>&["receiptWorkspaceId","objectId","eventId","automaticRetryAllowed"],
            "RECOVERY_REQUIRED"|"OUTCOME_UNKNOWN"=>&["automaticRetryAllowed"],
            _=>&[]
        };
        if !management_task_id(&r["taskId"])||
           !["taskRevisionId","sourceLedgerDigest","effectKey","payloadDigest"].iter().all(|k|validate_hex(r[*k].as_str()))||
           !["executorId","grantId"].iter().all(|k|r[*k].as_str().is_some_and(t3::valid_identifier))||
           r["executorId"]==binding["actorId"]||
           !r["sourceLedgerSequence"].as_u64().is_some_and(|v|v>0&&v<=9_007_199_254_740_991)||
           !r["accessValidUntil"].as_str().is_some_and(|v|v.len()==24&&v.ends_with('Z'))||
           !r.as_object().is_some_and(|m|m.len()==common.len()+ready.len()+extra.len()&&
               common.iter().chain(ready.iter()).chain(extra.iter()).all(|k|m.contains_key(*k)))||
           (extra.contains(&"automaticRetryAllowed")&&r["automaticRetryAllowed"]!=false)||
           (applying&&status!="SOURCE_CHANGED"&&
              !["grantId","effectKey","payloadDigest","sourceLedgerDigest","sourceLedgerSequence"]
                 .iter().all(|k|r[*k]==input[*k])){
            return Err(invalid());
        }
        if confirmed{
            let receipt=r["receiptWorkspaceId"].as_str().and_then(|v|v.strip_prefix("workspace:registry:"));
            if !validate_hex(receipt)||r["receiptWorkspaceId"]==binding["workspaceId"]||
               r["objectId"]!=json!(format!("result:applied:{}",r["effectKey"].as_str().unwrap_or("")))||
               !r["eventId"].as_str().is_some_and(t3::valid_identifier){
                return Err(invalid());
            }
        }
        return Ok(r.clone());
    }
    if r["originalReadback"]!=true{return Err(invalid());}
    if operation=="d3ManagementResultDecisionExport"{
        let fields=["schema","taskId","taskRevisionId","resultRevisionId","executorId","managerPersonId",
          "organizationId","workspaceId","transferId","packageSha256","reviewGrantId","externalContextCoreApplied",
          "companyWideDecisionVerified","acceptanceId","decisionState","ackId","acknowledgmentDigest",
          "acknowledgmentPackageSha256","signatureVerified","decisionDelivered","originalReadback",
          "status","bytes","actorId","contextId","contextEpoch"];
        if r["schema"]!="IWXA_T3_MANAGEMENT_DECISION_EXPORT/1"||
           r["status"]!="SIGNED_DECISION_EXPORTED_NOT_DELIVERED"||
           r["decisionDelivered"]!=false||r["signatureVerified"]!=true||
           r["managerPersonId"]!=binding["actorId"]||r["executorId"]==binding["actorId"]||
           !management_task_id(&r["taskId"])||
           !["executorId","reviewGrantId","transferId","ackId"].iter().all(|k|r[*k].as_str().is_some_and(t3::valid_identifier))||
           !["taskRevisionId","acknowledgmentDigest","acknowledgmentPackageSha256"].iter().all(|k|validate_hex(r[*k].as_str()))||
           !["packageSha256","acceptanceId","resultRevisionId","decisionState"].iter().all(|k|r[*k]==input[*k])||
           !r["bytes"].as_u64().is_some_and(|n|n>0&&n<=MAX_IWXA)||
           !r.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k))){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if operation=="d3ManagementResultInbox"{
        let rows=r["rows"].as_array().ok_or_else(invalid)?;
        let total=management_queue_count(&r["total"]).ok_or_else(invalid)?;
        let offset=management_queue_count(&r["offset"]).ok_or_else(invalid)?;
        let mut seen=std::collections::HashSet::new();
        if r["schema"]!="IWXA_T3_MANAGEMENT_RESULT_INBOX/1"||r["offset"]!=input["offset"]||
           (offset!=0&&offset>=total)||rows.len() as u64!=total.saturating_sub(offset).min(16)||
           !rows.iter().all(|row|{
               validate_hex(row["packageSha256"].as_str())&&row["packageSha256"].as_str().is_some_and(|v|seen.insert(v))&&
               (if row["decisionState"]=="HOLD"{
                  row.as_object().is_some_and(|m|m.len()==2)
               }else{
                  row.as_object().is_some_and(|m|m.len()==4&&!m.contains_key("taskTitle")||
                      m.len()==5&&m.get("taskTitle").and_then(Value::as_str)
                          .is_some_and(|title|!title.trim().is_empty()&&original_text_len(title)<=160))&&
                  management_task_id(&row["taskId"])&&row["executorId"].as_str().is_some_and(t3::valid_identifier)&&
                  matches!(row["decisionState"].as_str(),Some("PENDING"|"ACCEPTED"|"REJECTED"))
               })
           }){return Err(invalid());}
        return Ok(r.clone());
    }
    let offset=management_queue_count(&r["offset"]).ok_or_else(invalid)?;
    let total=management_queue_count(&r["totalTextLength"]).ok_or_else(invalid)?;
    let len=r["text"].as_str().map(original_text_len).ok_or_else(invalid)? as u64;
    let end=offset.checked_add(len).ok_or_else(invalid)?;
    let decided=matches!(r["decisionState"].as_str(),Some("ACCEPTED"|"REJECTED"));
    if r["schema"]!="IWXA_T3_MANAGEMENT_RESULT_REVIEW/1"||
       r["signatureVerified"]!=true||r["organizationRecipient"]!=true||
       !["packageSha256","taskRevisionId","resultRevisionId","previewDigest"].iter().all(|k|validate_hex(r[*k].as_str()))||
       !management_task_id(&r["taskId"])||!r["executorId"].as_str().is_some_and(t3::valid_identifier)||
       r["executorId"]==binding["actorId"]||!r["taskTitle"].as_str().is_some_and(|v|original_text_len(v)<=160)||
       !r["classification"].as_str().is_some_and(|v|!v.is_empty()&&v.len()<=80&&v.bytes().all(|c|c.is_ascii_uppercase()||c==b'_'))||
       !matches!(r["decisionState"].as_str(),Some("PENDING"|"ACCEPTED"|"REJECTED"))||
       !["canAccept","canReject","allTextRead"].iter().all(|k|r[*k].is_boolean())||
       total>2_000_000||len>8000||end>total||(offset!=0&&offset>=total)||(end<total&&len==0)||
       (if end<total{r["nextOffset"]!=json!(end)}else{!r["nextOffset"].is_null()})||
       (decided&&(!validate_hex(r["acceptanceId"].as_str())||
          !r["operationId"].as_str().is_some_and(t3::valid_identifier)||r["canAccept"]!=false||r["canReject"]!=false))||
       (!decided&&(!r["acceptanceId"].is_null()||!r["operationId"].is_null()))||
       r.get("rejectionReason").is_some_and(|reason|r["decisionState"]!="REJECTED"||
          !reason.as_str().is_some_and(|v|!v.trim().is_empty()&&original_text_len(v)<=1000)||
          (operation=="d3ManagementResultDecide"&&reason!=&input["reason"]))||
       (!matches!(operation,"d3ManagementResultReceive"|"d3ManagementResultWorkspaceReceive")&&r["packageSha256"]!=input["packageSha256"])||
       (operation=="d3ManagementResultWorkspaceReceive"&&
         !["taskId","taskRevisionId","executorId"].iter().all(|k|r[*k]==input[*k]))||
       (operation=="d3ManagementResultReadback"&&r["offset"]!=input["offset"])||
       (operation!="d3ManagementResultReadback"&&offset!=0)||
       (operation=="d3ManagementResultDecide"&&
          (r["operationId"]!=input["operationId"]||r["decisionState"]!=if input["decision"]=="ACCEPT"{"ACCEPTED"}else{"REJECTED"})){
        return Err(invalid());
    }
    Ok(r.clone())
}
#[tauri::command]
pub async fn center_management_holder_result(app:AppHandle,binding:Value,operation:String,input:Value)->Result<Value,String>{
    if !management_result_input(&operation,&input){return Err("CEN_D3_MANAGEMENT_RESULT_INTENT_INVALID".into());}
    tauri::async_runtime::spawn_blocking(move||{
        let state=app.state::<Mutex<Session>>();
        let matches=|view:&Value|{
            let s=&view["snapshot"];
            binding==json!({"organizationId":s["organizationId"],"workspaceId":s["workspaceId"],
                "actorId":s["actorId"],"contextId":s["contextId"],"contextEpoch":s["contextEpoch"]})&&
              (if matches!(operation.as_str(),"d3ManagementResultWorkspaceReadback"|"d3ManagementResultWorkspaceInitialize"){
                  s["managementProvisionAvailable"]==true
               }else{s["managementResultAvailable"]==true&&
                  (operation!="d3ManagementResultWorkspaceReceive"||s["managementWorkspaceResultAvailable"]==true)&&
                  (operation!="d3ManagementResultDecisionExport"||s["managementDecisionExportAvailable"]==true)&&
                  (!matches!(operation.as_str(),"d3ManagementResultApply"|"d3ManagementResultRecover")||
                    s["managementApplicationAvailable"]==true)})
        };
        {
            let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
            if !matches(&read_management_holder_locked(&app,&mut guard)?){
                return Err("CEN_D3_MANAGEMENT_RESULT_CONTEXT_CHANGED".into());
            }
        }
        let path=if operation=="d3ManagementResultReceive"{
            let Some(path)=rfd::FileDialog::new().set_title("Получить результат сотрудника IWXA")
                .add_filter("IWXA",&["iwxa"]).pick_file()
                else{return Ok(json!({"status":"CANCELLED"}));};
            let meta=fs::symlink_metadata(&path).map_err(|_|"CEN_D3_IWXA_SOURCE_INVALID")?;
            if !meta.is_file()||meta.file_type().is_symlink()||meta.len()==0||meta.len()>MAX_IWXA{
                return Err("CEN_D3_IWXA_SOURCE_INVALID".into());
            }
            Some(path)
        }else if operation=="d3ManagementResultDecisionExport"{
            // Explicit local save of a signed attestation, not a second
            // acceptance or an application of the Result.
            let Some(path)=rfd::FileDialog::new().set_title("Сохранить решение для сотрудника")
                .set_file_name("iwxa-result-decision.iwxa").add_filter("IWXA",&["iwxa"]).save_file()
                else{return Ok(json!({"status":"CANCELLED"}));};
            Some(path)
        }else if operation=="d3ManagementResultWorkspaceInitialize"{
            let answer=rfd::MessageDialog::new().set_title("IWXA: подготовка служебной области")
                .set_description("Подготовить служебную рабочую область этого корпоративного подключения? Будет создана только область для исходных записей применения. Поручения, результаты, рабочие документы и реестр полномочий не будут изменены.")
                .set_buttons(rfd::MessageButtons::YesNo).set_level(rfd::MessageLevel::Info).show();
            if answer!=rfd::MessageDialogResult::Yes{return Ok(json!({"status":"CANCELLED"}));}
            None
        }else if operation=="d3ManagementResultApply"{
            let answer=rfd::MessageDialog::new().set_title("IWXA: применение результата")
                .set_description("Применить ранее принятый результат под вашей корпоративной идентичностью? Будет сохранена исходная служебная запись применения. План Atlas, рабочие документы и данные других участников не изменяются автоматически.")
                .set_buttons(rfd::MessageButtons::YesNo).set_level(rfd::MessageLevel::Info).show();
            if answer!=rfd::MessageDialogResult::Yes{return Ok(json!({"status":"CANCELLED"}));}
            None
        }else if operation=="d3ManagementResultDecide"{
            let description=if input["decision"]=="ACCEPT"{
                "Принять прочитанный результат под вашей корпоративной идентичностью? Решение будет зафиксировано исходным Reconciliation. Рабочая область и план не изменятся.".to_owned()
            }else{format!("Отклонить результат под вашей корпоративной идентичностью?\n\nПричина: {}",input["reason"].as_str().unwrap_or(""))};
            let answer=rfd::MessageDialog::new().set_title("IWXA: решение по результату")
                .set_description(&description).set_buttons(rfd::MessageButtons::YesNo)
                .set_level(rfd::MessageLevel::Info).show();
            if answer!=rfd::MessageDialogResult::Yes{return Ok(json!({"status":"CANCELLED"}));}
            None
        }else{None};
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        let view=read_management_holder_locked(&app,&mut guard)?;
        if !matches(&view){return Err("CEN_D3_MANAGEMENT_RESULT_CONTEXT_CHANGED".into());}
        let owner=guard.owner.as_mut().filter(|o|o.holder_mode).ok_or("CEN_D3_MANAGEMENT_HOLDER_NOT_SELECTED")?;
        let reply=owner.call("action",&json!({"operation":operation,"organizationId":binding["organizationId"],
            "binding":binding,"input":input,"archivePath":path.as_ref().map(|p|p.to_string_lossy().to_string())}));
        let result=reply.and_then(|r|management_result_readback(&r,&binding,&operation,&input));
        if result.is_err(){
            let _=close_original_signed_workspace(&app);
            release_original_owner_in_session(&mut guard);
        }
        result
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}


const MANAGEMENT_DOCUMENT_SCOPE:[&str;4]=["taskId","taskRevisionId","taskPackageSha256","executorId"];
fn management_document_input(operation:&str,input:&Value)->bool{
    let extra:&[&str]=match operation{
        "d3ManagementDocumentReceive"=>&[],
        "d3ManagementDocumentReadback"=>&["packageSha256","offset"],
        "d3ManagementDocumentCatalog"=>&["offset","expectedCatalogDigest"],
        _=>return false
    };
    input.as_object().is_some_and(|m|m.len()==MANAGEMENT_DOCUMENT_SCOPE.len()+extra.len()&&
        MANAGEMENT_DOCUMENT_SCOPE.iter().chain(extra.iter()).all(|k|m.contains_key(*k)))&&
    management_task_id(&input["taskId"])&&input["executorId"].as_str().is_some_and(t3::valid_identifier)&&
    ["taskRevisionId","taskPackageSha256"].iter().all(|k|validate_hex(input[*k].as_str()))&&
    (operation=="d3ManagementDocumentReceive"||management_queue_count(&input["offset"]).is_some())&&
    (operation!="d3ManagementDocumentReadback"||validate_hex(input["packageSha256"].as_str()))&&
    (operation!="d3ManagementDocumentCatalog"||input["expectedCatalogDigest"].is_null()||
        validate_hex(input["expectedCatalogDigest"].as_str()))
}
fn management_document_summary(r:&Value)->bool{
    ["packageSha256","documentRevisionId","artifactSha256"].iter().all(|k|validate_hex(r[*k].as_str()))&&
    r["transferId"].as_str().is_some_and(t3::valid_identifier)&&
    r["artifactId"].as_str().is_some_and(|s|s.starts_with("document:TXR-")&&s.len()<=160&&
        s.rsplit_once(':').is_some_and(|(prefix,hash)|prefix.len()>13&&Some(hash)==r["artifactSha256"].as_str()))&&
    matches!(r["mimeType"].as_str(),Some("text/plain"|"text/markdown"|"application/json"))&&
    r["totalTextLength"].as_u64().is_some_and(|n|n>0&&n<=1024*1024)&&
    r["title"].as_str().is_some_and(|s|original_text_len(s)<=160)&&
    r["signatureVerified"]==true&&r["originalSenderProvenance"]==true&&r["quarantined"]==true&&
    r["accepted"]==false&&r["applied"]==false&&r["acknowledged"]==false
}
fn management_document_readback(reply:&Value,binding:&Value,operation:&str,input:&Value)->Result<Value,String>{
    let invalid=||"CEN_D3_MANAGEMENT_DOCUMENT_READBACK_INVALID".to_owned();
    let r=&reply["result"];
    if reply["schema"]!=SCHEMA||reply["operation"]!="D3_ACTION"||
       reply["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||reply["organizationId"]!=binding["organizationId"]||
       reply["productionActivation"]!=false||reply["T3_READY"]!=false||reply["activeSeats"]!=0||
       !["organizationId","workspaceId","actorId","contextId","contextEpoch"].iter().all(|k|r[*k]==binding[*k])||
       !MANAGEMENT_DOCUMENT_SCOPE.iter().all(|k|r[*k]==input[*k])||
       r["executorId"]==binding["actorId"]||r["accepted"]!=false||r["applied"]!=false||r["acknowledged"]!=false{
       return Err(invalid());
    }
    let exact=|fields:&[&str]|r.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k)));
    if r["state"]=="SOURCE_HOLD"{
        if r["schema"]!="IWXA_T3_MANAGEMENT_DOCUMENT_HOLD/1"||r["originalReadback"]!=false||
           !exact(&["schema","state","taskId","taskRevisionId","taskPackageSha256","executorId",
              "originalReadback","accepted","applied","acknowledged","organizationId","workspaceId","actorId","contextId","contextEpoch"]){
            return Err(invalid());
        }
        return Ok(r.clone());
    }
    if r["originalReadback"]!=true{return Err(invalid());}
    if operation=="d3ManagementDocumentCatalog"{
        let rows=r["rows"].as_array().ok_or_else(invalid)?;
        let offset=management_queue_count(&r["offset"]).ok_or_else(invalid)?;
        let scanned=management_queue_count(&r["scanned"]).ok_or_else(invalid)?;
        let held=management_queue_count(&r["held"]).ok_or_else(invalid)?;
        if r["schema"]!="IWXA_T3_MANAGEMENT_DOCUMENT_CATALOG/1"||
           !exact(&["schema","state","taskId","taskRevisionId","taskPackageSha256","executorId",
             "catalogDigest","originalReadback","accepted","applied","acknowledged","offset","scanned","held","rows","nextOffset",
             "organizationId","workspaceId","actorId","contextId","contextEpoch"])||
           !validate_hex(r["catalogDigest"].as_str())||r["offset"]!=input["offset"]||
           scanned>16||held>scanned||rows.len() as u64>scanned-held{
            return Err(invalid());
        }
        if r["state"]=="SOURCE_CHANGED"{
            if input["expectedCatalogDigest"].is_null()||r["catalogDigest"]==input["expectedCatalogDigest"]||
              scanned!=0||held!=0||!rows.is_empty()||!r["nextOffset"].is_null(){return Err(invalid());}
            return Ok(r.clone());
        }
        if r["state"]!="CURRENT_LOCAL_READBACK"||
           (!input["expectedCatalogDigest"].is_null()&&r["catalogDigest"]!=input["expectedCatalogDigest"])||
           (!r["nextOffset"].is_null()&&(scanned!=16||r["nextOffset"]!=json!(offset+scanned))){return Err(invalid());}
        let mut seen=std::collections::HashSet::new();
        if !rows.iter().all(|row|management_document_summary(row)&&
            row.as_object().is_some_and(|m|m.len()==14)&&
            row.get("text").is_none()&&row.get("document").is_none()&&
            row["packageSha256"].as_str().is_some_and(|s|seen.insert(s))){return Err(invalid());}
        return Ok(r.clone());
    }
    let offset=management_queue_count(&r["offset"]).ok_or_else(invalid)?;
    let total=management_queue_count(&r["totalTextLength"]).ok_or_else(invalid)?;
    let text=r["text"].as_str().ok_or_else(invalid)?;
    let n=original_text_len(text) as u64;
    let end=offset.checked_add(n).ok_or_else(invalid)?;
    if r["schema"]!="IWXA_T3_MANAGEMENT_DOCUMENT_PAGE/1"||r["state"]!="SIGNED_DOCUMENT_READABLE"||
       !exact(&["schema","state","taskId","taskRevisionId","taskPackageSha256","executorId",
         "packageSha256","documentRevisionId","artifactId","artifactSha256","transferId","mimeType","totalTextLength","title",
         "signatureVerified","originalSenderProvenance","quarantined","accepted","applied","acknowledged",
         "recipientId","offset","text","nextOffset","originalReadback","organizationId","workspaceId","actorId","contextId","contextEpoch"])||
       !management_document_summary(r)||r["recipientId"]!=binding["actorId"]||
       n==0||n>8000||end>total||
       r["nextOffset"]!=(if end<total{json!(end)}else{Value::Null})||
       (operation=="d3ManagementDocumentReceive"&&offset!=0)||
       (operation=="d3ManagementDocumentReadback"&&(r["packageSha256"]!=input["packageSha256"]||r["offset"]!=input["offset"])){
        return Err(invalid());
    }
    Ok(r.clone())
}
#[tauri::command]
pub async fn center_management_holder_document(app:AppHandle,binding:Value,operation:String,input:Value)->Result<Value,String>{
    if !management_document_input(&operation,&input){return Err("CEN_D3_MANAGEMENT_DOCUMENT_INTENT_INVALID".into());}
    tauri::async_runtime::spawn_blocking(move||{
        let state=app.state::<Mutex<Session>>();
        let matches=|view:&Value|{
            let s=&view["snapshot"];
            binding==json!({"organizationId":s["organizationId"],"workspaceId":s["workspaceId"],
                "actorId":s["actorId"],"contextId":s["contextId"],"contextEpoch":s["contextEpoch"]})&&
              s["managementDocumentAvailable"]==true&&input["executorId"]!=s["actorId"]
        };
        {
            let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
            if !matches(&read_management_holder_locked(&app,&mut guard)?){
                return Err("CEN_D3_MANAGEMENT_DOCUMENT_CONTEXT_CHANGED".into());
            }
        }
        let path=if operation=="d3ManagementDocumentReceive"{
            let Some(path)=rfd::FileDialog::new().set_title("Получить подписанный рабочий документ IWXA")
                .add_filter("IWXA",&["iwxa"]).pick_file()
                else{return Ok(json!({"status":"CANCELLED"}));};
            source_file(&path)?;
            if fs::symlink_metadata(&path).map_err(|_|"CEN_D3_IWXA_SOURCE_INVALID")?.len()>5*1024*1024{
                return Err("CEN_D3_IWXA_SOURCE_INVALID".into());
            }
            Some(path)
        }else{None};
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        let view=read_management_holder_locked(&app,&mut guard)?;
        if !matches(&view){return Err("CEN_D3_MANAGEMENT_DOCUMENT_CONTEXT_CHANGED".into());}
        let owner=guard.owner.as_mut().filter(|o|o.holder_mode).ok_or("CEN_D3_MANAGEMENT_HOLDER_NOT_SELECTED")?;
        let reply=owner.call("action",&json!({"operation":operation,"organizationId":binding["organizationId"],
            "binding":binding,"input":input,"archivePath":path.as_ref().map(|p|p.to_string_lossy().to_string())}));
        let result=reply.and_then(|r|management_document_readback(&r,&binding,&operation,&input));
        if result.is_err(){
            let _=close_original_signed_workspace(&app);
            release_original_owner_in_session(&mut guard);
        }
        result
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}
#[cfg(test)]
mod management_document_boundary_tests{
    use super::*;
    #[test]
    fn management_document_exact_task_scope_and_bounded_readback(){
        let op="d3ManagementDocumentReadback";
        let binding=json!({"organizationId":"org:one","workspaceId":"workspace:one","actorId":"person:manager",
           "contextId":"context:one","contextEpoch":1});
        let input=json!({"taskId":"task:one","taskRevisionId":"a".repeat(64),"taskPackageSha256":"b".repeat(64),
           "executorId":"person:worker","packageSha256":"c".repeat(64),"offset":0});
        assert!(management_document_input(op,&input));
        let mut forged=input.clone();forged["path"]=json!("C:/untrusted.iwxa");
        assert!(!management_document_input(op,&forged));
        let result=json!({"schema":"IWXA_T3_MANAGEMENT_DOCUMENT_PAGE/1","state":"SIGNED_DOCUMENT_READABLE",
          "organizationId":"org:one","workspaceId":"workspace:one","actorId":"person:manager","contextId":"context:one","contextEpoch":1,
          "taskId":"task:one","taskRevisionId":"a".repeat(64),"taskPackageSha256":"b".repeat(64),"executorId":"person:worker",
          "packageSha256":"c".repeat(64),"documentRevisionId":"d".repeat(64),"artifactId":format!("document:TXR-one:{}","e".repeat(64)),
          "artifactSha256":"e".repeat(64),"transferId":"transfer:one","mimeType":"text/plain","totalTextLength":4,"title":"A🚀B",
          "signatureVerified":true,"originalSenderProvenance":true,"quarantined":true,"accepted":false,"applied":false,"acknowledged":false,
          "recipientId":"person:manager","offset":0,"text":"A🚀B","nextOffset":null,"originalReadback":true});
        let reply=json!({"schema":SCHEMA,"operation":"D3_ACTION","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
          "organizationId":"org:one","productionActivation":false,"T3_READY":false,"activeSeats":0,"result":result});
        assert!(management_document_readback(&reply,&binding,op,&input).is_ok());
        for (k,v) in [("accepted",json!(true)),("recipientId",json!("person:other")),("taskRevisionId",json!("f".repeat(64))),
          ("signatureVerified",json!(false)),("nextOffset",json!(4)),("offset",json!(1)),("totalTextLength",json!(3))]{
            let mut bad=reply.clone();bad["result"][k]=v;
            assert!(management_document_readback(&bad,&binding,op,&input).is_err());
        }
        let mut bad=reply.clone();bad["result"]["document"]=json!("extra");
        assert!(management_document_readback(&bad,&binding,op,&input).is_err());
    }
}

#[tauri::command]
pub async fn center_management_holder_close(app:AppHandle)->Result<(),String>{
    tauri::async_runtime::spawn_blocking(move||{
        let state=app.state::<Mutex<Session>>();
        let mut guard=state.lock().map_err(|_|"CEN_D3_ORIGINAL_HOST_SESSION_UNAVAILABLE")?;
        if guard.owner.as_ref().is_some_and(|o|o.holder_mode){
            close_original_signed_workspace(&app)?;
            release_original_owner_in_session(&mut guard);
        }
        Ok(())
    }).await.map_err(|_|"CEN_D3_MANAGEMENT_HOLDER_WORKER_FAILED".to_owned())?
}

fn corporate_age_root(app:&AppHandle,organization_id:&str)->Result<PathBuf,String>{
    Ok(t3::admin_d3_root(app,organization_id)?.join("age"))
}
#[tauri::command]
pub async fn center_corporate_age_status(
    app:AppHandle,organization_id:String
)->Result<Value,String>{
    check_org(&organization_id)?;
    if !t3::admin_d3_availability(&app,&organization_id){
        return Err("CEN_D3_ORIGINAL_OWNER_NOT_BUNDLED".into());
    }
    tauri::async_runtime::spawn_blocking(move||{
        private_owner_state(&app,&organization_id)?;
        age::status(&app,&corporate_age_root(&app,&organization_id)?)
    }).await.map_err(|_|"CEN_D3_NATIVE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_age_create_recipient(
    app:AppHandle,organization_id:String
)->Result<Value,String>{
    check_org(&organization_id)?;
    if !t3::admin_d3_availability(&app,&organization_id){
        return Err("CEN_D3_ORIGINAL_OWNER_NOT_BUNDLED".into());
    }
    let accepted=rfd::MessageDialog::new()
        .set_title("IWXA T3: ключ защищённого приёма")
        .set_description("Создать ключ age1 для этой организации? Закрытый ключ останется в её каталоге и будет защищён Windows DPAPI.")
        .set_buttons(rfd::MessageButtons::YesNo)
        .set_level(rfd::MessageLevel::Info).show();
    if accepted!=rfd::MessageDialogResult::Yes{
        return Err("CEN_D3_AGE_CREATION_CANCELLED".into());
    }
    tauri::async_runtime::spawn_blocking(move||{
        private_owner_state(&app,&organization_id)?;
        age::create_recipient(&app,&corporate_age_root(&app,&organization_id)?)
    }).await.map_err(|_|"CEN_D3_NATIVE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_state(
    app:AppHandle,organization_id:String
)->Result<Value,String>{
    check_org(&organization_id)?;
    // Public Center is fully functional for unsigned preparation/Atlas even
    // without a private signed original corporate owner installed.
    if !t3::admin_d3_availability(&app,&organization_id) {
        // A switch to an unenrolled organization must release the previous
        // original product.lock, not leave a hidden owner in another scope.
        close_original_owner(&app)?;
        return Ok(json!({"status":"NOT_CONNECTED",
            "enrollmentAvailable":t3::binary_present(&app,"admin-d3")}));
    }
    tauri::async_runtime::spawn_blocking(move||
        private_owner_state(&app,&organization_id)
            .map(public_signed_workspace_projection))
        .await.map_err(|_|"CEN_D3_NATIVE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_enroll(
    app:AppHandle,organization_id:String,workspace_id:String,
    organization_name:String
)->Result<Value,String>{
    check_org(&organization_id)?;
    if !valid_enrollment_details(&workspace_id,&organization_name){
        return Err("CEN_D3_EXPLICIT_ORGANIZATION_REQUIRED".into());
    }
    if !t3::binary_present(&app,"admin-d3"){
        return Err("CEN_D3_ORIGINAL_OWNER_NOT_BUNDLED".into());
    }
    // Original signed corporate Access is explicitly created under this
    // Windows account. No draft becomes an issuer without this ceremony.
    let answered=rfd::MessageDialog::new()
        .set_title("IWXA T3: подключить организацию")
        .set_description(&format!(
            "Создать подписанную организацию T3 «{}» для выбранной рабочей области? Полномочия будут закреплены за текущей учётной записью Windows.",
            organization_name.trim()))
        .set_buttons(rfd::MessageButtons::YesNo)
        .set_level(rfd::MessageLevel::Info)
        .show();
    if answered!=rfd::MessageDialogResult::Yes{
        return Err("CEN_D3_ENROLLMENT_CANCELLED".into());
    }
    tauri::async_runtime::spawn_blocking(move||{
        let data=json!({"organizationId":organization_id,
            "organizationName":organization_name.trim(),
            "workspaceId":workspace_id});
        let transient=store_request(&app,&data)?;
        // Enrollment is the existing private CLI ceremony. It cannot run
        // concurrently with the persistent owner of this same product.lock.
        close_original_owner(&app)?;
        let out=t3::run(&app,"admin-d3","d3-enroll",
            &[organization_id.clone(),transient.0.to_string_lossy().into_owned()])?;
        supported_state(&out,&organization_id,"D3_ENROLLED")
    }).await.map_err(|_|"CEN_D3_NATIVE_WORKER_FAILED".to_owned())?
}
#[tauri::command]
pub async fn center_corporate_action(
    app:AppHandle,organization_id:String,operation:String,
    mut input:Value,binding:Value
)->Result<Value,String>{
    check_org(&organization_id)?;
    // A local presentation is an ordinary original .iwxa export followed
    // by the existing Atlas window navigation. The caller cannot select a
    // path or change the expected previously verified publication.
    let local_handoff=if operation=="d3AtlasWorkspaceResultOpen"{
        if !input.as_object().is_some_and(|m|m.len()==5)||
           !atlas_publication_operation(&input["expectedOperationId"])||
           !validate_hex(input["expectedArchiveSha256"].as_str()){
            return Err("CEN_D3_ATLAS_LOCAL_HANDOFF_INVALID".into());
        }
        let map=input.as_object_mut().ok_or("CEN_D3_INPUT_INVALID")?;
        let operation_id=map.remove("expectedOperationId").ok_or("CEN_D3_ATLAS_LOCAL_HANDOFF_INVALID")?;
        let archive_sha256=map.remove("expectedArchiveSha256").ok_or("CEN_D3_ATLAS_LOCAL_HANDOFF_INVALID")?;
        Some((Uuid::new_v4().to_string(),operation_id,archive_sha256))
    }else{None};
    let operation=if local_handoff.is_some(){"d3AtlasWorkspaceResultExport".to_owned()}else{operation};
    check_bound_request(&input,&operation)?;
    if !t3::admin_d3_availability(&app,&organization_id){
        return Err("CEN_D3_ORIGINAL_OWNER_NOT_BUNDLED".into());
    }
    let mut sou_employee = false;
    if operation.starts_with("d3Employee"){
        // Exactly one live private original employee authority is required.
        // Unsupported builds fail before any signed write reaches the owner.
        let state=original_owner_call(&app,&organization_id,"state",Value::Null)?;
        let current=supported_state(&state,&organization_id,"D3_STATE")?;
        sou_employee=organization_id=="iwxa" && current["snapshot"]["workspaceId"]=="iwxa-sou-test";
        if !exact_kernel_apply_capability(&current,&operation)||
           (operation=="d3EmployeeExportInvite"&&input["includeManagementRights"]==true&&
            current["snapshot"]["d3EmployeeManagementRightsAvailable"]!=true){
            return Err("CEN_D3_ORIGINAL_EMPLOYEE_OWNER_NOT_CONNECTED".into());
        }
    }
    if operation=="d2ActivityReadback" &&
       app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none(){
        return Err("CEN_D2_ORIGINAL_SIGNED_WORKSPACE_NOT_RUNNING".into());
    }
    if matches!(operation.as_str(),"d3ApplyAccepted"|"d3RecoverApplied")||
       operation.starts_with("d3Atlas"){
        // The ORIGINAL T2 Kernel lives exclusively in the currently
        // mounted trusted child WebView. A stale native APPLY capability
        // after that view is gone must NOT prompt Human approval or enter
        // an operation that can only end as OUTCOME_UNKNOWN.
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none(){
            close_original_owner(&app)?;
            return Err("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING".into());
        }
        // Application is NOT implicit in ACCEPT. The original owner must
        // actually advertise a signed D1 Kernel port before Center can
        // offer either writing or recovery. Never ask for Human APPLY when
        // the only installed owner is the read-only Reconciliation recipient.
        let verified=private_owner_state(&app,&organization_id)?;
        if !exact_binding(&verified,&organization_id,&binding){
            return Err("CEN_D3_CONTEXT_CHANGED".into());
        }
        if !exact_kernel_apply_capability(&verified,&operation){
            return Err("CEN_D3_ORIGINAL_KERNEL_APPLY_NOT_CONNECTED".into());
        }
    }
    if matches!(operation.as_str(),"d3EmployeeSeatView"|"d3EmployeeSeatPolicyEnable"|"d3EmployeeSeatChange"|"d3EmployeeSeatCommandReadback"){
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none(){
            return Err("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING".into());
        }
        let verified=private_owner_state(&app,&organization_id)?;
        if !exact_binding(&verified,&organization_id,&binding)||
           !exact_kernel_apply_capability(&verified,&operation){
            return Err("CEN_D3_CONTEXT_CHANGED".into());
        }
        if matches!(operation.as_str(),"d3EmployeeSeatPolicyEnable"|"d3EmployeeSeatChange"){
            let description=if operation=="d3EmployeeSeatPolicyEnable"{
                "Подключить продуктовые места в исходной политике организации? Существующие сотрудники, ключи и права доступа к данным и задачам сохраняются.".to_owned()
            }else{
                let kind=input["kind"].as_str().unwrap_or("");
                let who=input["employeePersonId"].as_str().unwrap_or("—");
                let source=input["fromGrantId"].as_str().unwrap_or("—");
                let action=match kind{"ASSIGN"=>"Назначить","RELEASE"=>"Освободить",_=>"Передать"};
                format!("{} корпоративное место Personal Agent? Получатель: {}. Исходное назначение: {}. Изменяется только продуктовый ENTITLEMENT в исходном T3. Доставка и подключение Agent не подтверждаются.",action,who,source)
            };
            let answer=rfd::MessageDialog::new()
                .set_title("IWXA T3: распределение корпоративных мест")
                .set_description(&description)
                .set_buttons(rfd::MessageButtons::YesNo)
                .set_level(rfd::MessageLevel::Warning).show();
            if answer!=rfd::MessageDialogResult::Yes{
                return Err("CEN_D3_CORPORATE_SEAT_HUMAN_CANCELLED".into());
            }
        }
    }
    if operation=="d3EmployeeRegistryInitialize"{
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none() {
            return Err("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING".into());
        }
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: исходный корпоративный реестр")
            .set_description("Инициализировать или перечитать оригинальный подписанный реестр организации в уже открытом T2 Kernel? Если запись началась, при потерянном подтверждении нельзя повторять её: используется только холодное чтение исходного Object/Event.")
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_REGISTRY_HUMAN_CANCELLED".into());
        }
    }
    if operation=="d3EmployeeSouProfile" {
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none() || input["confirmed"]!=true {
            return Err("SOU_PROFILE_SESSION_REQUIRED".into());
        }
        let answer=rfd::MessageDialog::new().set_title("IWXA — профиль СОУ")
            .set_description("Однократно сменить профиль существующей iwxa / iwxa-sou-test с generic на organization после резервирования записи? Разрешение на 10 минут. Без изменения прав сотрудника. Откат согласуется отдельно.")
            .set_buttons(rfd::MessageButtons::YesNo).show();
        if answer!=rfd::MessageDialogResult::Yes{return Err("SOU_PROFILE_CANCELLED".into());}
    }
    if operation=="d3EmployeeSouBinding" {
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none() || input["confirmed"]!=true {
            return Err("SOU_BINDING_SESSION_REQUIRED".into());
        }
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3 — СОУ")
            .set_description(&format!("Подписать привязку {} к iwxa / iwxa-sou-test для проверки издателем Фау2? Только SOU_READ, без выдачи гранта.",who))
            .set_buttons(rfd::MessageButtons::YesNo).show();
        if answer!=rfd::MessageDialogResult::Yes{return Err("SOU_BINDING_CANCELLED".into());}
    }
    if operation=="d3EmployeeCredentialAdmit"{
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let key=input["credentialKeyId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: подтвердить ключ сотрудника")
            .set_description(&format!(
                "Подтвердить публичный PROOF-ключ {} сотрудника {}? Закрытая часть ключа не передаётся. Запись выполняется только через оригинальный Kernel, при потерянном ответе повторять её нельзя.",key,who))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_CREDENTIAL_HUMAN_CANCELLED".into());
        }
    }
    if operation=="d3EmployeeComplete"{
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let key=input["credentialKeyId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: выдать полномочия сотруднику")
            .set_description(if sou_employee {
                format!("Выдать сотруднику {} в iwxa / iwxa-sou-test только DATA workspace.read на 24 часа без импорта, экспорта, записи и продления?",who)
            } else { format!(
                "Выдать сотруднику {} (PROOF {}) отдельные оригинальные ACTION work.prepare и DATA package.export только для подписанной Workspace организации? Экспорт к iwxa.atlas, права руководителя и issuer не выдаются. Оригинальный Kernel сохраняет Object/Event и signed STATUS. После отправки повторная выдача запрещена.",who,key) })
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_GRANTS_HUMAN_CANCELLED".into());
        }
    }
    if operation=="d3EmployeeRecoverOrphanTask"{
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let task=input["taskId"].as_str().unwrap_or("");
        let enrollment=input["enrollmentId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: восстановить исходную подписанную Task")
            .set_description(&format!(
                "Восстановить каталог для существующей подписанной Task {} сотрудника {} (подключение {})? Проверяются оригинальный .iwxa, подпись и действующий Kernel. Новая подпись, новый grant и доставка не выполняются. Если подтверждение потеряется, восстановление не повторяется до холодного readback.",task,who,enrollment))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_TASK_RECOVERY_HUMAN_CANCELLED".into());
        }
    }
    if operation=="d3EmployeeCreateTask"{
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let task=input["taskId"].as_str().unwrap_or("");
        let enrollment=input["enrollmentId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: подписать поручение независимому сотруднику")
            .set_description(&format!(
                "Подписать оригинальное поручение {} для сотрудника {} (подключение {})? Используются отдельные действующие ACTION task.assign и DATA package.export из оригинального Kernel. Поручение сохраняется для передачи, но не считается доставленным. При потерянном ответе не подписывать его повторно.",task,who,enrollment))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning).show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_TASK_HUMAN_CANCELLED".into());
        }
    }
    if operation=="d3EmployeeManagementRightsIssue"{
        let verified=private_owner_state(&app,&organization_id)?;
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none()||
           !exact_binding(&verified,&organization_id,&binding)||
           !exact_kernel_apply_capability(&verified,&operation){
            return Err("CEN_D3_MANAGEMENT_CONTEXT_CHANGED".into());
        }
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let scope=binding["workspaceId"].as_str().unwrap_or("");
        let rights=input["groups"].as_array().ok_or("CEN_D3_MANAGEMENT_GRANT_SET_INTENT_INVALID")?
            .iter().map(|v|match v.as_str().unwrap_or(""){
                "observe"=>"просмотр рабочей области и деятельности",
                "issue"=>"назначение поручений (без права их передачи)",
                "review"=>"приёмка и отклонение результатов",
                "apply"=>"отдельное применение результата",
                _=>"неизвестное право"
            }).collect::<Vec<_>>().join("; ");
        let ttl=input["ttlSeconds"].as_u64().unwrap_or(0);
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: управленческие полномочия")
            .set_description(&format!("Подписать права сотрудника {} в рабочей области {}? {}. Срок: {} мин {} сек. Права администратора и ключи издателя не передаются. Приглашение сохраняется отдельно.",who,scope,rights,ttl/60,ttl%60))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Info).show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Ok(json!({"status":"CANCELLED"}));
        }
    }
    if operation=="d3EmployeeWorkspaceGrantIssue"{
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let enrollment=input["enrollmentId"].as_str().unwrap_or("");
        let description=if input["returnExport"]==true{
            format!("Добавить сотруднику {} (подключение {}) отдельное подписанное право DATA на экспорт полной корпоративной Workspace через T2 Exchange? Уже выданные четыре права сохраняются. Это не приёмка результата и не разрешение передавать личные данные. После отправки сначала перечитайте исходный Kernel.",who,enrollment)
        }else{
            format!("Выдать сотруднику {} (подключение {}) четыре отдельных подписанных полномочия исходного Kernel: чтение Workspace, запись объектов, создание Workspace и импорт полного архива через T2 Exchange? Личная область сотрудника и права руководителя не изменяются. После отправки повторная выдача запрещена до чтения исходного Kernel.",who,enrollment)
        };
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: права сотрудника в Workspace")
            .set_description(&description)
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_WORKSPACE_RIGHTS_HUMAN_CANCELLED".into());
        }
    }
    if operation.starts_with("d3EmployeeDocument"){
        if app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none(){
            return Err("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING".into());
        }
        let verified=private_owner_state(&app,&organization_id)?;
        if !exact_binding(&verified,&organization_id,&binding)||
           !exact_kernel_apply_capability(&verified,&operation){
            return Err("CEN_D3_CONTEXT_CHANGED".into());
        }
        if matches!(operation.as_str(),"d3EmployeeDocumentPolicyEnable"|"d3EmployeeDocumentGrantIssue"){
            let description=if operation=="d3EmployeeDocumentPolicyEnable"{
                "Разрешить выдачу отдельных прав на передачу документов в исходной политике организации? Существующие полномочия и данные не изменяются.".to_owned()
            }else{
                format!("Разрешить передачу документов от {} руководителю {} по выбранному подписанному поручению? Срок в секундах: {}. Право будет записано в исходный реестр. Передача самого документа не выполняется.",
                    input["employeePersonId"].as_str().unwrap_or(""),
                    input["assignerPersonId"].as_str().unwrap_or(""),
                    input["ttlSeconds"].as_u64().unwrap_or(0))
            };
            let answer=rfd::MessageDialog::new()
                .set_title("IWXA T3: полномочия передачи документов")
                .set_description(&description).set_buttons(rfd::MessageButtons::YesNo)
                .set_level(rfd::MessageLevel::Warning).show();
            if answer!=rfd::MessageDialogResult::Yes{return Ok(json!({"status":"CANCELLED"}));}
        }
    }
    if operation=="d3EmployeeDelegatedTaskGrantIssue"{
        let holder=input["assignerPersonId"].as_str().unwrap_or("");
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: передача поручений")
            .set_description(&format!("Разрешить руководителю {} передавать подписанные поручения сотруднику {} в выбранной рабочей области? Право ограничено данным получателем и сроком действующих полномочий. Административные права, ключи и личные данные не передаются.",holder,who))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Info).show();
        if answer!=rfd::MessageDialogResult::Yes{return Ok(json!({"status":"CANCELLED"}));}
    }
    if operation=="d3EmployeeTaskGrantIssue"{
        let who=input["employeePersonId"].as_str().unwrap_or("");
        let enrollment=input["enrollmentId"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: право выдачи поручений сотруднику")
            .set_description(&format!(
                "Выдать руководителю отдельный исходный подписанный DATA grant для экспорта Task только сотруднику {} (подключение {})? Это отдельная запись в оригинальный Kernel, не сама Task и не доставка файла. После потери подтверждения повторять выдачу нельзя.",who,enrollment))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_EMPLOYEE_TASK_DATA_HUMAN_CANCELLED".into());
        }
    }
    if matches!(operation.as_str(),"d3AtlasGrantIssue"|"d3AtlasResultPublish"|"d3AtlasWorkspaceResultPublish"){
        let description=if operation=="d3AtlasGrantIssue"{
            "Разрешить руководителю передавать выбранные корпоративные результаты только в Atlas? Право будет подписано в исходном реестре организации. Данные и план пока не изменятся."
        }else if operation=="d3AtlasWorkspaceResultPublish"{
            "Подписать выбранный результат из корпоративной Workspace для Atlas? Будет подготовлен файл .iwxa с исходным текстом. Это не отдельная D3-приёмка и не изменение плана. Получение ещё предстоит подтвердить в Atlas."
        }else{
            "Подписать выбранный результат для Atlas? Будет подготовлен отдельный файл .iwxa с проверенным текстом. Его ещё нужно сохранить и передать получателю."
        };
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: передача результата в Atlas")
            .set_description(description)
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Info).show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Ok(json!({"status":"CANCELLED"}));
        }
    }
    if operation=="d3ApplyAccepted"{
        let accepted=input["acceptanceId"].as_str().unwrap_or("");
        let count=input["revisionIds"].as_array().map(|v|v.len()).unwrap_or(0);
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: отдельное применение результата")
            .set_description(&format!(
                "ACCEPT уже записан в Reconciliation. Применить отдельно в оригинальный подписанный Kernel {} редакций для ACCEPT {}? Это самостоятельная операция, повторять её при потерянном ответе нельзя.",
                count,accepted))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_SEPARATE_HUMAN_APPLY_CANCELLED".into());
        }
    }
    if operation=="d3Decide" {
        let kind=input["decision"].as_str().unwrap_or("?");
        let digest=input["packageSha256"].as_str().unwrap_or("");
        let answer=rfd::MessageDialog::new()
            .set_title("IWXA T3: подтвердить корпоративное решение")
            .set_description(&format!(
                "Подтвердить {} для подписанного пакета {}? Операция будет записана исходным Reconciliation.",
                kind,digest))
            .set_buttons(rfd::MessageButtons::YesNo)
            .set_level(rfd::MessageLevel::Warning)
            .show();
        if answer!=rfd::MessageDialogResult::Yes{
            return Err("CEN_D3_HUMAN_REVIEW_CANCELLED".into());
        }
    }
    // Deliberately no WebView-resolved path or arbitrary Node executable.
    // For received .iwxa, use the pre-existing native Windows file chooser:
    // large original bytes never cross the Tauri JSON IPC.
    let selected_path=if let Some((handoff_id,_,_))=&local_handoff{
        // Disposable original export copy, resolved by Atlas from the
        // same Setup Core data location. No second durable Result ledger.
        let directory=atlas_handoff_directory(&app)?;
        Some(directory.join(format!("{}.iwxa",handoff_id)))
    }else if operation=="d3EmployeeDocumentTaskSelect"{
        let Some(path)=rfd::FileDialog::new()
            .set_title("Выбрать подписанное поручение")
            .add_filter("IWXA",&["iwxa"]).pick_file() else{
                return Ok(json!({"status":"CANCELLED"}));
            };
        source_file(&path)?;
        if fs::metadata(&path).map_err(|_|"CEN_D3_DOCUMENT_TASK_FILE_INVALID")?.len()>4*1024*1024{
            return Err("CEN_D3_DOCUMENT_TASK_FILE_INVALID".into());
        }
        Some(path)
    }else if operation=="d3Receive"{
        let selection=rfd::FileDialog::new()
            .set_title("Admin Center - получить подписанный Result T3")
            .add_filter("IWXA",&["iwxa"])
            .pick_file();
        let Some(path)=selection else {
            return Ok(json!({"status":"CANCELLED"}));
        };
        source_file(&path)?;
        Some(path)
    }else if operation=="d3ReceiveAge"{
        let Some(path)=age::choose_corporate_receive() else {
            return Ok(json!({"status":"CANCELLED"}));
        };
        Some(path)
    }else if matches!(operation.as_str(),"d3ExportTask"|"d3ExportInvitation"|"d3EmployeeExportInvite"|
        "d3EmployeeExportTask"|"d3AtlasResultExport"|"d3AtlasWorkspaceResultExport"){
        // Native Windows Save dialog, not a WebView-supplied arbitrary path.
        // The original private owner writes & reads back exact signed bytes.
        let title=match operation.as_str(){
            "d3ExportTask"=>"Сохранить подписанную Task T3",
            "d3EmployeeExportTask"=>"Сохранить Task независимому сотруднику T3",
            "d3EmployeeExportInvite" if input["includeManagementRights"]==true=>"Сохранить приглашение с управленческими правами",
            "d3EmployeeExportInvite"=>"Сохранить приглашение сотрудника T3",
            "d3AtlasResultExport"|"d3AtlasWorkspaceResultExport"=>"Сохранить корпоративный Result для Atlas",
            _=>"Сохранить подписанное приглашение T3"
        };
        let name=match operation.as_str(){
            "d3ExportTask"=>"iwxa-signed-task.iwxa",
            "d3EmployeeExportTask"=>"iwxa-employee-task.iwxa",
            "d3EmployeeExportInvite" if input["includeManagementRights"]==true=>"iwxa-management-invitation.iwxa",
            "d3EmployeeExportInvite"=>"iwxa-employee-invitation.iwxa",
            "d3AtlasResultExport"|"d3AtlasWorkspaceResultExport"=>"iwxa-atlas-result.iwxa",
            _=>"iwxa-signed-invitation.iwxa"
        };
        let selection=rfd::FileDialog::new()
            .set_title(title).add_filter("IWXA",&["iwxa"])
            .set_file_name(name).save_file();
        let Some(path)=selection else {
            return Ok(json!({"status":"CANCELLED"}));
        };
        if !path.extension().and_then(|s|s.to_str())
            .is_some_and(|s|s.eq_ignore_ascii_case("iwxa")){
            return Err("CEN_D3_IWXA_DESTINATION_REQUIRED".into());
        }
        Some(path)
    }else{None};
    tauri::async_runtime::spawn_blocking(move||{
        // A changed actor or signed scope cancels the selected UI decision.
        // The ORIGINAL owner must revalidate at its own JIT as well.
        let observed=private_owner_state(&app,&organization_id)?;
        if !exact_binding(&observed,&organization_id,&binding){
            return Err("CEN_D3_CONTEXT_CHANGED".into());
        }
        if !exact_kernel_apply_capability(&observed,&operation)||
           (operation=="d3EmployeeExportInvite"&&input["includeManagementRights"]==true&&
            observed["snapshot"]["d3EmployeeManagementRightsAvailable"]!=true){
            return Err("CEN_D3_ORIGINAL_KERNEL_APPLY_NOT_CONNECTED".into());
        }
        if operation=="d2ActivityReadback" &&
           app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none(){
            return Err("CEN_D2_ORIGINAL_SIGNED_WORKSPACE_NOT_RUNNING".into());
        }
        // The manager may have closed the child while the separate Windows
        // Human APPLY dialog was visible. This check still precedes the
        // private owner's first Kernel dispatch and cannot cause a replay.
        if (matches!(operation.as_str(),"d3ApplyAccepted"|"d3RecoverApplied")||
            operation.starts_with("d3Atlas")||operation.starts_with("d3EmployeeDocument"))&&
            app.get_webview(SIGNED_WORKSPACE_WEBVIEW).is_none(){
            close_original_owner(&app)?;
            return Err("CEN_D3_ORIGINAL_WORKSPACE_NOT_RUNNING".into());
        }
        // The already installed ORIGINAL T3 age executable first verifies
        // ciphertext/X25519 and creates a short-lived, private plaintext
        // file. It stays alive only until ORIGINAL D3 Reconciliation finishes.
        let mut original_age_file=None;
        let (source_for_owner,decrypted)=if operation=="d3ReceiveAge"{
            let chosen=selected_path.as_ref().ok_or("CEN_D3_AGE_SOURCE_REQUIRED")?;
            let transient=age::TransientPackage::new()?;
            let receipt=age::decrypt_source(
                &app,&corporate_age_root(&app,&organization_id)?,
                chosen,&transient.path)?;
            let source=transient.path.clone();
            original_age_file=Some(transient);
            (Some(source),Some(receipt))
        }else{(selected_path,None)};
        let payload=json!({
            "organizationId":organization_id,
            "operation":if operation=="d3ReceiveAge"{"d3Receive"}else{operation.as_str()},
            "input":input,
            "binding":binding,
            "archivePath":source_for_owner.as_ref()
                .map(|p|p.to_string_lossy().to_string())
        });
        // The same original DPAPI/Ed25519 owner now processes state, Task,
        // Result and Reconciliation without reopening its product.lock for
        // every button click. Signed context is revalidated inside it.
        let output=original_owner_call(&app,&organization_id,"action",payload)?;
        if output["schema"]!=SCHEMA||
           output["operation"]!="D3_ACTION"||
           output["ownerMode"]!="ORIGINAL_SIGNED_CORPORATE_D3"||
           output["organizationId"]!=organization_id||
           output["productionActivation"]!=false||
           output["T3_READY"]!=false||
           output["activeSeats"]!=0||
           output.get("result").is_none(){
            return Err("CEN_D3_ORIGINAL_OWNER_ACTION_INVALID".into());
        }
        // Age decryption is NOT admission. The original T3 recipient must
        // prove it received the same signed archive as the age tool verified.
        let mut result=output["result"].clone();
        if operation.starts_with("d3Atlas"){
            let status=result["status"].as_str().unwrap_or("");
            let valid=match operation.as_str(){
                "d3AtlasWorkspaceResultReadback"=>
                    result["schema"]=="IWXA_T3_ADMIN_ATLAS_WORKSPACE_READBACK/1"&&
                    matches!(status,"WORKSPACE_RESULTS_FOUND"|"WORKSPACE_TASK_FOUND"|"NO_WORKSPACE_RECORDS_FOUND")&&
                    result["organizationId"]==organization_id&&
                    result["workspaceId"]==observed["snapshot"]["workspaceId"]&&
                    result["taskId"]==input["taskId"]&&
                    result["originalKernelReadback"]==true&&result["originalSignedTaskVerified"]==true&&
                    result["signedReceiptVerified"]==false&&result["recipientAcceptance"]==false&&
                    validate_hex(result["taskRevisionId"].as_str())&&
                    validate_hex(result["taskPackageSha256"].as_str())&&
                    result["executorId"].as_str().is_some_and(t3::valid_identifier)&&
                    result["workRef"]["projectId"].as_str().is_some_and(t3::valid_identifier)&&
                    result["workRef"]["workId"].as_str().is_some_and(t3::valid_identifier)&&
                    result["workRef"]["revision"].as_str().is_some_and(|v|
                      !v.is_empty()&&v.parse::<u64>().is_ok_and(|n|n<=9_007_199_254_740_991&&n.to_string()==v))&&
                    result["offset"].as_u64()==Some(input["offset"].as_u64().unwrap_or(0))&&
                    result["total"].as_u64().is_some()&&
                    result["results"].as_array().is_some_and(|rows|rows.len()<=64)&&
                    (if let Some(id)=input.get("resultObjectId"){
                        result["selectedResult"]["objectId"]==*id
                     }else{result["selectedResult"].is_null()}),
                "d3AtlasGrantReadback"|"d3AtlasGrantIssue"=>
                    result["originalKernelRegistry"]==true&&
                    matches!(status,"ACTIVE"|"ISSUED"|"NOT_ACTIVE"|"NOT_ISSUED"|"UNKNOWN")&&
                    (!matches!(status,"ACTIVE"|"ISSUED")||
                      result["grantId"].as_str().is_some_and(t3::valid_identifier)),
                "d3AtlasWorkspaceResultPreview"=>
                    matches!(status,"READY_FOR_EXPLICIT_CONSENT"|"ALREADY_COMMITTED"|"RECOVERY_REQUIRED"|"OUTCOME_UNKNOWN")&&
                    atlas_publication_operation(&result["operationId"])&&
                    result["recipientId"]=="iwxa.atlas"&&result["sourceKind"]=="ADMIN_WORKSPACE_RESULT"&&
                    result["organizationId"]==organization_id&&
                    result["workspaceId"]==observed["snapshot"]["workspaceId"]&&
                    result["managerId"]==observed["snapshot"]["actorId"]&&
                    result["taskId"]==input["taskId"]&&
                    result["sourceObjectRef"]["object_id"]==input["resultObjectId"]&&
                    result["sourceObjectRef"]["workspace_id"]==observed["snapshot"]["workspaceId"]&&
                    result["sourceObjectRef"]["schema_id"]=="iwxa.t3.company-work-record"&&
                    result["sourceObjectRef"]["revision"]==1&&
                    result["selectedSummarySha256"]==input["resultSha256"]&&
                    result["originalWorkspaceRecordVerified"]==true&&
                    result["originalKernelApplyVerified"]==false&&result["signedReceiptVerified"]==false&&
                    result["originalRecipientGrantVerified"]==true&&
                    result["previewId"].as_str().is_some_and(t3::valid_identifier)&&
                    validate_hex(result["previewDigest"].as_str())&&
                    result["selectedAcceptedSummary"].as_str().is_some_and(|s|
                        !s.trim().is_empty()&&s.len()<=65536),
                "d3AtlasWorkspaceResultPublish"|"d3AtlasWorkspaceResultRecover"=>{
                    let bound=atlas_publication_operation(&result["operationId"])&&
                        (operation!="d3AtlasWorkspaceResultPublish"||result["operationId"]==input["operationId"]);
                    bound&&(if status=="ORIGINAL_ADMIN_RESULT_PUBLISHED"{
                        result["recipientId"]=="iwxa.atlas"&&result["sourceKind"]=="ADMIN_WORKSPACE_RESULT"&&
                        result["originalWorkspaceRecordVerified"]==true&&
                        result["originalKernelApplyVerified"]==false&&result["signedReceiptVerified"]==false&&
                        validate_hex(result["archiveSha256"].as_str())&&
                        result["carrierPrepared"]==true&&result["delivered"]==false&&
                        result["transferred"]==false&&result["ledgerStatus"]=="COMMITTED"
                    }else{matches!(status,"USER_CANCELLED"|"RECOVERY_REQUIRED"|"OUTCOME_UNKNOWN"|"NOT_PUBLISHED_CONFIRMED")})
                },
                "d3AtlasResultPreview"=>
                    matches!(status,"READY_FOR_EXPLICIT_CONSENT"|"ALREADY_COMMITTED"|"RECOVERY_REQUIRED"|"OUTCOME_UNKNOWN")&&
                    atlas_publication_operation(&result["operationId"])&&
                    result["recipientId"]=="iwxa.atlas"&&result["sourceKind"]=="ADMIN_APPLIED_RESULT"&&
                    result["organizationId"]==organization_id&&
                    result["workspaceId"]==observed["snapshot"]["workspaceId"]&&
                    result["managerId"]==observed["snapshot"]["actorId"]&&
                    result["acceptanceId"]==input["acceptanceId"]&&result["resultId"]==input["resultRevisionId"]&&
                    result["originalKernelApplyVerified"]==true&&result["originalRecipientGrantVerified"]==true&&
                    result["previewId"].as_str().is_some_and(t3::valid_identifier)&&
                    validate_hex(result["previewDigest"].as_str())&&
                    validate_hex(result["selectedSummarySha256"].as_str())&&
                    result["selectedAcceptedSummary"].as_str().is_some_and(|s|
                        !s.trim().is_empty()&&s.len()<=65536),
                "d3AtlasResultPublish"|"d3AtlasResultRecover"=>{
                    let bound=atlas_publication_operation(&result["operationId"])&&
                        (operation!="d3AtlasResultPublish"||result["operationId"]==input["operationId"]);
                    bound&&(if status=="ORIGINAL_ADMIN_RESULT_PUBLISHED"{
                        result["recipientId"]=="iwxa.atlas"&&
                        validate_hex(result["archiveSha256"].as_str())&&
                        result["carrierPrepared"]==true&&result["delivered"]==false&&
                        result["transferred"]==false&&result["ledgerStatus"]=="COMMITTED"
                    }else{matches!(status,"USER_CANCELLED"|"RECOVERY_REQUIRED"|"OUTCOME_UNKNOWN"|"NOT_PUBLISHED_CONFIRMED")})
                },
                "d3AtlasResultExport"|"d3AtlasWorkspaceResultExport"=>status=="EXPORTED_UNDELIVERED"&&
                    result["recipientId"]=="iwxa.atlas"&&result["delivered"]==false&&
                    atlas_publication_operation(&result["operationId"])&&
                    validate_hex(result["packageSha256"].as_str())&&
                    result["bytes"].as_u64().is_some_and(|n|n>0&&n<=MAX_IWXA),
                _=>false
            };
            if !valid{
                let _=close_original_owner(&app);
                return Err("CEN_D3_ATLAS_ORIGINAL_READBACK_INVALID".into());
            }
        }
        if let Some((handoff_id,expected_operation,expected_archive))=local_handoff{
            if result["operationId"]!=expected_operation||result["packageSha256"]!=expected_archive{
                if let Some(path)=source_for_owner.as_ref(){let _=fs::remove_file(path);}
                return Err("CEN_D3_ATLAS_LOCAL_HANDOFF_SOURCE_CHANGED".into());
            }
            // The original owner has already verified and exported the
            // exact signed bytes. Window activation is only a request, not
            // a delivery receipt. A failed activation must not re-sign.
            result["localHandoff"]=match crate::cen05_host::present_signed_result(
                &app,&organization_id,&handoff_id,
                expected_archive.as_str().ok_or("CEN_D3_ATLAS_LOCAL_HANDOFF_INVALID")?){
                Ok(observation)=>observation,
                Err(reason)=>json!({"status":"HANDOFF_UNCONFIRMED","reason":reason,"delivered":false}),
            };
            // The receiver definitively refused to queue this locator.
            // On unknown window-message outcomes leave the copy available
            // until consumption or ordinary expiry; never re-sign.
            if matches!(result["localHandoff"]["navigation"].as_str(),
                Some("NOT_SUPPORTED"|"REQUEST_INVALID"|"REQUEST_NOT_QUEUED")){
                if let Some(path)=source_for_owner.as_ref(){let _=fs::remove_file(path);}
            }
        }
        if operation=="d3EmployeeBootstrapProfile"{
            let p=&result["profile"];
            let fields=["audience","authorityId","confirmedIssuerSha256","issuerKeyId",
              "issuerPublicKey","managerPersonId","organizationDataRootId",
              "organizationId","organizationName","realmId","reviewKeyId","reviewPublicKey","workspaceId"];
            let pem=|v:&Value|v.as_str().is_some_and(|s|s.len()<4096&&
                s.starts_with("-----BEGIN PUBLIC KEY-----")&&s.contains("-----END PUBLIC KEY-----")&&
                !s.contains("PRIVATE KEY"));
            if result["schema"]!="IWXA_T3_ORIGINAL_EMPLOYEE_BOOTSTRAP/1"||
               result["organizationId"]!=organization_id||
               result["workspaceId"]!=observed["snapshot"]["workspaceId"]||
               result["originalReadback"]!=true||result["employeeEnrolled"]!=false||
               result["grantIssued"]!=false||!validate_hex(result["profileDigest"].as_str())||
               !p.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k)))||
               p["organizationId"]!=organization_id||p["workspaceId"]!=result["workspaceId"]||
               p["managerPersonId"]!=observed["snapshot"]["actorId"]||
               !validate_hex(p["confirmedIssuerSha256"].as_str())||
               !pem(&p["issuerPublicKey"])||!pem(&p["reviewPublicKey"])||
               p["issuerKeyId"]==p["reviewKeyId"]||p["issuerPublicKey"]==p["reviewPublicKey"]{
                return Err("CEN_D3_EMPLOYEE_BOOTSTRAP_READBACK_INVALID".into());
            }
        }
        if operation.starts_with("d3EmployeeDocument")&&
           !verify_document_authority_readback(&result,&input,&operation,&observed){
            let _=close_original_owner(&app);
            return Err("CEN_D3_DOCUMENT_AUTHORITY_READBACK_INVALID".into());
        }
        if matches!(operation.as_str(),"d3EmployeeSeatView"|"d3EmployeeSeatPolicyEnable"|"d3EmployeeSeatChange"|"d3EmployeeSeatCommandReadback"){
            if let Err(error)=verify_corporate_seat_readback(&result,&input,&operation,&organization_id,&observed){
                let _=close_original_owner(&app);
                return Err(error);
            }
        }
        if matches!(operation.as_str(),"d3EmployeeDelegatedTaskGrantReadback"|"d3EmployeeDelegatedTaskGrantIssue"){
            let write=operation=="d3EmployeeDelegatedTaskGrantIssue";
            let active=result["recordState"]=="SIGNED_ACTIVE";
            let fields=["schema","organizationId","workspaceId","assignerPersonId","assignerEnrollmentId",
                "employeePersonId","enrollmentId","registryDigest","statusSequence","recordState",
                "assignmentGrantId","grantId","expiresAt","originalReadback","taskSigned","taskDelivered"];
            if !result.as_object().is_some_and(|m|m.len()==fields.len()&&fields.iter().all(|k|m.contains_key(*k)))||
               result["schema"]!="IWXA_T3_DELEGATED_TASK_DATA_VIEW/1"||
               result["organizationId"]!=organization_id||result["workspaceId"]!=observed["snapshot"]["workspaceId"]||
               !["assignerPersonId","assignerEnrollmentId","employeePersonId","enrollmentId"].iter().all(|k|result[*k]==input[*k])||
               result["assignerPersonId"]==observed["snapshot"]["actorId"]||
               result["employeePersonId"]==observed["snapshot"]["actorId"]||
               result["originalReadback"]!=true||result["taskSigned"]!=false||result["taskDelivered"]!=false||
               !validate_hex(result["registryDigest"].as_str())||
               !result["statusSequence"].as_u64().is_some_and(|n|n>0)||
               !matches!(result["recordState"].as_str(),Some("HOLD"|"NOT_ISSUED"|"POLICY_UNAVAILABLE"|"ASSIGNMENT_REQUIRED"|"SIGNED_ACTIVE"))||
               (!result["assignmentGrantId"].is_null()&&!result["assignmentGrantId"].as_str().is_some_and(t3::valid_identifier))||
               (active&&(!result["assignmentGrantId"].as_str().is_some_and(t3::valid_identifier)||
                 !result["grantId"].as_str().is_some_and(t3::valid_identifier)||
                 !result["expiresAt"].as_str().is_some_and(|v|v.len()==24&&v.ends_with('Z'))))||
               (!active&&(!result["grantId"].is_null()||!result["expiresAt"].is_null()))||
               (write&&(!active||result["registryDigest"]==input["expectedRegistryDigest"])){
                if write{let _=close_original_owner(&app);}
                return Err("CEN_D3_DELEGATED_TASK_DATA_READBACK_INVALID".into());
            }
        }
        if operation=="d3EmployeeManagementGrantReadback"{
            verify_management_grant_readback(&result,&input,&observed)?;
        }
        if matches!(operation.as_str(),"d3EmployeeManagementRightsReadback"|"d3EmployeeManagementRightsIssue"){
            if let Err(error)=verify_management_set_readback(&result,&input,&observed,operation=="d3EmployeeManagementRightsIssue"){
                if operation=="d3EmployeeManagementRightsIssue"{let _=close_original_owner(&app);}
                return Err(error);
            }
        }
        if operation=="d3EmployeeExportInvite"&&input["includeManagementRights"]==true{
            verify_management_invitation_readback(&result,&input,&observed)?;
        }
        if operation=="d2ActivityReadback"{
            // The source stays the ORIGINAL trusted T2 Kernel and private
            // D1 signed DATA owner. Center receives only a bounded sanitized
            // D2 projection, never private keys or arbitrary Object.data.
            let view=&result["view"];
            let bounded=|key:&str,max:usize|->
                bool{view[key].as_array().is_some_and(|items|items.len()<=max)};
            if result["schema"]!="IWXA_T3_ORIGINAL_ADMIN_ACTIVITY_READBACK/1"||
               result["organizationId"]!=organization_id||
               result["workspaceId"]!=observed["snapshot"]["workspaceId"]||
               result["actorId"]!=observed["snapshot"]["actorId"]||
               result["source"]!="ORIGINAL_T2_KERNEL_D1_ACTIVITY_DATA"||
               result["evidenceScope"]!="METADATA_ONLY_NOT_BUSINESS_COMPLETION_PROOF"||
               view["workspace_id"]!=observed["snapshot"]["workspaceId"]||
               !bounded("nodes",256)||!bounded("events",2000)||
               !bounded("relations",10000)||!bounded("unresolved",10000)||
               !view["unmapped"]["object_ids"].is_array()||
               !view["unmapped"]["event_ids"].is_array()||
               !view["unmapped"]["relation_ids"].is_array(){
                return Err("CEN_D2_ORIGINAL_ACTIVITY_READBACK_INVALID".into());
            }
        }
        if operation=="d3ApplyAccepted"{
            if let Err(error)=verify_kernel_apply(&result,&input,&observed){
                // The ORIGINAL Kernel may already have written an Object and
                // Event. A forged/missing independent readback is UNKNOWN,
                // never a pre-dispatch denial. End the same signed session;
                // recovery must cold-open the original owner and READ only.
                let _=close_original_owner(&app);
                return Err(error);
            }
        }
        if operation=="d3RecoverApplied"{
            if let Err(error)=verify_kernel_recovery(&result,&input,&observed){
                // Do not retain a native owner that returned false original
                // Kernel evidence, even during a read-only recovery attempt.
                let _=close_original_owner(&app);
                return Err(error);
            }
        }
        if let Some(proof)=decrypted{
            if proof["operation"]!="AGE_DECRYPTED"||
               proof["admitted"]!=false||
               proof["state"]!="DECRYPTED_INTEGRITY_VERIFIED_NOT_ADMITTED"||
               !validate_hex(proof["sourceSha256"].as_str())||
               !validate_hex(proof["ciphertextSha256"].as_str())||
               result["preview"]["packageSha256"]!=proof["sourceSha256"]||
               result["transportReceipt"]["packageSha256"]!=proof["sourceSha256"]{
                return Err("CEN_D3_AGE_ADMISSION_READBACK_UNKNOWN".into());
            }
            result["encryptedTransport"]=json!({
                "ciphertextSha256":proof["ciphertextSha256"],
                "sourceSha256":proof["sourceSha256"],
                "status":"DECRYPTED_THEN_RECEIVED_BY_ORIGINAL_T3"
            });
        }
        drop(original_age_file);
        // These three original native actions advance the signed D3 epoch
        // and rotate the bearer in the existing private Host. Its former
        // Workspace must no longer remain mounted after successful Task
        // issuance. A view-close failure cannot turn an already completed
        // signed operation into a retryable failure.
        if matches!(operation.as_str(),
            "d3CreateTask"|"d3ExportTask"|"d3ExportInvitation"|
            "d3EmployeeCreateTask"|"d3EmployeeRecoverOrphanTask"){
            let _=close_original_signed_workspace(&app);
        }
        // No implicit ACCEPT or Kernel Apply.
        Ok(result)
    }).await.map_err(|_|"CEN_D3_NATIVE_WORKER_FAILED".to_owned())?
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn document_authority_checks_exact_native_selection_and_signed_readback(){
        let selection=json!({"employeePersonId":"person:worker","enrollmentId":"enrollment:worker",
            "assignerPersonId":"person:manager","assignerEnrollmentId":"enrollment:manager",
            "taskId":"task:one","taskRevisionId":"a".repeat(64),"taskPackageSha256":"b".repeat(64),
            "delegationGrantId":"grant:assignment"});
        let observed=json!({"snapshot":{"organizationId":"org:one","workspaceId":"ws:one","actorId":"person:director",
            "d3EmployeeEnrollmentAvailable":true,"d3EmployeeDocumentAuthorityAvailable":true}});
        let view=json!({"organizationId":"org:one","workspaceId":"ws:one","executorId":"person:worker",
            "recipientId":"person:manager","taskId":"task:one","taskRevisionId":"a".repeat(64),
            "taskPackageSha256":"b".repeat(64),"delegationGrantId":"grant:assignment",
            "registryDigest":"c".repeat(64),"statusSequence":1,"recordState":"NOT_ISSUED",
            "grantId":null,"expiresAt":null,"maxTtlSeconds":300,"originalReadback":true,
            "safeToReissue":false,"documentSigned":false,"documentDelivered":false});
        let preview=json!({"selection":selection.clone(),"taskSummary":"Prepare work",
            "signatureVerified":true,"view":view});
        assert!(check_bound_request(&json!({}),"d3EmployeeDocumentTaskSelect").is_ok());
        assert!(check_bound_request(&json!({"archivePath":"C:/wrong.iwxa"}),"d3EmployeeDocumentTaskSelect").is_err());
        assert!(verify_document_authority_readback(&preview,&json!({}),"d3EmployeeDocumentTaskSelect",&observed));
        let mut bad=preview.clone();bad["view"]["recipientId"]=json!("person:other");
        assert!(!verify_document_authority_readback(&bad,&json!({}),"d3EmployeeDocumentTaskSelect",&observed));
        let mut issue=selection;
        issue["confirmed"]=json!(true);issue["expectedRegistryDigest"]=json!("c".repeat(64));issue["ttlSeconds"]=json!(60);
        assert!(check_bound_request(&issue,"d3EmployeeDocumentGrantIssue").is_ok());
        issue["ttlSeconds"]=json!(0);
        assert!(check_bound_request(&issue,"d3EmployeeDocumentGrantIssue").is_err());
        assert!(exact_kernel_apply_capability(&observed,"d3EmployeeDocumentGrantIssue"));
        let mut old=observed;old["snapshot"]["d3EmployeeDocumentAuthorityAvailable"]=Value::Null;
        assert!(!exact_kernel_apply_capability(&old,"d3EmployeeDocumentGrantIssue"));
    }
    #[test]
    fn pre_apply_workspace_refusal_keeps_original_native_owner_live(){
        let apply=json!({"operation":"d3ApplyAccepted"});
        for code in [
            "T3_D3_ORIGINAL_WORKSPACE_PROVISION_REQUIRED",
            "T3_D3_ORIGINAL_WORKSPACE_DELETED",
            "T3_D3_ORIGINAL_WORKSPACE_READ_ONLY",
        ]{
            let refusal=Err(code.to_string());
            assert!(definite_d3_pre_apply_workspace_refusal(
                "action",&apply,&refusal));
            assert!(!definite_d3_pre_apply_workspace_refusal(
                "state",&apply,&refusal));
            assert!(!definite_d3_pre_apply_workspace_refusal(
                "action",&json!({"operation":"d3Decide"}),&refusal));
        }
        for code in [
            "T3_D3_ORIGINAL_KERNEL_OUTCOME_UNKNOWN",
            "T3_D3_KERNEL_WRITE_MAY_HAVE_COMMITTED",
            "WORKSPACE_NOT_FOUND","PERMISSION_DENIED",
            "CEN_D3_ORIGINAL_HOST_OUTCOME_UNKNOWN",
        ]{
            assert!(!definite_d3_pre_apply_workspace_refusal(
                "action",&apply,&Err(code.to_string())));
        }
        assert!(!definite_d3_pre_apply_workspace_refusal(
            "action",&apply,&Ok(json!({"status":"CONFIRMED"}))));
    }
    #[test]
    fn employee_task_capacity_refusal_is_safe_only_for_original_issue(){
        let issue=json!({"operation":"d3EmployeeCreateTask"});
        let reply=json!({"schema":D3_HOST_REPLY,"id":1,"ok":false,
            "code":"T3_D3_EMPLOYEE_TASK_CATALOG_CAPACITY"});
        let refusal=host_reply(&reply,1);
        assert!(definite_d3_employee_task_capacity_refusal("action",&issue,&refusal));
        assert!(!definite_d3_employee_task_capacity_refusal("state",&issue,&refusal));
        assert!(!definite_d3_employee_task_capacity_refusal("action",
            &json!({"operation":"d3EmployeeRecoverOrphanTask"}),&refusal));
        assert!(!definite_d3_employee_task_capacity_refusal("action",&issue,
            &host_reply(&reply,2)));
        assert!(!definite_d3_employee_task_capacity_refusal("action",&issue,
            &Err("CEN_D3_ORIGINAL_HOST_OUTCOME_UNKNOWN".into())));
    }
    #[test]
    fn native_child_ui_status_restores_only_the_same_signed_owner(){
        let hidden=signed_workspace_ui_state(Some("org:a"),true,false,"org:a");
        assert_eq!(hidden["open"],true);
        assert_eq!(hidden["visible"],false);
        assert_eq!(hidden["foreignOrOrphaned"],false);
        let shown=signed_workspace_ui_state(Some("org:a"),true,true,"org:a");
        assert_eq!(shown["visible"],true);
        let foreign=signed_workspace_ui_state(Some("org:a"),true,true,"org:b");
        assert_eq!(foreign["open"],false);
        assert_eq!(foreign["foreignOrOrphaned"],true);
        let missing=signed_workspace_ui_state(Some("org:a"),false,true,"org:a");
        assert_eq!(missing["open"],false);
        assert_eq!(missing["visible"],false);
    }
    #[test]
        fn signed_workspace_comes_only_from_original_two_loopback_origins(){
        let original=json!({"snapshot":{
            "product":"admin","d3RecipientAvailable":true,"T3_READY":false,
            "originalControlEpoch":8,
            "originalControlOrigin":"http://127.0.0.1:18883",
            "originalIsolatedWorkspaceUrl":
                format!("http://127.0.0.1:18884/workspace/isolated-signed-workspace.html#{}",
                    "A".repeat(43))
        }});
        let (url,ui,kernel)=original_signed_workspace_origins(&original).unwrap();
        assert_eq!(url.path(),"/workspace/isolated-signed-workspace.html");
        assert_eq!(ui,"http://127.0.0.1:18884");
        assert_eq!(kernel,"http://127.0.0.1:18883");
        let projected=public_signed_workspace_projection(original.clone());
        assert_eq!(projected["snapshot"]["originalSignedWorkspaceAvailable"],true);
        assert!(projected["snapshot"].get("originalIsolatedWorkspaceUrl").is_none(),
            "React must never see the session fragment bearer");
        assert!(projected["snapshot"].get("originalControlOrigin").is_none(),
            "the pinned Control URL belongs only to native code");
        assert!(projected["snapshot"].get("originalControlEpoch").is_none());
        assert!(signed_workspace_navigation_allowed(&url,&ui,&kernel));
        let trusted=tauri::Url::parse(
            "http://127.0.0.1:18883/workspace/trusted-kernel-realm.html"
        ).unwrap();
        assert!(signed_workspace_navigation_allowed(&trusted,&ui,&kernel));
        for denied in [
            "http://127.0.0.1:18883/api/t3/context-epoch",
            "http://127.0.0.1:18883/_iwxa/loader.js",
            "http://127.0.0.1:18884/workspace/signed-workspace.html",
            "http://127.0.0.1:18884/workspace/isolated-signed-workspace.html?x=1",
            "http://localhost:18884/workspace/",
            "https://127.0.0.1:18884/workspace/",
            "http://127.0.0.1:18883/workspace/trusted-kernel-realm.html#forged",
        ]{
            assert!(!signed_workspace_navigation_allowed(
                &tauri::Url::parse(denied).unwrap(),&ui,&kernel),
                "signed WebView navigation must not follow {denied}");
        }
        for forged in [
            "https://127.0.0.1:18884/workspace/isolated-signed-workspace.html",
            "http://localhost:18884/workspace/isolated-signed-workspace.html",
            "http://127.0.0.1:18883/workspace/isolated-signed-workspace.html",
            "http://127.0.0.1:18884/workspace/signed-workspace.html",
            "http://127.0.0.1:18884/workspace/isolated-signed-workspace.html?open=1",
        ]{
            let mut test=original.clone();
            test["snapshot"]["originalIsolatedWorkspaceUrl"]=
                json!(format!("{forged}#{}","A".repeat(43)));
            assert!(original_signed_workspace_origins(&test).is_err(),
                "forged installed URL must not open: {forged}");
        }
        let mut without_epoch=original.clone();
        without_epoch["snapshot"]["originalControlEpoch"]=json!(0);
        assert!(original_signed_workspace_origins(&without_epoch).is_err());
        let mut bearer=original.clone();
        bearer["snapshot"]["originalIsolatedWorkspaceUrl"]=json!(
            "http://127.0.0.1:18884/workspace/isolated-signed-workspace.html#short");
        assert!(original_signed_workspace_origins(&bearer).is_err());
    }
    #[cfg(windows)]
    #[test]
    fn one_native_process_handles_two_consecutive_original_host_commands(){
        use std::process::{Command,Stdio};
        // This standard Windows OS process verifies physical pipes, numeric
        // request IDs and lifetime. It is NOT the private signer or Kernel.
        let script=r#"
          while($true){
            $line=[Console]::In.ReadLine()
            if($null -eq $line){break}
            $q=ConvertFrom-Json -InputObject $line
            $response=@{
              schema='IWXA_T3_D3_NATIVE_OWNER_REPLY/1'
              id=[long]$q.id
              ok=$true
              result=@{
                schema='IWXA_T3_ADMIN_D3_NATIVE/1'
                operation='D3_STATE'
                organizationId='org:test'
                ownerMode='ORIGINAL_SIGNED_CORPORATE_D3'
                productionActivation=$false
                T3_READY=$false
                activeSeats=0
              }
            }
            [Console]::Out.WriteLine(($response |
                ConvertTo-Json -Compress -Depth 5))
          }
        "#;
        let child=Command::new("powershell.exe")
            .args(["-NoProfile","-NonInteractive","-Command",script])
            .stdin(Stdio::piped()).stdout(Stdio::piped())
            .stderr(Stdio::null()).spawn()
            .expect("Windows OS pipe fixture");
        let mut owner=OriginalOwner::from_child(child,"org:test").unwrap();
        let first=owner.call("state",&Value::Null).unwrap();
        let second=owner.call("state",&Value::Null).unwrap();
        assert_eq!(first["organizationId"],"org:test");
        assert_eq!(second["organizationId"],"org:test");
        assert_eq!(owner.next_id,2);
        assert!(owner.child.try_wait().unwrap().is_none(),
            "owner stays alive between requests");
        drop(owner); // ordinary EOF closes the child on detach
    }
    #[cfg(windows)]
    #[test]
    fn ordinary_owner_detach_uses_explicit_shutdown_on_private_pipe(){
        use std::process::{Command,Stdio};
        // Physical OS pipe fixture. The separate installed qualification
        // proves the actual T3 product.lock release, not this marker.
        let marker=std::env::temp_dir().join(format!("iwxa-owner-close-{}.txt",Uuid::new_v4()));
        let script=r#"
          while($true){
            $line=[Console]::In.ReadLine()
            if($null -eq $line){break}
            $q=ConvertFrom-Json -InputObject $line
            $body=@{schema='IWXA_T3_ADMIN_D3_NATIVE/1';organizationId='org:test';
              ownerMode='ORIGINAL_SIGNED_CORPORATE_D3';productionActivation=$false;
              T3_READY=$false;activeSeats=0}
            if($q.verb -eq 'state'){
              $body.operation='D3_STATE'
              $body.view=@{snapshot=@{nativeShutdownAvailable=$true}}
            }elseif($q.verb -eq 'shutdown' -and $q.id -eq 2 -and $null -eq $q.body){
              [IO.File]::WriteAllText($env:IWXA_OWNER_CLOSE_TEST_MARKER,'CLEAN_SHUTDOWN')
              $body.operation='D3_SHUTDOWN';$body.originalOwnerClosed=$true
            }else{exit 4}
            $response=@{schema='IWXA_T3_D3_NATIVE_OWNER_REPLY/1';id=[long]$q.id;ok=$true;result=$body}
            [Console]::Out.WriteLine(($response|ConvertTo-Json -Compress -Depth 6))
            if($q.verb -eq 'shutdown'){break}
          }
        "#;
        let child=Command::new("powershell.exe")
            .args(["-NoProfile","-NonInteractive","-Command",script])
            .env("IWXA_OWNER_CLOSE_TEST_MARKER",&marker)
            .stdin(Stdio::piped()).stdout(Stdio::piped())
            .stderr(Stdio::null()).spawn().expect("Windows shutdown fixture");
        let mut owner=OriginalOwner::from_child(child,"org:test").unwrap();
        owner.call("state",&Value::Null).unwrap();
        assert!(owner.shutdown_available&&owner.reply_confirmed);
        drop(owner);
        let observed=fs::read_to_string(&marker);
        let _=fs::remove_file(&marker);
        assert_eq!(observed.expect("child completed explicit cleanup"),"CLEAN_SHUTDOWN");
    }
    #[test]
    fn native_close_admission_is_single_and_never_reopens(){
        use std::sync::{Arc,Barrier};
        let closing=Arc::new(NativeClose::default());
        assert!(!closing.ui_ready());
        assert!(closing.begin_fallback());
        assert!(!closing.begin_fallback());
        closing.end_fallback();
        assert!(!closing.closing());
        closing.mark_ui_ready();
        assert!(closing.ui_ready());
        let barrier=Arc::new(Barrier::new(8));
        let handles=(0..8).map(|_|{
            let closing=closing.clone();
            let barrier=barrier.clone();
            std::thread::spawn(move||{
                barrier.wait();
                closing.begin()
            })
        }).collect::<Vec<_>>();
        let admitted=handles.into_iter().map(|h|h.join().unwrap())
            .filter(|v|*v).count();
        assert_eq!(admitted,1);
        assert!(closing.closing());
        assert!(!closing.begin());
    }
    #[cfg(windows)]
    #[test]
    fn native_exit_releases_original_owner_child_before_cold_reopen(){
        use std::process::{Command,Stdio};
        // Physical Windows OS child, not a second signer or mock T2 Store.
        // The same Session cleanup is wired to the native close worker.
        let child=Command::new("powershell.exe")
            .args(["-NoProfile","-NonInteractive","-Command",
                "Start-Sleep -Seconds 30"])
            .stdin(Stdio::piped()).stdout(Stdio::piped())
            .stderr(Stdio::null()).spawn().expect("Windows child");
        let mut session=Session{
            owner:Some(OriginalOwner::from_child(child,"org:test").unwrap()),
            signed_workspace_visible:true,
        };
        assert!(session.owner.as_mut().unwrap().child.try_wait().unwrap().is_none());
        release_original_owner_in_session(&mut session);
        assert!(session.owner.is_none(),
            "native exit must release the original signed child before returning");
        assert!(!session.signed_workspace_visible,
            "signed UI cannot remain visible after native owner exit");
    }
    #[cfg(windows)]
    #[test]
    fn spawned_process_with_missing_pipe_is_terminated(){
        use std::process::{Command,Stdio};
        // A missing pipe previously returned Err and orphaned a live Child.
        let child=Command::new("powershell.exe")
            .args(["-NoProfile","-NonInteractive","-Command",
                "Start-Sleep -Seconds 15"])
            .stdin(Stdio::null()).stdout(Stdio::null())
            .stderr(Stdio::null()).spawn().unwrap();
        let err=OriginalOwner::from_child(child,"org:test").err().unwrap();
        assert_eq!(err,"CEN_D3_ORIGINAL_HOST_STDIN_UNAVAILABLE");
    }
    #[test]
    fn persistent_original_owner_replies_are_exact_and_fail_closed(){
        let good=json!({"schema":D3_HOST_REPLY,"id":4,"ok":true,
            "result":{"schema":SCHEMA,"operation":"D3_STATE",
              "ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
              "productionActivation":false,"T3_READY":false,
              "activeSeats":0}});
        assert_eq!(host_reply(&good,4).unwrap()["operation"],"D3_STATE");
        assert!(host_reply(&good,5).is_err());
        let mut forged=good.clone();
        forged["result"]["productionActivation"]=json!(true);
        assert!(host_reply(&forged,4).is_err());
        forged=good.clone();
        forged["result"]["ownerMode"]=json!("TEST");
        assert!(host_reply(&forged,4).is_err());
        forged=good.clone();
        forged["schema"]=json!("OTHER_PROTOCOL");
        assert!(host_reply(&forged,4).is_err());
        let denial=json!({"schema":D3_HOST_REPLY,"id":7,"ok":false,
            "code":"T3_D3_ORIGINAL_KERNEL_APPLY_NOT_CONNECTED"});
        assert_eq!(host_reply(&denial,7).unwrap_err(),
            "T3_D3_ORIGINAL_KERNEL_APPLY_NOT_CONNECTED");
        let unsafe_error=json!({"schema":D3_HOST_REPLY,"id":7,"ok":false,
            "code":"C:\\\\Users\\\\private\\\\secret"});
        assert_eq!(host_reply(&unsafe_error,7).unwrap_err(),
            "CEN_D3_ORIGINAL_HOST_REJECTED");
    }

    #[test]
    fn original_d3_utf16_limits_match_russian_windows_forms(){
        // Original private Node T3 checks JS String.length, not UTF-8 bytes.
        // Russian letters must get the same 10k/1k/120 limits as Latin text.
        let task=json!({"task":"З".repeat(6000),"taskId":"task:ru-1"});
        assert!(check_bound_request(&task,"d3CreateTask").is_ok());
        let maximum=json!({"task":"Я".repeat(10000),"taskId":"task:ru-max"});
        assert!(check_bound_request(&maximum,"d3CreateTask").is_ok());
        let too_long=json!({"task":"Я".repeat(10001),"taskId":"task:ru-max"});
        assert_eq!(check_bound_request(&too_long,"d3CreateTask").unwrap_err(),
            "CEN_D3_SIGNED_TASK_TEXT_REQUIRED");
        let mut decision=json!({"packageSha256":"a".repeat(64),
            "previewDigest":"b".repeat(64),"operationId":"decision:ru",
            "decision":"REJECT","reason":"Н".repeat(850)});
        assert!(check_bound_request(&decision,"d3Decide").is_ok());
        decision["reason"]=json!("Н".repeat(1001));
        assert_eq!(check_bound_request(&decision,"d3Decide").unwrap_err(),
            "CEN_D3_EXPLICIT_DECISION_REQUIRED");
        assert!(valid_enrollment_details("workspace:ru","Организация"));
        assert!(valid_enrollment_details("workspace:ru",&"Ж".repeat(120)));
        assert!(!valid_enrollment_details("workspace:ru",&"Ж".repeat(121)));
        // Non-BMP characters occupy two JS UTF-16 code units.
        assert_eq!(original_text_len("🚀"),2);
        assert!(valid_enrollment_details("workspace:ru",&"🚀".repeat(60)));
        assert!(!valid_enrollment_details("workspace:ru",&"🚀".repeat(61)));
    }
    #[test]
    fn state_must_be_genuinely_scoped_and_not_a_test_owner(){
        let valid=json!({"schema":SCHEMA,"operation":"D3_STATE",
            "ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
            "organizationId":"org:1","productionActivation":false,
            "T3_READY":false,"activeSeats":0,
            "view":{"status":"D3_OWNER_READY","snapshot":{"product":"admin",
              "organizationId":"org:1","workspaceId":"workspace:1",
              "actorId":"person:manager","contextId":"context:one",
              "contextEpoch":4,"d3RecipientAvailable":true,
              "d3TaskIssueAvailable":true,"tasks":[],"totalTasks":0,
              "d3ApplyAvailable":false,"productionActivation":false,
              "T3_READY":false}}});
        let qualified=supported_state(&valid,"org:1","D3_STATE").unwrap();
        assert_eq!(qualified["snapshot"]["d3ApplyRecoverAvailable"],false);
        assert!(!exact_kernel_apply_capability(&qualified,"d3ApplyAccepted"));
        assert!(!exact_kernel_apply_capability(&qualified,"d3RecoverApplied"));
        assert!(exact_kernel_apply_capability(&qualified,"d3InspectAccepted"));
        let mut recovery_capable=valid.clone();
        recovery_capable["view"]["snapshot"]["d3ApplyAvailable"]=Value::Bool(true);
        recovery_capable["view"]["snapshot"]["d3ApplyRecoverAvailable"]=Value::Bool(true);
        assert_eq!(supported_state(&recovery_capable,"org:1","D3_STATE")
            .unwrap()["snapshot"]["d3ApplyRecoverAvailable"],true);
        let checked=supported_state(&recovery_capable,"org:1","D3_STATE").unwrap();
        assert!(exact_kernel_apply_capability(&checked,"d3ApplyAccepted"));
        assert!(exact_kernel_apply_capability(&checked,"d3RecoverApplied"));
        let mut no_recovery=checked.clone();
        no_recovery["snapshot"]["d3ApplyRecoverAvailable"]=Value::Bool(false);
        assert!(exact_kernel_apply_capability(&no_recovery,"d3ApplyAccepted"));
        assert!(!exact_kernel_apply_capability(&no_recovery,"d3RecoverApplied"));
        recovery_capable["view"]["snapshot"]["d3ApplyAvailable"]=Value::Bool(false);
        assert!(supported_state(&recovery_capable,"org:1","D3_STATE").is_err());
        // New installed original owners can still recover a legacy effect
        // while the independently provisioned admin partition is not ready.
        let snapshot=&mut recovery_capable["view"]["snapshot"];
        snapshot["d3ApplicationReceiptWorkspaceId"]=json!(format!("workspace:registry:{}", "a".repeat(64)));
        snapshot["d3ApplicationReceiptWorkspaceReady"]=json!(false);
        let checked=supported_state(&recovery_capable,"org:1","D3_STATE").unwrap();
        assert!(!exact_kernel_apply_capability(&checked,"d3ApplyAccepted"));
        assert!(exact_kernel_apply_capability(&checked,"d3RecoverApplied"));
        recovery_capable["view"]["snapshot"]["d3ApplyAvailable"]=json!(true);
        assert!(supported_state(&recovery_capable,"org:1","D3_STATE").is_err());
        recovery_capable["view"]["snapshot"]["d3ApplicationReceiptWorkspaceReady"]=json!(true);
        let checked=supported_state(&recovery_capable,"org:1","D3_STATE").unwrap();
        assert!(exact_kernel_apply_capability(&checked,"d3ApplyAccepted"));
        assert!(exact_kernel_apply_capability(&checked,"d3RecoverApplied"));
        recovery_capable["view"]["snapshot"]["d3ApplicationReceiptWorkspaceId"]=json!("workspace:foreign");
        assert!(supported_state(&recovery_capable,"org:1","D3_STATE").is_err());
        assert!(supported_state(&valid,"org:2","D3_STATE").is_err());
        let mut forged=valid.clone();
        forged["view"]["snapshot"]["T3_READY"]=Value::Bool(true);
        assert!(supported_state(&forged,"org:1","D3_STATE").is_err());
        forged=valid.clone();forged["ownerMode"]=Value::String("TEST_OWNER".into());
        assert!(supported_state(&forged,"org:1","D3_STATE").is_err());
        assert!(exact_binding(&valid["view"],"org:1",&json!({
            "organizationId":"org:1","workspaceId":"workspace:1",
            "actorId":"person:manager","contextId":"context:one",
            "contextEpoch":4
        })));
    }
    #[test]
    fn original_d3_actions_require_exact_identifiers_and_hashes(){
        assert!(check_bound_request(&json!({"packageSha256":"a".repeat(64)}),
            "d3Preview").is_ok());
        assert!(check_bound_request(&json!({"packageSha256":"Z".repeat(64)}),
            "d3Preview").is_err());
        assert!(check_bound_request(&json!({"packageSha256":"a".repeat(64),
            "resultOffset":4096}),"d3Preview").is_ok());
        assert!(check_bound_request(&json!({"packageSha256":"a".repeat(64),
            "resultOffset":-1}),"d3Preview").is_err());
        assert!(check_bound_request(&json!({"packageSha256":"a".repeat(64),
            "resultOffset":100001}),"d3Preview").is_err());
        assert!(check_bound_request(&json!({"task":"Подготовить смету",
            "taskId":"task:11111111-2222-3333-4444-555555555555"}),
            "d3CreateTask").is_ok());
        assert!(check_bound_request(&json!({"taskId":"task:11111111"}),
            "d3TaskReadback").is_ok());
        assert!(check_bound_request(&json!({"task":"Подготовить смету"}),
            "d3CreateTask").is_err());
        assert!(check_bound_request(&json!({"task":"  "}),
            "d3CreateTask").is_err());
        assert!(check_bound_request(&json!({"taskId":"task:one"}),
            "d3ExportTask").is_ok());
        assert!(check_bound_request(&json!({"decision":"ACCEPT",
            "operationId":"decision:one","packageSha256":"a".repeat(64),
            "previewDigest":"b".repeat(64)}),"d3Decide").is_ok());
        assert!(check_bound_request(&json!({"acceptanceId":"c".repeat(64),
            "revisionIds":["d".repeat(64),"d".repeat(64)]}),
            "d3ApplyAccepted").is_err());
    }
    #[test]
    fn independent_employee_commands_require_original_key_and_scope(){
        let record=json!({"subjectId":"person:worker","environment":"PRODUCTION",
          "publicKey":"-----BEGIN PUBLIC KEY-----known-----END PUBLIC KEY-----",
          "status":"ACTIVE","uses":["PROOF"],"notBefore":"2026-11-16T00:00:00Z",
          "expiresAt":"2026-12-16T00:00:00Z"});
        assert!(check_bound_request(&json!({}),"d3EmployeeBootstrapProfile").is_ok());
        assert!(check_bound_request(&json!({"organizationId":"org:foreign"}),"d3EmployeeBootstrapProfile").is_err());
        assert!(check_bound_request(&json!({}),"d3EmployeeRegistryReadback").is_ok());
        assert!(check_bound_request(&json!({"confirmed":true}),
            "d3EmployeeRegistryInitialize").is_ok());
        assert!(check_bound_request(&json!({"confirmed":false}),
            "d3EmployeeRegistryInitialize").is_err());
        let args=json!({"employeePersonId":"person:worker",
            "credentialKeyId":"key:worker","keyRecord":record});
        assert!(check_bound_request(&args,"d3EmployeeCredentialBegin").is_ok());
        let mut poisoned=args.clone();
        poisoned["keyRecord"]["privateKeyPem"]=json!("FORBIDDEN");
        assert!(check_bound_request(&poisoned,"d3EmployeeCredentialBegin").is_err());
        poisoned=args.clone();
        poisoned["keyRecord"]["subjectId"]=json!("person:manager");
        assert!(check_bound_request(&poisoned,"d3EmployeeCredentialBegin").is_err());
        let proof=json!({"schema":"IWXA_T3_ACCESS_SIGNED/1",
            "keyId":"key:worker","payload":{"kind":"PROOF"}});
        let admit=json!({"employeePersonId":"person:worker",
            "credentialKeyId":"key:worker","admissionId":"admission:one",
            "employeeProof":proof});
        assert!(check_bound_request(&admit,"d3EmployeeCredentialAdmit").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "credentialKeyId":"key:worker","admissionId":"admission:one"}),
            "d3EmployeeCredentialCancel").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "credentialKeyId":"key:worker"}),
            "d3EmployeeCredentialCancel").is_err());
        let mut wrong=admit.clone();
        wrong["employeeProof"]["keyId"]=json!("key:manager");
        assert!(check_bound_request(&wrong,"d3EmployeeCredentialAdmit").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "credentialKeyId":"key:worker"}),"d3EmployeeCredentialRead").is_ok());
        assert!(check_bound_request(&json!({"enrollmentId":"enrollment:one",
            "employeePersonId":"person:worker","credentialKeyId":"key:worker",
            "employeeProof":proof}),"d3EmployeeComplete").is_ok());
        assert!(check_bound_request(&json!({"enrollmentId":"enrollment:one",
            "employeePersonId":"person:worker","credentialKeyId":"key:manager",
            "employeeProof":proof}),"d3EmployeeComplete").is_err());
        assert!(check_bound_request(&json!({"enrollmentId":"enrollment:one",
            "employeePersonId":"person:worker"}),"d3EmployeeCancel").is_ok());
        assert!(check_bound_request(&json!({"enrollmentId":"enrollment:one"}),
            "d3EmployeeCancel").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one"}),"d3EmployeeRead").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one"}),"d3EmployeeExportInvite").is_ok());
        let management=json!({"employeePersonId":"person:worker","enrollmentId":"enrollment:one",
            "groups":["review"],"ttlSeconds":900,"expectedRegistryDigest":"a".repeat(64),"confirmed":true});
        assert!(check_bound_request(&management,"d3EmployeeManagementRightsIssue").is_ok());
        let mut invalid=management.clone();
        invalid["groups"]=json!(["review","review"]);
        assert!(check_bound_request(&invalid,"d3EmployeeManagementRightsIssue").is_err());
        invalid["groups"]=json!(["access"]);
        assert!(check_bound_request(&invalid,"d3EmployeeManagementRightsIssue").is_err());
        invalid=management.clone();invalid["confirmed"]=json!(false);
        assert!(check_bound_request(&invalid,"d3EmployeeManagementRightsIssue").is_err());
        let management_export=json!({"employeePersonId":"person:worker","enrollmentId":"enrollment:one",
            "includeManagementRights":true,"expectedManagementRegistryDigest":"a".repeat(64)});
        assert!(check_bound_request(&management_export,"d3EmployeeExportInvite").is_ok());
        let mut bad_export=management_export.clone();
        bad_export["includeManagementRights"]=json!(false);
        assert!(check_bound_request(&bad_export,"d3EmployeeExportInvite").is_err());
        bad_export=management_export.clone();
        bad_export.as_object_mut().unwrap().remove("expectedManagementRegistryDigest");
        assert!(check_bound_request(&bad_export,"d3EmployeeExportInvite").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","confirmed":true}),
            "d3EmployeeWorkspaceGrantIssue").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","confirmed":false}),
            "d3EmployeeWorkspaceGrantIssue").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","confirmed":true,"returnExport":true}),
            "d3EmployeeWorkspaceGrantIssue").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","confirmed":true,"returnExport":"yes"}),
            "d3EmployeeWorkspaceGrantIssue").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one"}),
            "d3EmployeeWorkspaceGrantReadback").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","confirmed":true}),
            "d3EmployeeTaskGrantIssue").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","confirmed":false}),
            "d3EmployeeTaskGrantIssue").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one"}),
            "d3EmployeeTaskGrantReadback").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker"}),
            "d3EmployeeExportInvite").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","taskId":"task:one",
            "task":"Source supplier receipt","confirmed":true}),"d3EmployeeCreateTask").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","taskId":"task:two"}),
            "d3EmployeeTaskReadback").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","taskId":"task:two",
            "confirmed":true}),"d3EmployeeRecoverOrphanTask").is_ok());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","taskId":"task:two"}),
            "d3EmployeeRecoverOrphanTask").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","taskId":"task:two/foreign",
            "confirmed":true}),"d3EmployeeRecoverOrphanTask").is_err());
        assert!(check_bound_request(&json!({"employeePersonId":"person:worker",
            "enrollmentId":"enrollment:one","taskId":"task:two",
            "task":"  "}),"d3EmployeeCreateTask").is_err());
        let mut absent=json!({"snapshot":{"d3EmployeeEnrollmentAvailable":false}});
        assert!(!exact_kernel_apply_capability(&absent,"d3EmployeeBegin"));
        assert!(!exact_kernel_apply_capability(&absent,"d3EmployeeBootstrapProfile"));
        absent["snapshot"]["d3EmployeeEnrollmentAvailable"]=Value::Bool(true);
        assert!(exact_kernel_apply_capability(&absent,"d3EmployeeBegin"));
        assert!(exact_kernel_apply_capability(&absent,"d3EmployeeBootstrapProfile"));
    }
    #[test]
    fn first_kernel_apply_requires_original_committed_object_event_and_result(){
        let effect="a".repeat(64);
        let accepted="b".repeat(64);
        let revision="c".repeat(64);
        let view=json!({"snapshot":{"workspaceId":"workspace:1",
            "organizationId":"org:1"}});
        let selection=json!({"acceptanceId":accepted,
            "revisionIds":[revision]});
        let object_id=format!("result:applied:{effect}");
        let mut result=json!({
            "kernelWriteReadback":"CONFIRMED",
            "reconciliationLedgerSync":"OWNER_FOLLOWUP_REQUIRED",
            "externalProductAcceptance":"NOT_ACCEPTED",
            "originalKernelReceipt":{
                "workspace_id":"workspace:1",
                "object":{"workspace_id":"workspace:1",
                    "object_id":object_id,"revision":1,
                    "schema_id":"iwxa.admin.applied-results"},
                "event":{"event_id":"event:original-1",
                    "workspace_id":"workspace:1",
                    "object_id":format!("result:applied:{effect}"),
                    "revision":1,
                    "event_type":"iwxa.admin.result.applied",
                    "idempotency_key":effect,
                    "payload":{"reconciliation_acceptance_id":accepted,
                        "reconciliation_revision_ids":[revision]}}
            },
            "originalKernelReadback":{"object":{
                "workspace_id":"workspace:1",
                "object_id":format!("result:applied:{effect}"),
                "revision":1,"schema_id":"iwxa.admin.applied-results",
                "schema_version":"1.0.0",
                "data":{"schema":"IWXA_T3_ADMIN_APPLIED_RESULTS/1",
                    "records":[{"acceptanceId":accepted,
                        "resultRevisionId":revision,
                        "workspaceId":"workspace:1","organizationId":"org:1",
                        "result":"Результат принят"}]}}}
        });
        result["originalEventReadback"]=result["originalKernelReceipt"]["event"].clone();
        assert!(verify_kernel_apply(&result,&selection,&view).is_ok());
        let mut partition_view=view.clone();
        let partition=json!(format!("workspace:registry:{}", "7".repeat(64)));
        partition_view["snapshot"]["d3ApplicationReceiptWorkspaceId"]=partition.clone();
        partition_view["snapshot"]["d3ApplicationReceiptWorkspaceReady"]=json!(true);
        // New APPLY must never write another receipt into the business scope.
        assert!(verify_kernel_apply(&result,&selection,&partition_view).is_err());
        let mut partition_result=result.clone();
        partition_result["originalKernelReceipt"]["workspace_id"]=partition.clone();
        partition_result["originalKernelReceipt"]["object"]["workspace_id"]=partition.clone();
        partition_result["originalKernelReceipt"]["event"]["workspace_id"]=partition.clone();
        partition_result["originalKernelReadback"]["object"]["workspace_id"]=partition.clone();
        partition_result["originalEventReadback"]["workspace_id"]=partition.clone();
        assert!(verify_kernel_apply(&partition_result,&selection,&partition_view).is_ok());
        partition_result["originalKernelReadback"]["object"]["data"]["records"][0]["workspaceId"]=partition.clone();
        assert!(verify_kernel_apply(&partition_result,&selection,&partition_view).is_err());
        partition_result["originalKernelReadback"]["object"]["data"]["records"][0]["workspaceId"]=json!("workspace:1");
        partition_view["snapshot"]["d3ApplicationReceiptWorkspaceReady"]=json!(false);
        assert!(verify_kernel_apply(&partition_result,&selection,&partition_view).is_err());
        partition_view["snapshot"]["d3ApplicationReceiptWorkspaceReady"]=json!(true);
        partition_result["originalEventReadback"]["workspace_id"]=json!(format!("workspace:registry:{}", "8".repeat(64)));
        assert!(verify_kernel_apply(&partition_result,&selection,&partition_view).is_err());
        let original_event=result["originalEventReadback"].clone();
        result["originalEventReadback"]=Value::Null;
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
        result["originalEventReadback"]=original_event.clone();
        result["originalEventReadback"]["event_id"]=json!("event:foreign");
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
        result["originalEventReadback"]=original_event.clone();
        result["originalEventReadback"]["payload"]
            ["reconciliation_acceptance_id"]=json!("f".repeat(64));
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
        result["originalEventReadback"]=original_event;
        assert!(verify_kernel_apply(&result,&selection,&view).is_ok());
        result["originalKernelReceipt"]["event"]["idempotency_key"]
            =json!("d".repeat(64));
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
        result["originalKernelReceipt"]["event"]["idempotency_key"]
            =json!(effect);
        result["originalKernelReadback"]["object"]["data"]["records"][0]
            ["resultRevisionId"]=json!("e".repeat(64));
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
        result["originalKernelReadback"]["object"]["data"]["records"][0]
            ["resultRevisionId"]=selection["revisionIds"][0].clone();
        result["originalKernelReceipt"]["event"]["payload"]
            ["reconciliation_acceptance_id"]=json!("f".repeat(64));
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
        result["originalKernelReceipt"]["event"]["payload"]
            ["reconciliation_acceptance_id"]=selection["acceptanceId"].clone();
        result["originalKernelReadback"]["object"]["workspace_id"]
            =json!("workspace:foreign");
        assert!(verify_kernel_apply(&result,&selection,&view).is_err());
    }
    #[test]
    fn recovery_requires_exact_original_event_object_and_acceptance_proof(){
        let digest="a".repeat(64);
        let accepted="c".repeat(64);
        let revision="d".repeat(64);
        let input=json!({"acceptanceId":accepted,"revisionIds":[revision]});
        let view=json!({"snapshot":{"workspaceId":"workspace:1",
            "organizationId":"org:1"}});
        let mut result=json!({
            "status":"ORIGINAL_KERNEL_APPLY_READBACK_CONFIRMED",
            "effectKey":digest,"kernelWriteReadback":"CONFIRMED",
            "automaticRetryAllowed":false,
            "externalProductAcceptance":"NOT_ACCEPTED",
            "originalKernelReadback":{"object":{
                "workspace_id":"workspace:1",
                "object_id":format!("result:applied:{digest}"),
                "revision":1,"schema_id":"iwxa.admin.applied-results",
                "schema_version":"1.0.0",
                "data":{"schema":"IWXA_T3_ADMIN_APPLIED_RESULTS/1",
                    "records":[{"acceptanceId":accepted,
                        "resultRevisionId":revision,
                        "workspaceId":"workspace:1","organizationId":"org:1",
                        "result":"Подписанный результат"}]}}},
            "originalEventReadback":{"workspace_id":"workspace:1",
                "event_id":"event:1","event_type":"iwxa.admin.result.applied",
                "object_id":format!("result:applied:{digest}"),
                "revision":1,"idempotency_key":digest,
                "payload":{"reconciliation_acceptance_id":accepted,
                    "reconciliation_revision_ids":[revision]}}
        });
        assert!(verify_kernel_recovery(&result,&input,&view).is_ok());
        let mut partition_view=view.clone();
        let partition=json!(format!("workspace:registry:{}", "7".repeat(64)));
        partition_view["snapshot"]["d3ApplicationReceiptWorkspaceId"]=partition.clone();
        partition_view["snapshot"]["d3ApplicationReceiptWorkspaceReady"]=json!(false);
        assert!(verify_kernel_recovery(&result,&input,&partition_view).is_ok());
        let mut separated=result.clone();
        separated["originalKernelReadback"]["object"]["workspace_id"]=partition.clone();
        separated["originalEventReadback"]["workspace_id"]=partition.clone();
        assert!(verify_kernel_recovery(&separated,&input,&partition_view).is_ok());
        separated["originalKernelReadback"]["object"]["workspace_id"]=json!(format!("workspace:registry:{}", "8".repeat(64)));
        assert!(verify_kernel_recovery(&separated,&input,&partition_view).is_err());
        result["originalEventReadback"]["idempotency_key"]=json!("b".repeat(64));
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result["originalEventReadback"]["idempotency_key"]=json!(digest);
        result["originalEventReadback"]["payload"]["reconciliation_acceptance_id"]
            =json!("d".repeat(64));
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result["originalEventReadback"]["payload"]["reconciliation_acceptance_id"]
            =json!(accepted);
        result["originalKernelReadback"]["object"]["workspace_id"]=json!("workspace:other");
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result["originalKernelReadback"]["object"]["workspace_id"]=json!("workspace:1");
        assert!(verify_kernel_recovery(&result,&input,&view).is_ok());
        // A superficially matching event must not turn an unrelated
        // Object or altered accepted Result into a successful recovery.
        let canonical=result.clone();
        result["originalKernelReadback"]["object"]["object_id"]=json!("object:foreign");
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result=canonical.clone();
        result["originalKernelReadback"]["object"]["schema_id"]=json!("other");
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result=canonical.clone();
        result["originalKernelReadback"]["object"]["data"]["records"][0]
            ["resultRevisionId"]=json!("f".repeat(64));
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result=canonical.clone();
        result["originalKernelReadback"]["object"]["data"]["records"][0]
            ["organizationId"]=json!("org:other");
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result=canonical.clone();
        result["originalEventReadback"]["event_type"]=json!("other");
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result=canonical.clone();
        result["originalKernelReadback"]["object"]["revision"]=json!(2);
        assert!(verify_kernel_recovery(&result,&input,&view).is_err());
        result=canonical;
        let unknown=json!({"status":"OUTCOME_UNKNOWN","effectKey":digest,
            "kernelWriteReadback":"NOT_CONFIRMED","automaticRetryAllowed":false});
        assert!(verify_kernel_recovery(&unknown,&input,&view).is_ok());
        let mut forged=unknown.clone();
        forged["originalEventReadback"]=json!({"event_id":"event:fake"});
        assert!(verify_kernel_recovery(&forged,&input,&view).is_err());
    }
}

#[cfg(test)]
mod management_inventory_boundary_tests{
    use super::*;
    #[test]
    fn management_inventory_exact_paging_and_scope(){
        let operation="d3ManagementTaskInventory";
        let input=json!({"offset":0,"expectedCatalogDigest":null});
        assert!(management_task_input(operation,&input));
        assert!(!management_task_input(operation,&json!({"offset":-1,"expectedCatalogDigest":null})));
        assert!(!management_task_input(operation,&json!({"offset":0,"expectedCatalogDigest":null,"actorId":"person:other"})));
        let binding=json!({"organizationId":"org:one","workspaceId":"workspace:one","actorId":"person:manager",
            "contextId":"context:one","contextEpoch":1});
        let result=json!({"schema":"IWXA_T3_MANAGEMENT_TASK_INVENTORY/1",
            "catalogDigest":"a".repeat(64),"offset":0,"total":2,
            "originalReadback":true,"taskDelivered":false,"executionStateVerified":false,
            "status":"CURRENT_LOCAL_READBACK","nextOffset":null,
            "organizationId":binding["organizationId"],"workspaceId":binding["workspaceId"],
            "actorId":binding["actorId"],"contextId":binding["contextId"],"contextEpoch":binding["contextEpoch"],
            "rows":[{"taskId":"task:one","status":"SIGNED_TASK_PERSISTED_NOT_DELIVERED",
                "recipientId":"person:worker","title":"Работа","taskRevisionId":"b".repeat(64),"packageSha256":"c".repeat(64)},
                {"taskId":"task:two","status":"HOLD"}]});
        let reply=json!({"schema":SCHEMA,"operation":"D3_ACTION","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
            "organizationId":"org:one","productionActivation":false,"T3_READY":false,"activeSeats":0,"result":result});
        assert!(management_task_result(&reply,&binding,operation,&input).is_ok());
        for (key,value) in [("taskDelivered",json!(true)),("executionStateVerified",json!(true)),
            ("actorId",json!("person:other")),("nextOffset",json!(2)),("total",json!(3))]{
            let mut bad=reply.clone();bad["result"][key]=value;
            assert!(management_task_result(&bad,&binding,operation,&input).is_err());
        }
        let mut bad=reply.clone();bad["result"]["rows"][1]["title"]=json!("Непроверенный текст");
        assert!(management_task_result(&bad,&binding,operation,&input).is_err());
        let mut bad=reply.clone();bad["result"]["rows"][1]["taskId"]=json!("task:one");
        assert!(management_task_result(&bad,&binding,operation,&input).is_err());
        let mut changed=reply.clone();changed["result"]["status"]=json!("SOURCE_CHANGED");
        changed["result"]["rows"]=json!([]);
        assert!(management_task_result(&changed,&binding,operation,&input).is_ok());
        assert!(management_task_result(&reply,&binding,operation,
            &json!({"offset":0,"expectedCatalogDigest":"f".repeat(64)})).is_err());
    }
    #[test]
    fn management_inventory_native_bootstrap_does_not_offer_workspace_read(){
        let view=json!({"status":"D3_HOLDER_READY","snapshot":{
            "product":"admin","holderMode":true,"d3RecipientAvailable":false,"T3_READY":false,
            "managementWorkspaceAvailable":false,"managementApplicationConnectAvailable":true,
            "originalControlEpoch":1,"originalControlOrigin":"http://127.0.0.1:32100",
            "originalIsolatedWorkspaceUrl":format!("http://127.0.0.1:32101/workspace/isolated-signed-workspace.html#{}","a".repeat(48))
        }});
        assert!(original_signed_workspace_origins(&view).is_ok());
        let public=public_management_holder_state(view.clone(),false);
        assert_eq!(public["workspaceAvailable"],false);
        assert_eq!(public["applicationConnectAvailable"],true);
        assert_eq!(public["workspaceVisible"],false);
        let mut denied=view;denied["snapshot"]["managementApplicationConnectAvailable"]=json!(false);
        assert!(original_signed_workspace_origins(&denied).is_err());
    }
}

#[cfg(test)]
mod management_decision_export_tests{
    use super::*;
    #[test]
    fn signed_decision_export_requires_exact_terminal_selection_and_native_readback(){
        let op="d3ManagementResultDecisionExport";
        let input=json!({"packageSha256":"a".repeat(64),"acceptanceId":"b".repeat(64),
            "resultRevisionId":"c".repeat(64),"decisionState":"ACCEPTED","confirmed":true});
        assert!(management_result_input(op,&input));
        let mut bad=input.clone();bad["decisionState"]=json!("PENDING");
        assert!(!management_result_input(op,&bad));
        let mut bad=input.clone();bad["confirmed"]=json!(false);
        assert!(!management_result_input(op,&bad));
        let mut bad=input.clone();bad["recipientId"]=json!("person:other");
        assert!(!management_result_input(op,&bad));
        let binding=json!({"organizationId":"org:one","workspaceId":"workspace:one","actorId":"person:manager",
            "contextId":"context:one","contextEpoch":1});
        let result=json!({"schema":"IWXA_T3_MANAGEMENT_DECISION_EXPORT/1",
            "taskId":"task:one","taskRevisionId":"d".repeat(64),"resultRevisionId":input["resultRevisionId"],
            "executorId":"person:worker","managerPersonId":binding["actorId"],
            "organizationId":binding["organizationId"],"workspaceId":binding["workspaceId"],
            "transferId":"transfer:one","packageSha256":input["packageSha256"],"reviewGrantId":"grant:review",
            "externalContextCoreApplied":false,"companyWideDecisionVerified":false,
            "acceptanceId":input["acceptanceId"],"decisionState":input["decisionState"],"ackId":"ack:one",
            "acknowledgmentDigest":"e".repeat(64),"acknowledgmentPackageSha256":"f".repeat(64),
            "signatureVerified":true,"decisionDelivered":false,"originalReadback":true,
            "status":"SIGNED_DECISION_EXPORTED_NOT_DELIVERED","bytes":1234,
            "actorId":binding["actorId"],"contextId":binding["contextId"],"contextEpoch":binding["contextEpoch"]});
        let reply=json!({"schema":SCHEMA,"operation":"D3_ACTION","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
            "organizationId":"org:one","productionActivation":false,"T3_READY":false,"activeSeats":0,"result":result});
        assert!(management_result_readback(&reply,&binding,op,&input).is_ok());
        for (key,value) in [("decisionDelivered",json!(true)),("signatureVerified",json!(false)),
            ("managerPersonId",json!("person:other")),("resultRevisionId",json!("9".repeat(64))),
            ("decisionState",json!("REJECTED")),("externalContextCoreApplied",json!(true)),
            ("acknowledgmentDigest",json!("bad")),("bytes",json!(0))]{
            let mut altered=reply.clone();altered["result"][key]=value;
            assert!(management_result_readback(&altered,&binding,op,&input).is_err());
        }
    }
}

#[cfg(test)]
mod corporate_seat_boundary_tests{
    use super::*;
    #[test]
    fn seat_actions_require_exact_snapshot_and_human_confirmation(){
        let mut command=json!({"kind":"ASSIGN","confirmed":true,"commandId":"seat:one",
            "expectedRegistryDigest":"a".repeat(64),"expectedLicenseDigest":"b".repeat(64),
            "employeePersonId":"person:worker","enrollmentId":"enrollment:one","fromGrantId":null});
        assert!(check_bound_request(&command,"d3EmployeeSeatChange").is_ok());
        command["confirmed"]=json!(false);
        assert!(check_bound_request(&command,"d3EmployeeSeatChange").is_err());
        command["confirmed"]=json!(true);
        command["managerGrantId"]=json!("grant:forged");
        assert!(check_bound_request(&command,"d3EmployeeSeatChange").is_err());
        command.as_object_mut().unwrap().remove("managerGrantId");
        command["kind"]=json!("RELEASE");
        command["expectedLicenseDigest"]=Value::Null;
        command["fromGrantId"]=json!("grant:seat:one");
        command["employeePersonId"]=Value::Null;
        command["enrollmentId"]=Value::Null;
        assert!(check_bound_request(&command,"d3EmployeeSeatChange").is_ok());
        assert!(check_bound_request(&json!({"offset":64,"employeeOffset":128}),"d3EmployeeSeatView").is_ok());
        command.as_object_mut().unwrap().remove("confirmed");
        assert!(check_bound_request(&command,"d3EmployeeSeatCommandReadback").is_ok());
        assert!(check_bound_request(&command,"d3EmployeeSeatChange").is_err());
        assert!(check_bound_request(&json!({"offset":-1}),"d3EmployeeSeatView").is_err());
        assert!(check_bound_request(&json!({"confirmed":true,"expectedRegistryDigest":"a".repeat(64)}),
            "d3EmployeeSeatPolicyEnable").is_ok());
        assert!(!exact_kernel_apply_capability(&json!({"snapshot":{"d3EmployeeEnrollmentAvailable":true}}),
            "d3EmployeeSeatChange"));
    }
    #[test]
    fn seat_receipt_must_match_original_scope_and_operation(){
        let observed=json!({"snapshot":{"workspaceId":"workspace:one"}});
        let view=json!({"schema":"IWXA_T3_ORIGINAL_CORPORATE_SEAT_VIEW/1",
            "organizationId":"org:one","workspaceId":"workspace:one","originalReadback":true,
            "productionActivation":false,"registryDigest":"a".repeat(64),
            "seatPolicyReady":true,"reservedSeats":1,"assignments":[],"assignmentOffset":0,
            "eligibleEmployees":[],"employeeOffset":0});
        assert!(verify_corporate_seat_readback(&view,&json!({}),"d3EmployeeSeatView","org:one",&observed).is_ok());
        let mut receipt=json!({"originalReadback":true,"outcome":"COMMITTED","commandId":"seat:one",
            "grantId":"grant:seat:one","releasedGrantId":null,"view":view});
        let command=json!({"commandId":"seat:one","kind":"ASSIGN","fromGrantId":null});
        assert!(verify_corporate_seat_readback(&receipt,&command,"d3EmployeeSeatChange","org:one",&observed).is_ok());
        receipt["commandId"]=json!("seat:other");
        assert!(verify_corporate_seat_readback(&receipt,&command,"d3EmployeeSeatChange","org:one",&observed).is_err());
    }
}

#[cfg(test)]
mod management_receipt_workspace_tests{
    use super::*;
    #[test]
    fn management_workspace_provision_is_exact_and_does_not_claim_apply(){
        let read="d3ManagementResultWorkspaceReadback";
        let write="d3ManagementResultWorkspaceInitialize";
        assert!(management_result_input(read,&json!({})));
        assert!(management_result_input(write,&json!({"confirmed":true})));
        assert!(!management_result_input(write,&json!({"confirmed":false})));
        assert!(!management_result_input(write,&json!({"confirmed":true,"workspaceId":"other"})));
        let binding=json!({"organizationId":"org:one","workspaceId":"workspace:one",
            "actorId":"person:manager","contextId":"context:one","contextEpoch":1});
        let result=json!({"schema":"IWXA_T3_MANAGEMENT_PROVISION_READBACK/1","status":"READY",
            "workspaceId":binding["workspaceId"],"receiptWorkspaceId":format!("workspace:registry:{}","a".repeat(64)),
            "originalKernelReadback":true,"createDispatched":false,"automaticRetryAllowed":false,
            "registryInitialized":false,"resultApplied":false,"companyWideDecisionVerified":false,
            "externalContextCoreApplied":false,"organizationId":binding["organizationId"],
            "actorId":binding["actorId"],"contextId":binding["contextId"],"contextEpoch":binding["contextEpoch"]});
        let reply=json!({"schema":SCHEMA,"operation":"D3_ACTION","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
            "organizationId":"org:one","productionActivation":false,"T3_READY":false,"activeSeats":0,"result":result});
        assert!(management_result_readback(&reply,&binding,read,&json!({})).is_ok());
        for (k,v) in [("registryInitialized",json!(true)),("resultApplied",json!(true)),
          ("automaticRetryAllowed",json!(true)),("receiptWorkspaceId",json!("workspace:one")),
          ("actorId",json!("person:other")),("createDispatched",json!(true))]{
            let mut bad=reply.clone();bad["result"][k]=v;
            assert!(management_result_readback(&bad,&binding,read,&json!({})).is_err());
        }
        let mut unknown=reply.clone();unknown["result"]["status"]=json!("OUTCOME_UNKNOWN");
        unknown["result"]["createDispatched"]=json!(true);
        unknown["result"]["originalKernelReadback"]=json!(false);
        assert!(management_result_readback(&unknown,&binding,write,&json!({"confirmed":true})).is_ok());
        assert!(management_result_readback(&unknown,&binding,read,&json!({})).is_err());
    }
}

#[cfg(test)]
mod management_workspace_result_receive_tests{
    use super::*;
    #[test]
    fn original_workspace_result_receive_requires_exact_selected_artifact(){
        let op="d3ManagementResultWorkspaceReceive";
        let input=json!({"taskId":"task:one","taskRevisionId":"a".repeat(64),
          "taskPackageSha256":"b".repeat(64),"executorId":"person:employee",
          "objectId":format!("company:work:{}","c".repeat(64)),"artifactSha256":"d".repeat(64)});
        assert!(management_result_input(op,&input));
        for (key,value) in [("taskId",json!("other")),("taskRevisionId",json!("bad")),
            ("taskPackageSha256",json!("bad")),("objectId",json!("foreign")),("artifactSha256",json!("bad"))]{
            let mut bad=input.clone();bad[key]=value;
            assert!(!management_result_input(op,&bad));
        }
        let mut bad=input.clone();bad["confirmed"]=json!(true);
        assert!(!management_result_input(op,&bad));
    }
}

#[cfg(test)]
mod management_business_intake_tests{
    use super::*;
    fn fixture()->Value{
        let org="org:test";let ws="workspace:test";
        let expires="2026-11-30T12:00:00.000Z";
        let row=|kind:&str,id:&str,action:&str,purpose:&str|json!({"kind":kind,"grantId":id,
            "actions":[action],"resources":[ws],"purposes":[purpose],"expiresAt":expires});
        let holder=json!({"schema":"IWXA_T3_ORIGINAL_MANAGEMENT_HOLDER_SESSION/1",
          "organizationId":org,"organizationName":"Organization","workspaceId":ws,
          "personId":"person:manager","personName":"Manager","credentialKeyId":"key:manager",
          "contextId":"context:test:management:2","contextEpoch":2,
          "groupStates":{"observe":"SIGNED_ACTIVE","issue":"NOT_RECEIVED","review":"NOT_RECEIVED",
            "apply":"NOT_RECEIVED","provision":"NOT_RECEIVED","receive":"SIGNED_ACTIVE"},
          "grants":[row("management-workspace-read","grant:read","workspace.read","workspace.read"),
            row("management-activity-read","grant:activity","activity.read","activity.read"),
            row("management-business-create","grant:business-create","workspace.create","workspace.onboarding"),
            row("management-workspace-import","grant:business-import","workspace.exchange.import","workspace.exchange.import")],
          "originalReadback":true,"independentHolder":true,"authorizationEstablished":false,
          "productionActivation":false,"holderProofVerified":true,"holderProofValidUntil":expires});
        json!({"schema":SCHEMA,"operation":"D3_STATE","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
          "organizationId":org,"productionActivation":false,"T3_READY":false,"activeSeats":0,
          "view":{"status":"D3_HOLDER_READY","snapshot":{"product":"admin","holderMode":true,
            "organizationId":org,"workspaceId":ws,"actorId":"person:manager","contextId":"context:test:management:2",
            "contextEpoch":2,"d3RecipientAvailable":false,"d3TaskIssueAvailable":false,"d3InspectAvailable":false,
            "d3ApplyAvailable":false,"d3ApplyRecoverAvailable":false,"productionActivation":false,"T3_READY":false,
            "originalKernelAttached":false,"managementInvitationReceived":true,"managementWorkspaceAvailable":true,
            "managementBusinessReceiveAvailable":true,"managementHolder":holder}}})
    }
    #[test]
    fn management_intake_exact_grants_and_scope_are_independent(){
        let ok=fixture();assert!(management_holder_view(&ok,"org:test").is_ok());
        let mut bad=ok.clone();bad["view"]["snapshot"]["managementHolder"]["grants"][3]["actions"]=json!(["object.write"]);
        assert!(management_holder_view(&bad,"org:test").is_err());
        let mut bad=ok.clone();bad["view"]["snapshot"]["managementHolder"]["grants"][3]["resources"]=json!(["workspace:foreign"]);
        assert!(management_holder_view(&bad,"org:test").is_err());
        let mut bad=ok.clone();bad["view"]["snapshot"]["managementHolder"]["grants"].as_array_mut().unwrap().pop();
        assert!(management_holder_view(&bad,"org:test").is_err());
        let mut old=ok.clone();
        let s=&mut old["view"]["snapshot"];
        s.as_object_mut().unwrap().remove("managementBusinessReceiveAvailable");
        let h=&mut s["managementHolder"];
        h["groupStates"].as_object_mut().unwrap().remove("receive");
        h["grants"].as_array_mut().unwrap().truncate(2);
        assert!(management_holder_view(&old,"org:test").is_ok());
        let mut bad=old.clone();bad["view"]["snapshot"]["managementBusinessReceiveAvailable"]=json!(true);
        assert!(management_holder_view(&bad,"org:test").is_err());
        let mut receive_only=ok.clone();let s=&mut receive_only["view"]["snapshot"];
        s["managementWorkspaceAvailable"]=json!(false);s["managementBusinessReceiveAvailable"]=json!(false);
        let h=&mut s["managementHolder"];h["groupStates"]["observe"]=json!("NOT_RECEIVED");
        h["grants"].as_array_mut().unwrap().drain(0..2);
        assert!(management_holder_view(&receive_only,"org:test").is_ok());
        receive_only["view"]["snapshot"]["managementBusinessReceiveAvailable"]=json!(true);
        assert!(management_holder_view(&receive_only,"org:test").is_err());
    }
}

#[cfg(test)]
mod management_full_rights_tests{
    use super::*;
    #[test]
    fn all_six_management_groups_and_eight_invitation_grants_are_admitted(){
        let groups:Vec<&str>=MANAGEMENT_GROUP_SIZES.iter().filter(|(name,_)|*name!="observeAssigned").map(|(name,_)|*name).collect();
        let ids:Vec<String>=(0..8).map(|i|format!("grant:management:{}",i)).collect();
        assert_eq!(MAX_MANAGEMENT_GRANTS,8);
        let issue=json!({"employeePersonId":"person:worker","enrollmentId":"enrollment:one",
            "groups":groups,"ttlSeconds":900,"expectedRegistryDigest":"a".repeat(64),"confirmed":true});
        assert!(check_bound_request(&issue,"d3EmployeeManagementRightsIssue").is_ok());
        let mut assigned=issue.clone();assigned["groups"]=json!(["observeAssigned","issue","review"]);
        assert!(check_bound_request(&assigned,"d3EmployeeManagementRightsIssue").is_ok());
        for bad_groups in [json!(["observe","observeAssigned"]),json!(["observe","issue","review","apply","provision","receive","other"]),
            json!(["observe","issue","review","apply","provision","provision"]),json!([])]{
            let mut bad=issue.clone();bad["groups"]=bad_groups;
            assert!(check_bound_request(&bad,"d3EmployeeManagementRightsIssue").is_err());
        }
        let input=json!({"employeePersonId":"person:worker","enrollmentId":"enrollment:one",
            "includeManagementRights":true,"expectedManagementRegistryDigest":"a".repeat(64)});
        let observed=json!({"snapshot":{"workspaceId":"workspace:test"}});
        let receipt=json!({"schema":"IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1",
            "state":"SIGNED_INVITATION_EXPORTED_NOT_DELIVERED","employeePersonId":"person:worker",
            "recipientId":"person:worker","enrollmentId":"enrollment:one","workspaceId":"workspace:test",
            "managementRegistryDigest":"a".repeat(64),"managementRightsIncluded":true,"independentManagementSession":false,
            "originalSigned":true,"originalKernelReadback":true,"invitationDelivered":false,"automaticTransfer":false,
            "packageSha256":"b".repeat(64),"bytes":1024,"statusSequence":8,"managementGrantIds":ids});
        assert!(verify_management_invitation_readback(&receipt,&input,&observed).is_ok());
        // The original export also permits a signed empty management update
        // for an ordinary worker whose management attachments were withdrawn.
        // The holder-only invitation path separately requires active rights.
        let mut withdrawn=receipt.clone();withdrawn["managementGrantIds"]=json!([]);
        assert!(verify_management_invitation_readback(&withdrawn,&input,&observed).is_ok());
        for invalid in [json!((0..9).map(|i|format!("grant:management:{}",i)).collect::<Vec<_>>()),
            json!(["grant:duplicate","grant:duplicate"]),json!(["invalid id"])]{
            let mut bad=receipt.clone();bad["managementGrantIds"]=invalid;
            assert!(verify_management_invitation_readback(&bad,&input,&observed).is_err());
        }
        let mut bad=receipt.clone();bad["managementRegistryDigest"]=json!("c".repeat(64));
        assert!(verify_management_invitation_readback(&bad,&input,&observed).is_err());
        let mut bad=receipt.clone();bad["recipientId"]=json!("person:foreign");
        assert!(verify_management_invitation_readback(&bad,&input,&observed).is_err());
    }
}

#[cfg(test)]
mod management_analysis_page_boundary_tests{
    use super::*;
    fn fixture()->(Value,Value,Value){
        let binding=json!({"organizationId":"org:one","workspaceId":"workspace:one",
            "actorId":"person:manager","contextId":"context:one","contextEpoch":1});
        let query=json!({"analysisOffset":24});
        let result=json!({"schema":"IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1","status":"CURRENT_LOCAL_READBACK",
            "organizationId":binding["organizationId"],"workspaceId":binding["workspaceId"],
            "actorId":binding["actorId"],"contextId":binding["contextId"],"contextEpoch":binding["contextEpoch"],
            "sourceDigest":"a".repeat(64),"originalKernelReadback":true,"signedReceiptVerified":false,
            "completeOrganizationInventory":false,"executionStateVerified":false,"observedAt":"2026-11-30T10:00:00.000Z",
            "filter":"ALL","executorId":null,"offset":0,"pageSize":16,"matchingTasks":0,
            "rows":[],"executorOffset":0,"executorTotal":0,"executors":[],"selected":null,
            "counts":{"tasks":0,"records":0,"executors":0,"ambiguousExecutorTasks":0,
              "REVISION_REVIEW":0,"TASK_MISSING":0,"RESULT_PRESENT":0,"TASK_PRESENT":0},
            "managementAnalyses":{"total":25,"offset":24,"rows":[{
                "objectId":format!("company:analysis:{}","b".repeat(64)),"eventId":"event:analysis",
                "personId":"person:director","agentTaskId":format!("TASK-CHAT-{}","c".repeat(24)),
                "resultId":"RES-analysis","contentSha256":"d".repeat(64),"sourceCount":2,
                "title":"План снабжения","titleTruncated":false
            }]}});
        let reply=json!({"schema":SCHEMA,"operation":"D3_ACTION","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
            "organizationId":"org:one","productionActivation":false,"T3_READY":false,"activeSeats":0,"result":result});
        (reply,binding,query)
    }
    #[test]
    fn management_task_scope_native_boundary(){
        let (mut reply,binding,_)=fixture();
        let query=json!({"readScope":"ASSIGNED_TASKS"});
        reply["result"]["managementAnalyses"]=json!({"total":0,"offset":0,"rows":[]});
        reply["result"]["taskScopeDigest"]=json!("f".repeat(64));
        assert!(management_queue_query_valid(&query));
        assert!(management_queue_result(&reply,&binding,&query).is_ok());
        assert!(management_queue_result(&reply,&binding,&json!({})).is_err());
        assert!(!management_queue_query_valid(&json!({"readScope":"unknown"})));
        assert!(!management_queue_query_valid(&json!({"readScope":"ASSIGNED_TASKS","analysisOffset":12})));
        let mut bad=reply.clone();bad["result"].as_object_mut().unwrap().remove("taskScopeDigest");
        assert!(management_queue_result(&bad,&binding,&query).is_err());
        let mut bad=reply.clone();bad["result"]["managementAnalyses"]["total"]=json!(1);
        assert!(management_queue_result(&bad,&binding,&query).is_err());
        let mut bad=reply.clone();bad["result"]["taskScopeDigest"]=json!("invalid");
        assert!(management_queue_result(&bad,&binding,&query).is_err());
    }
    #[test]
    fn management_analysis_page_exact_native_boundary(){
        let (reply,binding,query)=fixture();
        assert!(management_queue_query_valid(&query));
        assert!(management_queue_result(&reply,&binding,&query).is_ok());
        for bad in [json!({"analysisOffset":-12}),json!({"analysisOffset":13}),json!({"analysisOffset":"24"}),
            json!({"analysisOffset":24,"unknown":true})]{
            assert!(!management_queue_query_valid(&bad));
        }
        for (key,value) in [("offset",json!(0)),("total",json!(24)),("total",json!(26)),("rows",json!([]))]{
            let mut bad=reply.clone();bad["result"]["managementAnalyses"][key]=value;
            assert!(management_queue_result(&bad,&binding,&query).is_err());
        }
        for (key,value) in [("objectId",json!("company:work:foreign")),("sourceCount",json!(9)),
            ("contentSha256",json!("foreign")),("text",json!("Full document must not enter this page"))]{
            let mut bad=reply.clone();bad["result"]["managementAnalyses"]["rows"][0][key]=value;
            assert!(management_queue_result(&bad,&binding,&query).is_err());
        }
        let mut missing=reply.clone();
        missing["result"].as_object_mut().unwrap().remove("managementAnalyses");
        assert!(management_queue_result(&missing,&binding,&query).is_err());
        assert!(management_queue_result(&missing,&binding,&json!({})).is_ok());
        let mut changed=reply.clone();changed["result"]["status"]=json!("SOURCE_CHANGED");
        assert!(management_queue_result(&changed,&binding,&json!({"analysisOffset":24,"expectedSourceDigest":"e".repeat(64)})).is_err());
    }
}

#[cfg(test)]
mod management_result_readback_compatibility_tests{
    use super::*;
    fn binding()->Value{
        json!({"organizationId":"org:one","workspaceId":"workspace:one","actorId":"person:manager",
            "contextId":"context:one","contextEpoch":1})
    }
    fn reply(mut result:Value)->Value{
        let b=binding();
        for (k,v) in b.as_object().unwrap(){result[k]=v.clone();}
        result["companyWideDecisionVerified"]=json!(false);
        result["externalContextCoreApplied"]=json!(false);
        json!({"schema":SCHEMA,"operation":"D3_ACTION","ownerMode":"ORIGINAL_SIGNED_CORPORATE_D3",
            "organizationId":b["organizationId"],"productionActivation":false,"T3_READY":false,
            "activeSeats":0,"result":result})
    }
    #[test]
    fn result_inbox_accepts_bounded_verified_title_and_legacy_rows_only(){
        let op="d3ManagementResultInbox";
        let input=json!({"offset":0});
        let legacy=json!({"packageSha256":"a".repeat(64),"taskId":"task:one",
            "executorId":"person:worker","decisionState":"PENDING"});
        let make=|row:Value|reply(json!({"schema":"IWXA_T3_MANAGEMENT_RESULT_INBOX/1",
            "offset":0,"total":1,"rows":[row],"originalReadback":true}));
        assert!(management_result_readback(&make(legacy.clone()),&binding(),op,&input).is_ok());
        let mut titled=legacy.clone();titled["taskTitle"]=json!("Prepare order 241");
        let accepted=management_result_readback(&make(titled.clone()),&binding(),op,&input).unwrap();
        assert_eq!(accepted["rows"][0]["taskTitle"],titled["taskTitle"]);
        for title in [json!(null),json!(" "),json!(123),json!("x".repeat(161)),json!("😀".repeat(81))]{
            let mut bad=legacy.clone();bad["taskTitle"]=title;
            assert!(management_result_readback(&make(bad),&binding(),op,&input).is_err());
        }
        let mut leaked=titled;leaked["rejectionReason"]=json!("private");
        assert!(management_result_readback(&make(leaked),&binding(),op,&input).is_err());
        let mut hold=json!({"packageSha256":"a".repeat(64),"decisionState":"HOLD"});
        assert!(management_result_readback(&make(hold.clone()),&binding(),op,&input).is_ok());
        hold["taskTitle"]=json!("private");
        assert!(management_result_readback(&make(hold),&binding(),op,&input).is_err());
    }
    #[test]
    fn result_review_accepts_exact_local_rejection_reason_and_legacy_absence(){
        let op="d3ManagementResultReadback";
        let input=json!({"packageSha256":"a".repeat(64),"offset":0});
        let original=json!({"schema":"IWXA_T3_MANAGEMENT_RESULT_REVIEW/1",
            "packageSha256":input["packageSha256"],"taskId":"task:one","executorId":"person:worker",
            "taskTitle":"Order 241","taskRevisionId":"b".repeat(64),"resultRevisionId":"c".repeat(64),
            "previewDigest":"d".repeat(64),"classification":"DUPLICATE_ARCHIVE",
            "decisionState":"REJECTED","operationId":"decision:one","acceptanceId":"e".repeat(64),
            "canAccept":false,"canReject":false,"allTextRead":true,"offset":0,"totalTextLength":4,
            "text":"work","nextOffset":null,"originalReadback":true,"signatureVerified":true,
            "organizationRecipient":true});
        assert!(management_result_readback(&reply(original.clone()),&binding(),op,&input).is_ok());
        let mut rejected=original.clone();rejected["rejectionReason"]=json!("Need a new date.");
        assert_eq!(management_result_readback(&reply(rejected.clone()),&binding(),op,&input).unwrap()["rejectionReason"],
            rejected["rejectionReason"]);
        let selection=json!({"packageSha256":input["packageSha256"],"operationId":"decision:one",
            "decision":"REJECT","reason":"Need a new date.","confirmed":true,"previewDigest":"d".repeat(64)});
        assert!(management_result_readback(&reply(rejected.clone()),&binding(),"d3ManagementResultDecide",&selection).is_ok());
        let mut changed=selection.clone();changed["reason"]=json!("Other reason");
        assert!(management_result_readback(&reply(rejected.clone()),&binding(),"d3ManagementResultDecide",&changed).is_err());
        for reason in [json!(null),json!(" "),json!(123),json!("x".repeat(1001)),json!("😀".repeat(501))]{
            let mut bad=original.clone();bad["rejectionReason"]=reason;
            assert!(management_result_readback(&reply(bad),&binding(),op,&input).is_err());
        }
        rejected["decisionState"]=json!("ACCEPTED");
        assert!(management_result_readback(&reply(rejected),&binding(),op,&input).is_err());
    }
    #[test]
    fn unconfirmed_workspace_result_is_read_only_hold_not_invalid_response(){
        let held=reply(json!({"schema":"IWXA_T3_MANAGEMENT_RESULT_HOLD/1","status":"SOURCE_HOLD",
            "originalReadback":false}));
        assert!(management_result_readback(&held,&binding(),"d3ManagementResultWorkspaceReceive",&json!({})).is_ok());
        assert!(management_result_readback(&held,&binding(),"d3ManagementResultDecide",&json!({})).is_err());
        let mut leaked=held;leaked["result"]["taskTitle"]=json!("private");
        assert!(management_result_readback(&leaked,&binding(),"d3ManagementResultWorkspaceReceive",&json!({})).is_err());
    }
}
