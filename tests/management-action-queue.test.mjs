import test from 'node:test';
import assert from 'node:assert/strict';
import {projectManagementActionQueue,observedManagementResults,managementCorrectionQueueAvailable,readManagementCorrectionQueue} from '../src/management-action-queue.mjs';
import {prepareManagementResultFollowup,managementResultFollowupTaskText} from '../src/management-result-followup.mjs';
const hex=n=>n.toString(16).padStart(64,'0');
function fixture(){
 const holder={organizationId:'org:one',workspaceId:'workspace:one',personId:'person:manager',contextId:'context:one',contextEpoch:2,
   originalReadback:true,independentHolder:true,holderProofVerified:true,groupStates:{issue:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE'}};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,taskInventoryAvailable:true,resultAvailable:true};
 const makeTask=(n)=>({taskId:'task:'+n,recipientId:'person:worker',taskRevisionId:hex(n+10),packageSha256:hex(n+20),title:'Task '+n,status:'SIGNED_TASK_PERSISTED_NOT_DELIVERED'});
 const taskRows=[makeTask(1),makeTask(2),makeTask(3),{taskId:'task:4',status:'HOLD'}];
 const original={...binding,schema:'IWXA_T3_MANAGEMENT_RESULT_REVIEW/1',originalReadback:true,signatureVerified:true,
   organizationRecipient:true,companyWideDecisionVerified:false,externalContextCoreApplied:false,decisionState:'REJECTED',canAccept:false,canReject:false,
   taskId:'task:1',taskRevisionId:hex(11),resultRevisionId:hex(30),packageSha256:hex(31),acceptanceId:hex(32),operationId:'decision:1',
   executorId:'person:worker',taskTitle:'Original',rejectionReason:'Private reason',text:'Private result',offset:0};
 const resultRows=[{packageSha256:original.packageSha256,taskId:original.taskId,executorId:original.executorId,decisionState:'REJECTED',taskTitle:'Original'},
   {packageSha256:hex(40),taskId:'task:2',executorId:'person:worker',decisionState:'PENDING',taskTitle:'Correction'},
   {packageSha256:hex(41),taskId:'task:2',executorId:'person:other',decisionState:'ACCEPTED',taskTitle:'Other executor'},
   {packageSha256:hex(42),taskId:'task:2',executorId:'person:worker',decisionState:'ACCEPTED',taskTitle:'Another observed package'},
   {packageSha256:hex(43),decisionState:'HOLD'}];
 const signed=managementResultFollowupTaskText('Correct amount',prepareManagementResultFollowup(view,original),'person:worker','task:2');
 const taskReadbacks=taskRows.slice(0,3).map((r,i)=>({...binding,...r,found:true,originalReadback:true,taskDelivered:false,
   taskText:i===1||i===2?signed:'Ordinary task'}));
 const queue=projectManagementActionQueue({binding,taskRows,resultRows});
 const calls=[];
 const invoke=async(command,args)=>{calls.push({command,args});assert.deepEqual(args.binding,binding);
   if(command==='center_management_holder_task'){assert.equal(args.operation,'d3ManagementTaskReadback');return taskReadbacks.find(r=>r.taskId===args.input.taskId);}
   assert.equal(command,'center_management_holder_result');assert.equal(args.operation,'d3ManagementResultReadback');assert.equal(args.input.offset,0);
   return args.input.packageSha256===original.packageSha256?original:null;
 };
 return {view,holder,binding,taskRows,resultRows,original,taskReadbacks,queue,calls,invoke,read:extra=>readManagementCorrectionQueue({view,queue,invoke,...extra})};
}
test('action projection retains individually verified records, not HOLD rows or private bodies',()=>{
 const f=fixture();assert.equal(f.queue.tasks.length,3);assert.equal(f.queue.results.length,4);
 assert.deepEqual(f.queue.results.map(r=>r.decisionState),['REJECTED','PENDING','ACCEPTED','ACCEPTED']);
 assert.ok(!JSON.stringify(f.queue).includes('Private'));assert.equal(f.calls.length,0);
});
test('matching is by Task and executor; multiple observed packages stay separate',()=>{
 const f=fixture();assert.deepEqual(observedManagementResults(f.queue,f.queue.tasks[1]).map(r=>r.packageSha256),[hex(40),hex(42)]);
 assert.deepEqual(observedManagementResults(f.queue,f.queue.tasks[2]),[]);
});
test('read correction references and retain only observed package statuses; absence is not execution state',async()=>{
 const f=fixture(),v=await f.read();assert.equal(v.checked,3);assert.equal(v.hold,0);assert.equal(v.withoutVerifiedReference,1);
 assert.deepEqual(v.rows.map(r=>[r.task.taskId,r.originalResultHash,r.observedResults.length]),[['task:2',hex(31),2],['task:3',hex(31),0]]);
 assert.ok(!JSON.stringify(v).includes('Private'));assert.equal(f.calls.length,5);
});
test('replaced Task or mismatched source decision cannot enter the correction queue',async()=>{
 for(const edit of [f=>f.taskReadbacks[1].taskRevisionId=hex(99),f=>f.taskReadbacks[1].recipientId='person:other',
   f=>f.taskReadbacks[1].taskText=f.taskReadbacks[1].taskText.replace('workspace:one','workspace:other'),
   f=>f.original.acceptanceId=hex(99),f=>f.original.signatureVerified=false]){
  const f=fixture();edit(f);const r=await f.read();assert.ok(r.hold>=1);assert.ok(!r.rows.some(row=>row.task.taskId==='task:2'));
 }
});
test('read requires both live grants and exact holder scope',async()=>{
 for(const edit of [f=>f.view.taskAvailable=false,f=>f.view.taskInventoryAvailable=false,f=>f.view.resultAvailable=false,
   f=>f.holder.groupStates.issue='HOLD',f=>f.holder.groupStates.review='HOLD',f=>f.holder.contextEpoch=3,f=>f.holder.holderProofVerified=false]){
  const f=fixture();edit(f);assert.equal(managementCorrectionQueueAvailable(f.view,f.queue),false);assert.equal(await f.read(),null);assert.equal(f.calls.length,0);
 }
});
test('leaving scope or losing authority discards partial scan',async()=>{
 for(const stop of [1,2,3,4,5]){
  const f=fixture();let active=true;assert.equal(await f.read({isCurrent:()=>active,invoke:async(...args)=>{const v=await f.invoke(...args);if(f.calls.length===stop)active=false;return v;}}),null);assert.equal(f.calls.length,stop);
 }
 const f=fixture();assert.equal(await f.read({invoke:async(...args)=>{const v=await f.invoke(...args);f.holder.groupStates.review='HOLD';return v;}}),null);
});
test('oversized, duplicate and invalid source pages cannot be projected',()=>{
 for(const edit of [f=>f.taskRows.push(f.taskRows[0]),f=>f.resultRows.push(f.resultRows[0]),f=>f.resultRows[0].decisionState='APPLIED',
   f=>f.taskRows[0].packageSha256='invalid',f=>f.resultRows[0].executorId=f.binding.actorId,
   f=>f.taskRows=Array.from({length:17},(_,i)=>({...f.taskRows[0],taskId:'task:'+i}))]){
  const f=fixture();edit(f);assert.throws(()=>projectManagementActionQueue(f),/CEN_MANAGEMENT_ACTION_/);
 }
});
test('empty verified page yields an empty scan without native calls',async()=>{
 const f=fixture(),queue=projectManagementActionQueue({binding:f.binding,taskRows:[],resultRows:[]});
 assert.deepEqual(await f.read({queue}),{checked:0,hold:0,withoutVerifiedReference:0,rows:[]});assert.equal(f.calls.length,0);
});
