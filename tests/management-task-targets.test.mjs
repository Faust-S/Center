import test from 'node:test';
import assert from 'node:assert/strict';
import {managementTargetBinding,projectManagementTaskTargets,readManagementTaskTargets,managementRequestedRecipient,readManagementTaskTargetSelection,readManagementTaskTargetPage,isManagementTaskCapacityHold} from '../src/management-task-targets.mjs';
const fixture=()=>{
 const holder={organizationId:'org:one',workspaceId:'workspace:one',personId:'person:head',contextId:'context:one',contextEpoch:2,originalReadback:true,independentHolder:true,holderProofVerified:true,groupStates:{issue:'SIGNED_ACTIVE'},grants:[{kind:'management-task-assign',grantId:'grant:assign'}]};
 const view={status:'D3_HOLDER_READY',taskAvailable:true,holder};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const row=n=>({recipientId:'person:'+n,enrollmentId:'enroll:'+n,grantId:'grant:'+n,assignmentGrantId:'grant:assign',expiresAt:'2027-01-01T00:00:00.000Z'});
 const source={...binding,schema:'IWXA_T3_MANAGEMENT_TASK_TARGETS/1',registryDigest:'a'.repeat(64),total:2,truncated:false,originalReadback:true,taskSigned:false,taskDelivered:false,rows:[row(1),row(2)]};
 return {view,holder,binding,source,row};
};
test('only exact native recipient rows are copied; input remains unchanged',()=>{
 const f=fixture(),before=JSON.stringify(f),p=projectManagementTaskTargets(f.view,f.source);assert.equal(JSON.stringify(f),before);
 assert.deepEqual(p.rows,f.source.rows);assert.notEqual(p.rows,f.source.rows);assert.deepEqual(p.binding,f.binding);assert.equal(p.total,2);
});
test('lost rights, wrong context, no independent holder or proof hide all targets',()=>{
 for(const edit of [f=>f.view.taskAvailable=false,f=>f.holder.groupStates.issue='HOLD',f=>f.holder.independentHolder=false,f=>f.holder.holderProofVerified=false,f=>f.source.contextEpoch++,f=>f.source.actorId='person:other',f=>f.source.workspaceId='ws:other',f=>f.source.organizationId='org:other']){
   const f=fixture();edit(f);assert.equal(projectManagementTaskTargets(f.view,f.source),null);
 }
});
test('invalid page, duplicate identity, self-target or foreign grant fail closed',()=>{
 for(const edit of [f=>f.source.total++,f=>f.source.truncated=true,f=>f.source.rows[1].recipientId=f.source.rows[0].recipientId,f=>f.source.rows[1].enrollmentId=f.source.rows[0].enrollmentId,f=>f.source.rows[1].grantId=f.source.rows[0].grantId,f=>f.source.rows[0].recipientId=f.holder.personId,f=>f.source.rows[0].assignmentGrantId='grant:other',f=>f.source.rows[0].expiresAt='2026-02-30T00:00:00.000Z',f=>f.source.taskSigned=true,f=>f.source.taskDelivered=true,f=>f.source.registryDigest='invalid']){
   const f=fixture();edit(f);assert.equal(projectManagementTaskTargets(f.view,f.source),null);
 }
});
test('empty confirmed and bounded incomplete lists are distinct',()=>{
 const f=fixture();Object.assign(f.source,{rows:[],total:0});assert.equal(projectManagementTaskTargets(f.view,f.source).total,0);
 Object.assign(f.source,{rows:Array.from({length:256},(_,i)=>f.row(i)),total:257,truncated:true});const page=projectManagementTaskTargets(f.view,f.source);assert.equal(page.rows.length,256);assert.equal(page.total,257);assert.equal(page.truncated,true);
});
test('one original native read and no write, abort on stale session',async()=>{
 const f=fixture(),calls=[];let current=true;
 const invoke=async(command,args)=>{calls.push({command,args});return f.source;};
 assert.equal(await readManagementTaskTargets({view:f.view,invoke}),f.source);
 assert.deepEqual(calls,[{command:'center_management_holder_task',args:{binding:f.binding,operation:'d3ManagementTaskTargets',input:{}}}]);
 assert.equal(await readManagementTaskTargets({view:f.view,invoke,isCurrent:()=>false}),null);assert.equal(calls.length,1);
 assert.equal(await readManagementTaskTargets({view:f.view,invoke:async()=>{current=false;return f.source;},isCurrent:()=>current}),null);
 await assert.rejects(readManagementTaskTargets({view:f.view,invoke:async()=>({...f.source,taskSigned:true})}),/TARGETS_REQUIRED/);
});
test('preselection never substitutes a different recipient after refresh',()=>{
 const f=fixture();let page=projectManagementTaskTargets(f.view,f.source);assert.equal(managementRequestedRecipient(page,'person:2'),'person:2');
 f.source.rows.pop();f.source.total=1;page=projectManagementTaskTargets(f.view,f.source);assert.equal(managementRequestedRecipient(page,'person:2'),'');assert.equal(managementRequestedRecipient(null,'person:1'),'');
 assert.deepEqual(managementTargetBinding(f.view),f.binding);
});
test('direct card selection survives only with the same enrollment and grants',()=>{
 const f=fixture(),before=projectManagementTaskTargets(f.view,f.source).rows[1];
 assert.equal(managementRequestedRecipient(projectManagementTaskTargets(f.view,f.source),before),'person:2');
 for(const key of ['enrollmentId','grantId']){
   const g=fixture();g.source.rows[1][key]+=':replacement';
   const page=projectManagementTaskTargets(g.view,g.source);assert.ok(page);
   assert.equal(managementRequestedRecipient(page,before),'');
   assert.equal(managementRequestedRecipient(page,page.rows[1]),'person:2');
 }
 const g=fixture();g.holder.grants[0].grantId='grant:new-assignment';g.source.rows.forEach(r=>r.assignmentGrantId='grant:new-assignment');
 const page=projectManagementTaskTargets(g.view,g.source);assert.ok(page);assert.equal(managementRequestedRecipient(page,before),'');
});
test('same identity with renewed expiry or unrelated registry change does not force another selection',()=>{
 const f=fixture(),before=projectManagementTaskTargets(f.view,f.source).rows[0];
 f.source.registryDigest='b'.repeat(64);f.source.rows[0].expiresAt='2027-02-01T00:00:00.000Z';
 assert.equal(managementRequestedRecipient(projectManagementTaskTargets(f.view,f.source),before),'person:1');
 assert.equal(managementRequestedRecipient(projectManagementTaskTargets(f.view,f.source),null),'');
 assert.equal(managementRequestedRecipient(null,before),'');
});

test('follow-up resolves executor 257 only through the original exact lookup',async()=>{
 const f=fixture(),executor=f.row(257);
 const list={...f.source,total:257,rows:Array.from({length:256},(_,i)=>f.row(i+1)),truncated:true};
 const exact={...f.source,registryDigest:'b'.repeat(64),exactRecipientLookup:true,
   requestedRecipientId:executor.recipientId,total:1,rows:[executor]};
 const calls=[];
 const read=async input=>{calls.push(input);return input.recipientId?exact:{...list,exactRecipientLookup:true};};
 const found=await readManagementTaskTargetSelection({view:f.view,read,executor:executor.recipientId});
 assert.equal(managementRequestedRecipient(found.page,executor.recipientId),executor.recipientId);
 assert.equal(found.page.registryDigest,exact.registryDigest);
 assert.deepEqual(calls,[{},{recipientId:executor.recipientId}]);
 let oldCalls=0;
 const old=await readManagementTaskTargetSelection({view:f.view,executor:executor.recipientId,read:async()=>{oldCalls++;return list;}});
 assert.equal(oldCalls,1);assert.equal(old.page.truncated,true);
 assert.equal(managementRequestedRecipient(old.page,executor.recipientId),'');
 for(const patch of [{requestedRecipientId:'person:other'},{contextEpoch:3},{rows:[f.row(1)]},{exactRecipientLookup:false}]){
   await assert.rejects(readManagementTaskTargetSelection({view:f.view,executor:executor.recipientId,
     read:async input=>input.recipientId?{...exact,...patch}:{...list,exactRecipientLookup:true}}),/TARGETS_REQUIRED/);
 }
 const blank=await readManagementTaskTargetSelection({view:f.view,executor:executor.recipientId,
   read:async input=>input.recipientId?{...exact,total:0,rows:[]}:{...list,exactRecipientLookup:true}});
 assert.equal(blank.page.truncated,false);assert.deepEqual(blank.page.rows,[]);
 assert.equal(projectManagementTaskTargets(f.view,exact),null);
});

test('roster pagination sees recipients 257–513 and keeps a stable listing snapshot',async()=>{
 const f=fixture(),rosterDigest='d'.repeat(64),rows=Array.from({length:513},(_,i)=>f.row(i+1));
 const first={...f.source,rosterDigest,rows:rows.slice(0,256),total:513,truncated:true};
 assert.equal(projectManagementTaskTargets(f.view,first).nextOffset,256);
 const read=async({offset,expectedRosterDigest})=>{
   assert.equal(expectedRosterDigest,rosterDigest);
   return {...first,offset,status:'CURRENT_LOCAL_READBACK',rows:rows.slice(offset,offset+256),
     nextOffset:offset+256<rows.length?offset+256:null};
 };
 const second=await readManagementTaskTargetPage({view:f.view,read,offset:256,rosterDigest});
 assert.equal(second.page.rows[0].recipientId,'person:257');
 assert.equal(second.page.nextOffset,512);
 const last=await readManagementTaskTargetPage({view:f.view,read,offset:512,rosterDigest});
 assert.equal(last.page.rows[0].recipientId,'person:513');assert.equal(last.page.nextOffset,null);
 assert.equal(projectManagementTaskTargets(f.view,last.source),null);
 for(const edit of [{rosterDigest:'c'.repeat(64)},{offset:768},{nextOffset:768},{contextEpoch:3}]){
   await assert.rejects(readManagementTaskTargetPage({view:f.view,offset:512,rosterDigest,
     read:async q=>({...await read(q),...edit})}),/TARGETS_REQUIRED/);
 }
});
test('a changed roster restarts at the first page with fresh evidence',async()=>{
 const f=fixture(),rosterDigest='d'.repeat(64),newDigest='e'.repeat(64);
 const calls=[];
 const read=async query=>{
   calls.push(query);
   return query.offset?{...f.source,rosterDigest:newDigest,rows:[],total:0,truncated:false,
     offset:256,status:'SOURCE_CHANGED',nextOffset:null}:{...f.source,rosterDigest:newDigest};
 };
 const x=await readManagementTaskTargetPage({view:f.view,read,offset:256,rosterDigest});
 assert.equal(x.changed,true);assert.equal(x.page.offset,0);assert.equal(x.page.rosterDigest,newDigest);
 assert.deepEqual(calls,[{offset:256,expectedRosterDigest:rosterDigest},{}]);
});

test('an old owner, an available catalog and a full catalog stay distinct',()=>{
 const f=fixture();
 assert.equal(projectManagementTaskTargets(f.view,f.source).issueCapacityAvailable,null);
 for(const value of [true,false])
   assert.equal(projectManagementTaskTargets(f.view,{...f.source,issueCapacityAvailable:value}).issueCapacityAvailable,value);
 assert.equal(projectManagementTaskTargets(f.view,{...f.source,issueCapacityAvailable:'true'}),null);
});
test('release the recovery marker only for a definite no-write capacity reply',()=>{
 const taskId='task:new';
 const reply={status:'TASK_CAPACITY_HOLD',taskId,found:false,originalReadback:true,taskSigned:false,
    taskDelivered:false,issueCapacityAvailable:false};
 assert.equal(isManagementTaskCapacityHold(reply,taskId),true);
 for(const patch of [{taskId:'task:other'},{taskSigned:true},{originalReadback:false},{packageSha256:'a'.repeat(64)},
   {issueCapacityAvailable:true},{status:'ORIGINAL_SIGNED_CARRIER_WITHOUT_INVENTORY_HOLD'}])
   assert.equal(isManagementTaskCapacityHold({...reply,...patch},taskId),false);
});
