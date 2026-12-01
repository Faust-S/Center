import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareManagementResultFollowup,recheckManagementResultFollowup,managementResultFollowupReference,managementResultFollowupTaskText} from '../src/management-result-followup.mjs';
const H=n=>String(n).repeat(64);
function fixture(){
 const holder={organizationId:'org:factory',workspaceId:'workspace:factory',personId:'person:manager',
   contextId:'context:manager',contextEpoch:3,originalReadback:true,independentHolder:true,holderProofVerified:true,
   groupStates:{issue:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE'}};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,
   contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,resultAvailable:true};
 const review={...binding,schema:'IWXA_T3_MANAGEMENT_RESULT_REVIEW/1',originalReadback:true,
   signatureVerified:true,organizationRecipient:true,companyWideDecisionVerified:false,externalContextCoreApplied:false,
   decisionState:'REJECTED',canAccept:false,canReject:false,executorId:'person:worker',taskId:'task:old',
   taskRevisionId:H(1),resultRevisionId:H(2),packageSha256:H(3),acceptanceId:H(4),operationId:'decision:one',
   taskTitle:'Заказ 241',rejectionReason:'Уточнить срок поставки.',text:'PRIVATE ORIGINAL RESULT',offset:0,previewDigest:H(5)};
 const calls=[];
 const invoke=async(command,args)=>{calls.push({command,args});return review;};
 return {holder,binding,view,review,calls,invoke,source:()=>prepareManagementResultFollowup(view,review)};
}
test('verified rejected result creates only a reference in a fresh ordinary Task for the same executor',()=>{
 const f=fixture(),source=f.source(),ref=managementResultFollowupReference(source);
 const text=managementResultFollowupTaskText('  Сверьте остатки.  ',source,'person:worker','task:new');
 assert.equal(text,'Сверьте остатки.'+ref);
 for(const key of ['taskId','taskRevisionId','resultRevisionId','packageSha256','acceptanceId'])assert.ok(ref.includes(f.review[key]));
 for(const privateText of [f.review.text,f.review.rejectionReason,f.review.taskTitle])assert.ok(!text.includes(privateText));
 assert.ok(Object.isFrozen(source)&&Object.isFrozen(source.binding)&&Object.isFrozen(source.row));
 assert.throws(()=>managementResultFollowupTaskText('work',source,'person:other','task:new'),/TARGET_REQUIRED/);
 assert.throws(()=>managementResultFollowupTaskText('work',source,'person:worker','task:old'),/TARGET_REQUIRED/);
 assert.throws(()=>managementResultFollowupTaskText(' ',source,'person:worker','task:new'),/TASK_REQUIRED/);
 assert.equal(managementResultFollowupTaskText('x'.repeat(10000-ref.length),source,'person:worker','task:new').length,10000);
 assert.throws(()=>managementResultFollowupTaskText('x'.repeat(10001-ref.length),source,'person:worker','task:new'),/TOO_LONG/);
});
test('legacy rejected receipt without a reason can be followed up without inventing one',()=>{
 const f=fixture();delete f.review.rejectionReason;delete f.review.taskTitle;
 assert.equal(f.source().row.reason,null);assert.equal(f.source().row.taskTitle,'');
});
test('only the exact independent holder with both rights and a verified terminal rejection may prepare',()=>{
 for(const change of [f=>f.view.resultAvailable=false,f=>f.view.taskAvailable=false,
   f=>f.holder.groupStates.review='HOLD',f=>f.holder.groupStates.issue='HOLD',f=>f.holder.holderProofVerified=false,
   f=>f.review.actorId='person:foreign',f=>f.review.contextEpoch=4,f=>f.review.signatureVerified=false,
   f=>f.review.originalReadback=false,f=>f.review.organizationRecipient=false,f=>f.review.companyWideDecisionVerified=true,
   f=>f.review.externalContextCoreApplied=true,f=>f.review.decisionState='ACCEPTED',f=>f.review.decisionState='PENDING',
   f=>f.review.canReject=true,f=>f.review.acceptanceId=null,f=>f.review.executorId=f.holder.personId,
   f=>f.review.rejectionReason=' ',f=>f.review.rejectionReason='x'.repeat(1001),f=>f.review.taskRevisionId='bad']){
   const f=fixture();change(f);assert.equal(f.source(),null);
 }
});
test('readback before issue uses the original result owner and tolerates unrelated preview digest change',async()=>{
 const f=fixture(),source=f.source();f.review.previewDigest=H(6);
 assert.equal(await recheckManagementResultFollowup({view:f.view,source,invoke:f.invoke}),true);
 assert.deepEqual(f.calls,[{command:'center_management_holder_result',args:{binding:f.binding,
   operation:'d3ManagementResultReadback',input:{packageSha256:f.review.packageSha256,offset:0}}}]);
});
test('any changed original identity, decision, reason, scope or source hold stops the new task',async()=>{
 for(const change of [f=>f.review.resultRevisionId=H(7),f=>f.review.acceptanceId=H(7),
   f=>f.review.packageSha256=H(7),f=>f.review.operationId='decision:other',f=>f.review.executorId='person:other',
   f=>f.review.rejectionReason='Different reason',f=>f.review.taskTitle='Other task',f=>f.review.offset=8000,
   f=>f.review.decisionState='ACCEPTED',f=>f.review.schema='IWXA_T3_MANAGEMENT_RESULT_HOLD/1',
   f=>f.holder.groupStates.review='HOLD',f=>f.holder.contextEpoch=4]){
   const f=fixture(),source=f.source();change(f);
   assert.equal(await recheckManagementResultFollowup({view:f.view,source,invoke:f.invoke}),false);
 }
});
test('a late readback after leaving the original context never authorizes signing',async()=>{
 const f=fixture(),source=f.source();let active=true;
 assert.equal(await recheckManagementResultFollowup({view:f.view,source,isCurrent:()=>active,invoke:async(...args)=>{
   const r=await f.invoke(...args);active=false;return r;
 }}),false);
 assert.equal(await recheckManagementResultFollowup({view:f.view,source,isCurrent:()=>active,invoke:f.invoke}),false);
 assert.equal(f.calls.length,1);
});
