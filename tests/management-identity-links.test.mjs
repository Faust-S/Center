import test from 'node:test';
import assert from 'node:assert/strict';
import {validateManagementIdentityLinks,applyManagementIdentityLink,prepareManagementIdentityLink,projectManagementIdentityLinks} from '../src/management-identity-links.mjs';
const hash=n=>n.toString(16).padStart(64,'0');
function fixture(){
 const organization={id:'org:one',participants:[{id:'contact:a',name:'Alice'},{id:'contact:b',name:'Bob'},{id:'contact:c',name:'Carol'}],workspaces:[{id:'ws:one'},{id:'ws:two'}],
   managementPlan:{units:[{id:'unit:a',name:'Design',workspaceIds:['ws:one'],participantIds:['contact:a','contact:b']},{id:'unit:b',name:'Sales',workspaceIds:['ws:two'],participantIds:['contact:c']}]}};
 const prior={actorId:'person:admin',contextId:'context:one',contextEpoch:3,view:{schema:'IWXA_T3_ORIGINAL_CORPORATE_SEAT_VIEW/1',originalReadback:true,productionActivation:false,
   organizationId:'org:one',workspaceId:'ws:one',registryDigest:hash(10),licenseEvidenceDigest:null,employeeTotal:2,employeeOffset:0,employeeNextOffset:null,
   eligibleEmployees:[{personId:'person:1',enrollmentId:'enroll:1'},{personId:'person:2',enrollmentId:'enroll:2'}]}};
 const fresh=structuredClone(prior);
 const prepare=(overrides={})=>prepareManagementIdentityLink({organization,prior,fresh,participantId:'contact:a',personId:'person:1',...overrides});
 const link=()=>{const cmd=prepare();applyManagementIdentityLink(organization,cmd);return cmd;};
 const project=(observation=prior)=>projectManagementIdentityLinks(organization,observation);
 return {organization,prior,fresh,prepare,link,project};
}
test('old draft has no links; explicit fresh selection prepares only a local command',()=>{
 const f=fixture();assert.deepEqual(validateManagementIdentityLinks(f.organization),[]);
 const cmd=f.prepare();assert.equal(f.organization.managementIdentityLinks,undefined);
 assert.deepEqual(cmd,{type:'LINK_MANAGEMENT_IDENTITY',organizationId:'org:one',workspaceId:'ws:one',participantId:'contact:a',personId:'person:1',enrollmentId:'enroll:1'});
 applyManagementIdentityLink(f.organization,cmd);const stored=JSON.parse(JSON.stringify(f.organization));
 assert.deepEqual(validateManagementIdentityLinks(stored),[{participantId:'contact:a',workspaceId:'ws:one',personId:'person:1',enrollmentId:'enroll:1'}]);
 assert.equal(stored.participants[0].credentialState,undefined);assert.ok(!JSON.stringify(stored).includes('SIGNED_ACTIVE'));
});
test('one-to-one per workspace; no silent replacement of contact, person or enrollment',()=>{
 const f=fixture(),cmd=f.link();applyManagementIdentityLink(f.organization,cmd);
 for(const other of [{...cmd,participantId:'contact:b'},{...cmd,personId:'person:2',enrollmentId:'enroll:2'},
   {...cmd,participantId:'contact:b',personId:'person:2'}])assert.throws(()=>applyManagementIdentityLink(f.organization,other),/CONFLICT/);
 applyManagementIdentityLink(f.organization,{...cmd,workspaceId:'ws:two'});assert.equal(f.organization.managementIdentityLinks.length,2);
});
test('explicit unlink is exact and local; original enrollment and plan remain untouched',()=>{
 const f=fixture(),cmd=f.link(),before=structuredClone(f.organization.managementPlan);
 assert.throws(()=>applyManagementIdentityLink(f.organization,{...cmd,type:'UNLINK_MANAGEMENT_IDENTITY',enrollmentId:'enroll:other'}),/CHANGED/);
 applyManagementIdentityLink(f.organization,{...cmd,type:'UNLINK_MANAGEMENT_IDENTITY'});
 assert.deepEqual(f.organization.managementIdentityLinks,[]);assert.deepEqual(f.organization.managementPlan,before);
 assert.equal(f.prior.view.eligibleEmployees.length,2);
});
test('invalid draft links and foreign organization or workspace are rejected',()=>{
 for(const edit of [x=>x.participantId='contact:missing',x=>x.workspaceId='ws:foreign',x=>x.personId='invalid id',x=>x.enrollmentId='',x=>x.verified=true]){
   const f=fixture();f.link();edit(f.organization.managementIdentityLinks[0]);assert.throws(()=>validateManagementIdentityLinks(f.organization),/INVALID/);
 }
 const f=fixture();assert.throws(()=>applyManagementIdentityLink(f.organization,{...f.prepare(),organizationId:'org:other'}),/INVALID/);
 f.link();f.organization.managementIdentityLinks.push({...f.organization.managementIdentityLinks[0]});assert.throws(()=>validateManagementIdentityLinks(f.organization),/CONFLICT/);
});
test('registry, context, enrollment and page change prevent linking',()=>{
 for(const edit of [f=>f.fresh.view.registryDigest=hash(11),f=>f.fresh.contextEpoch=4,f=>f.fresh.actorId='person:other',f=>f.fresh.contextId='context:other',
   f=>f.fresh.view.organizationId='org:other',f=>f.fresh.view.workspaceId='ws:two',f=>f.fresh.view.eligibleEmployees[0].enrollmentId='enroll:changed',
   f=>f.fresh.view.originalReadback=false,f=>f.fresh.view.productionActivation=true,f=>f.fresh.view.eligibleEmployees.reverse().pop(),
   f=>f.fresh.view.eligibleEmployees[1].personId='person:1']){
   const f=fixture();edit(f);assert.throws(()=>f.prepare(),/SOURCE_CHANGED/);assert.equal(f.organization.managementIdentityLinks,undefined);
 }
});
test('only exact contact locator joins roster and planned departments; no name guessing',()=>{
 const f=fixture();f.organization.participants[1].name='person:2';f.link();const p=f.project();
 assert.deepEqual(p.contacts.map(x=>[x.participantId,x.status]),[['contact:a','ON_READ_PAGE'],['contact:b','UNLINKED'],['contact:c','UNLINKED']]);
 assert.deepEqual(p.employees.map(x=>[x.personId,x.participantId]),[['person:1','contact:a'],['person:2',null]]);
 assert.deepEqual(p.units.map(u=>[u.id,u.workspacePlanned,u.participantIds]),[['unit:a',true,['contact:a','contact:b']],['unit:b',false,['contact:c']]]);
});
test('saved locator without current matching enrollment does not establish membership',()=>{
 const f=fixture();f.link();f.fresh.view.eligibleEmployees[0].enrollmentId='enroll:replacement';let p=f.project(f.fresh);
 assert.equal(p.contacts[0].status,'ENROLLMENT_CHANGED');assert.equal(p.employees[0].name,null);
 f.fresh.view.eligibleEmployees[0].personId='person:3';p=f.project(f.fresh);assert.equal(p.contacts[0].status,'NOT_OBSERVED');
 assert.ok(p.employees.every(e=>e.participantId===null));
});
test('links are workspace-specific and stale or malformed observations do not populate projection',()=>{
 const f=fixture();f.link();f.fresh.view.workspaceId='ws:two';assert.equal(f.project(f.fresh).contacts[0].status,'UNLINKED');
 f.fresh.view.workspaceId='ws:foreign';assert.equal(f.project(f.fresh),null);
 f.fresh.view.workspaceId='ws:one';f.fresh.view.employeeTotal=4;assert.equal(f.project(f.fresh),null);
});
test('empty page is distinct from a linked person and cannot establish new link',()=>{
 const f=fixture();f.link();Object.assign(f.fresh.view,{employeeTotal:0,eligibleEmployees:[]});
 assert.equal(f.project(f.fresh).contacts[0].status,'NOT_OBSERVED');assert.throws(()=>f.prepare(),/SOURCE_CHANGED/);
});
