// Presentation-level continuation of an original immutable Workspace document.
// The existing native holder reads the source and signs the ordinary Task.
// A reference is not authority, a new schema, or proof of delivery/Apply.
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const check=(ok,code)=>{if(!ok)throw Error(code);};
/** @typedef {{organizationId:string,workspaceId:string,actorId:string,contextId:string,contextEpoch:number}} Binding */
/** @typedef {{objectId:string,eventId:string,personId:string,agentTaskId:string,resultId:string,contentSha256:string,sourceCount:number,title:string,titleTruncated:boolean}} AnalysisRow */
/** @typedef {{binding:Binding,row:AnalysisRow,analysisOffset:number}} AnalysisSource */
const fields=['objectId','eventId','personId','agentTaskId','resultId','contentSha256','sourceCount','title','titleTruncated'];
/** @param {any} view @returns {Binding} */
function bindingFor(view){
 const h=view?.holder;
 check(view?.status==='D3_HOLDER_READY'&&view.queueAvailable===true&&view.taskAvailable===true&&
   h?.originalReadback===true&&h.independentHolder===true&&h.holderProofVerified===true&&
   h.groupStates?.observe==='SIGNED_ACTIVE'&&h.groupStates?.issue==='SIGNED_ACTIVE'&&
   [h.organizationId,h.workspaceId,h.personId,h.contextId].every(id)&&count(h.contextEpoch),
   'CEN_ANALYSIS_FOLLOWUP_SCOPE_REQUIRED');
 return {organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
   contextId:h.contextId,contextEpoch:h.contextEpoch};
}
const same=(a,b,keys)=>keys.every(k=>a?.[k]===b?.[k]);
const validRow=r=>r&&/^company:analysis:[a-f0-9]{64}$/.test(r.objectId??'')&&
 [r.eventId,r.personId,r.agentTaskId,r.resultId].every(id)&&
 /^TASK-CHAT-[a-f0-9]{24}$/.test(r.agentTaskId)&&/^RES-[A-Za-z0-9_-]+$/.test(r.resultId)&&
 hex(r.contentSha256)&&count(r.sourceCount)&&r.sourceCount<=8&&
 typeof r.title==='string'&&r.title.trim().length>0&&r.title.length<=240&&typeof r.titleTruncated==='boolean';
function rowsFrom(data,binding,expectedOffset=null){
 check(data?.schema==='IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1'&&same(data,binding,Object.keys(binding))&&
   data.signedReceiptVerified===false&&data.completeOrganizationInventory===false&&data.executionStateVerified===false,
   'CEN_ANALYSIS_FOLLOWUP_READBACK_REQUIRED');
 if(['ACCESS_REQUIRED','WORKSPACE_NOT_CONNECTED','WORKSPACE_NOT_PRESENT','SOURCE_READ_HOLD','SOURCE_CHANGED'].includes(data.status))return null;
 const p=data.managementAnalyses;
 check(data.status==='CURRENT_LOCAL_READBACK'&&data.originalKernelReadback===true&&hex(data.sourceDigest)&&
   count(p?.total)&&count(p.offset??0)&&(p.offset??0)%12===0&&
   ((p.offset??0)===0||p.offset<p.total)&&
   (expectedOffset===null||(p.offset??0)===expectedOffset)&&
   Array.isArray(p.rows)&&p.rows.length===Math.min(p.total-(p.offset??0),12)&&p.rows.every(validRow)&&
   new Set(p.rows.map(r=>r.objectId)).size===p.rows.length,'CEN_ANALYSIS_FOLLOWUP_READBACK_REQUIRED');
 return p.rows;
}
/** @param {any} view @param {any} data @param {string} objectId @returns {AnalysisSource} */
export function prepareManagementAnalysisFollowup(view,data,objectId){
 const binding=bindingFor(view),rows=rowsFrom(data,binding);
 const r=rows?.find(r=>r.objectId===objectId);
 check(r,'CEN_ANALYSIS_FOLLOWUP_SELECTION_REQUIRED');
 return Object.freeze({binding:Object.freeze(binding),analysisOffset:data.managementAnalyses.offset??0,row:Object.freeze(Object.fromEntries(fields.map(k=>[k,r[k]])))});
}
/** @param {{view:any,source:AnalysisSource,invoke:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} options */
export async function recheckManagementAnalysisFollowup({view,source,invoke,isCurrent=()=>true}){
 if(!isCurrent())return false;
 let binding;
 try{binding=bindingFor(view);}catch{return false;}
 if(!same(source?.binding,binding,Object.keys(binding))||!validRow(source?.row)||
   !count(source?.analysisOffset)||source.analysisOffset%12!==0)return false;
 // Read a current original page: unrelated changes in Workspace do not
 // invalidate an unchanged immutable document.
 const query=source.analysisOffset===0?{}:{analysisOffset:source.analysisOffset};
 const data=await invoke('center_management_holder_queue',{binding,query});
 if(!isCurrent())return false;
 const rows=rowsFrom(data,binding,source.analysisOffset);
 return !!rows?.some(r=>same(r,source.row,fields));
}
/** @param {AnalysisSource} source */
export function managementAnalysisReference(source){
 check(validRow(source?.row)&&id(source?.binding?.workspaceId),'CEN_ANALYSIS_FOLLOWUP_SELECTION_REQUIRED');
 const r=source.row;
 return '\n\nОснование поручения (ссылка на исходный документ Workspace):\nWorkspace: '+source.binding.workspaceId+
   '\nObject: '+r.objectId+'\nResult: '+r.resultId+'\nSHA-256: '+r.contentSha256;
}
/** @param {string} task @param {AnalysisSource|null} source */
export function managementFollowupTaskText(task,source){
 check(typeof task==='string'&&task.trim().length>0,'CEN_ANALYSIS_FOLLOWUP_TASK_REQUIRED');
 const text=task.trim()+(source?managementAnalysisReference(source):'');
 check(text.length<=10000,'CEN_ANALYSIS_FOLLOWUP_TASK_TOO_LONG');
 return text;
}
