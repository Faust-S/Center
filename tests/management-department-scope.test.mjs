import test from 'node:test';
import assert from 'node:assert/strict';
import {projectDepartmentAppointments,departmentAppointmentsForGrant} from '../src/management-department-scope.mjs';
const fixture=()=>({identity:{workspaceId:'ws:1',units:[{id:'u1',name:'Design',workspacePlanned:true,participantIds:['a','b','c']},{id:'u2',name:'Sales',workspacePlanned:true,participantIds:['d']},{id:'u3',name:'Remote',workspacePlanned:false,participantIds:['e']}],contacts:[{participantId:'a',name:'Alice',status:'ON_READ_PAGE',link:{personId:'p1',enrollmentId:'e1'}},{participantId:'b',name:'Bob',status:'ON_READ_PAGE',link:{personId:'p2',enrollmentId:'e2'}},{participantId:'c',name:'Carol',status:'NOT_OBSERVED',link:{personId:'p3',enrollmentId:'e3'}},{participantId:'d',name:'Dan',status:'ON_READ_PAGE',link:{personId:'p4',enrollmentId:'e4'}}],employees:[{personId:'p1',participantId:'a'},{personId:'p2',participantId:'b'},{personId:'p4',participantId:'d'},{personId:'p5',participantId:null}]},plan:{appointments:[{id:'ap1',participantId:'a',title:'Head',scope:{kind:'DEPARTMENT',ids:['u1']},requestedActions:['observe','issue','review','projects']}]}});
const project=f=>projectDepartmentAppointments(f.identity,f.plan);
test('exact linked manager, planned recipients, shared workspace and partial coverage',()=>{
 const f=fixture(),before=structuredClone(f),[a]=project(f);assert.deepEqual(f,before);
 assert.equal(a.personId,'p1');assert.equal(a.enrollmentId,'e1');assert.deepEqual(a.plannedPersonIds,['p2']);assert.deepEqual(a.otherUnitNames,['Sales']);assert.equal(a.unmatchedMembers,1);assert.equal(a.outsideOrUnlinkedOnPage,2);
});
test('no scope inference from other units or remote workspace',()=>{
 const f=fixture();f.plan.appointments[0].scope.ids=['u3'];const [a]=project(f);assert.equal(a.workspacePlanned,false);assert.deepEqual(a.plannedPersonIds,[]);
});
test('no manager from changed or missing enrollment',()=>{
 const f=fixture();f.identity.contacts[0].status='ENROLLMENT_CHANGED';const [a]=project(f);assert.equal(a.personId,null);assert.equal(a.enrollmentId,null);assert.deepEqual(departmentAppointmentsForGrant([a],{employeePersonId:'p1',enrollmentId:'e1'}),[]);
});
test('grant target must match both person and enrollment',()=>{
 const a=project(fixture());assert.equal(departmentAppointmentsForGrant(a,{employeePersonId:'p1',enrollmentId:'e1'}).length,1);assert.deepEqual(departmentAppointmentsForGrant(a,{employeePersonId:'p1',enrollmentId:'e9'}),[]);assert.deepEqual(departmentAppointmentsForGrant(a,null),[]);
});
test('only explicit department appointments, empty legacy plan is harmless',()=>{
 const f=fixture();f.plan.appointments[0].scope.kind='WORKSPACE';assert.deepEqual(project(f),[]);assert.deepEqual(projectDepartmentAppointments(null,f.plan),[]);assert.deepEqual(projectDepartmentAppointments(f.identity,undefined),[]);
});
test('multiple explicitly chosen units deduplicate recipients, no implied extra scope',()=>{
 const f=fixture();f.plan.appointments[0].scope.ids=['u1','u2'];f.identity.units[1].participantIds.push('b');const [a]=project(f);assert.deepEqual(a.plannedPersonIds,['p2','p4']);assert.deepEqual(a.otherUnitNames,[]);assert.equal(a.outsideOrUnlinkedOnPage,1);
});
