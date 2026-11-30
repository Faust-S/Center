import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareWorkspaceResultReview,readWorkspaceResultReview} from '../src/workspace-result-review.mjs';
const H='a'.repeat(64);
function fixture(){
 const holder={organizationId:'org:one',workspaceId:'workspace:one',contextId:'context:one',contextEpoch:2,
  personId:'person:manager',groupStates:{observe:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE'}};
 const view={holder,workspaceResultAvailable:true,resultAvailable:true,queueAvailable:true};
 const record={kind:'RESULT',executorId:'person:employee',taskRevisionId:H,taskPackageSha256:H,
   objectId:'company:work:'+H,sha256:H};
 const data={...holder,actorId:holder.personId,status:'CURRENT_LOCAL_READBACK',originalKernelReadback:true,
  signedReceiptVerified:false,selected:{taskId:'task:one',records:[record]}};
 const args=prepareWorkspaceResultReview(view,data,record);
 const response={...args.binding,schema:'IWXA_T3_MANAGEMENT_RESULT_REVIEW/1',companyWideDecisionVerified:false,
  externalContextCoreApplied:false,originalReadback:true,signatureVerified:true,organizationRecipient:true,
  taskId:'task:one',taskRevisionId:H,executorId:record.executorId,packageSha256:H,resultRevisionId:H,offset:0,decisionState:'PENDING'};
 return {view,data,record,args,response};
}
test('selected immutable company Result opens original signed review, not a direct decision',()=>{
 const f=fixture();assert.equal(f.args.operation,'d3ManagementResultWorkspaceReceive');
 assert.deepEqual(Object.keys(f.args.input).sort(),['artifactSha256','executorId','objectId','taskId','taskPackageSha256','taskRevisionId']);
 assert.equal(readWorkspaceResultReview(f.response,f.args),H);
 const hold={...f.args.binding,schema:'IWXA_T3_MANAGEMENT_RESULT_HOLD/1',status:'SOURCE_HOLD',
  originalReadback:false,companyWideDecisionVerified:false,externalContextCoreApplied:false};
 assert.equal(readWorkspaceResultReview(hold,f.args),null);
});
test('foreign record, revoked scope, stale catalogue, wrong signature and guessed readback refuse navigation',()=>{
 for(const change of [f=>f.view.workspaceResultAvailable=false,f=>f.view.holder.groupStates.review='HOLD',
   f=>f.record.kind='HISTORY',f=>f.data.actorId='person:other',f=>f.record={...f.record},
   f=>f.data.status='SOURCE_CHANGED',f=>f.data.selected.records.push(f.record)]){
   const f=fixture();change(f);assert.throws(()=>prepareWorkspaceResultReview(f.view,f.data,f.record));
 }
 for(const change of [f=>f.response.executorId='person:other',f=>f.response.signatureVerified=false,
   f=>f.response.externalContextCoreApplied=true,f=>f.response.taskId='task:other',f=>f.response.contextEpoch=3]){
   const f=fixture();change(f);assert.throws(()=>readWorkspaceResultReview(f.response,f.args));
 }
});
