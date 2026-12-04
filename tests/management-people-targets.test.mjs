import test from 'node:test';
import assert from 'node:assert/strict';
import {projectManagementPeople,projectManagementDepartmentWork} from '../src/management-people.mjs';
const hash='a'.repeat(64);
function fixture(){
 const holder={organizationId:'org:one',workspaceId:'ws:one',personId:'person:manager',contextId:'ctx:one',contextEpoch:1,originalReadback:true,independentHolder:true,holderProofVerified:true,groupStates:{issue:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE'},grants:[{kind:'management-task-assign',grantId:'grant:assign'}]};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,taskInventoryAvailable:true,resultAvailable:true};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const target=n=>({recipientId:'person:'+n,enrollmentId:'enroll:'+n,grantId:'grant:'+n,assignmentGrantId:'grant:assign',expiresAt:'2027-01-01T00:00:00.000Z'});
 const targets={...binding,schema:'IWXA_T3_MANAGEMENT_TASK_TARGETS/1',originalReadback:true,taskSigned:false,taskDelivered:false,registryDigest:hash,total:2,truncated:false,rows:[target(1),target(2)]};
 const overview={actions:{binding,tasks:[{taskId:'task:1',recipientId:'person:1',taskRevisionId:hash,packageSha256:hash,title:'Task'}],results:[{taskId:'task:1',executorId:'person:3',packageSha256:hash,decisionState:'PENDING',title:'Result'}]},tasks:{state:'READ',total:1,examined:1,complete:true,verified:1,hold:0},results:{state:'READ',total:1,examined:1,complete:true,counts:{PENDING:1,ACCEPTED:0,REJECTED:0,HOLD:0}}};
 return {view,targets,overview};
}
test('new recipient appears without task history and joins existing work by exact identity',()=>{
 const f=fixture(),r=projectManagementPeople(f);assert.deepEqual(r.people.map(p=>p.executorId),['person:3','person:1','person:2']);
 assert.equal(r.people[0].target,null);assert.equal(r.people[1].tasks.length,1);assert.equal(r.people[2].target.grantId,'grant:2');assert.deepEqual(r.people[2].tasks,[]);assert.deepEqual(r.targets,{total:2,examined:2,truncated:false});
});
test('targets alone are sufficient for people cards, not for claims about work counts',()=>{
 const f=fixture();f.overview=null;const r=projectManagementPeople(f);assert.equal(r.people.length,2);assert.ok(r.people.every(p=>p.tasks===null&&p.results===null&&p.workspace===null));
});
test('stale target evidence leaves independently verified work unchanged',()=>{
 const f=fixture();f.targets.contextEpoch++;const r=projectManagementPeople(f);assert.equal(r.targets,null);assert.deepEqual(r.people.map(p=>p.executorId),['person:3','person:1']);assert.ok(r.people.every(p=>p.target===null));
});
test('revoked issue permission hides targets but not independently available result',()=>{
 const f=fixture();f.view.holder.groupStates.issue='HOLD';const r=projectManagementPeople(f);assert.equal(r.targets,null);assert.deepEqual(r.people.map(p=>p.executorId),['person:3']);assert.equal(r.people[0].tasks,null);
});

function withDepartments(){
 const f=fixture();
 const member=n=>({personId:'person:'+n,enrollmentId:'enroll:'+n,name:'Person '+n,grantId:'grant:'+n});
 f.targets.departmentContext={schema:'IWXA_T3_MANAGEMENT_DEPARTMENT_CONTEXT/1',organizationId:'org:one',workspaceId:'ws:one',personId:'person:manager',enrollmentId:'enroll:manager',assignmentGrantId:'grant:assign',observedAt:'2026-12-04T09:00:00.000Z',units:[
   {id:'unit:empty',name:'Unconfirmed',memberTotal:1,members:[]},
   {id:'unit:b',name:'Second',memberTotal:1,members:[member(2)]},
   {id:'unit:a',name:'First',memberTotal:3,members:[member(1),member(2)]}
 ]};
 f.overview.actions.results.push({taskId:'task:2',executorId:'person:1',packageSha256:'b'.repeat(64),decisionState:'PENDING',title:'Pending'});
 f.overview.results={state:'READ',total:20,examined:16,complete:false,counts:{PENDING:2,ACCEPTED:0,REJECTED:0,HOLD:14}};
 return f;
}
test('department work summarizes only observed records for verified members and prioritizes pending decisions',()=>{
 const f=withDepartments(),v=projectManagementPeople(f),before=JSON.stringify(v),units=projectManagementDepartmentWork(v);
 assert.deepEqual(units.map(u=>u.id),['unit:a','unit:b','unit:empty']);
 assert.deepEqual(units[0],{id:'unit:a',name:'First',memberTotal:3,confirmedMembers:2,sharedMembers:1,tasks:1,results:{pending:1,accepted:0,rejected:0},pendingRows:[{taskId:'task:2',executorId:'person:1',packageSha256:'b'.repeat(64),decisionState:'PENDING',title:'Pending'}],corrections:null});
 assert.deepEqual(units[1].results,{pending:0,accepted:0,rejected:0});assert.equal(units[1].sharedMembers,1);
 assert.equal(units[2].confirmedMembers,0);assert.equal(units[2].results,null);assert.equal(units[2].tasks,null);assert.equal(JSON.stringify(v),before);
 // A historical Result outside the confirmed unit is not silently counted there.
 assert.equal(v.people.find(p=>p.executorId==='person:3').results.length,1);
});
test('unread or revoked sources remain unknown rather than zero',()=>{
 const f=withDepartments();f.view.holder.groupStates.review='HOLD';const v=projectManagementPeople(f),units=projectManagementDepartmentWork(v);
 assert.ok(units.every(u=>u.results===null&&u.corrections===null));assert.equal(units.find(u=>u.id==='unit:a').tasks,1);
 f.overview=null;assert.ok(projectManagementDepartmentWork(projectManagementPeople(f)).every(u=>u.tasks===null&&u.results===null));
 f.view.holder.groupStates.issue='HOLD';assert.equal(projectManagementPeople(f),null);
});
test('corrections are counted only from the verified original references, and stale context has no unit totals',()=>{
 const f=withDepartments();f.corrections={checked:1,hold:0,withoutVerifiedReference:0,rows:[{task:f.overview.actions.tasks[0],originalResultHash:'c'.repeat(64)}]};
 let v=projectManagementPeople(f),units=projectManagementDepartmentWork(v);assert.equal(units[0].corrections,1);assert.equal(units[1].corrections,0);
 f.corrections.rows[0].task={...f.corrections.rows[0].task,taskRevisionId:'d'.repeat(64)};
 assert.ok(projectManagementDepartmentWork(projectManagementPeople(f)).every(u=>u.corrections===null));
 f.targets.contextEpoch++;v=projectManagementPeople(f);assert.deepEqual(projectManagementDepartmentWork(v),[]);
});
test('overlapping units intentionally count the same authorized work separately without a global total',()=>{
 const f=withDepartments();f.targets.departmentContext.units[1].members.push({...f.targets.departmentContext.units[2].members[0]});f.targets.departmentContext.units[1].memberTotal=2;
 const units=projectManagementDepartmentWork(projectManagementPeople(f));assert.equal(units[0].sharedMembers,2);assert.equal(units[1].sharedMembers,2);assert.equal(units[0].tasks,1);assert.equal(units[1].tasks,1);
});

test('department queue gives direct original package identities, excludes decisions and people outside unit',()=>{
 const f=withDepartments();
 f.overview.actions.results.push({taskId:'task:3',executorId:'person:2',packageSha256:'c'.repeat(64),decisionState:'PENDING',title:'Second employee'},
  {taskId:'task:4',executorId:'person:1',packageSha256:'d'.repeat(64),decisionState:'ACCEPTED',title:'Already accepted'});
 f.overview.results.counts={PENDING:3,ACCEPTED:1,REJECTED:0,HOLD:12};
 const v=projectManagementPeople(f),units=projectManagementDepartmentWork(v),a=units.find(u=>u.id==='unit:a'),b=units.find(u=>u.id==='unit:b');
 assert.equal(a.pendingRows.length,a.results.pending);
 assert.deepEqual(a.pendingRows.map(r=>r.packageSha256).sort(),['b'.repeat(64),'c'.repeat(64)]);
 assert.deepEqual(b.pendingRows.map(r=>r.packageSha256),['c'.repeat(64)]);
 assert.ok(a.pendingRows.every(r=>r.decisionState==='PENDING'));
 f.view.holder.groupStates.review='HOLD';
 assert.ok(projectManagementDepartmentWork(projectManagementPeople(f)).every(u=>u.pendingRows===null));
});
test('observed empty queue differs from an unread or unconfirmed department',()=>{
 const f=withDepartments(),units=projectManagementDepartmentWork(projectManagementPeople(f));
 assert.deepEqual(units.find(u=>u.id==='unit:b').pendingRows,[]);
 assert.equal(units.find(u=>u.id==='unit:empty').pendingRows,null);
 f.targets.contextEpoch++;
 assert.deepEqual(projectManagementDepartmentWork(projectManagementPeople(f)),[]);
});
