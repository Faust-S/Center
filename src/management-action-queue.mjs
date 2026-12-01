import {readManagementResultFollowupHistory} from './management-result-followup.mjs';
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const taskId=x=>typeof x==='string'&&/^task:[A-Za-z0-9-]{1,100}$/.test(x);
const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const keys=['organizationId','workspaceId','actorId','contextId','contextEpoch'];
const same=(a,b)=>keys.every(k=>a?.[k]===b?.[k]);
const title=x=>typeof x==='string'&&x.trim()&&x.length<=160?x:'';
const validBinding=b=>[b?.organizationId,b?.workspaceId,b?.actorId,b?.contextId].every(id)&&Number.isSafeInteger(b.contextEpoch)&&b.contextEpoch>=0;
/** @typedef {{organizationId:string,workspaceId:string,actorId:string,contextId:string,contextEpoch:number}} Binding */
/** @typedef {{taskId:string,recipientId:string,taskRevisionId:string,packageSha256:string,title:string}} TaskRow */
/** @typedef {{taskId:string,executorId:string,packageSha256:string,decisionState:'PENDING'|'ACCEPTED'|'REJECTED',title:string}} ResultRow */
/** @typedef {{binding:Binding,tasks:TaskRow[],results:ResultRow[]}} ActionQueue */
/** @param {{binding:Binding,taskRows:any[],resultRows:any[]}} options @returns {ActionQueue} */
export function projectManagementActionQueue({binding,taskRows,resultRows}){
 if(!validBinding(binding)||!Array.isArray(taskRows)||taskRows.length>16||!Array.isArray(resultRows)||resultRows.length>16||
   new Set(taskRows.map(r=>r?.taskId)).size!==taskRows.length||new Set(resultRows.map(r=>r?.packageSha256)).size!==resultRows.length)
   throw Error('CEN_MANAGEMENT_ACTION_QUEUE_INVALID');
 const tasks=taskRows.filter(r=>r?.status!=='HOLD').map(r=>{
   if(r?.status!=='SIGNED_TASK_PERSISTED_NOT_DELIVERED'||!taskId(r.taskId)||!id(r.recipientId)||r.recipientId===binding.actorId||
      !hash(r.taskRevisionId)||!hash(r.packageSha256))throw Error('CEN_MANAGEMENT_ACTION_TASK_INVALID');
   return {taskId:r.taskId,recipientId:r.recipientId,taskRevisionId:r.taskRevisionId,packageSha256:r.packageSha256,title:title(r.title)};
 });
 const results=resultRows.filter(r=>r?.decisionState!=='HOLD').map(r=>{
   if(!['PENDING','ACCEPTED','REJECTED'].includes(r?.decisionState)||!taskId(r.taskId)||!id(r.executorId)||r.executorId===binding.actorId||
      !hash(r.packageSha256))throw Error('CEN_MANAGEMENT_ACTION_RESULT_INVALID');
   return {taskId:r.taskId,executorId:r.executorId,packageSha256:r.packageSha256,decisionState:r.decisionState,title:title(r.taskTitle)};
 });
 return {binding:{...binding},tasks,results};
}
/** @param {ActionQueue} queue @param {TaskRow} task */
export function observedManagementResults(queue,task){
 return queue.results.filter(r=>r.taskId===task.taskId&&r.executorId===task.recipientId);
}
/** @param {any} view @param {ActionQueue|null|undefined} queue */
export function managementCorrectionQueueAvailable(view,queue){
 const h=view?.holder;
 return !!queue&&view?.status==='D3_HOLDER_READY'&&h?.originalReadback===true&&h.independentHolder===true&&h.holderProofVerified===true&&
   view.taskAvailable===true&&view.taskInventoryAvailable===true&&view.resultAvailable===true&&
   h.groupStates?.issue==='SIGNED_ACTIVE'&&h.groupStates?.review==='SIGNED_ACTIVE'&&validBinding(queue.binding)&&
   same(queue.binding,{organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,contextId:h.contextId,contextEpoch:h.contextEpoch});
}
/** @typedef {{task:TaskRow,originalResultHash:string,originalTitle:string,observedResults:ResultRow[]}} CorrectionRow */
/** @typedef {{checked:number,hold:number,withoutVerifiedReference:number,rows:CorrectionRow[]}} CorrectionQueue */
/** @param {{view:any,queue:ActionQueue,invoke:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} options @returns {Promise<CorrectionQueue|null>} */
export async function readManagementCorrectionQueue({view,queue,invoke,isCurrent=()=>true}){
 const current=()=>isCurrent()&&managementCorrectionQueueAvailable(view,queue);
 if(!current())return null;
 // The verified inventory is a candidate, not a substitute for the original Task readback.
 if(!Array.isArray(queue.tasks)||queue.tasks.length>16||!Array.isArray(queue.results)||queue.results.length>16||
    new Set(queue.tasks.map(r=>r?.taskId)).size!==queue.tasks.length)throw Error('CEN_MANAGEMENT_CORRECTION_QUEUE_INVALID');
 const rows=[];let hold=0,withoutVerifiedReference=0;
 for(const task of queue.tasks){
   if(!current())return null;
   if(!taskId(task?.taskId)||!id(task.recipientId)||task.recipientId===queue.binding.actorId||!hash(task.taskRevisionId)||!hash(task.packageSha256))
     throw Error('CEN_MANAGEMENT_CORRECTION_QUEUE_INVALID');
   const source=await readManagementResultFollowupHistory({view,invoke,isCurrent:current,task:{...queue.binding,
     taskId:task.taskId,recipientId:task.recipientId,taskRevisionId:task.taskRevisionId,packageSha256:task.packageSha256,
     found:true,originalReadback:true,taskDelivered:false,status:'SIGNED_TASK_PERSISTED_NOT_DELIVERED'}});
   if(!current()||source===null)return null;
   if(source.status==='SOURCE_HOLD'){hold++;continue;}
   if(source.status==='NO_REFERENCE'){withoutVerifiedReference++;continue;}
   if(source.status!=='VERIFIED_REFERENCE'||source.followupPackageSha256!==task.packageSha256)throw Error('CEN_MANAGEMENT_CORRECTION_QUEUE_INVALID');
   rows.push({task,originalResultHash:source.source.packageSha256,originalTitle:source.source.taskTitle,
     observedResults:observedManagementResults(queue,task)});
 }
 return {checked:queue.tasks.length,hold,withoutVerifiedReference,rows};
}
