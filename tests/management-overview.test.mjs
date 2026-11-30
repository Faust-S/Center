import test from 'node:test';
import assert from 'node:assert/strict';
import {managementEvidenceBreakdown,readManagementOverview} from '../src/management-overview.mjs';
const hash=n=>n.toString(16).padStart(64,'0');
function fixture(){
  const holder={organizationId:'org:one',workspaceId:'workspace:one',personId:'person:manager',
    contextId:'context:one',contextEpoch:2,originalReadback:true,independentHolder:true,holderProofVerified:true};
  const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,
    contextId:holder.contextId,contextEpoch:holder.contextEpoch};
  const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,taskInventoryAvailable:true,resultAvailable:true,
    workspaceAvailable:false,queueAvailable:false};
  const signed=n=>({taskId:'task:'+n,status:'SIGNED_TASK_PERSISTED_NOT_DELIVERED',recipientId:'person:worker',
    taskRevisionId:hash(90+n),packageSha256:hash(100+n),title:'Task '+n});
  const task={...binding,schema:'IWXA_T3_MANAGEMENT_TASK_INVENTORY/1',originalReadback:true,taskDelivered:false,
    executionStateVerified:false,catalogDigest:hash(80),status:'CURRENT_LOCAL_READBACK',offset:0,total:2,nextOffset:null,
    rows:[signed(1),{taskId:'task:2',status:'HOLD'}]};
  const row=(n,decisionState)=>({packageSha256:hash(n),taskId:'task:'+n,executorId:'person:worker',decisionState});
  const result={...binding,schema:'IWXA_T3_MANAGEMENT_RESULT_INBOX/1',originalReadback:true,
    companyWideDecisionVerified:false,externalContextCoreApplied:false,offset:0,total:4,
    rows:[row(1,'PENDING'),row(2,'ACCEPTED'),row(3,'REJECTED'),{packageSha256:hash(4),decisionState:'HOLD'}]};
  const calls=[];
  const invoke=async(command,args)=>{
    calls.push([command,args]);
    return command==='center_management_holder_task'?task:result;
  };
  return {view,binding,task,result,signed,row,calls,invoke,read:extra=>readManagementOverview({view,invoke,...extra})};
}
test('desktop uses only original bounded read operations without a connected Workspace',async()=>{
  const f=fixture(),v=await f.read();
  assert.deepEqual(f.calls,[
    ['center_management_holder_task',{binding:f.binding,operation:'d3ManagementTaskInventory',
      input:{offset:0,expectedCatalogDigest:null}}],
    ['center_management_holder_result',{binding:f.binding,operation:'d3ManagementResultInbox',input:{offset:0}}]]);
  assert.deepEqual(v.tasks,{state:'READ',total:2,examined:2,complete:true,verified:1,hold:1});
  assert.deepEqual(v.results,{state:'READ',total:4,examined:4,complete:true,
    counts:{PENDING:1,ACCEPTED:1,REJECTED:1,HOLD:1},firstPending:hash(1)});
});
test('each native catalogue requires its own current capability',async()=>{
  for(const [task,result] of [[false,false],[true,false],[false,true]]){
    const f=fixture();f.view.taskInventoryAvailable=task;f.view.resultAvailable=result;
    const v=await f.read();
    assert.equal(f.calls.length,Number(task)+Number(result));
    assert.equal(v.tasks.state,task?'READ':'UNAVAILABLE');
    assert.equal(v.results.state,result?'READ':'UNAVAILABLE');
    if(!task)assert.equal(v.tasks.total,undefined);
    if(!result)assert.equal(v.results.total,undefined);
  }
  const f=fixture();f.view.taskAvailable=false;
  assert.equal((await f.read()).tasks.state,'UNAVAILABLE');
  assert.equal(f.calls.length,1);
});
test('larger catalogues expose total records but only first-page verified state counts',async()=>{
  const f=fixture();
  f.task.rows=Array.from({length:16},(_,i)=>f.signed(i+1));f.task.total=20;f.task.nextOffset=16;
  f.result.rows=Array.from({length:16},(_,i)=>f.row(i+1,'ACCEPTED'));f.result.total=32;
  const v=await f.read();
  assert.equal(v.tasks.complete,false);assert.equal(v.tasks.total,20);assert.equal(v.tasks.verified,16);
  assert.equal(v.results.complete,false);assert.equal(v.results.total,32);assert.equal(v.results.counts.ACCEPTED,16);
  assert.equal(v.results.firstPending,null);assert.equal(f.calls.length,2);
});
test('source change never displays old counts or invents a zero catalogue',async()=>{
  const f=fixture();Object.assign(f.task,{status:'SOURCE_CHANGED',rows:[],nextOffset:null});
  const v=await f.read();
  assert.deepEqual(v.tasks,{state:'SOURCE_CHANGED'});
  assert.equal(v.results.counts.PENDING,1);
});
test('different actor, context or unconfirmed original proof cannot populate the desktop',async()=>{
  for(const key of Object.keys(fixture().binding)){
    const f=fixture();f.result[key]=key==='contextEpoch'?5:'other';
    await assert.rejects(()=>f.read(),/SCOPE_REQUIRED/);
  }
  const f=fixture();f.view.holder.holderProofVerified=false;
  await assert.rejects(()=>f.read(),/SCOPE_REQUIRED/);assert.equal(f.calls.length,0);
});
test('invalid page, repeated task or package and invented decision are rejected',async()=>{
  for(const change of [
    f=>f.task.total=19,f=>f.task.rows[1]=f.task.rows[0],f=>f.result.rows[1]=f.result.rows[0],
    f=>f.result.rows[0].decisionState='APPLIED',f=>f.result.rows[0].executorId=f.view.holder.personId,
    f=>f.result.externalContextCoreApplied=true,f=>f.task.executionStateVerified=true,
    f=>f.task.taskDelivered=true,f=>f.result.rows[0].packageSha256='foreign']){
    const f=fixture();change(f);await assert.rejects(()=>f.read(),/CEN_MANAGEMENT_OVERVIEW_/);
  }
});
test('leaving the exact context stops further catalogue requests and discards the partial readback',async()=>{
  const f=fixture();let active=true;
  assert.equal(await f.read({isCurrent:()=>false}),null);assert.equal(f.calls.length,0);
  const v=await f.read({isCurrent:()=>active,invoke:async(...args)=>{const r=await f.invoke(...args);active=false;return r;}});
  assert.equal(v,null);assert.equal(f.calls.length,1);
});
test('empty verified catalogue is distinct from an unavailable source',async()=>{
  const f=fixture();f.task.total=0;f.task.rows=[];f.result.total=0;f.result.rows=[];
  const v=await f.read();
  assert.equal(v.tasks.verified,0);assert.equal(v.tasks.complete,true);
  assert.deepEqual(v.results.counts,{PENDING:0,ACCEPTED:0,REJECTED:0,HOLD:0});assert.equal(v.results.complete,true);
});

test('visualize signed Task and Result catalogues using separate exact denominators',async()=>{
  const f=fixture(),v=await f.read();
  assert.deepEqual(managementEvidenceBreakdown('tasks',v.tasks).segments.map(s=>[s.key,s.count]),[['SIGNED',1],['HOLD',1]]);
  assert.deepEqual(managementEvidenceBreakdown('results',v.results).segments.map(s=>[s.key,s.count]),[['PENDING',1],['ACCEPTED',1],['REJECTED',1],['HOLD',1]]);
});
test('bounded page exposes unread portion as unknown, never as work in progress',async()=>{
  const f=fixture();f.task.rows=Array.from({length:16},(_,i)=>f.signed(i+1));f.task.total=19;f.task.nextOffset=16;
  f.result.rows=Array.from({length:16},(_,i)=>f.row(i+1,'ACCEPTED'));f.result.total=40;
  const v=await f.read();
  for(const [kind,total,unread] of [['tasks',19,3],['results',40,24]]){
    const b=managementEvidenceBreakdown(kind,v[kind]);
    assert.equal(b.total,total);assert.equal(b.examined,16);
    assert.deepEqual(b.segments.at(-1),{key:'UNREAD',label:'Вне прочитанной страницы',tone:'unknown',count:unread});
    assert.equal(b.segments.reduce((n,s)=>n+s.count,0),total);
  }
});
test('unavailable, stale and inconsistent evidence never becomes a zero or complete chart',()=>{
  for(const kind of ['tasks','results','workspace']){
    for(const source of [null,{state:'UNAVAILABLE'},{status:'SOURCE_CHANGED'},{state:'READ',total:2,examined:1,complete:true}])
      assert.equal(managementEvidenceBreakdown(kind,source),null);
  }
  assert.equal(managementEvidenceBreakdown('tasks',{state:'READ',total:5,examined:2,complete:false,verified:2,hold:1}),null);
  assert.equal(managementEvidenceBreakdown('results',{state:'READ',total:2,examined:2,complete:true,counts:{PENDING:1,ACCEPTED:-1,REJECTED:2,HOLD:0}}),null);
  assert.equal(managementEvidenceBreakdown('constructor',{}),null);
});
test('empty catalogue is verified zero; Workspace distribution uses only local original readback',()=>{
  assert.deepEqual(managementEvidenceBreakdown('tasks',{state:'READ',total:0,examined:0,complete:true,verified:0,hold:0}).segments.map(s=>s.count),[0,0]);
  const source={status:'CURRENT_LOCAL_READBACK',originalKernelReadback:true,
    completeOrganizationInventory:false,executionStateVerified:false,signedReceiptVerified:false,
    counts:{tasks:8,TASK_PRESENT:3,RESULT_PRESENT:2,REVISION_REVIEW:2,TASK_MISSING:1}};
  const b=managementEvidenceBreakdown('workspace',source);
  assert.equal(b.total,8);assert.equal(b.examined,8);
  assert.deepEqual(b.segments.map(s=>[s.key,s.count]),[['TASK_PRESENT',3],['RESULT_PRESENT',2],['REVISION_REVIEW',2],['TASK_MISSING',1]]);
  for(const flag of ['completeOrganizationInventory','executionStateVerified','signedReceiptVerified'])
    assert.equal(managementEvidenceBreakdown('workspace',{...source,[flag]:true}),null);
  assert.equal(managementEvidenceBreakdown('workspace',{...source,counts:{...source.counts,tasks:9}}),null);
});
