import {useEffect,useRef,useState} from 'react';
import ManagementReceiptWorkspace from './ManagementReceiptWorkspace';
import {prepareManagementResultFollowup,managementResultChainAvailable,readManagementResultChain} from './management-result-followup.mjs';
import {managementResultRejectionReason,managementResultDecisionProgress,managementResultInboxLabel,presentManagementResultDocument,readManagementResultPage} from './management-result-document.mjs';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={onDraftChange:(dirty:boolean)=>void;confirmedApplications:Map<string,any>;receiptUncertain:boolean;onReceiptUncertain:(uncertain:boolean)=>void;view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;onConnectApplication:()=>void;onConnectProvision:()=>void;initialResultHash?:string;initialReceive?:boolean;onConsumeInitialReceive?:()=>void;onResultFollowup?:(source:NonNullable<ReturnType<typeof prepareManagementResultFollowup>>)=>void};
const labels:Record<string,string>={PENDING:'Ожидает решения',ACCEPTED:'Принят',REJECTED:'Отклонён',HOLD:'Требует уточнения'};
function AcceptedResultDocument({document}:{document:NonNullable<ReturnType<typeof presentManagementResultDocument>>}){
 return <div className="v8-result-document" data-testid="management-readable-result">
   <p className="muted">Первичная проверка сотрудником: проект принят. Решение руководителя оформляется отдельно.</p>
   <div className="v8-result-summary"><h4>Краткий результат</h4>
     <p>{document.summary||'В исходном результате нет отдельного резюме.'}</p></div>
   <div className="v8-result-sections">
     <section><h4>Выводы и основания</h4>
       {document.claims.length===0?<p className="muted">Нет отдельных выводов.</p>:document.claims.map((claim,i)=>
         <div key={i} className="v8-result-claim"><p>{claim.text}</p>
           <small>{claim.basis==='assumption'?'Предположение автора':'Указано автором на основании сведений'}</small>
           {claim.assumption&&<p className="muted">{claim.assumption}</p>}</div>)}</section>
     <section><h4>Что требуется уточнить</h4>
       {document.uncertainties.length===0?<p className="muted">Неопределённости не указаны.</p>:
         <ul>{document.uncertainties.map((value,i)=><li key={i}>{value}</li>)}</ul>}
       <h4>Подготовленные материалы</h4>
       {document.drafts.length===0?<p className="muted">Отдельных материалов нет.</p>:
         <ul>{document.drafts.map((value,i)=><li key={i}>{value}</li>)}</ul>}
       {document.actionCount>0&&<p className="muted">Предлагаемых действий: {document.actionCount}. Они не выполнены автоматически; подробности в исходном документе.</p>}
     </section>
   </div>
   <details><summary>Полный исходный подписанный документ</summary>
     <pre className="v8-result-source">{document.originalText}</pre></details>
 </div>;
}
export default function ManagementResultPanel({view,invoke,run,busy,onDraftChange,confirmedApplications,receiptUncertain,onReceiptUncertain,onConnectApplication,onConnectProvision,initialResultHash='',initialReceive=false,onConsumeInitialReceive,onResultFollowup}:Props){
 const [inbox,setInbox]=useState<any>(null),[selected,setSelected]=useState<any>(null);
 const [resultPages,setResultPages]=useState<ReturnType<typeof readManagementResultPage>>(null);
 const [notice,setNotice]=useState(''),[reason,setReason]=useState(''),[rejecting,setRejecting]=useState(false);
 const [preservedReason,setPreservedReason]=useState('');
 const [attempted,setAttempted]=useState(false);
 const [application,setApplication]=useState<any>(null),[applyAttempted,setApplyAttempted]=useState(false);
 const [exportedDecision,setExportedDecision]=useState<any>(null);
 const [chain,setChain]=useState<Awaited<ReturnType<typeof readManagementResultChain>>>(null);
 const currentReview=useRef({view,selected});currentReview.current={view,selected};
 const active=useRef(true),started=useRef(false);
 const h=view.holder;
 useEffect(()=>{onDraftChange(!!reason.trim()||!!preservedReason);return()=>onDraftChange(false);},[reason,preservedReason,onDraftChange]);
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 const binding={organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
   contextId:h.contextId,contextEpoch:h.contextEpoch};
 const command=async(operation:string,input:Record<string,unknown>)=>{
   const result=await invoke('center_management_holder_result',{binding,operation,input});
   if(result?.status==='CANCELLED')return result;
   if(!Object.entries(binding).every(([k,v])=>result?.[k]===v)||
      result.companyWideDecisionVerified!==false)
      throw Error('CEN_MANAGEMENT_RESULT_SCOPE_REQUIRED');
   if(['d3ManagementResultApplicationReadback','d3ManagementResultApply','d3ManagementResultRecover'].includes(operation)){
     if(result.schema!=='IWXA_T3_MANAGEMENT_APPLICATION_READBACK/1'||
        !['packageSha256','acceptanceId','resultRevisionId'].every(k=>result[k]===input[k])||
        result.applicationAuthorized!==false||result.targetKernelReadback!==(result.status==='KERNEL_CONFIRMED')||
        result.externalContextCoreApplied!==result.targetKernelReadback||
        result.applicationAttempted!==(operation==='d3ManagementResultApply'&&result.status==='KERNEL_CONFIRMED'))
       throw Error('CEN_MANAGEMENT_APPLICATION_READBACK_REQUIRED');
     return result;
   }
   if(result.externalContextCoreApplied!==false)throw Error('CEN_MANAGEMENT_RESULT_SCOPE_REQUIRED');
   if(result.schema==='IWXA_T3_MANAGEMENT_RESULT_HOLD/1'&&result.status==='SOURCE_HOLD'&&
      result.originalReadback===false&&['d3ManagementResultReceive','d3ManagementResultReadback'].includes(operation))
      return result;
   if(result.originalReadback!==true)throw Error('CEN_MANAGEMENT_RESULT_SCOPE_REQUIRED');
   return result;
 };
 const loadInbox=async(offset=0)=>{
   const result=await command('d3ManagementResultInbox',{offset});
   if(!active.current)return;
   if(result.schema!=='IWXA_T3_MANAGEMENT_RESULT_INBOX/1'||result.offset!==offset)
     throw Error('CEN_MANAGEMENT_RESULT_INBOX_REQUIRED');
   setInbox(result);
 };
 const applicationKey=(row:any)=>JSON.stringify([...Object.values(binding),row.packageSha256,row.acceptanceId,row.resultRevisionId]);
 const show=(result:any)=>{
   if(result.schema!=='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'||result.signatureVerified!==true||
      result.organizationRecipient!==true)throw Error('CEN_MANAGEMENT_RESULT_REVIEW_REQUIRED');
   setResultPages(previous=>readManagementResultPage(previous,result));
   setSelected(result);setChain(null);
   setApplication(result.decisionState==='ACCEPTED'&&view.applicationAvailable===true?confirmedApplications.get(applicationKey(result))??null:null);
   setApplyAttempted(false);
   setExportedDecision((previous:any)=>previous&&['organizationId','workspaceId','actorId','contextId','contextEpoch','packageSha256','acceptanceId','resultRevisionId','decisionState'].every(k=>previous[k]===result[k])?previous:null);
 };
 const clearUnverifiedReview=()=>{
   // Drop unverified evidence and decision controls, not the user's own text.
   if(reason.trim())setPreservedReason(reason);
   setRejecting(false);setReason('');setSelected(null);setResultPages(null);setExportedDecision(null);
   setAttempted(false);setApplication(null);setApplyAttempted(false);setChain(null);
 };
 const open=()=>void run(async()=>{
   if(reason.trim()&&!window.confirm('Если новый результат будет получен, несохранённая причина отклонения будет потеряна. Продолжить?'))return;
   setNotice('');
   const result=await command('d3ManagementResultReceive',{});
   if(!active.current)return;
   if(result.status==='CANCELLED'){setNotice('Выбор файла отменён.');return;}
   if(result.status==='SOURCE_HOLD'){
     clearUnverifiedReview();await loadInbox();
     setNotice('Не удалось подтвердить выбранный результат. Проверьте, что он относится к вашему поручению и получены актуальные корпоративные полномочия. Сеанс сохранён.');return;
   }
   show(result);setRejecting(false);setReason('');setAttempted(false);await loadInbox();
   setNotice('Результат получен. Приёмка выполняется отдельно.');
 });
 const read=(packageSha256:string,offset=0)=>void run(async()=>{
   const changing=selected?.packageSha256!==packageSha256;
   if(changing&&reason.trim()&&!window.confirm('Открыть другой результат без сохранения причины отклонения?'))return;
   setNotice('');
   const result=await command('d3ManagementResultReadback',{packageSha256,offset});
   if(!active.current)return;
   if(result.status==='SOURCE_HOLD'){
     clearUnverifiedReview();await loadInbox();
     setNotice('Исходные сведения результата не подтверждены. Обновите полномочия или выберите другой результат.');return;
   }
   if(result.packageSha256!==packageSha256||result.offset!==offset)throw Error('CEN_MANAGEMENT_RESULT_REVIEW_REQUIRED');
   show(result);
   if(changing||result.decisionState!=='PENDING'){setRejecting(false);setReason('');}
   setAttempted(false);
 });
 const refresh=(offset=0)=>void run(async()=>{setInbox(null);await loadInbox(offset);});
 useEffect(()=>{
   if(view.resultAvailable===true&&!busy&&!started.current){
     started.current=true;
     if(initialReceive){
       onConsumeInitialReceive?.();open();
     }else if(/^[a-f0-9]{64}$/.test(initialResultHash))read(initialResultHash);else refresh();
   }
 },[view.resultAvailable,busy,initialReceive]);
 const decide=(decision:'ACCEPT'|'REJECT')=>void run(async()=>{
   const reviewed=selected;
   if(!reviewed||attempted||reviewed.decisionState!=='PENDING'||
     (decision==='ACCEPT'?!(reviewed.canAccept&&reviewed.allTextRead):!reviewed.canReject||!reason.trim()))return;
   setAttempted(true);setNotice('');
   const result=await command('d3ManagementResultDecide',{packageSha256:reviewed.packageSha256,
     previewDigest:reviewed.previewDigest,operationId:'decision:'+crypto.randomUUID(),
     decision,confirmed:true,...(decision==='REJECT'?{reason:reason.trim()}: {})});
   if(!active.current)return;
   if(result.status==='CANCELLED'){setAttempted(false);return;}
   if(result.packageSha256!==reviewed.packageSha256||result.taskRevisionId!==reviewed.taskRevisionId||
      result.decisionState!==(decision==='ACCEPT'?'ACCEPTED':'REJECTED'))throw Error('CEN_MANAGEMENT_RESULT_DECISION_REQUIRED');
   show(result);setRejecting(false);setReason('');
   setNotice(decision==='ACCEPT'?'Результат принят. Изменения рабочей области ещё не применены.':'Результат отклонён. Решение сохранено в исходном журнале.');
   await loadInbox();
 });
 const exportDecision=()=>void run(async()=>{
   const reviewed=selected;
   if(!view.decisionExportAvailable||!reviewed?.acceptanceId||
      !['ACCEPTED','REJECTED'].includes(reviewed.decisionState))return;
   setNotice('');
   const result=await command('d3ManagementResultDecisionExport',{
     packageSha256:reviewed.packageSha256,acceptanceId:reviewed.acceptanceId,
     resultRevisionId:reviewed.resultRevisionId,decisionState:reviewed.decisionState,confirmed:true});
   if(!active.current||result.status==='CANCELLED')return;
   if(result.schema!=='IWXA_T3_MANAGEMENT_DECISION_EXPORT/1'||
      result.status!=='SIGNED_DECISION_EXPORTED_NOT_DELIVERED'||result.signatureVerified!==true||
      result.decisionDelivered!==false||result.packageSha256!==reviewed.packageSha256||
      result.acceptanceId!==reviewed.acceptanceId||result.resultRevisionId!==reviewed.resultRevisionId||
      result.decisionState!==reviewed.decisionState||result.executorId!==reviewed.executorId||
      result.managerPersonId!==h.personId)throw Error('CEN_MANAGEMENT_DECISION_EXPORT_REQUIRED');
   setExportedDecision(result);
   setNotice('Подписанное решение сохранено. Передайте файл исполнителю. Получение решения ещё не подтверждено.');
 });
 const applicationSelection=()=>selected?.decisionState==='ACCEPTED'&&selected.acceptanceId?
   {packageSha256:selected.packageSha256,acceptanceId:selected.acceptanceId,resultRevisionId:selected.resultRevisionId}:null;
 const showApplication=(result:any)=>{
   if(result.status==='KERNEL_CONFIRMED')confirmedApplications.set(applicationKey(result),result);
   else if(result.status!=='CANCELLED')confirmedApplications.delete(applicationKey(result));
   setApplication(result);
   const messages:Record<string,string>={
     SOURCE_READY:'Исходный результат и ваши полномочия подтверждены. Применение ещё не выполнено.',
     ACCESS_REQUIRED:'Для применения необходимо отдельное право руководителя.',
     SOURCE_HOLD:'Исходная принятая редакция не подтверждена. Уточните сведения и полномочия.',
     TARGET_AUTHORITY_HOLD:'Не удалось подтвердить право изменения выбранной рабочей области.',
     SOURCE_CHANGED:'Исходные сведения изменились. Выполните новую проверку перед применением.',
     WORKSPACE_REQUIRED:'Исходная служебная область ещё не подготовлена. Обратитесь к администратору.',
     RECOVERY_REQUIRED:'Эффект уже обнаружен. Проверьте сохранённую запись без повторного применения.',
     OUTCOME_UNKNOWN:'Сохранённая запись применения не подтверждена. Автоматического повтора не будет.',
     KERNEL_CONFIRMED:'Запись применения подтверждена исходной рабочей системой. План Atlas не изменён.'
   };
   setNotice(messages[result.status]||'Состояние применения требует уточнения.');
 };
 const prepareApply=()=>void run(async()=>{
   const selection=applicationSelection();
   if(!selection)return;
   setApplication(null);setNotice('');
   const result=await command('d3ManagementResultApplicationReadback',selection);
   if(active.current&&result.status!=='CANCELLED'){setApplyAttempted(false);showApplication(result);}
 });
 const executeApply=()=>void run(async()=>{
   const selection=applicationSelection(),prepared=application;
   if(!selection||prepared?.status!=='SOURCE_READY'||!view.applicationAvailable||applyAttempted)return;
   setApplyAttempted(true);setNotice('');
   const result=await command('d3ManagementResultApply',{...selection,grantId:prepared.grantId,
     effectKey:prepared.effectKey,payloadDigest:prepared.payloadDigest,sourceLedgerDigest:prepared.sourceLedgerDigest,
     sourceLedgerSequence:prepared.sourceLedgerSequence,confirmed:true});
   if(!active.current)return;
   if(result.status==='CANCELLED'){setApplyAttempted(false);return;}
   showApplication(result);
 });
 const recoverApply=()=>void run(async()=>{
   const selection=applicationSelection();
   if(!selection||!view.applicationAvailable)return;
   setNotice('');
   const result=await command('d3ManagementResultRecover',selection);
   if(active.current&&result.status!=='CANCELLED'){setApplyAttempted(true);showApplication(result);}
 });
 const readChain=()=>void run(async()=>{
   const reviewed=selected;
   if(!managementResultChainAvailable(view,reviewed))return;
   setChain(null);
   const current=()=>active.current&&managementResultChainAvailable(currentReview.current.view,currentReview.current.selected)&&
     ['organizationId','workspaceId','actorId','contextId','contextEpoch','taskId','taskRevisionId','resultRevisionId','executorId','packageSha256','acceptanceId','decisionState'].every(k=>currentReview.current.selected?.[k]===reviewed[k]);
   const result=await readManagementResultChain({view,review:reviewed,invoke,isCurrent:current});
   if(current())setChain(result);
 });
 const back=()=>{if(reason.trim()&&!window.confirm('Закрыть результат без сохранения причины отклонения?'))return;setSelected(null);setChain(null);setResultPages(null);setExportedDecision(null);setAttempted(false);setApplication(null);setApplyAttempted(false);setNotice('');setReason('');setRejecting(false);if(!inbox)refresh();};
 const readable=presentManagementResultDocument(resultPages);
 const followup=prepareManagementResultFollowup(view,selected);
 const chainAvailable=managementResultChainAvailable(view,selected);
 const shownChain=chainAvailable&&chain?.leafPackageSha256===selected?.packageSha256&&chain?.leafAcceptanceId===selected?.acceptanceId?chain:null;
 const decisionProgress=managementResultDecisionProgress({review:selected,exported:exportedDecision,
   application,canExport:view.decisionExportAvailable===true,canApply:h.groupStates?.apply==='SIGNED_ACTIVE'});
 return <section className="v8-dashboard" data-testid="management-result-panel">
   <div className="v8-dashboard-heading"><div><div className="v8-eyebrow">УПРАВЛЕНЧЕСКИЕ РЕШЕНИЯ</div>
     <h1>Результаты</h1><p>{h.organizationName} · {h.personName}</p></div>
     <div className="v8-dashboard-actions"><button className="primary" type="button" disabled={busy||!view.resultAvailable}
       onClick={open}>Получить результат</button></div></div>
   {!view.resultAvailable?<section className="card padded">Не подтверждено действующее право приёмки.</section>:<>
     {notice&&<div className="notice" role="status">{notice}</div>}
     {preservedReason&&<div className="nested-form" data-testid="management-preserved-rejection-draft">
       <label>Несохранённая причина из предыдущего результата
         <textarea value={preservedReason} readOnly rows={3}/></label>
       <p className="muted">Текст можно скопировать. Он не отправлен и не подставится в другой результат.</p>
       <button type="button" className="secondary" disabled={busy} onClick={()=>setPreservedReason('')}>Убрать текст</button>
     </div>}
     {selected?<section className="card padded" data-testid="management-result-detail">
       <div className="section-head"><h2>{selected.taskTitle||selected.taskId}</h2>
         <button className="quiet" type="button" disabled={busy} onClick={back}>К списку</button></div>
       <p>Исполнитель: {selected.executorId} <span className="status neutral">{labels[selected.decisionState]}</span></p>
       {decisionProgress&&<dl className="v8-result-progress" aria-label="Подтверждённые состояния результата">
         {decisionProgress.map(step=><div key={step.key}><dt>{step.label}</dt>
           <dd><i aria-hidden="true" className={'v8-evidence-dot v8-evidence-'+step.tone}/>{step.state}</dd></div>)}
       </dl>}
       <div className="nested-form"><h3>Результат работы</h3>
         {readable?<AcceptedResultDocument document={readable}/>:<>
           <p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{selected.text||'Нет текста в записи результата.'}</p>
           {selected.totalTextLength>8000&&selected.nextOffset!==null&&<p className="muted">Дочитайте исходные страницы. Полный документ Core будет представлен по разделам после чтения всех его частей.</p>}
         </>}
         {selected.totalTextLength>8000&&<div className="actions">
           <button className="secondary" disabled={busy||selected.offset===0}
             onClick={()=>read(selected.packageSha256,0)}>К началу</button>
           <small>{selected.offset+1}–{selected.offset+selected.text.length} из {selected.totalTextLength} знаков</small>
           <button className="secondary" disabled={busy||selected.nextOffset===null}
             onClick={()=>read(selected.packageSha256,selected.nextOffset)}>Продолжить чтение</button>
         </div>}
       </div>
       {selected.decisionState==='PENDING'&&<>
         <div className="v8-evidence-next"><div>
           <strong>{!selected.allTextRead?'Следующее действие: дочитать результат':selected.canAccept?'Следующее действие: принять решение':'Следующее действие: уточнить сведения'}</strong>
           <p>{!selected.allTextRead?'Прочитайте полный исходный текст перед приёмкой.':selected.canAccept?'Приёмка фиксирует отдельное решение руководителя.':'Исходная редакция или журнал пока не допускают приёмку.'}</p>
         </div></div>
         {!selected.allTextRead&&<p className="muted">Прочитайте оставшуюся часть результата перед приёмкой.</p>}
         {!selected.canAccept&&<p className="muted">Приёмка недоступна по состоянию исходной редакции или журнала. Уточните исходные данные.</p>}
         <div className="actions">
           <button className="primary" disabled={busy||attempted||!selected.canAccept||!selected.allTextRead}
             onClick={()=>decide('ACCEPT')}>Принять результат</button>
           <button className="secondary" disabled={busy||attempted||!selected.canReject}
             onClick={()=>setRejecting(v=>!v)}>Отклонить</button>
         </div>
         {rejecting&&<div className="nested-form"><label>Причина отклонения
           <textarea rows={3} maxLength={1000} value={reason} disabled={busy||attempted} onChange={e=>setReason(e.target.value)}/></label>
           <button type="button" className="primary" disabled={busy||attempted||!reason.trim()}
             onClick={()=>decide('REJECT')}>Подтвердить отклонение</button></div>}
       </>}
       {selected.decisionState==='REJECTED'&&<div className="nested-form" data-testid="management-result-rejection-reason">
         <h3>Причина отклонения</h3>
         <p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{managementResultRejectionReason(selected)??'Причина не получена из исходного журнала.'}</p>
         <p className="muted">Это запись вашего решения. В подписанный файл для исполнителя текст причины не включается.</p>
         {followup&&onResultFollowup?<div className="v8-evidence-next"><div>
           <strong>Доработка результата</strong>
           <p>Подготовьте новое поручение тому же исполнителю. Прежний результат и решение сохраняются. Причину можно включить в текст по вашему выбору.</p>
           <button className="primary" type="button" disabled={busy} onClick={()=>onResultFollowup(followup)}>Подготовить поручение на доработку</button>
         </div></div>:<p className="muted">Для нового поручения требуется действующее право назначения.</p>}
       </div>}
       {['ACCEPTED','REJECTED'].includes(selected.decisionState)&&view.decisionExportAvailable===true&&
       <div className="nested-form" data-testid="management-result-decision-export">
         <h3>Сообщить исполнителю</h3>
         <p>Передайте подписанное решение именно по этой редакции результата. Это не изменяет рабочие документы и не применяет результат.</p>
         {selected.decisionState==='REJECTED'&&<p className="muted">Файл подтверждает отклонение. Для пояснения необходимых доработок отдельно сообщите исполнителю причину.</p>}
         <button type="button" className="primary" disabled={busy||!selected.acceptanceId}
           onClick={exportDecision}>{decisionProgress?.[1]?.tone==='known'?'Сохранить решение повторно':'Сохранить решение .iwxa'}</button>
       </div>}
       {selected.decisionState==='ACCEPTED'&&<div className="nested-form" data-testid="management-result-application">
         <h3>Применение результата</h3>
         <p>Приёмка и применение выполняются отдельно. Сохраняется служебная запись в исходной рабочей системе, а не изменение плана или рабочих документов.</p>
         {application?.status==='KERNEL_CONFIRMED'?<p className="status neutral">Запись применения подтверждена в этом сеансе</p>:<>
           {h.groupStates?.apply!=='SIGNED_ACTIVE'?<p className="muted">Нет действующего права применения.</p>:<>
             {!view.applicationAvailable&&<div className="actions">
               <p className="muted">Подключите рабочую систему для применения. Отдельное право просмотра рабочих документов не требуется.</p>
               <button type="button" className="secondary" disabled={busy||!view.applicationConnectAvailable}
                 onClick={onConnectApplication}>Подключить рабочую систему</button>
             </div>}
             <div className="actions">
               <button type="button" className="secondary" disabled={busy} onClick={prepareApply}>Проверить возможность применения</button>
               <button type="button" className="primary" disabled={busy||!view.applicationAvailable||applyAttempted||application?.status!=='SOURCE_READY'}
                 onClick={executeApply}>Применить</button>
               <button type="button" className="secondary" disabled={busy||!view.applicationAvailable}
                 onClick={recoverApply}>Проверить сохранённую запись</button>
             </div>
           </>}
         </>}
         {h.groupStates?.provision==='SIGNED_ACTIVE'&&<ManagementReceiptWorkspace view={view} invoke={invoke}
           run={run} busy={busy} onConnect={onConnectProvision} uncertain={receiptUncertain} onUncertain={onReceiptUncertain}/>}
         {application?.status==='KERNEL_CONFIRMED'&&<details><summary>Подтверждение исходной записи</summary>
           <p style={{overflowWrap:'anywhere'}}>Объект: {application.objectId}<br/>Событие: {application.eventId}</p>
         </details>}
       </div>}
       {chainAvailable&&<div className="nested-form" data-testid="management-result-correction-chain">
         <div className="section-head"><h3>История доработок</h3>
           <button type="button" className="secondary" disabled={busy} onClick={readChain}>{shownChain?'Обновить историю':'Прочитать историю'}</button></div>
         <p className="muted">Предыдущие поручения и решения в цепочке выбранного результата. Соседние ветви и последующие поручения не проверяются.</p>
         {shownChain&&<>
           {shownChain.status==='ROOT_REACHED'&&<p role="status">Достигнуто начало распознанной цепочки.</p>}
           {shownChain.status==='SOURCE_HOLD'&&<p role="status">Не вся цепочка подтверждена. Показаны только проверенные решения.</p>}
           {shownChain.status==='LIMIT_REACHED'&&<p role="status">Показаны восемь последних решений. Откройте самое раннее из них, чтобы продолжить чтение истории.</p>}
           <ol style={{margin:0,paddingLeft:'1.4rem'}}>
             {shownChain.rows.map(step=><li key={step.packageSha256}><div className="simple-row">
               <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}>
                 <strong>{step.taskTitle||step.taskId}</strong>
                 <small>{step.decisionState==='ACCEPTED'?'Принят руководителем':'Отклонён руководителем'}</small>
                 {step.reason!==null&&<p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>Причина: {step.reason}</p>}
               </div>
               {step.packageSha256===selected.packageSha256?<small>Открыт</small>:
                 <button type="button" className="secondary" disabled={busy} onClick={()=>read(step.packageSha256)}>Открыть результат</button>}
             </div></li>)}
           </ol>
           <small>Приёмка результата не подтверждает передачу решения, исполнение других поручений или применение результата.</small>
         </>}
       </div>}
       <details><summary>Исходные сведения</summary>
         <p style={{overflowWrap:'anywhere'}}>Поручение: {selected.taskId}<br/>Редакция: {selected.taskRevisionId}<br/>
           Редакция результата: {selected.resultRevisionId}<br/>Пакет: {selected.packageSha256}</p>
         <p>Состояние сверки: {selected.classification}</p>
         {selected.acceptanceId&&<p style={{overflowWrap:'anywhere'}}>Решение: {selected.acceptanceId}</p>}
       </details>
       <p className="muted">{selected.decisionState==='PENDING'?'Решение руководителя ещё не принято.':'Решение зафиксировано в журнале этого корпоративного подключения.'} Получение решения другими участниками и изменение рабочих данных не подтверждаются автоматически.</p>
     </section>:<section className="card padded">
       <div className="section-head"><h2>Полученные результаты</h2>
         <button className="secondary" type="button" disabled={busy} onClick={()=>refresh()}>Обновить</button></div>
       {!inbox&&<p className="muted">{busy?'Чтение исходного журнала…':'Прочитайте исходный журнал.'}</p>}
       {inbox?.total===0&&<p className="muted">В этом подключении ещё нет полученных результатов.</p>}
       {inbox?.rows.map((r:any)=><div className="simple-row" key={r.packageSha256}>
         <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}>
           <strong>{managementResultInboxLabel(r)}</strong>
           <small>{r.executorId||r.packageSha256} · {labels[r.decisionState]}</small></div>
         <button type="button" className="secondary" disabled={busy||r.decisionState==='HOLD'}
           onClick={()=>read(r.packageSha256)}>Открыть</button>
       </div>)}
       {inbox?.total>16&&<div className="actions">
         <button className="quiet" disabled={busy||inbox.offset===0}
           onClick={()=>refresh(Math.max(0,inbox.offset-16))}>Назад</button>
         <small>{inbox.offset+1}–{Math.min(inbox.offset+16,inbox.total)} из {inbox.total}</small>
         <button className="quiet" disabled={busy||inbox.offset+16>=inbox.total}
           onClick={()=>refresh(inbox.offset+16)}>Далее</button>
       </div>}
     </section>}
     <p className="muted">Получить и принять можно только подписанный Result, связанный с исходным поручением этого руководителя. Файл остаётся корпоративным пакетом IWXA.</p>
   </>}
 </section>;
}
