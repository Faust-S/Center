import {projectDepartmentInvitation} from './management-department-context.mjs';
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const fields=['organizationId','workspaceId','actorId','contextId','contextEpoch'];
const same=(a,b)=>fields.every(k=>a?.[k]===b?.[k]);
/** @typedef {{recipientId:string,enrollmentId:string,grantId:string,assignmentGrantId:string,expiresAt:string}} TaskTarget */
/** @typedef {{organizationId:string,workspaceId:string,actorId:string,contextId:string,contextEpoch:number}} Binding */
/** @typedef {{binding:Binding,registryDigest:string,total:number,truncated:boolean,offset:number,nextOffset:number|null,rosterDigest:string|null,issueCapacityAvailable:boolean|null,exactRecipientLookup:boolean,rows:TaskTarget[],departments:import('./management-department-context.mjs').DepartmentView|null}} TargetPage */
/** @param {any} view @returns {Binding|null} */
export function managementTargetBinding(view){
 const h=view?.holder;
 if(view?.status!=='D3_HOLDER_READY'||view.taskAvailable!==true||h?.groupStates?.issue!=='SIGNED_ACTIVE'||
    h.originalReadback!==true||h.independentHolder!==true||h.holderProofVerified!==true||
    ![h.organizationId,h.workspaceId,h.personId,h.contextId].every(id)||!Number.isSafeInteger(h.contextEpoch)||h.contextEpoch<1)return null;
 return {organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,contextId:h.contextId,contextEpoch:h.contextEpoch};
}
/** @param {any} view @param {any} source @param {string|null} [requestedRecipientId] @param {{offset:number,expectedRosterDigest:string}|null} [query] @returns {TargetPage|null} */
export function projectManagementTaskTargets(view,source,requestedRecipientId=null,query=null){
 const binding=managementTargetBinding(view);
 if(!binding||!same(source,binding)||source.schema!=='IWXA_T3_MANAGEMENT_TASK_TARGETS/1'||
   source.originalReadback!==true||source.taskSigned!==false||source.taskDelivered!==false||!hash(source.registryDigest)||
   !Number.isSafeInteger(source.total)||source.total<0||source.truncated!==(source.total>256)||
   !Array.isArray(source.rows)||Object.hasOwn(source,'issueCapacityAvailable')&&typeof source.issueCapacityAvailable!=='boolean')return null;
 const offset=query?.offset??0;
 const rosterDigest=hash(source.rosterDigest)?source.rosterDigest:null;
 const nextOffset=offset+source.rows.length<source.total?offset+source.rows.length:null;
 if(Object.hasOwn(source,'rosterDigest')&&(!rosterDigest||requestedRecipientId!==null)||
    source.rows.length!==Math.min(256,source.total-offset))return null;
 if(query?(requestedRecipientId!==null||!Number.isSafeInteger(offset)||offset<=0||offset%256!==0||
    offset>=source.total||source.status!=='CURRENT_LOCAL_READBACK'||source.offset!==offset||
    !rosterDigest||rosterDigest!==query.expectedRosterDigest||source.nextOffset!==nextOffset):
    (Object.hasOwn(source,'offset')||Object.hasOwn(source,'nextOffset')||Object.hasOwn(source,'status')))return null;
 if(requestedRecipientId===null?Object.hasOwn(source,'requestedRecipientId'):
    !id(requestedRecipientId)||source.exactRecipientLookup!==true||
    source.requestedRecipientId!==requestedRecipientId||source.total>1||
    source.rows.some(r=>r?.recipientId!==requestedRecipientId))return null;
 const assignment=Array.isArray(view.holder.grants)?view.holder.grants.filter(g=>g?.kind==='management-task-assign'):[];
 if(!Array.isArray(assignment)||assignment.length!==1||!id(assignment[0].grantId))return null;
 const people=new Set(),enrollments=new Set(),grants=new Set();
 /** @type {TaskTarget[]} */
 const rows=[];
 for(const r of source.rows){
   if(!r||Object.keys(r).length!==5||![r.recipientId,r.enrollmentId,r.grantId,r.assignmentGrantId].every(id)||
      r.recipientId===binding.actorId||r.assignmentGrantId!==assignment[0].grantId||r.grantId===r.assignmentGrantId||
      typeof r.expiresAt!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(r.expiresAt)||
      !Number.isFinite(Date.parse(r.expiresAt))||new Date(r.expiresAt).toISOString()!==r.expiresAt||
      people.has(r.recipientId)||enrollments.has(r.enrollmentId)||grants.has(r.grantId))return null;
   people.add(r.recipientId);enrollments.add(r.enrollmentId);grants.add(r.grantId);
   rows.push({recipientId:r.recipientId,enrollmentId:r.enrollmentId,grantId:r.grantId,assignmentGrantId:r.assignmentGrantId,expiresAt:r.expiresAt});
 }
 return {binding,registryDigest:source.registryDigest,total:source.total,truncated:source.truncated,offset,nextOffset:rosterDigest?nextOffset:null,rosterDigest,issueCapacityAvailable:source.issueCapacityAvailable??null,exactRecipientLookup:source.exactRecipientLookup===true,rows,
   departments:projectDepartmentInvitation({source,binding,assignmentGrantId:assignment[0].grantId,rows})};
}
/** Read only through the existing serialized native command; no new permission. @param {{view:any,invoke:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} args */
export async function readManagementTaskTargets({view,invoke,isCurrent=()=>true}){
 const binding=managementTargetBinding(view);if(!binding||!isCurrent())return null;
 const source=await invoke('center_management_holder_task',{binding,operation:'d3ManagementTaskTargets',input:{}});
 if(!isCurrent())return null;
 const page=projectManagementTaskTargets(view,source);
 if(!page)throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
 return source;
}
/** A direct selection is bound to the original enrollment and both grants; a historical followup may identify the executor by person only. @param {TargetPage|null} page @param {TaskTarget|string|null} requested */
export function managementRequestedRecipient(page,requested){
 if(!page||!requested)return '';
 const row=typeof requested==='string'?page.rows.find(r=>r.recipientId===requested):
   page.rows.find(r=>r.recipientId===requested.recipientId&&r.enrollmentId===requested.enrollmentId&&
     r.grantId===requested.grantId&&r.assignmentGrantId===requested.assignmentGrantId);
 return row?.recipientId??'';
}

/** Read a bounded roster, then request only the verified original executor when needed.
 * @param {{view:any,read:(input:Record<string,unknown>)=>Promise<any>,executor?:string,isCurrent?:()=>boolean}} args */
export async function readManagementTaskTargetSelection({view,read,executor,isCurrent=()=>true}){
 if(!isCurrent())return null;
 let source=await read({});
 if(!isCurrent())return null;
 let page=projectManagementTaskTargets(view,source);
 if(!page)throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
 if(executor&&page.truncated&&page.exactRecipientLookup&&!managementRequestedRecipient(page,executor)){
   source=await read({recipientId:executor});
   if(!isCurrent())return null;
   page=projectManagementTaskTargets(view,source,executor);
   if(!page)throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
 }
 return {source,page};
}

/** @param {{view:any,read:(input:Record<string,unknown>)=>Promise<any>,offset:number,rosterDigest:string,isCurrent?:()=>boolean}} opts */
export async function readManagementTaskTargetPage({view,read,offset,rosterDigest,isCurrent=()=>true}){
 const binding=managementTargetBinding(view);
 if(!binding||!isCurrent())return null;
 if(!Number.isSafeInteger(offset)||offset<=0||offset%256!==0||!hash(rosterDigest))
   throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
 const query={offset,expectedRosterDigest:rosterDigest};
 let source=await read(query);
 if(!isCurrent())return null;
 const changed=source?.status==='SOURCE_CHANGED';
 if(changed){
   if(!same(source,binding)||source.schema!=='IWXA_T3_MANAGEMENT_TASK_TARGETS/1'||
      source.originalReadback!==true||source.taskSigned!==false||source.taskDelivered!==false||
      !hash(source.registryDigest)||!hash(source.rosterDigest)||source.offset!==offset||
      source.total!==0||source.truncated!==false||source.nextOffset!==null||
      Object.hasOwn(source,'requestedRecipientId')||!Array.isArray(source.rows)||source.rows.length!==0)
     throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
   source=await read({});
   if(!isCurrent())return null;
 }
 const page=projectManagementTaskTargets(view,source,null,changed?null:query);
 if(!page)throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
 return {source,page,changed};
}

/** A typed pre-write refusal can release the exact recovery marker. @param {any} result @param {string} taskId */
export function isManagementTaskCapacityHold(result,taskId){
 return /^task:[A-Za-z0-9-]{1,100}$/.test(taskId)&&result?.status==='TASK_CAPACITY_HOLD'&&
   result.taskId===taskId&&result.found===false&&result.originalReadback===true&&
   result.taskSigned===false&&result.taskDelivered===false&&result.issueCapacityAvailable===false&&
   !Object.hasOwn(result,'packageSha256');
}
