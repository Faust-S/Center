import React,{useEffect,useRef,useState} from 'react';
import {prepareManagementAnalysisFollowup} from './management-analysis-followup.mjs';
import {readManagementOverview} from './management-overview.mjs';
import {prepareWorkspaceResultReview,readWorkspaceResultReview} from './workspace-result-review.mjs';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;
 onOpenWorkspace:()=>void;onRefreshAccess:()=>void;onOpenTasks:()=>void;
 onOpenResults:()=>void;onOpenResult:(packageSha256:string)=>void;
 onOpenAnalysisFollowup:(source:ReturnType<typeof prepareManagementAnalysisFollowup>)=>void};
type Filter='ALL'|'REVISION_REVIEW'|'TASK_MISSING'|'RESULT_PRESENT'|'TASK_PRESENT';
type Query={filter:Filter;executorId:string|null;offset:number;executorOffset:number;
 taskId:string|null;recordOffset:number;analysisOffset:number|null;expectedSourceDigest:string|null};
const fresh:Query={filter:'ALL',executorId:null,offset:0,executorOffset:0,
 taskId:null,recordOffset:0,analysisOffset:null,expectedSourceDigest:null};
const labels:Record<Filter,string>={ALL:'Все работы',REVISION_REVIEW:'Уточнить редакции',
 TASK_MISSING:'Нет исходного поручения',RESULT_PRESENT:'Результат в Workspace',TASK_PRESENT:'Поручение без записи результата'};
const issues:Record<string,string>={
 ACCESS_REQUIRED:'Для чтения рабочего стола требуется действующее право просмотра.',
 WORKSPACE_NOT_CONNECTED:'Подключите исходную рабочую область, затем вернитесь к рабочему столу.',
 WORKSPACE_NOT_PRESENT:'Исходная рабочая область ещё не доступна на этом компьютере. Получите её через существующий обмен IWXA.',
 SOURCE_READ_HOLD:'Исходные Object/Event не подтверждены. Обновите чтение; отсутствие данных не означает отсутствие работы.',
 SOURCE_CHANGED:'Рабочая область изменилась. Обновите очередь перед продолжением.'
};
const kindLabels:Record<string,string>={TASK:'Поручение',RESULT:'Результат',DRAFT:'Черновик',DOCUMENT:'Документ',HISTORY:'История'};
const cleanQuery=(q:Query)=>Object.fromEntries(Object.entries(q).filter(([,v])=>v!==null));
export default function ManagementWorkQueue({view,invoke,run,busy,onOpenWorkspace,onRefreshAccess,
 onOpenTasks,onOpenResults,onOpenResult,onOpenAnalysisFollowup}:Props){
 const [data,setData]=useState<any>(null);
 const [query,setQuery]=useState<Query>(fresh);
 const [reading,setReading]=useState(false);
 const [overview,setOverview]=useState<any>(null);
 const [resultNotice,setResultNotice]=useState('');
 const active=useRef(true),started=useRef({overview:false,queue:false});
 const overviewAvailable=(view.taskAvailable===true&&view.taskInventoryAvailable===true)||view.resultAvailable===true;
 const h=view.holder;
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 const load=(next:Query,refreshOverview=false,readQueue=true)=>{
   if(busy||reading)return;
   void run(async()=>{
     if(!active.current)return;
     setReading(true);
     if(readQueue){setData(null);setQuery(next);setResultNotice('');}
     try{
       if(refreshOverview){
         setOverview(null);
         const observed=await readManagementOverview({view,invoke,isCurrent:()=>active.current});
         if(!active.current||observed===null)return;
         setOverview(observed);
       }
       if(!readQueue||!active.current)return;
       const result=await invoke('center_management_holder_queue',{
         binding:{organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
           contextId:h.contextId,contextEpoch:h.contextEpoch},query:cleanQuery(next)});
       if(!active.current)return;
       if(result?.schema!=='IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1'||
          result.organizationId!==h.organizationId||result.workspaceId!==h.workspaceId||
          result.actorId!==h.personId||result.contextId!==h.contextId||result.contextEpoch!==h.contextEpoch||
          result.signedReceiptVerified!==false||result.completeOrganizationInventory!==false||
          result.executionStateVerified!==false||
          !(result.status==='CURRENT_LOCAL_READBACK'||Object.hasOwn(issues,result.status)))
         throw Error('CEN_MANAGEMENT_QUEUE_SCOPE_REQUIRED');
       if(result.status==='CURRENT_LOCAL_READBACK'&&(result.originalKernelReadback!==true||
          (next.analysisOffset!==null&&result.managementAnalyses?.offset!==next.analysisOffset)))
         throw Error('CEN_MANAGEMENT_QUEUE_ORIGINAL_READBACK_REQUIRED');
       setData(result);
     }finally{if(active.current)setReading(false);}
   });
 };

 const openWorkspaceResult=(record:any)=>void run(async()=>{
   if(!active.current||busy||reading)return;
   setResultNotice('');
   const args=prepareWorkspaceResultReview(view,data,record);
   const result=await invoke('center_management_holder_result',args);
   if(!active.current)return;
   const hash=readWorkspaceResultReview(result,args);
   if(hash===null){setResultNotice('Исходный подписанный Result не подтверждён. Запись Workspace доступна для чтения; решение пока невозможно.');return;}
   onOpenResult(hash);
 });

 // The two signed catalogues do not need the child Workspace. Use the same
 // serialized native run as the queue; no polling or repeat of a failed read.
 useEffect(()=>{
   if(busy||reading)return;
   const readOverview=overviewAvailable&&!started.current.overview;
   const readQueue=view.queueAvailable===true&&!started.current.queue;
   if(readOverview||readQueue){
     if(readOverview)started.current.overview=true;
     if(readQueue)started.current.queue=true;
     load(fresh,readOverview,readQueue);
   }
 },[overviewAvailable,view.queueAvailable,busy,reading]);
 const ready=view.queueAvailable===true&&data?.status==='CURRENT_LOCAL_READBACK';
 const tasks=view.taskAvailable===true&&view.taskInventoryAvailable===true?overview?.tasks:null;
 const results=view.resultAvailable===true?overview?.results:null;
 const pageLabel=(p:any)=>p.complete?'Все записи':'Проверены первые '+p.examined+' из '+p.total;
 const next=(patch:Partial<Query>)=>load({...query,expectedSourceDigest:data?.sourceDigest??null,...patch});
 const chooseFilter=(filter:Filter)=>next({filter,offset:0,taskId:null,recordOffset:0});
 const chooseExecutor=(executorId:string|null)=>next({executorId,offset:0,taskId:null,recordOffset:0});
 const disabled=busy||reading||view.queueSupported!==true;
 return <section className="v8-dashboard" data-testid="management-work-queue">
   <div className="v8-dashboard-heading"><div>
     <div className="v8-eyebrow">УПРАВЛЕНИЕ ДЕЯТЕЛЬНОСТЬЮ</div><h1>Рабочий стол</h1>
     <p>{h.organizationName} · {h.personName}</p>
   </div><div className="v8-dashboard-actions">
     {(overviewAvailable||view.queueAvailable===true)&&<button className="primary" type="button" disabled={busy||reading}
       onClick={()=>load(fresh,overviewAvailable,view.queueAvailable===true)}>Обновить сведения</button>}
     {view.queueAvailable!==true&&view.workspaceAvailable===true&&<button className="secondary" type="button" disabled={busy||reading}
       onClick={onOpenWorkspace}>Подключить рабочую область</button>}
   </div></div>
   <div className="v8-dashboard-subline">
     <span>Рабочая область: {h.workspaceId}</span>
     <span>{ready?'Исходные записи прочитаны':reading?'Чтение данных':'Источник не подтверждён'}</span>
   </div>
   {overviewAvailable&&<section className="card padded" data-testid="management-original-overview">
     <div className="section-head"><h2>Поручения и решения</h2></div>
     {view.taskAvailable===true&&view.taskInventoryAvailable===true&&<div className="simple-row">
       <div><strong>Каталог моих поручений: {tasks?.state==='READ'?tasks.total:'—'}</strong>
         <small>{tasks?.state==='READ'?pageLabel(tasks)+': подписано '+tasks.verified+', уточнить '+tasks.hold:
           tasks?.state==='SOURCE_CHANGED'?'Каталог изменился. Обновите сведения.':'Каталог ещё не прочитан.'}</small></div>
       <button type="button" className="secondary" disabled={busy||reading} onClick={onOpenTasks}>Поручения</button>
     </div>}
     {view.resultAvailable===true&&<div className="simple-row">
       <div><strong>Полученные пакеты результатов: {results?.state==='READ'?results.total:'—'}</strong>
         <small>{results?.state==='READ'?pageLabel(results)+': ожидают решения '+results.counts.PENDING+
           ', принято '+results.counts.ACCEPTED+', отклонено '+results.counts.REJECTED+
           ', уточнить '+results.counts.HOLD:'Журнал ещё не прочитан.'}</small></div>
       <button type="button" className="secondary" disabled={busy||reading} onClick={onOpenResults}>Результаты</button>
     </div>}
     {results?.state==='READ'&&results.firstPending&&<div className="actions">
       <button type="button" className="primary" disabled={busy||reading}
         onClick={()=>onOpenResult(results.firstPending)}>Открыть результат на проверку</button>
     </div>}
     <p className="muted">Каталоги читаются отдельно от Workspace. Передача поручения, получение решения исполнителем и применение результата здесь не подтверждаются.</p>
   </section>}
   {view.queueSupported!==true&&<section className="card padded"><p>Установленный оригинальный T3 пока не предоставляет рабочую очередь. Доступ к прежней Workspace сохранён.</p></section>}
   {view.queueSupported===true&&!view.queueAvailable&&!ready&&!reading&&<section className="card padded">
     <h2>Подключите данные организации</h2>
     <p>Откройте доступную рабочую область и вернитесь к рабочему столу. Будут прочитаны только её исходные рабочие записи.</p>
     <button type="button" className="secondary" disabled={busy} onClick={onRefreshAccess}>Проверить подключение</button>
   </section>}
   {reading&&<p className="notice" role="status">Читаем исходные поручения, результаты и их события. Повторный запрос не нужен.</p>}
   {view.queueAvailable===true&&data&&!ready&&<section className="card padded" role="status">
     <h2>Требуется обновление</h2><p>{issues[data.status]}</p>
     <button type="button" className="secondary" disabled={disabled} onClick={()=>load(fresh)}>Прочитать заново</button>
   </section>}
   {ready&&<>
     <div className="v8-summary-grid">
       {[['Работы',data.counts.tasks,'В доступной Workspace'],['Результаты',data.counts.RESULT_PRESENT,'Работы с результатом'],
         ['Уточнить',data.counts.REVISION_REVIEW+data.counts.TASK_MISSING,'Недостающие сведения и редакции'],
         ['Исполнители',data.counts.executors,'По прочитанным записям']].map(([label,n,sub])=>
           <div className="v8-summary-stat" key={String(label)}><span>{label}</span><strong>{n}</strong><small>{sub}</small></div>)}
     </div>
     {data.managementAnalyses&&<section className="card padded" data-testid="management-own-analysis">
       <div className="section-head"><h2>Собственная работа руководителей</h2>
         <small className="muted">Документов: {data.managementAnalyses.total}</small></div>
       {data.managementAnalyses.rows.length===0&&<p className="muted">В прочитанной рабочей области пока нет самостоятельных управленческих документов.</p>}
       {data.managementAnalyses.rows.map((row:any)=><details className="inspector-card" key={row.objectId}>
         <summary style={{overflowWrap:'anywhere'}}>{row.title}{row.titleTruncated?'…':''}</summary>
         <small style={{overflowWrap:'anywhere',display:'block'}}>Автор: {row.personId} · источников: {row.sourceCount}</small>
         <small style={{overflowWrap:'anywhere',display:'block'}}>Object: {row.objectId}</small>
         <small style={{overflowWrap:'anywhere',display:'block'}}>Result: {row.resultId}</small>
         {view.taskAvailable===true&&h.groupStates?.observe==='SIGNED_ACTIVE'&&h.groupStates?.issue==='SIGNED_ACTIVE'&&
           <button type="button" className="secondary" disabled={busy||reading}
             onClick={()=>void run(async()=>{
               if(!active.current)return;
               onOpenAnalysisFollowup(prepareManagementAnalysisFollowup(view,data,row.objectId));
             })}>Подготовить поручение по документу</button>}
       </details>)}
       {data.managementAnalyses.total>12&&(typeof data.managementAnalyses.offset==='number'?
         <div className="actions" aria-label="Страницы управленческих документов">
           <button className="quiet" type="button" disabled={disabled||data.managementAnalyses.offset===0}
             onClick={()=>next({analysisOffset:Math.max(0,data.managementAnalyses.offset-12)})}>Предыдущие документы</button>
           <small>{data.managementAnalyses.offset+1}–{data.managementAnalyses.offset+data.managementAnalyses.rows.length} из {data.managementAnalyses.total}</small>
           <button className="quiet" type="button" disabled={disabled||data.managementAnalyses.offset+12>=data.managementAnalyses.total}
             onClick={()=>next({analysisOffset:data.managementAnalyses.offset+12})}>Следующие документы</button>
         </div>:<p className="muted">Показаны первые {data.managementAnalyses.rows.length} из {data.managementAnalyses.total} документов. Полный список доступен в рабочей области.</p>)}
       <button className="secondary" type="button" disabled={busy||!view.workspaceAvailable} onClick={onOpenWorkspace}>Полные документы в Workspace</button>
       <p className="muted">Это документы собственной работы, а не поручения сотрудникам или принятые за них решения.</p>
     </section>}
     <section className="card padded">
       <div className="section-head"><h2>Работы</h2>
         <small className="muted">Прочитано: {new Date(data.observedAt).toLocaleString('ru-RU')}</small></div>
       <div className="form-grid">
         <label>Состояние сведений <select value={query.filter} disabled={disabled}
           onChange={event=>chooseFilter(event.target.value as Filter)}>
           {Object.entries(labels).map(([key,label])=><option key={key} value={key}>{label}</option>)}
         </select></label>
         {query.executorId&&<div><small>Исполнитель: {query.executorId}</small>
           <button className="quiet" disabled={disabled} type="button" onClick={()=>chooseExecutor(null)}>Все исполнители</button></div>}
       </div>
       {data.rows.length===0&&<p className="muted">В прочитанной рабочей области нет записей по этому фильтру.</p>}
       {data.rows.map((row:any)=><div className="simple-row" key={row.taskId}>
         <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}>
           <strong>{row.title||row.taskId}</strong>
           <small>{row.executorId||'Исполнитель неоднозначен'} · {labels[row.status as Filter]} · записей: {row.recordCount}</small>
         </div>
         <button type="button" className="secondary" disabled={disabled}
           onClick={()=>next({taskId:row.taskId,recordOffset:0})}>Открыть</button>
       </div>)}
       {data.matchingTasks>data.pageSize&&<div className="actions">
         <button className="quiet" disabled={disabled||data.offset===0} onClick={()=>next({offset:Math.max(0,data.offset-data.pageSize),taskId:null,recordOffset:0})}>Назад</button>
         <small>{data.offset+1}–{Math.min(data.offset+data.pageSize,data.matchingTasks)} из {data.matchingTasks}</small>
         <button className="quiet" disabled={disabled||data.offset+data.pageSize>=data.matchingTasks}
           onClick={()=>next({offset:data.offset+data.pageSize,taskId:null,recordOffset:0})}>Далее</button>
       </div>}
       {data.selected&&<div className="nested-form" data-testid="management-work-detail">
         <div className="section-head"><h3>Записи выбранной работы</h3><button type="button" className="quiet" disabled={disabled}
           onClick={()=>next({taskId:null,recordOffset:0})}>Закрыть</button></div>
         <small style={{overflowWrap:'anywhere'}}>{data.selected.taskId}</small>
         {resultNotice&&<p role="status">{resultNotice}</p>}
         {data.selected.records.map((r:any)=><details key={r.objectId} className="inspector-card">
           <summary>{kindLabels[r.kind]||r.kind} · {r.artifactId}</summary>
           <p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{r.excerpt}{r.textTruncated?'…':''}</p>
           <small style={{overflowWrap:'anywhere',display:'block'}}>Исполнитель: {r.executorId}</small>
           <small style={{overflowWrap:'anywhere',display:'block'}}>Редакция: {r.taskRevisionId}</small>
           <small style={{overflowWrap:'anywhere',display:'block'}}>Object: {r.objectId}</small>
           <small style={{overflowWrap:'anywhere',display:'block'}}>Event: {r.eventId}</small>
           {r.kind==='RESULT'&&view.workspaceResultAvailable===true&&<div className="actions">
             <button className="secondary" type="button" disabled={disabled} onClick={()=>openWorkspaceResult(r)}>Открыть подписанный Result на проверку</button>
           </div>}
         </details>)}
         {data.selected.totalRecords>12&&<div className="actions">
           <button className="quiet" disabled={disabled||data.selected.recordOffset===0}
             onClick={()=>next({recordOffset:Math.max(0,data.selected.recordOffset-12)})}>Назад</button>
           <small>{data.selected.recordOffset+1}–{Math.min(data.selected.recordOffset+12,data.selected.totalRecords)} из {data.selected.totalRecords}</small>
           <button className="quiet" disabled={disabled||data.selected.recordOffset+12>=data.selected.totalRecords}
             onClick={()=>next({recordOffset:data.selected.recordOffset+12})}>Далее</button>
         </div>}
         <button className="secondary" disabled={busy||!view.workspaceAvailable} onClick={onOpenWorkspace}>Полные записи в Workspace</button>
       </div>}
     </section>
     <section className="card padded">
       <h2>Работы по исполнителям</h2>
       <p className="muted">Количество работ, связанных с сотрудником в прочитанных данных, не текущая загрузка Agent и не оценка производительности.</p>
       {data.counts.ambiguousExecutorTasks>0&&<p className="muted">Неоднозначный исполнитель: {data.counts.ambiguousExecutorTasks} работ.</p>}
       {data.executors.map((r:any)=><div className="simple-row" key={r.executorId}>
         <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{r.executorId}</strong>
           <small>Работ: {r.observedTasks}; с результатом: {r.resultPresent}; уточнить: {r.needsEvidenceReview}</small></div>
         <button className="secondary" type="button" disabled={disabled} onClick={()=>chooseExecutor(r.executorId)}>Работы</button>
       </div>)}
       {data.executorTotal>16&&<div className="actions">
         <button className="quiet" disabled={disabled||data.executorOffset===0}
           onClick={()=>next({executorOffset:Math.max(0,data.executorOffset-16)})}>Назад</button>
         <small>{data.executorOffset+1}–{Math.min(data.executorOffset+16,data.executorTotal)} из {data.executorTotal}</small>
         <button className="quiet" disabled={disabled||data.executorOffset+16>=data.executorTotal}
           onClick={()=>next({executorOffset:data.executorOffset+16})}>Далее</button>
       </div>}
     </section>
     <p className="muted">Отображается только содержимое этой локальной корпоративной Workspace. Запись результата не означает приёмку руководителем, завершение Task или применение результата. Личные данные и фактическая загрузка Agent не читаются.</p>
   </>}
 </section>;
}
