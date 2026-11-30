// Presentation only. Accumulate the exact original signed pages already
// opened by the user. This is transient UI state, not another Result Store,
// proof of attention, a new approval or a way to enable native ACCEPT.
const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const id=x=>typeof x==='string'&&x.length>0&&x.length<=160;
const count=x=>Number.isSafeInteger(x)&&x>=0;
const scope=['organizationId','workspaceId','actorId','contextId','contextEpoch',
 'taskId','executorId','taskRevisionId','resultRevisionId','packageSha256','previewDigest'];
const record=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
/** @param {any} previous @param {any} page */
export function readManagementResultPage(previous,page){
 if(page?.schema!=='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'||page.originalReadback!==true||
    page.signatureVerified!==true||page.organizationRecipient!==true||
    page.companyWideDecisionVerified!==false||page.externalContextCoreApplied!==false||
    !scope.slice(0,4).every(k=>id(page[k]))||!count(page.contextEpoch)||
    !id(page.taskId)||!id(page.executorId)||
    !['taskRevisionId','resultRevisionId','packageSha256','previewDigest'].every(k=>hash(page[k]))||
    !count(page.offset)||!count(page.totalTextLength)||page.totalTextLength>2000000||
    typeof page.text!=='string'||page.text.length>8000||
    page.offset+page.text.length>page.totalTextLength||
    (page.offset>0&&page.offset>=page.totalTextLength)||
    (page.text.length===0&&page.totalTextLength!==0))return null;
 const end=page.offset+page.text.length;
 if(page.nextOffset!==(end<page.totalTextLength?end:null))return null;
 const key=JSON.stringify(scope.map(k=>page[k]));
 const old=previous?.key===key&&previous.total===page.totalTextLength?previous:null;
 if(!old&&page.offset!==0)return null;
 if(old&&page.offset>old.text.length)return null;
 if(old&&page.offset<old.text.length&&old.text.slice(page.offset,Math.min(end,old.text.length))!==
    page.text.slice(0,Math.min(end,old.text.length)-page.offset))return null;
 const text=old?(end<=old.text.length?old.text:old.text+page.text.slice(old.text.length-page.offset)):page.text;
 return {key,total:page.totalTextLength,text,complete:text.length===page.totalTextLength};
}
const strings=x=>Array.isArray(x)&&x.every(s=>typeof s==='string');
/** @param {any} pages
 * @returns {{summary:string,claims:{text:string,basis:'evidence'|'assumption',assumption:string}[],uncertainties:string[],drafts:string[],actionCount:number,originalText:string}|null}
 */
export function presentManagementResultDocument(pages){
 if(pages?.complete!==true||typeof pages.text!=='string'||pages.text.length!==pages.total)return null;
 let d;
 try{d=JSON.parse(pages.text);}catch{return null;}
 if(!record(d)||d.schema!=='IWXA_T3_COMPANY_ACCEPTED_RESULT/1')return null;
 const r=d.accepted_result,h=d.human_review,a=d.accepted_artifact,o=d.origin;
 if(![r,h,a,o].every(record)||r.schema_version!=='0.5'||h.schema_version!=='0.5'||
    a.schema_version!=='0.5'||!id(r.task_id)||!id(r.result_id)||
    o.agent_task_id!==r.task_id||o.agent_result_id!==r.result_id||
    !hash(o.agent_result_sha256)||!hash(o.accepted_artifact_sha256)||
    h.decision!=='approve_draft'||h.result_ref?.ref_id!==r.result_id||
    h.result_digest!==o.agent_result_sha256||h.review_id!==o.review_id||
    a.acceptance_kind!=='HUMAN_ACCEPTED_DRAFT'||a.result_ref?.ref_id!==r.result_id||
    a.review_ref?.ref_id!==h.review_id||a.artifact_digest!==o.accepted_artifact_sha256||
    a.accepted_artifact_id!==o.accepted_artifact_id||!id(h.review_id)||!id(a.accepted_artifact_id)||
    r.performed_external_actions!==false||typeof r.summary!=='string'||
    !Array.isArray(r.claims)||!r.claims.every(c=>record(c)&&typeof c.text==='string'&&
      ['evidence','assumption'].includes(c.basis))||
    !strings(r.uncertainties)||!strings(r.draft_artifacts)||!Array.isArray(r.action_candidates))return null;
 return {summary:r.summary,claims:r.claims.map(c=>({text:c.text,basis:c.basis,
   assumption:typeof c.assumption==='string'?c.assumption:''})),
   uncertainties:r.uncertainties,drafts:r.draft_artifacts,actionCount:r.action_candidates.length,
   originalText:pages.text};
}

/** Read-only row label. Original review provides an optional signed-task
 * title; old inventories still work. HOLD must never disclose a stale title.
 * @param {any} row @returns {string}
 */
export function managementResultInboxLabel(row){
 if(row?.decisionState==='HOLD')return 'Исходная запись требует уточнения';
 if(!['PENDING','ACCEPTED','REJECTED'].includes(row?.decisionState)||
    typeof row.taskId!=='string'||!/^task:[A-Za-z0-9-]{1,100}$/.test(row.taskId))
    return 'Исходная запись требует уточнения';
 const title=typeof row.taskTitle==='string'?
   row.taskTitle.trim().replace(/\s+/g,' ').slice(0,160).replace(/[\uD800-\uDBFF]$/,''):'';
 return title||row.taskId;
}

/** Three independent observed states, not a percentage of completed work.
 * The export observation belongs only to this session and exact decision.
 * Missing evidence never implies that a transfer or Apply did not occur.
 * @param {{review?:any,exported?:any,application?:any,canExport?:boolean,canApply?:boolean}} [input]
 */
export function managementResultDecisionProgress({review,exported,application,canExport=false,canApply=false}={}){
 if(review?.schema!=='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'||review.originalReadback!==true||
    review.signatureVerified!==true||review.organizationRecipient!==true||
    review.companyWideDecisionVerified!==false||review.externalContextCoreApplied!==false||
    !['packageSha256','taskRevisionId','resultRevisionId'].every(k=>hash(review[k]))||
    !['PENDING','ACCEPTED','REJECTED'].includes(review.decisionState))return null;
 const terminal=review.decisionState!=='PENDING';
 if(terminal!==hash(review.acceptanceId)||(!terminal&&review.acceptanceId!==null))return null;
 const identity=['organizationId','workspaceId','actorId','contextId','contextEpoch',
    'packageSha256','acceptanceId','resultRevisionId'];
 const same=x=>!!x&&identity.every(k=>x[k]===review[k]);
 const saved=terminal&&same(exported)&&exported.schema==='IWXA_T3_MANAGEMENT_DECISION_EXPORT/1'&&
   exported.status==='SIGNED_DECISION_EXPORTED_NOT_DELIVERED'&&exported.originalReadback===true&&
   exported.signatureVerified===true&&exported.decisionState===review.decisionState&&
   exported.decisionDelivered===false&&exported.externalContextCoreApplied===false&&
   exported.companyWideDecisionVerified===false&&hash(exported.acknowledgmentPackageSha256);
 const applied=review.decisionState==='ACCEPTED'&&same(application)&&
   application.schema==='IWXA_T3_MANAGEMENT_APPLICATION_READBACK/1'&&application.status==='KERNEL_CONFIRMED'&&
   application.targetKernelReadback===true&&application.externalContextCoreApplied===true&&
   application.applicationAuthorized===false&&hash(application.effectKey);
 return [
   {key:'decision',label:'Решение',state:review.decisionState==='ACCEPTED'?'Принят':
     review.decisionState==='REJECTED'?'Отклонён':'Ожидает решения',
     tone:terminal?'known':'attention'},
   {key:'transfer',label:'Передача исполнителю',state:!terminal?'После решения':saved?'Файл сохранён в этом сеансе':
     canExport?'Передача не подтверждена':'Экспорт недоступен',tone:saved?'known':'unknown'},
   {key:'application',label:'Применение',state:review.decisionState==='REJECTED'?'Не требуется':
     applied?'Запись подтверждена':!terminal?'После приёмки':!canApply?'Нет права применения':
     'Запись не подтверждена',tone:applied?'known':'unknown'}
 ];
}

/** The original local decision reason is never inferred from the result.
 * Older review projections may not expose it. @param {any} review */
export function managementResultRejectionReason(review){
 if(review?.schema!=='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'||review.originalReadback!==true||
    review.signatureVerified!==true||review.organizationRecipient!==true||
    review.companyWideDecisionVerified!==false||review.externalContextCoreApplied!==false||
    review.decisionState!=='REJECTED'||!hash(review.packageSha256)||!hash(review.acceptanceId)||
    !hash(review.resultRevisionId)||typeof review.rejectionReason!=='string'||
    !review.rejectionReason.trim()||review.rejectionReason.length>1000)return null;
 return review.rejectionReason;
}
