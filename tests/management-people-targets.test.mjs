import test from 'node:test';
import assert from 'node:assert/strict';
import {projectManagementPeople} from '../src/management-people.mjs';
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
