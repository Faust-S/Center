import {prepareManagementAnalysisFollowup,recheckManagementAnalysisFollowup,managementAnalysisReference,managementFollowupTaskText} from './management-analysis-followup.mjs';
import {prepareManagementResultFollowup,recheckManagementResultFollowup,managementResultFollowupReference,managementResultFollowupTaskText,parseManagementResultFollowupReference,readManagementResultFollowupHistory} from './management-result-followup.mjs';
type ResultFollowup=NonNullable<ReturnType<typeof prepareManagementResultFollowup>>;
type AnalysisSource=ReturnType<typeof prepareManagementAnalysisFollowup>;
import {useEffect,useRef,useState} from 'react';
import {projectManagementTaskTargets,managementRequestedRecipient,isManagementTaskCapacityHold,readManagementTaskTargetSelection,readManagementTaskTargetPage,type TaskTarget} from './management-task-targets.mjs';
import {departmentRecipientLabel} from './management-department-context.mjs';
import ManagementDocumentPanel from './ManagementDocumentPanel';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;
 recoveryTaskId:string;onDraftChange:(dirty:boolean)=>void;initialRecipient?:TaskTarget|null;initialNewTask?:boolean;initialTaskRead?:string;initialAnalysis?:AnalysisSource|null;initialResultFollowup?:ResultFollowup|null;onRememberTaskId:(id:string)=>void;onClearInitialAnalysis?:()=>void;onOpenOriginalResult?:(hash:string)=>void};
export default function ManagementTaskPanel({view,invoke,run,busy,recoveryTaskId,onDraftChange,initialRecipient=null,initialNewTask=false,initialTaskRead='',initialAnalysis=null,initialResultFollowup=null,onRememberTaskId,onClearInitialAnalysis=()=>{},onOpenOriginalResult}:Props){
 const [analysis,setAnalysis]=useState<AnalysisSource|null>(initialAnalysis);
 const [followup,setFollowup]=useState<ResultFollowup|null>(initialResultFollowup);
 const [targets,setTargets]=useState<any>(null),[recipient,setRecipient]=useState('');
 const [recipientSearch,setRecipientSearch]=useState('');
 const [requestedRecipient,setRequestedRecipient]=useState<TaskTarget|null>(initialRecipient);
 const startedTargets=useRef('');
 const [task,setTask]=useState(''),[taskId,setTaskId]=useState(()=>initialAnalysis||initialResultFollowup?'task:'+crypto.randomUUID():initialTaskRead||recoveryTaskId||(initialNewTask?'task:'+crypto.randomUUID():''));
 const [receipt,setReceipt]=useState<any>(null),[notice,setNotice]=useState('');
 const [history,setHistory]=useState<Awaited<ReturnType<typeof readManagementResultFollowupHistory>>>(null);
 const [attempted,setAttempted]=useState(!initialAnalysis&&!initialResultFollowup&&!!(initialTaskRead||recoveryTaskId));
 const [mode,setMode]=useState<'LIST'|'NEW'|'READ'>(initialAnalysis||initialResultFollowup?'NEW':initialTaskRead||recoveryTaskId?'READ':initialNewTask?'NEW':view.taskInventoryAvailable?'LIST':'READ');
 const [inventory,setInventory]=useState<any>(null);
 const active=useRef(true),started=useRef(false);
 const h=view.holder;
 const [capacityBlocked,setCapacityBlocked]=useState(false);
 const [targetQuery,setTargetQuery]=useState<{offset:number;expectedRosterDigest:string}|null>(null);
 const currentTargets=projectManagementTaskTargets(view,targets,targets?.requestedRecipientId?followup?.row.executorId??null:null,targetQuery);
 const catalogFull=capacityBlocked||currentTargets?.issueCapacityAvailable===false;
 const personLabel=(personId:string)=>departmentRecipientLabel(currentTargets?.departments,personId);
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 useEffect(()=>{onDraftChange(mode==='NEW'&&!!task.trim()&&!receipt);return()=>onDraftChange(false);},[mode,task,receipt,onDraftChange]);
 useEffect(()=>{setHistory(null);},[receipt?.packageSha256]);
 const binding={organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
   contextId:h.contextId,contextEpoch:h.contextEpoch};
 const command=async(operation:string,input:Record<string,unknown>)=>{
   const result=await invoke('center_management_holder_task',{binding,operation,input});
   if(result?.status==='CANCELLED')return result;
   if(!Object.entries(binding).every(([k,v])=>result?.[k]===v)||result.taskDelivered!==false)
     throw Error('CEN_MANAGEMENT_TASK_SCOPE_REQUIRED');
   return result;
 };
 const loadInventory=async(offset=0,expectedCatalogDigest:string|null=null)=>{
   const result=await command('d3ManagementTaskInventory',{offset,expectedCatalogDigest});
   if(!active.current)return;
   if(result.schema!=='IWXA_T3_MANAGEMENT_TASK_INVENTORY/1'||result.originalReadback!==true||
      result.executionStateVerified!==false||result.offset!==offset)
     throw Error('CEN_MANAGEMENT_TASK_INVENTORY_REQUIRED');
   if(result.status==='SOURCE_CHANGED'){
     setNotice('Состав поручений изменился. Список перечитан с первой страницы.');
     if(offset!==0||expectedCatalogDigest!==null){await loadInventory();return;}
     setInventory(null);return;
   }
   if(result.status!=='CURRENT_LOCAL_READBACK')throw Error('CEN_MANAGEMENT_TASK_INVENTORY_REQUIRED');
   setInventory(result);
 };
 const refreshInventory=(offset=0,digest:string|null=null)=>void run(async()=>{
   setNotice('');await loadInventory(offset,digest);
 });
 useEffect(()=>{
   if(mode==='LIST'&&!initialTaskRead&&view.taskInventoryAvailable===true&&!busy&&!started.current){started.current=true;refreshInventory();}
 },[mode,initialTaskRead,view.taskInventoryAvailable,busy]);
 const loadTargets=(reset=false)=>void run(async()=>{
   if(reset){setRequestedRecipient(null);setRecipientSearch('');}
   setTargetQuery(null);setTargets(null);setRecipient('');setNotice('');
   const executor=followup?.row.executorId;
   const selection=await readManagementTaskTargetSelection({view,executor,
     read:input=>command('d3ManagementTaskTargets',input),isCurrent:()=>active.current});
   if(!selection)return;
   const requested=executor??(reset?null:requestedRecipient);
   const {source,page}=selection;
   setTargets(source);
   if(page.issueCapacityAvailable!==null)setCapacityBlocked(!page.issueCapacityAvailable);
   const chosen=managementRequestedRecipient(page,requested);
   setRecipient(chosen);
   if(requested&&!chosen)setNotice(page.truncated?
     'Исполнитель не найден в прочитанной части списка. Его полномочия пока не проверены.':
     followup?'В исходном списке не подтверждено право передачи этому исполнителю. Доработку пока нельзя подписать.':
       'Подключение или право передачи выбранному исполнителю не подтверждено. Выберите получателя из нового списка.');
 });
 useEffect(()=>{
   if(mode==='NEW'&&taskId&&!attempted&&!busy&&view.taskAvailable===true&&startedTargets.current!==taskId){startedTargets.current=taskId;loadTargets();}
 },[mode,taskId,attempted,busy,view.taskAvailable]);
 const loadTargetPage=(offset:number)=>{
   if(offset===0){loadTargets(true);return;}
   void run(async()=>{
     if(!currentTargets?.rosterDigest||followup||attempted)return;
     const expectedRosterDigest=currentTargets.rosterDigest;
     setTargets(null);setTargetQuery(null);setRecipient('');setRequestedRecipient(null);
     setRecipientSearch('');setNotice('');
     const result=await readManagementTaskTargetPage({view,offset,rosterDigest:expectedRosterDigest,
       read:input=>command('d3ManagementTaskTargets',input),isCurrent:()=>active.current});
     if(!result)return;
     setTargets(result.source);
     if(result.page.issueCapacityAvailable!==null)setCapacityBlocked(!result.page.issueCapacityAvailable);
     setTargetQuery(result.changed?null:{offset,expectedRosterDigest});
     if(result.changed)setNotice('Список получателей изменился. Открыта первая страница. Выберите исполнителя заново.');
   });
 };
 const newTask=()=>{
   if(mode==='NEW'&&task.trim()&&!receipt&&!window.confirm('Начать другое поручение без сохранения введённого текста?'))return;
   setRequestedRecipient(null);setTargets(null);setTargetQuery(null);setRecipientSearch('');
   // Explicitly start a different task. Never generate a replacement
   // automatically following an unconfirmed original write.
   const id='task:'+crypto.randomUUID();setTaskId(id);setTask('');setAnalysis(null);setFollowup(null);setRecipient('');onClearInitialAnalysis();
   setAttempted(false);setReceipt(null);setMode('NEW');setNotice('');
 };
 const issue=()=>void run(async()=>{
   const page=currentTargets;
   const selected=page?.rows.find(r=>r.recipientId===recipient);
   if(!selected||!task.trim()||!taskId||attempted||catalogFull||!!recoveryTaskId||managementRequestedRecipient(page,followup?.row.executorId??requestedRecipient)!==recipient)return;
   setNotice('');
   if(followup&&recipient!==followup.row.executorId)return;
   const signedTask=followup?managementResultFollowupTaskText(task,followup,recipient,taskId):analysis?managementFollowupTaskText(task,analysis):task;
   if(followup&&!await recheckManagementResultFollowup({view,source:followup,invoke,isCurrent:()=>active.current})){
     if(active.current)setNotice('Исходное отклонение больше не подтверждено. Поручение не подписано. Вернитесь к результату и перечитайте решение.');
     return;
   }
   if(analysis&&!await recheckManagementAnalysisFollowup({view,source:analysis,invoke,isCurrent:()=>active.current})){
     if(active.current)setNotice('Исходный документ больше не подтверждён в текущем каталоге. Поручение не подписано. Вернитесь к рабочему столу и перечитайте источник.');
     return;
   }
   if(!active.current)return;
   setAttempted(true);setReceipt(null);
   onRememberTaskId(taskId);
   const result=await command('d3ManagementTaskIssue',{taskId,task:signedTask,recipientId:recipient,
     grantId:selected.grantId,expectedRegistryDigest:targets.registryDigest,confirmed:true});
   if(!active.current)return;
   if(result.status==='CANCELLED'){onRememberTaskId('');setAttempted(false);setNotice('Подписание отменено.');return;}
   if(isManagementTaskCapacityHold(result,taskId)){
     onRememberTaskId('');setAttempted(false);setCapacityBlocked(true);return;
   }
   if(result.found!==true||result.taskId!==taskId||result.recipientId!==recipient||
      result.grantId!==selected.grantId||result.originalReadback!==true)throw Error('CEN_MANAGEMENT_TASK_READBACK_REQUIRED');
   onRememberTaskId('');setReceipt(result);setNotice('Поручение подписано и сохранено в исходном каталоге. Передача получателю ещё не подтверждена.');
   if(view.taskInventoryAvailable)await loadInventory();
 });
 const read=(selectedId=taskId)=>void run(async()=>{
   if(mode==='NEW'&&task.trim()&&!receipt&&
      !window.confirm('Открыть сохранённое поручение без сохранения введённого текста?'))return;
   setTaskId(selectedId);setMode('READ');setAnalysis(null);setFollowup(null);setReceipt(null);setNotice('');
   const result=await command('d3ManagementTaskReadback',{taskId:selectedId});
   if(!active.current)return;
   if(result.taskId!==selectedId)throw Error('CEN_MANAGEMENT_TASK_READBACK_REQUIRED');
   if(result.found===true){if(selectedId===recoveryTaskId)onRememberTaskId('');setReceipt(result);setAttempted(true);setNotice('Исходное подписанное поручение найдено.');}
   else{
     if(selectedId===recoveryTaskId&&result.status==='NOT_IN_ORIGINAL_TASK_INVENTORY')onRememberTaskId('');
     setAttempted(true);setNotice(result.status==='ORIGINAL_SIGNED_CARRIER_WITHOUT_INVENTORY_HOLD'?
     'Найден исходный файл без записи каталога. Не создавайте замену до восстановления.':
     'Поручение с этим идентификатором в исходном каталоге не найдено. Повторная выдача автоматически не выполняется.');}
 });
 useEffect(()=>{
   if(initialTaskRead&&/^task:[A-Za-z0-9-]{1,100}$/.test(initialTaskRead)&&view.taskAvailable===true&&!busy&&!started.current){
     started.current=true;read(initialTaskRead);
   }
 },[initialTaskRead,view.taskAvailable,busy]);
 const readHistory=()=>void run(async()=>{
   if(!receipt)return;
   setHistory(null);
   const result=await readManagementResultFollowupHistory({view,task:receipt,invoke,isCurrent:()=>active.current});
   if(active.current)setHistory(result);
 });
 const exportTask=()=>void run(async()=>{
   if(!receipt||!currentTargets)return;
   setNotice('');
   const result=await command('d3ManagementTaskExport',{taskId:receipt.taskId,recipientId:receipt.recipientId,
     packageSha256:receipt.packageSha256,expectedRegistryDigest:currentTargets.registryDigest,confirmed:true});
   if(!active.current)return;
   if(result.status==='CANCELLED'){setNotice('Сохранение файла отменено.');return;}
   if(result.packageSha256!==receipt.packageSha256||result.recipientId!==receipt.recipientId||
     result.status!=='SIGNED_TASK_EXPORTED_NOT_DELIVERED')throw Error('CEN_MANAGEMENT_TASK_EXPORT_REQUIRED');
   setNotice('Файл .iwxa сохранён. Передайте его получателю. Фактическое получение не подтверждено.');
 });
 return <section className="v8-dashboard" data-testid="management-task-panel">
   <div className="v8-dashboard-heading"><div><div className="v8-eyebrow">РАСПРЕДЕЛЕНИЕ РАБОТЫ</div><h1>Поручения</h1>
     <p>{h.organizationName} · {h.personName}</p></div>
     <div className="v8-dashboard-actions"><button type="button" className="secondary" disabled={busy||!view.taskAvailable}
       onClick={()=>loadTargets()}>Прочитать получателей</button></div></div>
   {!view.taskAvailable?<div className="card padded">Не подтверждено действующее право назначения поручений.</div>:<>
     <section className="card padded">
       <div className="actions"><button className="primary" disabled={busy} onClick={newTask}>Новое поручение</button>
         {view.taskInventoryAvailable&&<button className="secondary" disabled={busy} onClick={()=>{if(mode==='NEW'&&task.trim()&&!receipt&&!window.confirm('Открыть список без сохранения введённого текста?'))return;setMode('LIST');setAnalysis(null);setFollowup(null);setReceipt(null);setNotice('');started.current=true;refreshInventory();}}>Выданные поручения</button>}
         <button className="secondary" disabled={busy} onClick={()=>{if(mode==='NEW'&&task.trim()&&!receipt&&!window.confirm('Открыть поиск без сохранения введённого текста?'))return;setMode('READ');setAnalysis(null);setFollowup(null);onClearInitialAnalysis();setReceipt(null);setNotice('');}}>Поиск по идентификатору</button></div>
       {mode==='LIST'&&<div data-testid="management-outgoing-task-inventory">
         <div className="section-head"><h2>Выданные поручения {inventory?('· '+inventory.total):''}</h2>
           <button className="secondary" disabled={busy} onClick={()=>refreshInventory()}>Обновить</button></div>
         {!inventory&&<p className="muted">Чтение исходного каталога поручений.</p>}
         {inventory?.total===0&&<p className="muted">Вы пока не выдавали поручений в этой рабочей области.</p>}
         {inventory?.rows.map((r:any)=><div className="simple-row" key={r.taskId}>
           <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{r.title||'Поручение требует уточнения'}</strong>
             <small>{r.recipientId||r.taskId} · {r.status==='HOLD'?'Не подтверждено':'Подписано, передача не подтверждена'}</small></div>
           <button type="button" className="secondary" disabled={busy||r.status==='HOLD'} onClick={()=>read(r.taskId)}>Открыть</button>
         </div>)}
         {inventory?.total>16&&<div className="actions">
           <button className="quiet" disabled={busy||inventory.offset===0} onClick={()=>refreshInventory(Math.max(0,inventory.offset-16),inventory.catalogDigest)}>Назад</button>
           <small>{inventory.offset+1}–{Math.min(inventory.offset+16,inventory.total)} из {inventory.total}</small>
           <button className="quiet" disabled={busy||inventory.nextOffset===null} onClick={()=>refreshInventory(inventory.nextOffset,inventory.catalogDigest)}>Далее</button>
         </div>}
       </div>}
       {mode==='NEW'&&taskId&&<>
         {analysis&&<div className="nested-form" data-testid="management-followup-source">
           <h3>Основание нового поручения</h3>
           <p style={{overflowWrap:'anywhere'}}>{analysis.row.title}{analysis.row.titleTruncated?'…':''}</p>
           <small style={{overflowWrap:'anywhere',display:'block'}}>Автор: {analysis.row.personId}</small>
           <p className="muted">В подписанное поручение войдёт точная ссылка на документ, но не его содержание. Сформулируйте результат и необходимые сведения для исполнителя; сам документ доступен только в пределах его прав.</p>
           <details><summary>Ссылка, которая будет передана</summary><p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{managementAnalysisReference(analysis).trim()}</p></details>
           {recoveryTaskId&&recoveryTaskId!==taskId&&<button className="secondary" type="button" disabled={busy||attempted}
             onClick={()=>read(recoveryTaskId)}>Прочитать предыдущее поручение</button>}
         </div>}
         {followup&&<div className="nested-form" data-testid="management-result-followup-source">
           <h3>Доработка отклонённого результата</h3>
           <p style={{overflowWrap:'anywhere'}}>{followup.row.taskTitle||followup.row.taskId}</p>
           <p>Исполнитель: {followup.row.executorId}</p>
           {followup.row.reason!==null?<><p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>Причина отклонения: {followup.row.reason}</p>
             <button type="button" className="secondary" disabled={busy||attempted||!!task.trim()} onClick={()=>setTask(followup.row.reason??'')}>Использовать причину в тексте поручения</button></>:<p className="muted">Причина не получена из исходного журнала. Сформулируйте необходимые изменения.</p>}
           <p className="muted">Это отдельное новое поручение тому же исполнителю. Исходный Result и локальная причина не копируются автоматически. В текст войдёт ссылка на точное отклонённое поручение и решение.</p>
           <details><summary>Ссылка, которая будет передана</summary><p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{managementResultFollowupReference(followup).trim()}</p></details>
           {recoveryTaskId&&recoveryTaskId!==taskId&&<button className="secondary" type="button" disabled={busy||attempted}
             onClick={()=>read(recoveryTaskId)}>Прочитать предыдущее поручение</button>}
         </div>}
         {currentTargets&&!followup&&<label>{currentTargets.rosterDigest&&currentTargets.truncated?'Поиск на странице':'Поиск по получателям'}<input type="search" value={recipientSearch} disabled={busy||attempted} onChange={e=>setRecipientSearch(e.target.value)} /></label>}
          <div className="form-grid"><label>Исполнитель <select value={recipient} disabled={busy||attempted||!currentTargets||!!followup}
           onChange={e=>{const row=currentTargets?.rows.find(r=>r.recipientId===e.target.value);setRecipient(row?.recipientId??'');setRequestedRecipient(row??null);}}>
           <option value="">Выберите получателя</option>{currentTargets?.rows.filter(r=>r.recipientId===recipient||[r.recipientId,personLabel(r.recipientId)].some(value=>value.toLowerCase().includes(recipientSearch.trim().toLowerCase()))).map(r=><option value={r.recipientId} key={r.recipientId}>{personLabel(r.recipientId)}</option>)}
         </select></label></div>
         {!currentTargets&&<p className="muted">Сначала прочитайте список разрешённых получателей.</p>}
         {currentTargets?.truncated&&!followup&&(currentTargets.rosterDigest?
           <div className="actions" aria-label="Страницы списка получателей">
             <button type="button" className="secondary" disabled={busy||attempted||currentTargets.offset===0}
               onClick={()=>loadTargetPage(Math.max(0,currentTargets.offset-256))}>Предыдущие получатели</button>
             <span role="status">{currentTargets.offset+1}–{currentTargets.offset+currentTargets.rows.length} из {currentTargets.total}</span>
             <button type="button" className="secondary" disabled={busy||attempted||currentTargets.nextOffset===null}
               onClick={()=>{if(currentTargets.nextOffset!==null)loadTargetPage(currentTargets.nextOffset);}}>Следующие получатели</button>
           </div>:
           <p role="status">Показано {currentTargets.rows.length} из {currentTargets.total} получателей. Для следующих страниц обновите T3.</p>)}
         {currentTargets&&currentTargets.rows.length===0&&<p className="muted">Нет подтверждённых прав передачи. Обратитесь к администратору организации за отдельным правом.</p>}
         <label>Необходимый результат
           <textarea value={task} maxLength={10000-(followup?managementResultFollowupReference(followup).length:analysis?managementAnalysisReference(analysis).length:0)} rows={6} disabled={busy||attempted}
             placeholder="Опишите работу и критерии результата" onChange={e=>setTask(e.target.value)}/></label>
         <p className="muted" style={{overflowWrap:'anywhere'}}>Идентификатор: {taskId}</p>
         {catalogFull&&<p role="status">В профиле достигнут лимит сохранённых поручений. Новое поручение не подписано. Текст остался в редакторе, его можно скопировать. За помощью обратитесь к администратору организации.</p>}
         <button className="primary" type="button" disabled={busy||attempted||catalogFull||!!recoveryTaskId||!recipient||!task.trim()||!currentTargets||managementRequestedRecipient(currentTargets,followup?.row.executorId??requestedRecipient)!==recipient}
           onClick={issue}>Подписать поручение</button>
       </>}
       {mode==='READ'&&<div className="form-grid"><label>Идентификатор поручения
         <input value={taskId} disabled={busy} onChange={e=>{setTaskId(e.target.value);setReceipt(null);}} placeholder="task:..."/></label>
         <button type="button" className="secondary" disabled={busy||!/^task:[A-Za-z0-9-]{1,100}$/.test(taskId)} onClick={()=>read()}>Прочитать исходное поручение</button></div>}
       {attempted&&!receipt&&mode==='NEW'&&<button className="secondary" disabled={busy} onClick={()=>{setMode('READ');}}>Прочитать состояние вместо повторной выдачи</button>}
       {receipt&&<div className="nested-form"><h3>Подписанное поручение</h3>
         <div className="v8-evidence-next"><div><strong>Передача исполнителю</strong>
           <p>Сохраните подписанный .iwxa и передайте его указанному получателю. Получение и исполнение не подтверждены.</p></div></div>
         <p>Получатель: {personLabel(receipt.recipientId)}</p>
         {(receipt.taskText||(mode==='NEW'&&task))&&<p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{receipt.taskText||(followup?managementResultFollowupTaskText(task,followup,receipt.recipientId,receipt.taskId):analysis?managementFollowupTaskText(task,analysis):task)}</p>}
         <small style={{overflowWrap:'anywhere',display:'block'}}>{receipt.taskId}</small>
         <small style={{overflowWrap:'anywhere',display:'block'}}>Редакция: {receipt.taskRevisionId}</small>
         {view.resultAvailable===true&&h.groupStates?.review==='SIGNED_ACTIVE'&&(followup||parseManagementResultFollowupReference(receipt.taskText))&&<div className="nested-form" data-testid="management-result-followup-history">
           <h3>Основание доработки</h3>
           <button type="button" className="secondary" disabled={busy} onClick={readHistory}>Проверить исходное решение</button>
           {history?.status==='VERIFIED_REFERENCE'&&history.followupPackageSha256===receipt.packageSha256&&<div>
             <strong>{history.source.taskTitle||history.source.taskId}</strong>
             <p>Связь с отклонённым результатом подтверждена чтением подписанного поручения и исходного решения. Это не подтверждение исполнения нового поручения.</p>
             {onOpenOriginalResult&&<button type="button" className="secondary" disabled={busy} onClick={()=>onOpenOriginalResult(history.source.packageSha256)}>Открыть отклонённый результат</button>}
           </div>}
           {history?.status==='SOURCE_HOLD'&&<p role="status">Связь с исходным решением не подтверждена.</p>}
           {history?.status==='NO_REFERENCE'&&<p role="status">В исходном подписанном поручении нет подтверждаемой ссылки на отклонение.</p>}
         </div>}
         <button className="primary" disabled={busy||!currentTargets} onClick={exportTask}>Сохранить .iwxa</button>
         {!currentTargets&&<p className="muted">Перечитайте получателей перед передачей файла.</p>}
         {view.documentAvailable===true&&receipt.found===true&&<ManagementDocumentPanel
           key={receipt.taskId+'|'+receipt.taskRevisionId+'|'+receipt.packageSha256}
           receipt={receipt} binding={binding} invoke={invoke} run={run} busy={busy}/>}
       </div>}
       {notice&&<p role="status">{notice}</p>}
     </section>
     <p className="muted">Поручение подписывается вашим ключом. Передача файла, получение и исполнение являются разными действиями. Приёмка результата доступна в разделе «Результаты» при наличии отдельного права.</p>
   </>}
 </section>;
}
