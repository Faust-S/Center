import test from 'node:test';
import assert from 'node:assert/strict';
import {managementResultRejectionReason,managementResultDecisionProgress,managementResultInboxLabel,readManagementResultPage,presentManagementResultDocument} from '../src/management-result-document.mjs';
const H='a'.repeat(64);
function doc(){
 return {schema:'IWXA_T3_COMPANY_ACCEPTED_RESULT/1',
   origin:{agent_task_id:'TASK-1',agent_result_id:'RES-1',agent_result_sha256:H,
     accepted_artifact_sha256:H,review_id:'REV-1',accepted_artifact_id:'ACC-1'},
   accepted_result:{schema_version:'0.5',task_id:'TASK-1',result_id:'RES-1',summary:'Осталось 22 детали.',
     claims:[{text:'12 заготовок',basis:'evidence'},{text:'Поставка завтра',basis:'assumption',assumption:'Срок неизвестен'}],
     uncertainties:['Подтвердить срок'],draft_artifacts:['Записка снабжению'],action_candidates:[{title:'Проверить'}],
     performed_external_actions:false},
   human_review:{schema_version:'0.5',decision:'approve_draft',review_id:'REV-1',result_ref:{ref_id:'RES-1'},result_digest:H},
   accepted_artifact:{schema_version:'0.5',acceptance_kind:'HUMAN_ACCEPTED_DRAFT',accepted_artifact_id:'ACC-1',
     result_ref:{ref_id:'RES-1'},review_ref:{ref_id:'REV-1'},artifact_digest:H}};
}
function page(text,offset=0,end=text.length,patch={}){
 return {schema:'IWXA_T3_MANAGEMENT_RESULT_REVIEW/1',originalReadback:true,signatureVerified:true,organizationRecipient:true,
   companyWideDecisionVerified:false,externalContextCoreApplied:false,organizationId:'org:one',workspaceId:'ws:one',
   actorId:'person:manager',contextId:'context:one',contextEpoch:2,taskId:'task:1',executorId:'person:employee',
   taskRevisionId:H,resultRevisionId:H,packageSha256:H,previewDigest:H,
   offset,totalTextLength:text.length,text:text.slice(offset,end),nextOffset:end<text.length?end:null,
   allTextRead:end===text.length,decisionState:'PENDING',...patch};
}
test('render the complete original accepted content without treating employee approval as a manager decision',()=>{
 const text=JSON.stringify(doc()),view=page(text);
 const p=readManagementResultPage(null,view),display=presentManagementResultDocument(p);
 assert.equal(display.summary,'Осталось 22 детали.');
 assert.deepEqual(display.claims.map(x=>x.basis),['evidence','assumption']);
 assert.deepEqual(display.uncertainties,['Подтвердить срок']);
 assert.deepEqual(display.drafts,['Записка снабжению']);
 assert.equal(display.actionCount,1);assert.equal(display.originalText,text);
 assert.equal(view.decisionState,'PENDING');
});
test('long source is assembled only from contiguous exact pages',()=>{
 const d=doc();d.accepted_result.summary='Запись '.repeat(2800);
 const text=JSON.stringify(d);
 let p=readManagementResultPage(null,page(text,0,8000));
 assert.equal(p.complete,false);assert.equal(presentManagementResultDocument(p),null);
 assert.equal(readManagementResultPage(p,page(text,16000,text.length)),null);
 p=readManagementResultPage(p,page(text,8000,16000));
 assert.equal(presentManagementResultDocument(p),null);
 p=readManagementResultPage(p,page(text,16000,text.length));
 assert.equal(p.complete,true);assert.equal(presentManagementResultDocument(p).originalText,text);
 assert.deepEqual(readManagementResultPage(p,page(text,0,8000)),p);
});
test('never combine different package, revision, preview, scope, missing proof or altered page',()=>{
 const text=JSON.stringify(doc()),p=readManagementResultPage(null,page(text,0,100));
 for(const patch of [{packageSha256:'b'.repeat(64)},{resultRevisionId:'b'.repeat(64)},
   {previewDigest:'b'.repeat(64)},{contextEpoch:3},{actorId:'person:other'},
   {signatureVerified:false},{originalReadback:false},{nextOffset:999},{offset:101}]){
   assert.equal(readManagementResultPage(p,page(text,100,text.length,patch)),null);
 }
 assert.equal(readManagementResultPage(p,page(text,0,100,{text:'x'.repeat(100)})),null);
});
test('legacy plain text and inconsistent full document retain raw view only',()=>{
 for(const text of ['Обычная записка',JSON.stringify({selected:{summary:'Старый результат'}})]){
  assert.equal(presentManagementResultDocument(readManagementResultPage(null,page(text))),null);
 }
 for(const change of [d=>d.human_review.decision='reject',d=>d.origin.agent_result_id='RES-other',
   d=>d.accepted_artifact.review_ref.ref_id='REV-other',d=>d.accepted_result.performed_external_actions=true]){
  const d=doc();change(d);
  const text=JSON.stringify(d);
  assert.equal(presentManagementResultDocument(readManagementResultPage(null,page(text))),null);
 }
});

test('result list identifies the original Task by its readable title without hiding legacy or held rows',()=>{
 const row={taskId:'task:order-241',decisionState:'PENDING',taskTitle:'  Проверить  заказ М-241  '};
 assert.equal(managementResultInboxLabel(row),'Проверить заказ М-241');
 assert.equal(managementResultInboxLabel({...row,taskTitle:undefined}),'task:order-241');
 assert.equal(managementResultInboxLabel({...row,taskTitle:'x'.repeat(159)+'😀'}),'x'.repeat(159));
 for(const bad of [{...row,decisionState:'HOLD'},{...row,taskId:'bad'},{...row,decisionState:'UNKNOWN'}]){
   assert.equal(managementResultInboxLabel(bad),'Исходная запись требует уточнения');
 }
});

test('decision, export and application remain separate observable states',()=>{
 const pending=page('test',0,4,{acceptanceId:null});
 const states=(review,extra={})=>managementResultDecisionProgress({review,...extra}).map(s=>s.state);
 assert.deepEqual(states(pending),['Ожидает решения','После решения','После приёмки']);
 const review={...pending,decisionState:'ACCEPTED',acceptanceId:H};
 const receipt={...review,schema:'IWXA_T3_MANAGEMENT_DECISION_EXPORT/1',
   status:'SIGNED_DECISION_EXPORTED_NOT_DELIVERED',decisionDelivered:false,acknowledgmentPackageSha256:H};
 const application={...review,schema:'IWXA_T3_MANAGEMENT_APPLICATION_READBACK/1',status:'KERNEL_CONFIRMED',
   targetKernelReadback:true,externalContextCoreApplied:true,applicationAuthorized:false,effectKey:H};
 assert.deepEqual(states(review,{canExport:true,canApply:true}),['Принят','Передача не подтверждена','Запись не подтверждена']);
 assert.deepEqual(states(review,{exported:receipt,canApply:true}),['Принят','Файл сохранён в этом сеансе','Запись не подтверждена']);
 assert.deepEqual(states(review,{exported:receipt,application}),['Принят','Файл сохранён в этом сеансе','Запись подтверждена']);
 assert.deepEqual(states({...review,decisionState:'REJECTED'},{canExport:true,application}),['Отклонён','Передача не подтверждена','Не требуется']);
 for(const patch of [{contextEpoch:3},{acceptanceId:'b'.repeat(64)},{resultRevisionId:'b'.repeat(64)},
   {decisionDelivered:true},{originalReadback:false},{signatureVerified:false}]){
   assert.equal(states(review,{exported:{...receipt,...patch},canExport:true})[1],'Передача не подтверждена');
 }
 assert.equal(states(review,{application:{...application,externalContextCoreApplied:false},canApply:true})[2],'Запись не подтверждена');
 assert.equal(managementResultDecisionProgress({review:{...review,acceptanceId:null}}),null);
});

test('local rejected decision shows exact original reason and does not invent a legacy reason',()=>{
 const review=page('text',0,4,{decisionState:'REJECTED',acceptanceId:H,rejectionReason:'Уточните срок.\nСверьте остаток.'});
 assert.equal(managementResultRejectionReason(review),'Уточните срок.\nСверьте остаток.');
 for(const patch of [{rejectionReason:undefined},{rejectionReason:' '},{rejectionReason:'x'.repeat(1001)},
    {decisionState:'ACCEPTED'},{decisionState:'PENDING'},{acceptanceId:null},{originalReadback:false},
    {signatureVerified:false},{organizationRecipient:false},{externalContextCoreApplied:true}])
   assert.equal(managementResultRejectionReason({...review,...patch}),null);
});
