// A new ordinary signed Task may refer to a rejected Result. This is a
// presentation reference, not a new receipt, causal edge, or authority.
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const check=(ok,code)=>{if(!ok)throw Error(code);};
const bindingKeys=['organizationId','workspaceId','actorId','contextId','contextEpoch'];
const rowKeys=['taskId','taskRevisionId','resultRevisionId','packageSha256','acceptanceId','operationId','executorId','taskTitle','reason'];
const same=(a,b,keys)=>keys.every(k=>a?.[k]===b?.[k]);
/** @typedef {{organizationId:string,workspaceId:string,actorId:string,contextId:string,contextEpoch:number}} Binding */
/** @typedef {{taskId:string,taskRevisionId:string,resultRevisionId:string,packageSha256:string,acceptanceId:string,operationId:string,executorId:string,taskTitle:string,reason:string|null}} RejectedRow */
/** @typedef {{binding:Binding,row:RejectedRow}} ResultFollowup */
/** @param {any} view @returns {Binding} */
function bindingFor(view){
 const h=view?.holder;
 check(view?.status==='D3_HOLDER_READY'&&view.resultAvailable===true&&view.taskAvailable===true&&
   h?.originalReadback===true&&h.independentHolder===true&&h.holderProofVerified===true&&
   h.groupStates?.review==='SIGNED_ACTIVE'&&h.groupStates?.issue==='SIGNED_ACTIVE'&&
   [h.organizationId,h.workspaceId,h.personId,h.contextId].every(id)&&count(h.contextEpoch),
   'CEN_RESULT_FOLLOWUP_SCOPE_REQUIRED');
 return {organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
   contextId:h.contextId,contextEpoch:h.contextEpoch};
}
const validRow=r=>r&&/^task:[A-Za-z0-9-]{1,100}$/.test(r.taskId??'')&&
 [r.taskRevisionId,r.resultRevisionId,r.packageSha256,r.acceptanceId].every(hash)&&
 id(r.operationId)&&id(r.executorId)&&typeof r.taskTitle==='string'&&r.taskTitle.length<=160&&
 (r.reason===null||typeof r.reason==='string'&&!!r.reason.trim()&&r.reason.length<=1000);
function rowFrom(review,binding){
 if(review?.schema!=='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'||!same(review,binding,bindingKeys)||
    review.originalReadback!==true||review.signatureVerified!==true||review.organizationRecipient!==true||
    review.companyWideDecisionVerified!==false||review.externalContextCoreApplied!==false||
    review.decisionState!=='REJECTED'||review.canAccept!==false||review.canReject!==false||
    review.executorId===binding.actorId)return null;
 const row={taskId:review.taskId,taskRevisionId:review.taskRevisionId,resultRevisionId:review.resultRevisionId,
   packageSha256:review.packageSha256,acceptanceId:review.acceptanceId,operationId:review.operationId,
   executorId:review.executorId,taskTitle:review.taskTitle??'',reason:review.rejectionReason??null};
 return validRow(row)?row:null;
}
/** @param {any} view @param {any} review @returns {ResultFollowup|null} */
export function prepareManagementResultFollowup(view,review){
 try{
   const binding=bindingFor(view),row=rowFrom(review,binding);
   return row?Object.freeze({binding:Object.freeze(binding),row:Object.freeze(row)}):null;
 }catch{return null;}
}
/** @param {{view:any,source:ResultFollowup,invoke:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} options */
export async function recheckManagementResultFollowup({view,source,invoke,isCurrent=()=>true}){
 if(!isCurrent())return false;
 let binding;
 try{binding=bindingFor(view);}catch{return false;}
 if(!same(source?.binding,binding,bindingKeys)||!validRow(source?.row)||source.row.executorId===binding.actorId)return false;
 const review=await invoke('center_management_holder_result',{binding,operation:'d3ManagementResultReadback',
   input:{packageSha256:source.row.packageSha256,offset:0}});
 if(!isCurrent()||review?.offset!==0)return false;
 const row=rowFrom(review,binding);
 return !!row&&same(row,source.row,rowKeys);
}
/** @param {ResultFollowup} source */
export function managementResultFollowupReference(source){
 check(validRow(source?.row)&&id(source?.binding?.workspaceId),'CEN_RESULT_FOLLOWUP_SOURCE_REQUIRED');
 const r=source.row;
 return '\n\nОснование поручения на доработку:\nWorkspace: '+source.binding.workspaceId+
   '\nTask: '+r.taskId+'\nРедакция Task: '+r.taskRevisionId+'\nРедакция Result: '+r.resultRevisionId+
   '\nПакет Result SHA-256: '+r.packageSha256+'\nРешение об отклонении: '+r.acceptanceId;
}
/** @param {string} task @param {ResultFollowup} source @param {string} recipient @param {string} newTaskId */
export function managementResultFollowupTaskText(task,source,recipient,newTaskId){
 check(validRow(source?.row)&&recipient===source.row.executorId&&
   /^task:[A-Za-z0-9-]{1,100}$/.test(newTaskId)&&newTaskId!==source.row.taskId,'CEN_RESULT_FOLLOWUP_TARGET_REQUIRED');
 check(typeof task==='string'&&!!task.trim(),'CEN_RESULT_FOLLOWUP_TASK_REQUIRED');
 const text=task.trim()+managementResultFollowupReference(source);
 check(text.length<=10000,'CEN_RESULT_FOLLOWUP_TASK_TOO_LONG');
 return text;
}
