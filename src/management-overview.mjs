import {projectManagementActionQueue} from './management-action-queue.mjs';
// Read the existing native catalogues. No Workspace creation, new owner or
// inferred company-wide task state. Counts of verified states cover only
// the first bounded page unless the original catalogue fits on that page.
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const taskId=x=>typeof x==='string'&&/^task:[A-Za-z0-9-]{1,100}$/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const check=(ok,code)=>{if(!ok)throw Error(code);};
const missing=()=>({state:'UNAVAILABLE'});
const page=(r,key)=>{
  check(r.offset===0&&count(r.total)&&Array.isArray(r.rows)&&
    r.rows.length===Math.min(16,r.total)&&new Set(r.rows.map(x=>x?.[key])).size===r.rows.length,
    'CEN_MANAGEMENT_OVERVIEW_PAGE_INVALID');
  return {state:'READ',total:r.total,examined:r.rows.length,complete:r.total===r.rows.length};
};
/** @param {{view?:any,invoke?:(command:string,args:Record<string,unknown>)=>Promise<any>,isCurrent?:()=>boolean}} [options] */
export async function readManagementOverview({view,invoke,isCurrent=()=>true}={}){
  const h=view?.holder;
  check(view?.status==='D3_HOLDER_READY'&&h?.originalReadback===true&&
    h.independentHolder===true&&h.holderProofVerified===true&&
    [h.organizationId,h.workspaceId,h.personId,h.contextId].every(id)&&count(h.contextEpoch)&&
    typeof invoke==='function'&&typeof isCurrent==='function','CEN_MANAGEMENT_OVERVIEW_SCOPE_REQUIRED');
  const binding={organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
    contextId:h.contextId,contextEpoch:h.contextEpoch};
  const scope=r=>check(r?.originalReadback===true&&
    Object.entries(binding).every(([k,v])=>r[k]===v),'CEN_MANAGEMENT_OVERVIEW_SCOPE_REQUIRED');
  let tasks=missing(),results=missing(),taskRows=[],resultRows=[];
  if(!isCurrent())return null;
  if(view.taskAvailable===true&&view.taskInventoryAvailable===true){
    const r=await invoke('center_management_holder_task',{binding,
      operation:'d3ManagementTaskInventory',input:{offset:0,expectedCatalogDigest:null}});
    if(!isCurrent())return null;
    scope(r);
    check(r.schema==='IWXA_T3_MANAGEMENT_TASK_INVENTORY/1'&&r.taskDelivered===false&&
      r.executionStateVerified===false&&hex(r.catalogDigest)&&r.offset===0,
      'CEN_MANAGEMENT_OVERVIEW_TASK_REQUIRED');
    if(r.status==='SOURCE_CHANGED'){
      check(Array.isArray(r.rows)&&r.rows.length===0&&r.nextOffset===null,
        'CEN_MANAGEMENT_OVERVIEW_TASK_REQUIRED');
      tasks={state:'SOURCE_CHANGED'};
    }else{
      check(r.status==='CURRENT_LOCAL_READBACK','CEN_MANAGEMENT_OVERVIEW_TASK_REQUIRED');
      const p=page(r,'taskId');
      check(r.nextOffset===(p.complete?null:p.examined)&&r.rows.every(x=>taskId(x?.taskId)&&
        (x.status==='HOLD'?Object.keys(x).length===2:
          x.status==='SIGNED_TASK_PERSISTED_NOT_DELIVERED'&&id(x.recipientId)&&
          x.recipientId!==h.personId&&hex(x.taskRevisionId)&&hex(x.packageSha256))),
        'CEN_MANAGEMENT_OVERVIEW_TASK_REQUIRED');
      const hold=r.rows.filter(x=>x.status==='HOLD').length;
      tasks={...p,verified:p.examined-hold,hold};taskRows=r.rows;
    }
  }
  if(view.resultAvailable===true){
    const r=await invoke('center_management_holder_result',{binding,
      operation:'d3ManagementResultInbox',input:{offset:0}});
    if(!isCurrent())return null;
    scope(r);
    check(r.schema==='IWXA_T3_MANAGEMENT_RESULT_INBOX/1'&&r.companyWideDecisionVerified===false&&
      r.externalContextCoreApplied===false,'CEN_MANAGEMENT_OVERVIEW_RESULT_REQUIRED');
    const p=page(r,'packageSha256');
    const counts={PENDING:0,ACCEPTED:0,REJECTED:0,HOLD:0};
    let firstPending=null;
    for(const x of r.rows){
      check(hex(x?.packageSha256)&&Object.hasOwn(counts,x.decisionState)&&
        (x.decisionState==='HOLD'?Object.keys(x).length===2:
          taskId(x.taskId)&&id(x.executorId)&&x.executorId!==h.personId),
        'CEN_MANAGEMENT_OVERVIEW_RESULT_REQUIRED');
      counts[x.decisionState]++;
      if(x.decisionState==='PENDING'&&firstPending===null)firstPending=x.packageSha256;
    }
    results={...p,counts,firstPending};resultRows=r.rows;
  }
  return {tasks,results,actions:projectManagementActionQueue({binding,taskRows,resultRows})};
}

// Presentation only: three independent denominators. The original signed
// catalogues report bounded pages, while the Workspace queue reports the
// verified local records. Never combine them into a company-wide funnel,
// a live execution percentage or a count of completed employee Tasks.
const evidenceLabels=Object.freeze({
  tasks:[['SIGNED','Подписано','known'],['HOLD','Требует уточнения','hold']],
  results:[['PENDING','На приёмку','attention'],['ACCEPTED','Принято','accepted'],
    ['REJECTED','Отклонено','hold'],['HOLD','Требует уточнения','hold']],
  workspace:[['TASK_PRESENT','Только поручение','known'],['RESULT_PRESENT','Есть запись результата','accepted'],
    ['REVISION_REVIEW','Уточнить редакции','hold'],['TASK_MISSING','Нет исходного поручения','hold']]
});
/** @param {'tasks'|'results'|'workspace'} kind @param {any} source */
export function managementEvidenceBreakdown(kind,source){
  if(!Object.hasOwn(evidenceLabels,kind)||!source)return null;
  const workspace=kind==='workspace';
  if(workspace){
    if(source.status!=='CURRENT_LOCAL_READBACK'||source.originalKernelReadback!==true||
       source.completeOrganizationInventory!==false||source.executionStateVerified!==false||
       source.signedReceiptVerified!==false)return null;
  }else if(source.state!=='READ')return null;
  const total=workspace?source.counts?.tasks:source.total;
  const examined=workspace?total:source.examined;
  if(!count(total)||!count(examined)||examined>total||
     (!workspace&&source.complete!==(examined===total)))return null;
  const values=kind==='tasks'?{SIGNED:source.verified,HOLD:source.hold}:source.counts;
  const segments=evidenceLabels[kind].map(([key,label,tone])=>({key,label,tone,count:values?.[key]}));
  if(segments.some(s=>!count(s.count))||segments.reduce((sum,s)=>sum+s.count,0)!==examined)return null;
  if(total>examined)segments.push({key:'UNREAD',label:'Вне прочитанной страницы',tone:'unknown',count:total-examined});
  return {total,examined,segments};
}
