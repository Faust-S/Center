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
function rowFrom(review,binding,decisionState='REJECTED'){
 if(review?.schema!=='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'||!same(review,binding,bindingKeys)||
    review.originalReadback!==true||review.signatureVerified!==true||review.organizationRecipient!==true||
    review.companyWideDecisionVerified!==false||review.externalContextCoreApplied!==false||
    !['ACCEPTED','REJECTED'].includes(decisionState)||review.decisionState!==decisionState||
    (decisionState==='ACCEPTED'&&review.rejectionReason!==undefined)||review.canAccept!==false||review.canReject!==false||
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

// The signed Task text carries a reference, not a native Kernel relation.
const taskId=x=>typeof x==='string'&&/^task:[A-Za-z0-9-]{1,100}$/.test(x);
const taskKeys=['taskId','taskRevisionId','packageSha256','recipientId'];
const referenceHeading='\n\n\u041e\u0441\u043d\u043e\u0432\u0430\u043d\u0438\u0435 \u043f\u043e\u0440\u0443\u0447\u0435\u043d\u0438\u044f \u043d\u0430 \u0434\u043e\u0440\u0430\u0431\u043e\u0442\u043a\u0443:\n';
const referenceLabels=['Workspace: ','Task: ','\u0420\u0435\u0434\u0430\u043a\u0446\u0438\u044f Task: ','\u0420\u0435\u0434\u0430\u043a\u0446\u0438\u044f Result: ',
 '\u041f\u0430\u043a\u0435\u0442 Result SHA-256: ','\u0420\u0435\u0448\u0435\u043d\u0438\u0435 \u043e\u0431 \u043e\u0442\u043a\u043b\u043e\u043d\u0435\u043d\u0438\u0438: '];
/** @param {unknown} text */
export function parseManagementResultFollowupReference(text){
 if(typeof text!=='string'||text.length>10000)return null;
 const parts=text.split(referenceHeading);
 if(parts.length!==2||!parts[0].trim())return null;
 const lines=parts[1].split('\n');
 if(lines.length!==referenceLabels.length||!lines.every((line,i)=>line.startsWith(referenceLabels[i])))return null;
 const [workspaceId,originalTaskId,taskRevisionId,resultRevisionId,packageSha256,acceptanceId]=lines.map((line,i)=>line.slice(referenceLabels[i].length));
 if(!id(workspaceId)||!taskId(originalTaskId)||![taskRevisionId,resultRevisionId,packageSha256,acceptanceId].every(hash))return null;
 return {workspaceId,taskId:originalTaskId,taskRevisionId,resultRevisionId,packageSha256,acceptanceId};
}
const validTask=(r,b)=>r?.found===true&&r.originalReadback===true&&r.taskDelivered===false&&
 r.status==='SIGNED_TASK_PERSISTED_NOT_DELIVERED'&&same(r,b,bindingKeys)&&taskId(r.taskId)&&
 hash(r.taskRevisionId)&&hash(r.packageSha256)&&id(r.recipientId)&&r.recipientId!==b.actorId;
/** @typedef {{status:'NO_REFERENCE'|'SOURCE_HOLD'}|{status:'VERIFIED_REFERENCE',source:{taskId:string,taskTitle:string,taskRevisionId:string,resultRevisionId:string,packageSha256:string,acceptanceId:string},followupPackageSha256:string}} FollowupHistory */
/** @param {{view:any,task:any,invoke:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} options @returns {Promise<FollowupHistory|null>} */
export async function readManagementResultFollowupHistory({view,task,invoke,isCurrent=()=>true}){
 if(!isCurrent())return null;
 let binding;
 try{binding=bindingFor(view);}catch{return null;}
 if(!validTask(task,binding))return {status:'SOURCE_HOLD'};
 const current=()=>{if(!isCurrent())return false;try{return same(bindingFor(view),binding,bindingKeys);}catch{return false;}};
 const fresh=await invoke('center_management_holder_task',{binding,operation:'d3ManagementTaskReadback',input:{taskId:task.taskId}});
 if(!current())return null;
 if(!validTask(fresh,binding)||!same(fresh,task,taskKeys)||typeof fresh.taskText!=='string'||!fresh.taskText.trim())return {status:'SOURCE_HOLD'};
 const ref=parseManagementResultFollowupReference(fresh.taskText);
 if(!ref)return {status:'NO_REFERENCE'};
 if(ref.workspaceId!==binding.workspaceId||ref.taskId===fresh.taskId)return {status:'SOURCE_HOLD'};
 const review=await invoke('center_management_holder_result',{binding,operation:'d3ManagementResultReadback',input:{packageSha256:ref.packageSha256,offset:0}});
 if(!current())return null;
 const source=review?.offset===0?rowFrom(review,binding):null;
 const keys=['taskId','taskRevisionId','resultRevisionId','packageSha256','acceptanceId'];
 if(!source||source.executorId!==fresh.recipientId||!same(source,ref,keys)||
    !fresh.taskText.endsWith(managementResultFollowupReference({binding,row:source})))return {status:'SOURCE_HOLD'};
 return {status:'VERIFIED_REFERENCE',source:{taskId:source.taskId,taskTitle:source.taskTitle,
   taskRevisionId:source.taskRevisionId,resultRevisionId:source.resultRevisionId,packageSha256:source.packageSha256,
   acceptanceId:source.acceptanceId},followupPackageSha256:fresh.packageSha256};
}

// Read a bounded backward branch from a terminal decision. The original owner
// verifies each signed Task and Result. No graph, execution or Apply is created.
const MAX_CHAIN_RESULTS=8;
const referenceKeys=['taskId','taskRevisionId','resultRevisionId','packageSha256','acceptanceId'];
/** @typedef {Omit<RejectedRow,'operationId'> & {decisionState:'ACCEPTED'|'REJECTED'}} ChainRow */
/** @typedef {{status:'ROOT_REACHED'|'SOURCE_HOLD'|'LIMIT_REACHED',leafPackageSha256:string,leafAcceptanceId:string,rows:ChainRow[]}} ResultChain */
/** @param {any} view @param {any} review */
export function managementResultChainAvailable(view,review){
 try{return !!rowFrom(review,bindingFor(view),review?.decisionState??'');}catch{return false;}
}
/** @param {{view:any,review:any,invoke:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} options @returns {Promise<ResultChain|null>} */
export async function readManagementResultChain({view,review,invoke,isCurrent=()=>true}){
 if(!isCurrent())return null;
 let binding;
 try{binding=bindingFor(view);}catch{return null;}
 const decision=review?.decisionState,leaf=rowFrom(review,binding,decision??'');
 if(!leaf)return null;
 const current=()=>{if(!isCurrent())return false;try{return same(bindingFor(view),binding,bindingKeys);}catch{return false;}};
 const readReview=packageSha256=>invoke('center_management_holder_result',{binding,operation:'d3ManagementResultReadback',input:{packageSha256,offset:0}});
 const readTask=taskId=>invoke('center_management_holder_task',{binding,operation:'d3ManagementTaskReadback',input:{taskId}});
 /** @type {ChainRow[]} */
 const rows=[];
 /** @param {ResultChain['status']} status @returns {ResultChain} */
 const finish=status=>({status,leafPackageSha256:leaf.packageSha256,leafAcceptanceId:leaf.acceptanceId,rows:[...rows].reverse()});
 const verified=await readReview(leaf.packageSha256);
 if(!current())return null;
 let row=verified?.offset===0?rowFrom(verified,binding,decision):null;
 if(!row||!same(row,leaf,rowKeys))return finish('SOURCE_HOLD');
 const tasks=new Set(),packages=new Set();
 let state=decision;
 for(;;){
   const {operationId,...projection}=row;
   rows.push({...projection,decisionState:state});
   tasks.add(row.taskId);packages.add(row.packageSha256);
   const task=await readTask(row.taskId);
   if(!current())return null;
   if(!validTask(task,binding)||task.taskId!==row.taskId||task.taskRevisionId!==row.taskRevisionId||
      task.recipientId!==row.executorId||typeof task.taskText!=='string'||!task.taskText.trim()||task.taskText.length>10000)
     return finish('SOURCE_HOLD');
   const ref=parseManagementResultFollowupReference(task.taskText);
   if(!ref)return finish(task.taskText.includes(referenceHeading)?'SOURCE_HOLD':'ROOT_REACHED');
   if(ref.workspaceId!==binding.workspaceId||tasks.has(ref.taskId)||packages.has(ref.packageSha256))
     return finish('SOURCE_HOLD');
   if(rows.length===MAX_CHAIN_RESULTS)return finish('LIMIT_REACHED');
   const previous=await readReview(ref.packageSha256);
   if(!current())return null;
   const parent=previous?.offset===0?rowFrom(previous,binding):null;
   if(!parent||parent.executorId!==row.executorId||!same(parent,ref,referenceKeys)||
      !task.taskText.endsWith(managementResultFollowupReference({binding,row:parent})))
     return finish('SOURCE_HOLD');
   row=parent;state='REJECTED';
 }
}
