import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareManagementResultFollowup,managementResultFollowupTaskText,parseManagementResultFollowupReference,readManagementResultFollowupHistory} from '../src/management-result-followup.mjs';
const h=n=>String(n).repeat(64);
function fixture(){
 const holder={organizationId:'org:factory',workspaceId:'workspace:factory',personId:'person:manager',
   contextId:'context:manager',contextEpoch:3,originalReadback:true,independentHolder:true,holderProofVerified:true,
   groupStates:{issue:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE'}};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,
   contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,resultAvailable:true};
 const review={...binding,schema:'IWXA_T3_MANAGEMENT_RESULT_REVIEW/1',originalReadback:true,signatureVerified:true,
   organizationRecipient:true,companyWideDecisionVerified:false,externalContextCoreApplied:false,
   decisionState:'REJECTED',canAccept:false,canReject:false,taskId:'task:original',executorId:'person:worker',
   taskRevisionId:h(1),resultRevisionId:h(2),packageSha256:h(3),acceptanceId:h(4),operationId:'decision:one',
   taskTitle:'Original order',rejectionReason:'Private reason',text:'Private result',offset:0};
 const task={...binding,found:true,originalReadback:true,taskDelivered:false,status:'SIGNED_TASK_PERSISTED_NOT_DELIVERED',
   taskId:'task:followup',recipientId:review.executorId,taskRevisionId:h(5),packageSha256:h(6)};
 const fresh={...task,taskText:managementResultFollowupTaskText('Correct quantities',prepareManagementResultFollowup(view,review),task.recipientId,task.taskId)};
 const calls=[];
 const invoke=async(command,args)=>{calls.push({command,args});return command==='center_management_holder_task'?fresh:review;};
 return {holder,binding,view,review,task,fresh,calls,invoke,read:extra=>readManagementResultFollowupHistory({view,task,invoke,...extra})};
}
test('reopen exact signed follow-up and verify original rejected receipt with read-only calls',async()=>{
 const f=fixture(),result=await f.read();
 assert.equal(result.status,'VERIFIED_REFERENCE');
 assert.deepEqual(result.source,{taskId:f.review.taskId,taskTitle:f.review.taskTitle,taskRevisionId:f.review.taskRevisionId,
   resultRevisionId:f.review.resultRevisionId,packageSha256:f.review.packageSha256,acceptanceId:f.review.acceptanceId});
 assert.equal(result.followupPackageSha256,f.task.packageSha256);
 assert.deepEqual(f.calls,[{command:'center_management_holder_task',args:{binding:f.binding,operation:'d3ManagementTaskReadback',input:{taskId:f.task.taskId}}},
   {command:'center_management_holder_result',args:{binding:f.binding,operation:'d3ManagementResultReadback',input:{packageSha256:f.review.packageSha256,offset:0}}}]);
 assert.ok(!JSON.stringify(result).includes('Private'));
});
test('exact terminal reference only, no duplicate, truncation, ordinary text or appended content',()=>{
 const f=fixture(),text=f.fresh.taskText,ref=parseManagementResultFollowupReference(text);
 assert.equal(ref.packageSha256,f.review.packageSha256);
 for(const bad of [null,'Ordinary task',text+'\nextra',text.slice(0,-1),text+'\n'+text,'x'.repeat(10001),text.replace('Workspace:','Foreign:')])assert.equal(parseManagementResultFollowupReference(bad),null);
});
test('ordinary signed task reads no unrelated Result',async()=>{
 const f=fixture();f.fresh.taskText='Ordinary work';assert.deepEqual(await f.read(),{status:'NO_REFERENCE'});assert.equal(f.calls.length,1);
});
test('stale or unverified follow-up receipt stops before Result read',async()=>{
 for(const edit of [f=>f.fresh.taskId='task:other',f=>f.fresh.taskRevisionId=h(7),f=>f.fresh.packageSha256=h(7),
   f=>f.fresh.recipientId='person:other',f=>f.fresh.originalReadback=false,f=>f.fresh.taskDelivered=true,
   f=>f.fresh.contextEpoch=9,f=>f.fresh.found=false,f=>f.fresh.taskText=f.fresh.taskText.replace('workspace:factory','workspace:other'),
   f=>f.fresh.taskText=f.fresh.taskText.replace('task:original','task:followup')]){
   const f=fixture();edit(f);assert.deepEqual(await f.read(),{status:'SOURCE_HOLD'});assert.equal(f.calls.length,1);
 }
});
test('a textual reference cannot substitute for current original rejected receipt',async()=>{
 for(const edit of [f=>f.review.acceptanceId=h(7),f=>f.review.resultRevisionId=h(7),f=>f.review.taskRevisionId=h(7),
   f=>f.review.packageSha256=h(7),f=>f.review.executorId='person:other',f=>f.review.decisionState='ACCEPTED',
   f=>f.review.signatureVerified=false,f=>f.review.contextId='context:other',f=>f.review.offset=8000,
   f=>f.review.externalContextCoreApplied=true,f=>f.review.schema='IWXA_T3_MANAGEMENT_RESULT_HOLD/1']){
   const f=fixture();edit(f);assert.deepEqual(await f.read(),{status:'SOURCE_HOLD'});assert.equal(f.calls.length,2);
 }
});
test('current rights and exact manager scope are necessary before any read',async()=>{
 for(const edit of [f=>f.view.resultAvailable=false,f=>f.view.taskAvailable=false,f=>f.holder.groupStates.review='HOLD',f=>f.holder.holderProofVerified=false]){
   const f=fixture();edit(f);assert.equal(await f.read(),null);assert.equal(f.calls.length,0);
 }
 const f=fixture();f.task.actorId='person:other';assert.deepEqual(await f.read(),{status:'SOURCE_HOLD'});assert.equal(f.calls.length,0);
});
test('leaving context or losing rights discards async result and never advances further',async()=>{
 for(const stopAfter of [1,2]){
   const f=fixture();let active=true;
   assert.equal(await f.read({isCurrent:()=>active,invoke:async(...args)=>{const value=await f.invoke(...args);if(f.calls.length===stopAfter)active=false;return value;}}),null);
   assert.equal(f.calls.length,stopAfter);
 }
 const f=fixture();assert.equal(await f.read({invoke:async(...args)=>{const value=await f.invoke(...args);f.holder.groupStates.issue='HOLD';return value;}}),null);assert.equal(f.calls.length,1);
});
