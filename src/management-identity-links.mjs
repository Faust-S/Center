// Local planning locators only. The original registry, not these links,
// establishes membership, credentials and effective permissions.
const id=v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(v);
const hex=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const count=v=>Number.isSafeInteger(v)&&v>=0;
const need=(ok,code='MANAGEMENT_IDENTITY_LINK_INVALID')=>{if(!ok)throw Object.assign(Error(code),{code});};
const keys=['participantId','workspaceId','personId','enrollmentId'];
const same=(a,b,fields)=>fields.every(k=>a?.[k]===b?.[k]);
/** @typedef {{participantId:string,workspaceId:string,personId:string,enrollmentId:string}} IdentityLink */
/** @param {any} org @returns {IdentityLink[]} */
export function validateManagementIdentityLinks(org){
 const links=org.managementIdentityLinks===undefined?[]:org.managementIdentityLinks;
 need(Array.isArray(links)&&links.length<=2000);
 const participants=new Set(org.participants.map(p=>p.id)),workspaces=new Set(org.workspaces.map(w=>w.id));
 const contacts=new Set(),people=new Set(),enrollments=new Set();
 for(const link of links){
   need(link&&Object.keys(link).length===keys.length&&keys.every(k=>Object.hasOwn(link,k)&&id(link[k]))&&
     participants.has(link.participantId)&&workspaces.has(link.workspaceId));
   const contact=JSON.stringify([link.workspaceId,link.participantId]),person=JSON.stringify([link.workspaceId,link.personId]),
     enrollment=JSON.stringify([link.workspaceId,link.enrollmentId]);
   need(!contacts.has(contact)&&!people.has(person)&&!enrollments.has(enrollment),'MANAGEMENT_IDENTITY_LINK_CONFLICT');
   contacts.add(contact);people.add(person);enrollments.add(enrollment);
 }
 return links;
}
/** Mutate only the existing draft. Never dispatch a native write. @param {any} org @param {any} command */
export function applyManagementIdentityLink(org,command){
 const links=validateManagementIdentityLinks(org);
 need(command?.organizationId===org.id&&['LINK_MANAGEMENT_IDENTITY','UNLINK_MANAGEMENT_IDENTITY'].includes(command.type)&&keys.every(k=>id(command[k])));
 const link={participantId:command.participantId,workspaceId:command.workspaceId,personId:command.personId,enrollmentId:command.enrollmentId};
 const existing=links.find(x=>x.workspaceId===link.workspaceId&&x.participantId===link.participantId);
 if(command.type==='UNLINK_MANAGEMENT_IDENTITY'){
   need(existing&&same(existing,link,keys),'MANAGEMENT_IDENTITY_LINK_CHANGED');
   org.managementIdentityLinks=links.filter(x=>x!==existing);return;
 }
 if(existing){need(same(existing,link,keys),'MANAGEMENT_IDENTITY_LINK_CONFLICT');return;}
 const next=[...links,link];validateManagementIdentityLinks({...org,managementIdentityLinks:next});
 org.managementIdentityLinks=next;
}
// The caller first uses readOriginalSeatView on the native response. These
// additional checks bind the projection to one organization and read page.
function observed(org,observation){
 const v=observation?.view;
 return v?.schema==='IWXA_T3_ORIGINAL_CORPORATE_SEAT_VIEW/1'&&v.originalReadback===true&&v.productionActivation===false&&
   v.organizationId===org?.id&&org.workspaces.some(w=>w.id===v.workspaceId)&&id(v.workspaceId)&&hex(v.registryDigest)&&
   [observation.actorId,observation.contextId].every(id)&&count(observation.contextEpoch)&&observation.contextEpoch>0&&
   count(v.employeeTotal)&&count(v.employeeOffset)&&v.employeeOffset<=v.employeeTotal&&Array.isArray(v.eligibleEmployees)&&
   v.eligibleEmployees.length===Math.min(64,v.employeeTotal-v.employeeOffset)&&
   v.employeeNextOffset===(v.employeeOffset+64<v.employeeTotal?v.employeeOffset+64:null)&&
   v.eligibleEmployees.every(x=>id(x?.personId)&&id(x.enrollmentId)&&x.personId!==observation.actorId)&&
   new Set(v.eligibleEmployees.map(x=>x.personId)).size===v.eligibleEmployees.length&&
   new Set(v.eligibleEmployees.map(x=>x.enrollmentId)).size===v.eligibleEmployees.length?v:null;
}
/** @param {{organization:any,prior:any,fresh:any,participantId:string,personId:string}} options */
export function prepareManagementIdentityLink({organization,prior,fresh,participantId,personId}){
 const a=observed(organization,prior),b=observed(organization,fresh);
 need(a&&b&&same(prior,fresh,['actorId','contextId','contextEpoch'])&&
   same(a,b,['organizationId','workspaceId','registryDigest','licenseEvidenceDigest','employeeOffset','employeeTotal']),
   'MANAGEMENT_IDENTITY_SOURCE_CHANGED');
 const old=a.eligibleEmployees.find(x=>x.personId===personId),current=b.eligibleEmployees.find(x=>x.personId===personId);
 need(old&&current&&old.enrollmentId===current.enrollmentId,'MANAGEMENT_IDENTITY_SOURCE_CHANGED');
 const command={type:'LINK_MANAGEMENT_IDENTITY',organizationId:organization.id,workspaceId:b.workspaceId,
   participantId,personId,enrollmentId:current.enrollmentId};
 applyManagementIdentityLink({...organization},command);return command;
}
/** @typedef {{participantId:string,name:string,link:IdentityLink|null,status:'UNLINKED'|'ON_READ_PAGE'|'ENROLLMENT_CHANGED'|'NOT_OBSERVED'}} IdentityContact */
/** @typedef {{workspaceId:string,registryDigest:string,contacts:IdentityContact[],employees:{personId:string,enrollmentId:string,participantId:string|null,name:string|null}[],units:{id:string,name:string,workspacePlanned:boolean,participantIds:string[]}[]}} IdentityProjection */
/** @param {any} organization @param {any} observation @returns {IdentityProjection|null} */
export function projectManagementIdentityLinks(organization,observation){
 const v=observed(organization,observation);if(!v)return null;
 const links=validateManagementIdentityLinks(organization).filter(l=>l.workspaceId===v.workspaceId);
 const byContact=new Map(links.map(l=>[l.participantId,l])),byPerson=new Map(v.eligibleEmployees.map(r=>[r.personId,r]));
 /** @type {IdentityContact[]} */
 const contacts=organization.participants.map(p=>{
   const link=byContact.get(p.id)??null,row=link?byPerson.get(link.personId):null;
   return {participantId:p.id,name:p.name,link:link?{...link}:null,status:!link?'UNLINKED':!row?'NOT_OBSERVED':
     row.enrollmentId===link.enrollmentId?'ON_READ_PAGE':'ENROLLMENT_CHANGED'};
 });
 const confirmed=new Map(contacts.filter(p=>p.status==='ON_READ_PAGE').map(p=>[p.link.personId,p]));
 const employees=v.eligibleEmployees.map(r=>{const p=confirmed.get(r.personId);return {personId:r.personId,enrollmentId:r.enrollmentId,
   participantId:p?.participantId??null,name:p?.name??null};});
 const units=(organization.managementPlan?.units??[]).map(u=>({id:u.id,name:u.name,workspacePlanned:u.workspaceIds.includes(v.workspaceId),participantIds:[...u.participantIds]}));
 return {workspaceId:v.workspaceId,registryDigest:v.registryDigest,contacts,employees,units};
}
