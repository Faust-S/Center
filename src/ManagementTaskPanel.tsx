import {prepareManagementAnalysisFollowup,recheckManagementAnalysisFollowup,managementAnalysisReference,managementFollowupTaskText} from './management-analysis-followup.mjs';
type AnalysisSource=ReturnType<typeof prepareManagementAnalysisFollowup>;
import {useEffect,useRef,useState} from 'react';
import ManagementDocumentPanel from './ManagementDocumentPanel';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;
 recoveryTaskId:string;initialNewTask?:boolean;initialAnalysis?:AnalysisSource|null;onRememberTaskId:(id:string)=>void;onClearInitialAnalysis?:()=>void};
export default function ManagementTaskPanel({view,invoke,run,busy,recoveryTaskId,initialNewTask=false,initialAnalysis=null,onRememberTaskId,onClearInitialAnalysis=()=>{}}:Props){
 const [analysis,setAnalysis]=useState<AnalysisSource|null>(initialAnalysis);
 const [targets,setTargets]=useState<any>(null),[recipient,setRecipient]=useState('');
 const [task,setTask]=useState(''),[taskId,setTaskId]=useState(()=>initialAnalysis?'task:'+crypto.randomUUID():recoveryTaskId||(initialNewTask?'task:'+crypto.randomUUID():''));
 const [receipt,setReceipt]=useState<any>(null),[notice,setNotice]=useState('');
 const [attempted,setAttempted]=useState(!initialAnalysis&&!!recoveryTaskId);
 const [mode,setMode]=useState<'LIST'|'NEW'|'READ'>(initialAnalysis?'NEW':recoveryTaskId?'READ':initialNewTask?'NEW':view.taskInventoryAvailable?'LIST':'READ');
 const [inventory,setInventory]=useState<any>(null);
 const active=useRef(true),started=useRef(false);
 const h=view.holder;
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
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
   if(view.taskInventoryAvailable===true&&!busy&&!started.current){started.current=true;refreshInventory();}
 },[view.taskInventoryAvailable,busy]);
 const loadTargets=()=>void run(async()=>{
   setTargets(null);setRecipient('');setNotice('');
   const result=await command('d3ManagementTaskTargets',{});
   if(!active.current)return;
   if(result?.schema!=='IWXA_T3_MANAGEMENT_TASK_TARGETS/1'||result.originalReadback!==true)
     throw Error('CEN_MANAGEMENT_TARGETS_REQUIRED');
   setTargets(result);
 });
 const newTask=()=>{
   // Explicitly start a different task. Never generate a replacement
   // automatically following an unconfirmed original write.
   const id='task:'+crypto.randomUUID();setTaskId(id);setTask('');setAnalysis(null);onClearInitialAnalysis();
   setAttempted(false);setReceipt(null);setMode('NEW');setNotice('');
 };
 const issue=()=>void run(async()=>{
   const selected=targets?.rows.find((r:any)=>r.recipientId===recipient);
   if(!selected||!task.trim()||!taskId||attempted)return;
   setNotice('');
   const signedTask=analysis?managementFollowupTaskText(task,analysis):task;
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
   if(result.status==='CANCELLED'){setAttempted(false);setNotice('Подписание отменено.');return;}
   if(result.found!==true||result.taskId!==taskId||result.recipientId!==recipient||
      result.grantId!==selected.grantId||result.originalReadback!==true)throw Error('CEN_MANAGEMENT_TASK_READBACK_REQUIRED');
   setReceipt(result);setNotice('Поручение подписано и сохранено в исходном каталоге. Передача получателю ещё не подтверждена.');
   if(view.taskInventoryAvailable)await loadInventory();
 });
 const read=(selectedId=taskId)=>void run(async()=>{
   setTaskId(selectedId);setMode('READ');setAnalysis(null);setReceipt(null);setNotice('');onRememberTaskId(selectedId);
   const result=await command('d3ManagementTaskReadback',{taskId:selectedId});
   if(!active.current)return;
   if(result.taskId!==selectedId)throw Error('CEN_MANAGEMENT_TASK_READBACK_REQUIRED');
   if(result.found===true){setReceipt(result);setAttempted(true);setNotice('Исходное подписанное поручение найдено.');}
   else{setAttempted(true);setNotice(result.status==='ORIGINAL_SIGNED_CARRIER_WITHOUT_INVENTORY_HOLD'?
     'Найден исходный файл без записи каталога. Не создавайте замену до восстановления.':
     'Поручение с этим идентификатором в исходном каталоге не найдено. Повторная выдача автоматически не выполняется.');}
 });
 const exportTask=()=>void run(async()=>{
   if(!receipt||!targets)return;
   setNotice('');
   const result=await command('d3ManagementTaskExport',{taskId:receipt.taskId,recipientId:receipt.recipientId,
     packageSha256:receipt.packageSha256,expectedRegistryDigest:targets.registryDigest,confirmed:true});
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
       onClick={loadTargets}>Прочитать получателей</button></div></div>
   {!view.taskAvailable?<div className="card padded">Не подтверждено действующее право назначения поручений.</div>:<>
     <section className="card padded">
       <div className="actions"><button className="primary" disabled={busy} onClick={newTask}>Новое поручение</button>
         {view.taskInventoryAvailable&&<button className="secondary" disabled={busy} onClick={()=>{setMode('LIST');setAnalysis(null);setReceipt(null);setNotice('');onRememberTaskId('');refreshInventory();}}>Выданные поручения</button>}
         <button className="secondary" disabled={busy} onClick={()=>{setMode('READ');setAnalysis(null);onClearInitialAnalysis();setReceipt(null);setNotice('');}}>Поиск по идентификатору</button></div>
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
         <div className="form-grid"><label>Исполнитель <select value={recipient} disabled={busy||attempted||!targets}
           onChange={e=>setRecipient(e.target.value)}>
           <option value="">Выберите получателя</option>{targets?.rows.map((r:any)=><option value={r.recipientId} key={r.recipientId}>{r.recipientId}</option>)}
         </select></label></div>
         {!targets&&<p className="muted">Сначала прочитайте список разрешённых получателей.</p>}
         {targets&&targets.rows.length===0&&<p className="muted">Нет подтверждённых прав передачи. Обратитесь к администратору организации за отдельным правом.</p>}
         {targets?.truncated===true&&<p className="muted">Показаны первые 256 разрешённых получателей.</p>}
         <label>Необходимый результат
           <textarea value={task} maxLength={10000-(analysis?managementAnalysisReference(analysis).length:0)} rows={6} disabled={busy||attempted}
             placeholder="Опишите работу и критерии результата" onChange={e=>setTask(e.target.value)}/></label>
         <p className="muted" style={{overflowWrap:'anywhere'}}>Идентификатор: {taskId}</p>
         <button className="primary" type="button" disabled={busy||attempted||!recipient||!task.trim()||!targets}
           onClick={issue}>Подписать поручение</button>
       </>}
       {mode==='READ'&&<div className="form-grid"><label>Идентификатор поручения
         <input value={taskId} disabled={busy} onChange={e=>{setTaskId(e.target.value);setReceipt(null);}} placeholder="task:..."/></label>
         <button type="button" className="secondary" disabled={busy||!/^task:[A-Za-z0-9-]{1,100}$/.test(taskId)} onClick={()=>read()}>Прочитать исходное поручение</button></div>}
       {attempted&&!receipt&&mode==='NEW'&&<button className="secondary" disabled={busy} onClick={()=>{setMode('READ');}}>Прочитать состояние вместо повторной выдачи</button>}
       {receipt&&<div className="nested-form"><h3>Подписанное поручение</h3>
         <div className="v8-evidence-next"><div><strong>Передача исполнителю</strong>
           <p>Сохраните подписанный .iwxa и передайте его указанному получателю. Получение и исполнение не подтверждены.</p></div></div>
         <p>Получатель: {receipt.recipientId}</p>
         {(receipt.taskText||(mode==='NEW'&&task))&&<p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{receipt.taskText||(analysis?managementFollowupTaskText(task,analysis):task)}</p>}
         <small style={{overflowWrap:'anywhere',display:'block'}}>{receipt.taskId}</small>
         <small style={{overflowWrap:'anywhere',display:'block'}}>Редакция: {receipt.taskRevisionId}</small>
         <button className="primary" disabled={busy||!targets} onClick={exportTask}>Сохранить .iwxa</button>
         {!targets&&<p className="muted">Перечитайте получателей перед передачей файла.</p>}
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
