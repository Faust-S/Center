import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareDepartmentInvitationPlan,projectDepartmentInvitation,departmentRecipientLabel} from '../src/management-department-context.mjs';
const fixture=()=>({identity:{workspaceId:'ws:one',contacts:[{participantId:'a',name:'Head',status:'ON_READ_PAGE',link:{personId:'p:head',enrollmentId:'e:head'}},{participantId:'b',name:'Alice',status:'ON_READ_PAGE',link:{personId:'p:a',enrollmentId:'e:a'}},{participantId:'c',name:'Bob',status:'NOT_OBSERVED',link:{personId:'p:b',enrollmentId:'e:b'}},{participantId:'d',name:'Changed',status:'ENROLLMENT_CHANGED',link:{personId:'p:d',enrollmentId:'e:d'}},{participantId:'e',name:'Other',status:'ON_READ_PAGE',link:{personId:'p:e',enrollmentId:'e:e'}}],units:[{id:'u:one',name:'Production',workspacePlanned:true,participantIds:['a','b','c','d']},{id:'u:two',name:'Sales',workspacePlanned:true,participantIds:['e']},{id:'u:remote',name:'Remote',workspacePlanned:false,participantIds:['e']}]},plan:{appointments:[{participantId:'a',scope:{kind:'DEPARTMENT',ids:['u:one','u:remote']}},{participantId:'e',scope:{kind:'DEPARTMENT',ids:['u:two']}}]},grant:{groupStates:{issue:'SIGNED_ACTIVE'},workspaceId:'ws:one',employeePersonId:'p:head',enrollmentId:'e:head'}});
test('only explicit appointed current workspace units, linked members on and outside page, no unrelated unit',()=>{
 const f=fixture(),before=structuredClone(f);assert.deepEqual(prepareDepartmentInvitationPlan(f),{units:[{id:'u:one',name:'Production',members:[{personId:'p:a',enrollmentId:'e:a',name:'Alice'},{personId:'p:b',enrollmentId:'e:b',name:'Bob'}]}]});assert.deepEqual(f,before);
});
test('no matching management appointment, enrollment, workspace or issue right yields no proposal',()=>{
 for(const edit of [f=>f.grant.enrollmentId='other',f=>f.grant.workspaceId='other',f=>f.grant.groupStates.issue='HOLD',f=>f.plan.appointments[0].scope.kind='ORGANIZATION',f=>f.identity.contacts[0].status='NOT_OBSERVED']){const f=fixture();edit(f);assert.equal(prepareDepartmentInvitationPlan(f),null);}
});
test('over-limit plan is not silently truncated',()=>{
 const f=fixture();f.identity.units=Array.from({length:65},(_,i)=>({id:'unit:'+i,name:'Unit '+i,workspacePlanned:true,participantIds:[]}));f.plan.appointments[0].scope.ids=f.identity.units.map(u=>u.id);assert.equal(prepareDepartmentInvitationPlan(f),null);
});
const received=()=>({binding:{organizationId:'org:one',workspaceId:'ws:one',actorId:'p:head'},assignmentGrantId:'g:assign',rows:[{recipientId:'p:a',enrollmentId:'e:a',grantId:'g:a',assignmentGrantId:'g:assign',expiresAt:'2027-01-01T00:00:00.000Z'}],source:{departmentContext:{schema:'IWXA_T3_MANAGEMENT_DEPARTMENT_CONTEXT/1',organizationId:'org:one',workspaceId:'ws:one',personId:'p:head',enrollmentId:'e:head',assignmentGrantId:'g:assign',observedAt:'2026-12-04T09:00:00.000Z',units:[{id:'u:one',name:'Production',memberTotal:2,members:[{personId:'p:a',enrollmentId:'e:a',name:'Alice',grantId:'g:a'}]}]}}});
test('only signed context presentation fields are exposed with original target binding',()=>{
 const f=received();assert.deepEqual(projectDepartmentInvitation(f),{observedAt:'2026-12-04T09:00:00.000Z',units:[{id:'u:one',name:'Production',memberTotal:2,members:[{executorId:'p:a',name:'Alice'}]}]});
});
test('legacy and malformed or unconfirmed metadata are ignored independently',()=>{
 for(const edit of [f=>delete f.source.departmentContext,f=>f.binding.workspaceId='foreign',f=>f.assignmentGrantId='foreign',f=>f.rows[0].enrollmentId='foreign',f=>f.rows[0].grantId='foreign',f=>f.rows=[],f=>f.source.departmentContext.units[0].memberTotal=0,f=>f.source.departmentContext.units[0].members[0].name='\n']){const f=received();edit(f);assert.equal(projectDepartmentInvitation(f),null);}
});

test('recipient labels agree across views and remain exact with conflicting names',()=>{
 const f=received(),d=projectDepartmentInvitation(f);
 assert.equal(departmentRecipientLabel(d,'p:a'),'Alice (p:a)');
 assert.equal(departmentRecipientLabel(d,'p:unknown'),'p:unknown');
 assert.equal(departmentRecipientLabel(null,'p:a'),'p:a');
 const duplicate={...d.units[0],id:'u:two'};
 assert.equal(departmentRecipientLabel({...d,units:[...d.units,duplicate]},'p:a'),'Alice (p:a)');
 assert.equal(departmentRecipientLabel({...d,units:[...d.units,{...duplicate,members:[{executorId:'p:a',name:'Different'}]}]},'p:a'),'p:a');
});
test('no stale or re-enrolled name survives an unconfirmed target page',()=>{
 const f=received();f.rows[0].enrollmentId='e:replacement';
 assert.equal(departmentRecipientLabel(projectDepartmentInvitation(f),'p:a'),'p:a');
});
