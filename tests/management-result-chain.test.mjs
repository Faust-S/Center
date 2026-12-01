import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareManagementResultFollowup,managementResultFollowupTaskText,managementResultChainAvailable,readManagementResultChain} from '../src/management-result-followup.mjs';
const hash=n=>n.toString(16).padStart(64,'0');
function fixture(n=3){
 const holder={organizationId:'org:factory',workspaceId:'workspace:factory',personId:'person:manager',
   contextId:'context:manager',contextEpoch:3,originalReadback:true,independentHolder:true,holderProofVerified:true,
   groupStates:{issue:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE'}};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,
   contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,resultAvailable:true};
 const reviews=[],tasks=[];
 for(let i=0;i<n;i++){
  const accepted=i===n-1;
  const review={...binding,schema:'IWXA_T3_MANAGEMENT_RESULT_REVIEW/1',originalReadback:true,
   signatureVerified:true,organizationRecipient:true,companyWideDecisionVerified:false,externalContextCoreApplied:false,
   decisionState:accepted?'ACCEPTED':'REJECTED',canAccept:false,canReject:false,taskId:'task:work-'+i,
   executorId:'person:worker',taskRevisionId:hash(i*10+1),resultRevisionId:hash(i*10+2),
   packageSha256:hash(i*10+3),acceptanceId:hash(i*10+4),operationId:'decision:work-'+i,taskTitle:'Work '+i,
   ...(accepted?{}:{rejectionReason:'Correct amount '+i}),text:'PRIVATE RESULT TEXT',offset:0};
  const task={...binding,found:true,originalReadback:true,taskDelivered:false,status:'SIGNED_TASK_PERSISTED_NOT_DELIVERED',
   taskId:review.taskId,recipientId:review.executorId,taskRevisionId:review.taskRevisionId,packageSha256:hash(i*10+5),
   taskText:i===0?'Initial assignment':managementResultFollowupTaskText('Correct work '+i,prepareManagementResultFollowup(view,reviews[i-1]),review.executorId,review.taskId)};
  reviews.push(review);tasks.push(task);
 }
 const calls=[];
 const invoke=async(command,args)=>{
  calls.push({command,args});assert.deepEqual(args.binding,binding);
  if(command==='center_management_holder_result'){
   assert.equal(args.operation,'d3ManagementResultReadback');assert.equal(args.input.offset,0);
   return reviews.find(r=>r.packageSha256===args.input.packageSha256);
  }
  assert.equal(command,'center_management_holder_task');assert.equal(args.operation,'d3ManagementTaskReadback');
  return tasks.find(t=>t.taskId===args.input.taskId);
 };
 const review={...reviews.at(-1),offset:8000};
 return {view,holder,binding,reviews,tasks,review,calls,invoke,read:extra=>readManagementResultChain({view,review,invoke,...extra})};
}
test('terminal result reconstructs two correction rounds in chronological order',async()=>{
 const f=fixture(),chain=await f.read();
 assert.equal(chain.status,'ROOT_REACHED');assert.equal(chain.leafPackageSha256,f.review.packageSha256);
 assert.equal(chain.leafAcceptanceId,f.review.acceptanceId);
 assert.deepEqual(chain.rows.map(r=>[r.taskId,r.decisionState,r.reason]),[
   ['task:work-0','REJECTED','Correct amount 0'],['task:work-1','REJECTED','Correct amount 1'],['task:work-2','ACCEPTED',null]]);
 assert.equal(f.calls.length,6);assert.ok(!JSON.stringify(chain).includes('PRIVATE RESULT TEXT'));
 assert.ok(!JSON.stringify(chain).includes('operationId'));
 assert.deepEqual(f.calls.map(c=>c.args.input.taskId??c.args.input.packageSha256),[
   f.reviews[2].packageSha256,f.tasks[2].taskId,f.reviews[1].packageSha256,f.tasks[1].taskId,f.reviews[0].packageSha256,f.tasks[0].taskId]);
});
test('one ordinary terminal result is a root, not an invented correction',async()=>{
 const f=fixture(1),c=await f.read();assert.equal(c.status,'ROOT_REACHED');assert.equal(c.rows.length,1);assert.equal(f.calls.length,2);
});
test('rejected leaf is supported; no pending or unverified result can start history',async()=>{
 const f=fixture();assert.equal((await f.read({review:f.reviews[1]})).rows.at(-1).decisionState,'REJECTED');
 for(const edit of [r=>r.decisionState='PENDING',r=>r.signatureVerified=false,r=>r.originalReadback=false,
   r=>r.externalContextCoreApplied=true,r=>r.companyWideDecisionVerified=true,r=>r.acceptanceId=null,
   r=>r.canReject=true,r=>r.rejectionReason='unexpected accepted reason',r=>r.contextEpoch=4]){
  const g=fixture();edit(g.review);assert.equal(managementResultChainAvailable(g.view,g.review),false);
  assert.equal(await g.read(),null);assert.equal(g.calls.length,0);
 }
});
test('changed terminal decision readback is held before any Task query',async()=>{
 for(const edit of [r=>r.acceptanceId=hash(99),r=>r.resultRevisionId=hash(99),r=>r.operationId='decision:other',
   r=>r.executorId='person:other',r=>r.decisionState='PENDING',r=>r.offset=1]){
  const f=fixture();edit(f.reviews[2]);const c=await f.read();assert.equal(c.status,'SOURCE_HOLD');assert.equal(c.rows.length,0);assert.equal(f.calls.length,1);
 }
});
test('forged, stale or missing intermediate result stops without fabricating earlier decisions',async()=>{
 for(const edit of [r=>r.acceptanceId=hash(99),r=>r.taskRevisionId=hash(99),r=>r.resultRevisionId=hash(99),
   r=>r.executorId='person:other',r=>r.decisionState='ACCEPTED',r=>r.decisionState='PENDING',r=>r.signatureVerified=false,
   r=>r.workspaceId='workspace:other',r=>r.offset=2]){
  const f=fixture();edit(f.reviews[1]);const c=await f.read();assert.equal(c.status,'SOURCE_HOLD');assert.deepEqual(c.rows.map(r=>r.taskId),['task:work-2']);assert.equal(f.calls.length,3);
 }
 const f=fixture();f.reviews.splice(1,1);const c=await f.read();assert.equal(c.status,'SOURCE_HOLD');assert.equal(c.rows.length,1);
});
test('invalid task text, recipient, revision or malformed reference stops at last verified result',async()=>{
 for(const edit of [t=>t.taskRevisionId=hash(99),t=>t.recipientId='person:other',t=>t.originalReadback=false,
   t=>t.taskDelivered=true,t=>t.taskText+='\nextra',t=>t.taskText=t.taskText.replace('workspace:factory','workspace:other'),
   t=>t.taskText=t.taskText.replace('task:work-1','task:work-2'),t=>t.taskText=t.taskText.replace('task:work-1','task:foreign')]){
  const f=fixture();edit(f.tasks[2]);const c=await f.read();assert.equal(c.status,'SOURCE_HOLD');assert.equal(c.rows.length,1);assert.ok(f.calls.length<=3);
 }
});
test('cycle through earlier signed Task is not followed again',async()=>{
 const f=fixture(4);f.tasks[1].taskText=managementResultFollowupTaskText('cycle',prepareManagementResultFollowup(f.view,f.reviews[2]),f.tasks[1].recipientId,f.tasks[1].taskId);
 const c=await f.read();assert.equal(c.status,'SOURCE_HOLD');assert.deepEqual(c.rows.map(r=>r.taskId),['task:work-1','task:work-2','task:work-3']);assert.equal(f.calls.length,6);
});
test('maximum eight results and sixteen original calls; exact eight ending at root is complete',async()=>{
 const f=fixture(9),c=await f.read();assert.equal(c.status,'LIMIT_REACHED');assert.equal(c.rows.length,8);assert.equal(c.rows[0].taskId,'task:work-1');assert.equal(f.calls.length,16);
 const g=fixture(8);assert.equal((await g.read()).status,'ROOT_REACHED');assert.equal(g.calls.length,16);
});
test('lost rights or leaving context discards partial chain and stops further queries',async()=>{
 for(const stop of [1,2,3,4,5,6]){
  const f=fixture();let active=true;
  assert.equal(await f.read({isCurrent:()=>active,invoke:async(...args)=>{const r=await f.invoke(...args);if(f.calls.length===stop)active=false;return r;}}),null);assert.equal(f.calls.length,stop);
 }
 const f=fixture();assert.equal(await f.read({invoke:async(...args)=>{const r=await f.invoke(...args);f.holder.groupStates.review='HOLD';return r;}}),null);assert.equal(f.calls.length,1);
 const g=fixture();g.holder.groupStates.issue='HOLD';assert.equal(await g.read(),null);assert.equal(g.calls.length,0);
});
