import test from 'node:test';
import assert from 'node:assert/strict';
import {emptyDraft, applyDraftCommand as apply, encodeDraft, decodeDraft, overview, assignmentText, managementRoleTemplate} from '../src/organization.mjs';
const time = '2026-11-04T12:00:00.000Z';
function fixture() {
  let sequence = 0, state = emptyDraft(time);
  const run = command => state = apply(state, command, {id: () => `id-${++sequence}`, now: () => time});
  run({type:'CREATE_ORGANIZATION', name:'North group'}); const orgId = state.activeOrganizationId;
  run({type:'ADD_WORKSPACE', organizationId:orgId, name:'Operations'});
  run({type:'ADD_PARTICIPANT', organizationId:orgId, name:'Anna', roleLabel:'Coordinator'});
  run({type:'ADD_PARTICIPANT', organizationId:orgId, name:'Boris', roleLabel:'Reviewer'});
  const org = state.organizations[0];
  const assignment = {type:'SAVE_ASSIGNMENT', organizationId:orgId, title:'Prepare a proposal', workspaceId:org.workspaces[0].id,
    assigneeId:org.participants[0].id, reviewerId:org.participants[1].id, criteria:'Three alternatives', description:'Compare suppliers', dueDate:'2026-11-10'};
  return {run, assignment, get state() {return state;}, orgId};
}
test('starts empty, no seeded people or authority', () => {const s=emptyDraft(time); assert.equal(s.organizations.length,0); assert.equal(overview(s).accepted,null);});
test('zero, one and multiple participants are valid', () => {let s=apply(emptyDraft(time),{type:'CREATE_ORGANIZATION',name:'One'},{id:()=> 'org'});assert.equal(s.organizations[0].participants.length,0);s=apply(s,{type:'ADD_PARTICIPANT',organizationId:'org',name:'Person'},{id:()=> 'person'});assert.equal(s.organizations[0].participants.length,1);assert.equal(s.organizations[0].participants[0].credentialState,'NOT_ENROLLED');});
test('two independent drafts for the same person', () => {const f=fixture(); f.run(f.assignment); f.run({...f.assignment,title:'Second'});const a=f.state.organizations[0].assignments;assert.equal(a.length,2);assert.equal(a[0].assigneeId,a[1].assigneeId);assert.notEqual(a[0].id,a[1].id);});
test('draft edits retain id but cannot overwrite concurrent edit', () => {const f=fixture();f.run(f.assignment);const a=f.state.organizations[0].assignments[0];f.run({...f.assignment,assignmentId:a.id,expectedEditNumber:1,title:'Updated'});assert.equal(f.state.organizations[0].assignments[0].editNumber,2);assert.throws(()=>f.run({...f.assignment,assignmentId:a.id,expectedEditNumber:1}),/DRAFT_EDIT_CONFLICT/);});
test('switching org invalidates old command context', () => {const f=fixture(); f.run({type:'CREATE_ORGANIZATION',name:'South'});assert.throws(()=>f.run(f.assignment),/ORGANIZATION_CONTEXT_CHANGED/);assert.equal(f.state.organizations[1].assignments.length,0);});
test('foreign workspace or person is rejected', () => {const f=fixture();assert.throws(()=>f.run({...f.assignment,workspaceId:'foreign'}),/WORKSPACE_NOT_FOUND/);assert.throws(()=>f.run({...f.assignment,assigneeId:'foreign'}),/ASSIGNEE_NOT_FOUND/);});
test('draft snapshot roundtrip retains Unicode, ids and editor metadata', () => {const f=fixture();f.run({...f.assignment,title:'\u041f\u043e\u0440\u0443\u0447\u0435\u043d\u0438\u0435 \ud83c\udf0d'});assert.deepEqual(decodeDraft(encodeDraft(f.state)),f.state);});
test('corrupt snapshot is not an empty organization', () => {assert.throws(()=>decodeDraft('{broken'),/DRAFT_JSON_INVALID/);assert.throws(()=>decodeDraft('{"format":"other"}'),/DRAFT_FORMAT_INVALID/);});
test('draft file cannot claim issued credentials or accepted result', () => {const f=fixture();f.run(f.assignment);const s=structuredClone(f.state);s.organizations[0].assignments[0].status='ACCEPTED';assert.throws(()=>decodeDraft(JSON.stringify(s)),/DRAFT_AUTHORITY_CLAIM_DENIED/);s.organizations[0].assignments[0].status='DRAFT';s.organizations[0].participants[0].credentialState='ACTIVE';assert.throws(()=>decodeDraft(JSON.stringify(s)),/DRAFT_CREDENTIAL_CLAIM_DENIED/);});
test('format for existing T3 task preserves criteria and recipient', () => {const f=fixture();f.run(f.assignment);const org=f.state.organizations[0];const s=assignmentText(org,org.assignments[0]);assert.match(s,/Three alternatives/);assert.match(s,/Anna/);assert.match(s,/Boris/);assert.match(s,/2026-11-10/);});
test('blank fields and invalid date are rejected', () => {const f=fixture();assert.throws(()=>f.run({...f.assignment,title:'  '}),/TITLE_REQUIRED/);assert.throws(()=>f.run({...f.assignment,dueDate:'2026-02-30'}),/DUE_DATE_INVALID/);});
test('pure command never mutates old state on success or failure', () => {const f=fixture();const before=encodeDraft(f.state);const old=f.state;f.run(f.assignment);assert.equal(encodeDraft(old),before);const next=encodeDraft(f.state);assert.throws(()=>f.run({...f.assignment,priority:'invalid'}));assert.equal(encodeDraft(f.state),next);});

test('manager plans Personal Agent access without issuing a license or a grant', () => {
  const f=fixture(), person=f.state.organizations[0].participants[0];
  f.run({type:'PLAN_PERSONAL_AGENT_ACCESS',organizationId:f.orgId,participantId:person.id,plan:'PLANNED'});
  const updated=f.state.organizations[0].participants[0];
  assert.equal(updated.personalAgentPlan,'PLANNED');
  assert.equal(updated.credentialState,'NOT_ENROLLED');
  assert.equal('licenseId' in updated,false);
  assert.equal('entitlement' in updated,false);
  assert.throws(()=>f.run({type:'PLAN_PERSONAL_AGENT_ACCESS',organizationId:f.orgId,participantId:person.id,plan:'ACTIVE'}),/AGENT_SEAT_PLAN_INVALID/);
  assert.equal(f.state.organizations[0].participants[0].personalAgentPlan,'PLANNED');
  f.run({type:'PLAN_PERSONAL_AGENT_ACCESS',organizationId:f.orgId,participantId:person.id,plan:'NONE'});
  assert.equal(f.state.organizations[0].participants[0].personalAgentPlan,'NONE');
});

test('Atlas plan link follows exact project revision and survives manager draft roundtrip', () => {
  const f=fixture(), workspace=f.state.organizations[0].workspaces[0];
  f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,
    atlasRef:{projectId:'atlas:project-42',revision:'revision-1'}});
  const link=f.state.organizations[0].workspaces[0].atlasRef;
  f.run({...f.assignment,atlasRef:link});
  f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,
    atlasRef:{projectId:'atlas:project-42',revision:'revision-2'}});
  assert.equal(f.state.organizations[0].assignments[0].atlasRef.revision,'revision-1');
  assert.equal(f.state.organizations[0].workspaces[0].atlasRef.revision,'revision-2');
  assert.deepEqual(decodeDraft(encodeDraft(f.state)),f.state);
  const org=f.state.organizations[0];
  assert.match(assignmentText(org,org.assignments[0]),/atlas:project-42 @ revision-1/);
  assert.throws(()=>f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,atlasRef:{projectId:'',revision:'revision-3'}}),/ATLAS_REFERENCE_INVALID/);
});

test('independent corporate Task can omit Atlas while Workspace retains canonical project link', () => {
  const f=fixture(),workspace=f.state.organizations[0].workspaces[0];
  const linked={projectId:'atlas:original',workId:'atlas:work-1',revision:'9'};
  f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,atlasRef:linked});
  f.run({...f.assignment,atlasRef:null});
  const task=f.state.organizations[0].assignments[0];
  assert.equal(task.atlasRef,null);
  assert.deepEqual(f.state.organizations[0].workspaces[0].atlasRef,linked);
  assert.doesNotMatch(assignmentText(f.state.organizations[0],task),/Atlas project:/);
  assert.deepEqual(decodeDraft(encodeDraft(f.state)).organizations[0].assignments[0].atlasRef,null);
  f.run({...f.assignment,assignmentId:task.id,expectedEditNumber:1,atlasRef:null,title:'Still independent'});
  assert.equal(f.state.organizations[0].assignments[0].atlasRef,null);
  assert.deepEqual(f.state.organizations[0].workspaces[0].atlasRef,linked);
});

test('Atlas and license plans cannot be edited across organizational contexts', () => {
  const f=fixture(),org=f.state.organizations[0],person=org.participants[0],workspace=org.workspaces[0];
  f.run({type:'CREATE_ORGANIZATION',name:'Second'});
  assert.throws(()=>f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,atlasRef:null}),/ORGANIZATION_CONTEXT_CHANGED/);
  assert.throws(()=>f.run({type:'PLAN_PERSONAL_AGENT_ACCESS',organizationId:f.orgId,participantId:person.id,plan:'PLANNED'}),/ORGANIZATION_CONTEXT_CHANGED/);
});

test('older manager draft without Agent and Atlas fields still loads', () => {
  const f=fixture(), old=structuredClone(f.state);
  for(const p of old.organizations[0].participants)delete p.personalAgentPlan;
  for(const w of old.organizations[0].workspaces)delete w.atlasRef;
  assert.deepEqual(decodeDraft(JSON.stringify(old)),old);
});

test('work-level Atlas binding preserves exact plan edition during edits and relinks',()=>{
 const f=fixture(),workspace=f.state.organizations[0].workspaces[0];
 f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,
   atlasRef:{projectId:'atlas:project',revision:'7'}});
 f.run({...f.assignment,atlasRef:{projectId:'atlas:project',workId:'atlas:work-3',revision:'7'}});
 const first=f.state.organizations[0].assignments[0];
 f.run({type:'LINK_ATLAS_WORKSPACE',organizationId:f.orgId,workspaceId:workspace.id,
   atlasRef:{projectId:'atlas:project',revision:'8'}});
 f.run({...f.assignment,assignmentId:first.id,expectedEditNumber:1,title:'Edited work'});
 const saved=f.state.organizations[0].assignments[0];
 assert.deepEqual(saved.atlasRef,{projectId:'atlas:project',workId:'atlas:work-3',revision:'7'});
 assert.match(assignmentText(f.state.organizations[0],saved),/Atlas work: atlas:work-3/);
 assert.deepEqual(decodeDraft(encodeDraft(f.state)),f.state);
 assert.throws(()=>f.run({...f.assignment,atlasRef:{projectId:'atlas:project',workId:'',revision:'7'}}),/ATLAS_REFERENCE_INVALID/);
 f.run({...f.assignment,assignmentId:saved.id,expectedEditNumber:2,atlasRef:null});
 assert.equal(f.state.organizations[0].assignments[0].atlasRef,null);
});

test('signed Task preparation retains source applied Result IDs through local draft restart',()=>{
  const f=fixture(),base=f.state.organizations[0];
  const ref={organizationId:f.orgId,workspaceId:base.workspaces[0].id,
    taskId:'task:prior',taskRevisionId:'a'.repeat(64),
    resultRevisionId:'b'.repeat(64),acceptanceId:'acceptance:prior'};
  f.run({...f.assignment,sourceResultRef:ref});
  const before=f.state.organizations[0].assignments[0];
  assert.deepEqual(decodeDraft(encodeDraft(f.state)).organizations[0].assignments[0].sourceResultRef,ref);
  const signed=assignmentText(f.state.organizations[0],before);
  assert.match(signed,/Previously applied Result reference/);
  assert.match(signed,/acceptance:prior/);
  f.run({...f.assignment,assignmentId:before.id,expectedEditNumber:1,title:'Updated work'});
  assert.deepEqual(f.state.organizations[0].assignments[0].sourceResultRef,ref);
  f.run({...f.assignment,assignmentId:before.id,expectedEditNumber:2,sourceResultRef:null});
  assert.equal(f.state.organizations[0].assignments[0].sourceResultRef,null);
});
test('cross-org and unproven Result refs are rejected in local draft input',()=>{
  const f=fixture(),base=f.state.organizations[0];
  const ref={organizationId:f.orgId,workspaceId:base.workspaces[0].id,
    taskId:'task:prior',taskRevisionId:'a'.repeat(64),
    resultRevisionId:'b'.repeat(64),acceptanceId:'acceptance:prior'};
  assert.throws(()=>f.run({...f.assignment,sourceResultRef:{...ref,organizationId:'other'}}),
    /DRAFT_SOURCE_RESULT_SCOPE_CHANGED/);
  assert.throws(()=>f.run({...f.assignment,sourceResultRef:{...ref,resultRevisionId:'invalid'}}),
    /DRAFT_SOURCE_RESULT_REFERENCE_INVALID/);
  assert.throws(()=>f.run({...f.assignment,sourceResultRef:{...ref,accepted:true}}),
    /DRAFT_SOURCE_RESULT_REFERENCE_INVALID/);
  assert.equal(f.state.organizations[0].assignments.length,0);
});

test('Atlas resource associations are explicit, persistent and isolated in the existing organization draft',async()=>{
 const {emptyDraft,applyDraftCommand,encodeDraft,decodeDraft}=await import('../src/organization.mjs');
 let seq=0;
 const opts={id:()=> 'resource-test-'+(++seq)};
 const cmd=(s,c)=>applyDraftCommand(s,c,opts);
 let s=cmd(emptyDraft(),{type:'CREATE_ORGANIZATION',name:'First'});
 const first=s.activeOrganizationId;
 s=cmd(s,{type:'ADD_PARTICIPANT',organizationId:first,name:'Employee'});
 const person=s.organizations[0].participants[0].id;
 s=cmd(s,{type:'LINK_ATLAS_RESOURCE_PARTICIPANT',organizationId:first,resourceId:'r1',participantId:person});
 assert.deepEqual(decodeDraft(encodeDraft(s)).organizations[0].atlasResourceBindings,[{resourceId:'r1',participantId:person}]);
 s=cmd(s,{type:'CREATE_ORGANIZATION',name:'Second'});
 const second=s.activeOrganizationId;
 assert.throws(()=>cmd(s,{type:'LINK_ATLAS_RESOURCE_PARTICIPANT',organizationId:second,resourceId:'r1',participantId:person}),/PARTICIPANT_NOT_FOUND/);
 assert.throws(()=>cmd(s,{type:'LINK_ATLAS_RESOURCE_PARTICIPANT',organizationId:first,resourceId:'r1',participantId:null}),/ORGANIZATION_CONTEXT_CHANGED/);
 s=cmd(s,{type:'SELECT_ORGANIZATION',organizationId:first});
 s=cmd(s,{type:'LINK_ATLAS_RESOURCE_PARTICIPANT',organizationId:first,resourceId:'r1',participantId:null});
 assert.deepEqual(s.organizations[0].atlasResourceBindings,[]);
 assert.equal(s.organizations[1].atlasResourceBindings,undefined);
});

test('applied group pointer survives draft save and reload and rejects invalid recovery sets',()=>{
 const f=fixture();
 const ref={organizationId:f.state.organizations[0].id,workspaceId:f.assignment.workspaceId,
   taskId:'task:prior',taskRevisionId:'a'.repeat(64),resultRevisionId:'b'.repeat(64),acceptanceId:'c'.repeat(64),
   applicationRevisionIds:['b'.repeat(64),'d'.repeat(64)]};
 f.run({...f.assignment,sourceResultRef:ref});
 assert.deepEqual(decodeDraft(encodeDraft(f.state)).organizations[0].assignments[0].sourceResultRef,ref);
 for(const group of [['b'.repeat(64)],['b'.repeat(64),'b'.repeat(64)],['d'.repeat(64),'e'.repeat(64)]])
   assert.throws(()=>f.run({...f.assignment,sourceResultRef:{...ref,applicationRevisionIds:group}}),/DRAFT_SOURCE_RESULT_REFERENCE_INVALID/);
});

test('management design roundtrips, supports hierarchy and multiple roles without effective access',()=>{
 const f=fixture(),org=f.state.organizations[0],person=org.participants[0].id,ws=org.workspaces[0].id;
 f.run({type:'SAVE_MANAGEMENT_UNIT',organizationId:f.orgId,name:'Производство',parentId:null,participantIds:[person],workspaceIds:[ws]});
 const unit=f.state.organizations[0].managementPlan.units[0].id;
 f.run({type:'SAVE_MANAGEMENT_UNIT',organizationId:f.orgId,name:'Цех',parentId:unit,participantIds:[person],workspaceIds:[ws]});
 const ap={type:'SAVE_MANAGEMENT_APPOINTMENT',organizationId:f.orgId,participantId:person,role:'DEPARTMENT_HEAD',
  title:'Начальник производства',scope:{kind:'DEPARTMENT',ids:[unit]},requestedActions:managementRoleTemplate('DEPARTMENT_HEAD')};
 f.run(ap);
 f.run({...ap,role:'ADMINISTRATOR',title:'Администратор',scope:{kind:'WORKSPACE',ids:[ws]},requestedActions:['people','seats']});
 const persisted=decodeDraft(encodeDraft(f.state)).organizations[0];
 assert.equal(persisted.managementPlan.units.length,2);
 assert.equal(persisted.managementPlan.appointments.length,2);
 assert.deepEqual(persisted.managementPlan.appointments[1].requestedActions,['people','seats']);
 assert.equal(persisted.participants[0].credentialState,'NOT_ENROLLED');
 assert.equal(Object.hasOwn(persisted.managementPlan.appointments[0],'grantId'),false);
});
test('management structure rejects a cycle, foreign resources and removal of a used department',()=>{
 const f=fixture(),org=f.state.organizations[0],person=org.participants[0].id;
 const unit={type:'SAVE_MANAGEMENT_UNIT',organizationId:f.orgId,name:'Отдел',parentId:null,participantIds:[person],workspaceIds:[]};
 f.run(unit);const first=f.state.organizations[0].managementPlan.units[0].id;
 f.run({...unit,parentId:first,name:'Группа'});
 const child=f.state.organizations[0].managementPlan.units[1].id;
 assert.throws(()=>f.run({...unit,unitId:first,parentId:child}),/MANAGEMENT_UNIT_CYCLE/);
 assert.throws(()=>f.run({...unit,workspaceIds:['foreign']}),/WORKSPACE_NOT_FOUND/);
 assert.throws(()=>f.run({type:'REMOVE_MANAGEMENT_UNIT',organizationId:f.orgId,unitId:first}),/MANAGEMENT_UNIT_IN_USE/);
 assert.equal(f.state.organizations[0].managementPlan.units.length,2);
});
test('management requests are scoped and cannot import a claimed grant',()=>{
 const f=fixture(),person=f.state.organizations[0].participants[0].id,ws=f.state.organizations[0].workspaces[0].id;
 const ap={type:'SAVE_MANAGEMENT_APPOINTMENT',organizationId:f.orgId,participantId:person,role:'ADMINISTRATOR',
  title:'Администратор',scope:{kind:'WORKSPACE',ids:[ws]},requestedActions:['people']};
 assert.throws(()=>f.run({...ap,scope:{kind:'WORKSPACE',ids:[]}}),/MANAGEMENT_SCOPE_INVALID/);
 assert.throws(()=>f.run({...ap,requestedActions:['grant.issue']}),/MANAGEMENT_ACTION_INVALID/);
 f.run(ap);
 const tampered=JSON.parse(encodeDraft(f.state));tampered.organizations[0].managementPlan.appointments[0].grantId='forged';
 assert.throws(()=>decodeDraft(JSON.stringify(tampered)),/MANAGEMENT_APPOINTMENT_INVALID/);
 const id=f.state.organizations[0].managementPlan.appointments[0].id;
 f.run({...ap,appointmentId:id,requestedActions:['people','seats']});
 assert.deepEqual(f.state.organizations[0].managementPlan.appointments[0].requestedActions,['people','seats']);
 f.run({type:'REMOVE_MANAGEMENT_APPOINTMENT',organizationId:f.orgId,appointmentId:id});
 assert.equal(f.state.organizations[0].managementPlan.appointments.length,0);
});
