const id=v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(v);
const label=v=>typeof v==='string'&&v.trim()===v&&v.length>0&&v.length<=160&&!/[\u0000-\u001f\u007f]/.test(v);
const exact=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
/** @typedef {{units:{id:string,name:string,members:{personId:string,enrollmentId:string,name:string}[]}[]}} DepartmentPlan */
/** @typedef {{observedAt:string,units:{id:string,name:string,memberTotal:number,members:{executorId:string,name:string}[]}[]}} DepartmentView */
/** Build a disclosure proposal only from explicit assignments and linked plan contacts. Native T3 independently verifies all recipient grants. @param {{identity:any,plan:any,grant:any}} args @returns {DepartmentPlan|null} */
export function prepareDepartmentInvitationPlan({identity,plan,grant}){
 if(!identity||!plan||grant?.groupStates?.issue!=='SIGNED_ACTIVE'||identity.workspaceId!==grant.workspaceId||
    !Array.isArray(plan.appointments)||!Array.isArray(identity.contacts)||!Array.isArray(identity.units))return null;
 const manager=identity.contacts.find(c=>c.status==='ON_READ_PAGE'&&c.link?.personId===grant.employeePersonId&&c.link?.enrollmentId===grant.enrollmentId);
 if(!manager)return null;
 const selected=new Set(plan.appointments.filter(a=>a.participantId===manager.participantId&&a.scope.kind==='DEPARTMENT').flatMap(a=>a.scope.ids));
 const contacts=new Map(identity.contacts.map(c=>[c.participantId,c]));
 /** @type {DepartmentPlan['units']} */
 const units=[];let total=0;
 for(const u of identity.units){
   if(!selected.has(u.id)||!u.workspacePlanned)continue;
   if(!id(u.id)||!label(u.name)||!Array.isArray(u.participantIds)||units.some(x=>x.id===u.id))return null;
   /** @type {DepartmentPlan['units'][number]['members']} */
   const members=[];
   for(const participantId of new Set(u.participantIds)){
     const c=contacts.get(participantId);
     if(!c?.link||!['ON_READ_PAGE','NOT_OBSERVED'].includes(c.status)||c.link.personId===grant.employeePersonId)continue;
     if(!id(c.link.personId)||!id(c.link.enrollmentId)||!label(c.name)||members.some(m=>m.personId===c.link.personId))return null;
     members.push({personId:c.link.personId,enrollmentId:c.link.enrollmentId,name:c.name});
   }
   total+=members.length;if(total>256||units.length>=64)return null;
   units.push({id:u.id,name:u.name,members});
 }
 return units.length?{units}:null;
}
/** Display only the received snapshot intersected with the already verified original target rows. This never filters authorization or counts outside the current page. @param {{source:any,binding:{organizationId:string,workspaceId:string,actorId:string},assignmentGrantId:string,rows:import('./management-task-targets.mjs').TaskTarget[]}} args @returns {DepartmentView|null} */
export function projectDepartmentInvitation({source,binding,assignmentGrantId,rows}){
 const d=source?.departmentContext;
 if(!exact(d,['schema','organizationId','workspaceId','personId','enrollmentId','assignmentGrantId','observedAt','units'])||
   d.schema!=='IWXA_T3_MANAGEMENT_DEPARTMENT_CONTEXT/1'||d.organizationId!==binding.organizationId||d.workspaceId!==binding.workspaceId||
   d.personId!==binding.actorId||!id(d.enrollmentId)||d.assignmentGrantId!==assignmentGrantId||
   typeof d.observedAt!=='string'||!Number.isFinite(Date.parse(d.observedAt))||new Date(d.observedAt).toISOString()!==d.observedAt||
   !Array.isArray(d.units)||d.units.length>64)return null;
 const available=new Map(rows.map(r=>[r.recipientId,r]));
 /** @type {DepartmentView['units']} */
 const units=[];let total=0;
 for(const u of d.units){
   if(!exact(u,['id','name','memberTotal','members'])||!id(u.id)||!label(u.name)||units.some(x=>x.id===u.id)||
      !Number.isSafeInteger(u.memberTotal)||!Array.isArray(u.members)||u.memberTotal<u.members.length)return null;
   total+=u.memberTotal;if(total>256)return null;
   /** @type {DepartmentView['units'][number]['members']} */
   const members=[];const seen=new Set();
   for(const m of u.members){
     if(!exact(m,['personId','enrollmentId','name','grantId'])||![m.personId,m.enrollmentId,m.grantId].every(id)||!label(m.name)||seen.has(m.personId))return null;
     seen.add(m.personId);const row=available.get(m.personId);
     if(row?.enrollmentId!==m.enrollmentId||row.grantId!==m.grantId||row.assignmentGrantId!==assignmentGrantId)return null;
     members.push({executorId:m.personId,name:m.name});
   }
   units.push({id:u.id,name:u.name,memberTotal:u.memberTotal,members});
 }
 return {observedAt:d.observedAt,units};
}

/** Use one unambiguous name from the already verified department snapshot; never infer identity from a label.
 * @param {DepartmentView|null|undefined} departments @param {string} personId */
export function departmentRecipientLabel(departments,personId){
 const names=new Set((departments?.units??[]).flatMap(u=>u.members.filter(m=>m.executorId===personId).map(m=>m.name)));
 return names.size===1?[...names][0]+' ('+personId+')':personId;
}
