import React,{useEffect,useRef,useState} from 'react';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;
 recoveryTaskId:string;onRememberTaskId:(id:string)=>void};
export default function ManagementTaskPanel({view,invoke,run,busy,recoveryTaskId,onRememberTaskId}:Props){
 const [targets,setTargets]=useState<any>(null),[recipient,setRecipient]=useState('');
 const [task,setTask]=useState(''),[taskId,setTaskId]=useState(recoveryTaskId);
 const [receipt,setReceipt]=useState<any>(null),[notice,setNotice]=useState('');
 const [attempted,setAttempted]=useState(!!recoveryTaskId);
 const [mode,setMode]=useState<'NEW'|'READ'>(recoveryTaskId?'READ':'NEW');
 const active=useRef(true);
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
   const id='task:'+crypto.randomUUID();setTaskId(id);setTask('');
   setAttempted(false);setReceipt(null);setMode('NEW');setNotice('');
 };
 const issue=()=>void run(async()=>{
   const selected=targets?.rows.find((r:any)=>r.recipientId===recipient);
   if(!selected||!task.trim()||!taskId||attempted)return;
   setAttempted(true);setReceipt(null);setNotice('');
   onRememberTaskId(taskId);
   const result=await command('d3ManagementTaskIssue',{taskId,task,recipientId:recipient,
     grantId:selected.grantId,expectedRegistryDigest:targets.registryDigest,confirmed:true});
   if(!active.current)return;
   if(result.status==='CANCELLED'){setAttempted(false);setNotice('Подписание отменено.');return;}
   if(result.found!==true||result.taskId!==taskId||result.recipientId!==recipient||
      result.grantId!==selected.grantId||result.originalReadback!==true)throw Error('CEN_MANAGEMENT_TASK_READBACK_REQUIRED');
   setReceipt(result);setNotice('Поручение подписано и сохранено в исходном каталоге. Передача получателю ещё не подтверждена.');
 });
 const read=()=>void run(async()=>{
   setReceipt(null);setNotice('');onRememberTaskId(taskId);
   const result=await command('d3ManagementTaskReadback',{taskId});
   if(!active.current)return;
   if(result.taskId!==taskId)throw Error('CEN_MANAGEMENT_TASK_READBACK_REQUIRED');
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
         <button className="secondary" disabled={busy} onClick={()=>{setMode('READ');setReceipt(null);setNotice('');}}>Найти подписанное поручение</button></div>
       {mode==='NEW'&&taskId&&<>
         <div className="form-grid"><label>Исполнитель <select value={recipient} disabled={busy||attempted||!targets}
           onChange={e=>setRecipient(e.target.value)}>
           <option value="">Выберите получателя</option>{targets?.rows.map((r:any)=><option value={r.recipientId} key={r.recipientId}>{r.recipientId}</option>)}
         </select></label></div>
         {!targets&&<p className="muted">Сначала прочитайте список разрешённых получателей.</p>}
         {targets&&targets.rows.length===0&&<p className="muted">Нет подтверждённых прав передачи. Обратитесь к администратору организации за отдельным правом.</p>}
         {targets?.truncated===true&&<p className="muted">Показаны первые 256 разрешённых получателей.</p>}
         <label>Необходимый результат
           <textarea value={task} maxLength={10000} rows={6} disabled={busy||attempted}
             placeholder="Опишите работу и критерии результата" onChange={e=>setTask(e.target.value)}/></label>
         <p className="muted" style={{overflowWrap:'anywhere'}}>Идентификатор: {taskId}</p>
         <button className="primary" type="button" disabled={busy||attempted||!recipient||!task.trim()||!targets}
           onClick={issue}>Подписать поручение</button>
       </>}
       {mode==='READ'&&<div className="form-grid"><label>Идентификатор поручения
         <input value={taskId} disabled={busy} onChange={e=>{setTaskId(e.target.value);setReceipt(null);}} placeholder="task:..."/></label>
         <button type="button" className="secondary" disabled={busy||!/^task:[A-Za-z0-9-]{1,100}$/.test(taskId)} onClick={read}>Прочитать исходное поручение</button></div>}
       {attempted&&!receipt&&mode==='NEW'&&<button className="secondary" disabled={busy} onClick={()=>{setMode('READ');}}>Прочитать состояние вместо повторной выдачи</button>}
       {receipt&&<div className="nested-form"><h3>Подписанное поручение</h3>
         <p>Получатель: {receipt.recipientId}</p>
         <small style={{overflowWrap:'anywhere',display:'block'}}>{receipt.taskId}</small>
         <small style={{overflowWrap:'anywhere',display:'block'}}>Редакция: {receipt.taskRevisionId}</small>
         <button className="primary" disabled={busy||!targets} onClick={exportTask}>Сохранить .iwxa</button>
         {!targets&&<p className="muted">Перечитайте получателей перед передачей файла.</p>}
       </div>}
       {notice&&<p role="status">{notice}</p>}
     </section>
     <p className="muted">Поручение подписывается вашим ключом. Передача файла, получение и исполнение являются разными действиями. Приёмка результата доступна в разделе «Результаты» при наличии отдельного права.</p>
   </>}
 </section>;
}
