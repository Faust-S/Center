import {useEffect,useRef,useState} from 'react';
import ManagementPeoplePanel from './ManagementPeoplePanel';
import {projectManagementPeople} from './management-people.mjs';
import {managementTargetBinding,readManagementTaskTargets,type TaskTarget} from './management-task-targets.mjs';
import {prepareManagementAnalysisFollowup} from './management-analysis-followup.mjs';
import {managementEvidenceBreakdown,readManagementOverview} from './management-overview.mjs';
import {managementCorrectionQueueAvailable,readManagementCorrectionQueue,observedManagementResults,type ActionQueue,type CorrectionQueue} from './management-action-queue.mjs';
import {prepareWorkspaceResultReview,readWorkspaceResultReview} from './workspace-result-review.mjs';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;
 onOpenWorkspace:()=>void;onConnectTaskScope:()=>void;onRefreshAccess:()=>void;onOpenTasks:()=>void;onOpenTask:(taskId:string)=>void;
 onOpenResults:()=>void;onOpenResult:(packageSha256:string)=>void;onOpenRecipient?:(target:TaskTarget)=>void;
 onOpenAnalysisFollowup:(source:ReturnType<typeof prepareManagementAnalysisFollowup>)=>void};
type Filter='ALL'|'REVISION_REVIEW'|'TASK_MISSING'|'RESULT_PRESENT'|'TASK_PRESENT';
type Query={filter:Filter;executorId:string|null;offset:number;executorOffset:number;
 taskId:string|null;recordOffset:number;analysisOffset:number|null;expectedSourceDigest:string|null;
 readScope:'ASSIGNED_TASKS'|null};
const fresh:Query={filter:'ALL',executorId:null,offset:0,executorOffset:0,
 taskId:null,recordOffset:0,analysisOffset:null,expectedSourceDigest:null,readScope:null};
const initialQuery=(view:any):Query=>({...fresh,readScope:view.taskScopedQueueSupported===true&&
 (view.holder?.groupStates?.observe==='SIGNED_ACTIVE'||view.holder?.groupStates?.observeAssigned==='SIGNED_ACTIVE')&&
 view.holder?.groupStates?.issue==='SIGNED_ACTIVE'?'ASSIGNED_TASKS':null});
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
type Evidence=NonNullable<ReturnType<typeof managementEvidenceBreakdown>>;
function EvidenceBar({value,label,filter,onFilter,disabled=false}:{value:Evidence;label:string;
 filter?:Filter;onFilter?:(filter:Filter)=>void;disabled?:boolean}){
 return <div className="v8-evidence" aria-label={label}>
   {value.total>0&&<div className="v8-evidence-bar" aria-hidden="true">
     {value.segments.filter(s=>s.count>0).map(s=><span key={s.key}
       className={'v8-evidence-'+s.tone} style={{flexGrow:s.count}}/>)}
   </div>}
   <ul className="v8-evidence-legend">
     {value.segments.map(s=><li key={s.key}>
       {onFilter&&Object.hasOwn(labels,s.key)?<button type="button" disabled={disabled}
         className="v8-evidence-filter" aria-pressed={filter===s.key}
         onClick={()=>onFilter(s.key as Filter)}>
         <i className={'v8-evidence-dot v8-evidence-'+s.tone} aria-hidden="true"/>
         <span>{s.label}</span><strong>{s.count}</strong>
       </button>:<div className="v8-evidence-label">
         <i className={'v8-evidence-dot v8-evidence-'+s.tone} aria-hidden="true"/>
         <span>{s.label}</span><strong>{s.count}</strong>
       </div>}
     </li>)}
   </ul>
 </div>;
}
export default function ManagementWorkQueue({view,invoke,run,busy,onOpenWorkspace,onConnectTaskScope,onRefreshAccess,
 onOpenTasks,onOpenTask,onOpenResults,onOpenResult,onOpenAnalysisFollowup,onOpenRecipient}:Props){
 const [data,setData]=useState<any>(null);
 const [query,setQuery]=useState<Query>(()=>initialQuery(view));
 const [reading,setReading]=useState(false);
 const [overview,setOverview]=useState<any>(null);
 const [targets,setTargets]=useState<any>(null);
 const [corrections,setCorrections]=useState<CorrectionQueue|null>(null);
 const [correctionNotice,setCorrectionNotice]=useState('');
 const currentView=useRef(view);currentView.current=view;
 const [resultNotice,setResultNotice]=useState('');
 const active=useRef(true),started=useRef({overview:false,queue:false,targets:false});
 const targetsAvailable=managementTargetBinding(view)!==null;
 const overviewAvailable=(view.taskAvailable===true&&view.taskInventoryAvailable===true)||view.resultAvailable===true;
 const h=view.holder;
 const scoped=query.readScope==='ASSIGNED_TASKS';
 const queueSupported=scoped?view.taskScopedQueueSupported===true:view.queueSupported===true;
 const queueAvailable=scoped?view.taskScopedQueueAvailable===true:view.queueAvailable===true;
 const resetQuery=():Query=>({...fresh,readScope:query.readScope});
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 useEffect(()=>{
   if(!queueAvailable){started.current.queue=false;setData(null);}
 },[queueAvailable]);
 const load=(next:Query,refreshOverview=false,readQueue=true,refreshTargets=false)=>{
   if(busy||reading)return;
   void run(async()=>{
     if(!active.current)return;
     setReading(true);
     if(readQueue){setData(null);setQuery(next);setResultNotice('');}
     try{
       if(refreshTargets){
         setTargets(null);
         const source=await readManagementTaskTargets({view,invoke,isCurrent:()=>active.current});
         if(!active.current)return;
         setTargets(source);
       }
       if(refreshOverview){
         setOverview(null);setCorrections(null);setCorrectionNotice('');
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
       const sourceRead=result.status==='CURRENT_LOCAL_READBACK'||result.status==='SOURCE_CHANGED';
       if(sourceRead&&(next.readScope==='ASSIGNED_TASKS'?!/^[a-f0-9]{64}$/.test(result.taskScopeDigest??''):
          Object.hasOwn(result,'taskScopeDigest')))throw Error('CEN_MANAGEMENT_QUEUE_TASK_SCOPE_REQUIRED');
       if(result.status==='CURRENT_LOCAL_READBACK'&&(result.originalKernelReadback!==true||
          (next.readScope==='ASSIGNED_TASKS'&&(result.managementAnalyses?.total!==0||result.managementAnalyses?.rows?.length!==0))||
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
   const readQueue=queueAvailable&&!started.current.queue;
   const readTargets=targetsAvailable&&!started.current.targets;
   if(readOverview||readQueue||readTargets){
     if(readOverview)started.current.overview=true;
     if(readQueue)started.current.queue=true;
     if(readTargets)started.current.targets=true;
     load(resetQuery(),readOverview,readQueue,readTargets);
   }
 },[overviewAvailable,queueAvailable,targetsAvailable,busy,reading]);
 const ready=queueAvailable&&data?.status==='CURRENT_LOCAL_READBACK'&&
   (scoped?typeof data.taskScopeDigest==='string':!Object.hasOwn(data,'taskScopeDigest'));
 const tasks=view.taskAvailable===true&&view.taskInventoryAvailable===true?overview?.tasks:null;
 const results=view.resultAvailable===true?overview?.results:null;
 const actions:ActionQueue|null=overview?.actions??null;
 const pendingActions=results?.state==='READ'?(actions?.results.filter(r=>r.decisionState==='PENDING')??[]):[];
 const rejectedActions=results?.state==='READ'?(actions?.results.filter(r=>r.decisionState==='REJECTED')??[]):[];
 const taskActions=tasks?.state==='READ'?(actions?.tasks??[]):[];
 const canReadCorrections=tasks?.state==='READ'&&results?.state==='READ'&&managementCorrectionQueueAvailable(view,actions);
 const decisionLabel={PENDING:'На приёмку',ACCEPTED:'Принят',REJECTED:'Отклонён'};
 const scanCorrections=()=>void run(async()=>{
   if(!canReadCorrections||!actions||!active.current)return;
   setCorrections(null);setCorrectionNotice('');setReading(true);
   const current=()=>active.current&&managementCorrectionQueueAvailable(currentView.current,actions);
   try{
     const latest=await readManagementOverview({view,invoke,isCurrent:current});
     if(!current()||!latest)return;
     setOverview(latest);
     if(latest.tasks.state!=='READ'||latest.results.state!=='READ'){
       setCorrectionNotice('Исходные каталоги не подтверждены. Обновите сведения.');return;
     }
     const verified=await readManagementCorrectionQueue({view,queue:latest.actions,invoke,isCurrent:current});
     if(current())setCorrections(verified);
   }finally{if(active.current)setReading(false);}
 });
 const pageLabel=(p:any)=>p.complete?'Все записи':'Проверены первые '+p.examined+' из '+p.total;
 const next=(patch:Partial<Query>)=>load({...query,expectedSourceDigest:data?.sourceDigest??null,...patch});
 const chooseFilter=(filter:Filter)=>next({filter,offset:0,taskId:null,recordOffset:0});
 const chooseExecutor=(executorId:string|null)=>next({executorId,offset:0,taskId:null,recordOffset:0});
 const disabled=busy||reading||!queueSupported||!queueAvailable;
 const taskEvidence=managementEvidenceBreakdown('tasks',tasks);
 const resultEvidence=managementEvidenceBreakdown('results',results);
 const workEvidence=ready?managementEvidenceBreakdown('workspace',data):null;
 const people=projectManagementPeople({view,overview,workspace:ready?data:null,corrections,targets});
 return <section className="v8-dashboard" data-testid="management-work-queue">
   <div className="v8-dashboard-heading"><div>
     <div className="v8-eyebrow">УПРАВЛЕНИЕ ДЕЯТЕЛЬНОСТЬЮ</div><h1>Рабочий стол</h1>
     <p>{h.organizationName} · {h.personName}</p>
   </div><div className="v8-dashboard-actions">
     {(overviewAvailable||targetsAvailable||queueAvailable)&&<button className="primary" type="button" disabled={busy||reading}
       onClick={()=>load(resetQuery(),overviewAvailable,queueAvailable,targetsAvailable)}>Обновить сведения</button>}
     {!queueAvailable&&scoped&&view.taskScopedConnectAvailable===true&&<button className="secondary" type="button" disabled={busy||reading}
       onClick={onConnectTaskScope}>Подключить порученную работу</button>}
     {!queueAvailable&&!view.taskScopedConnectAvailable&&view.workspaceAvailable===true&&<button className="secondary" type="button" disabled={busy||reading}
       onClick={onOpenWorkspace}>Подключить рабочую область</button>}
   </div></div>
   <div className="v8-dashboard-subline">
     <span>Рабочая область: {h.workspaceId}</span>
     <span>{ready?'Исходные записи прочитаны':reading?'Чтение данных':'Источник не подтверждён'}</span>
   </div>
   {view.taskScopedQueueSupported===true&&<div className="nested-form" data-testid="management-workspace-read-scope">
     <label>Какие записи показать <select value={scoped?'assigned':'workspace'} disabled={busy||reading||(!queueAvailable&&!view.queueAvailable&&!view.taskScopedQueueAvailable)}
       onChange={event=>load({...fresh,readScope:event.target.value==='assigned'?'ASSIGNED_TASKS':null})}>
       <option value="assigned" disabled={view.taskScopedQueueAvailable!==true}>Порученная мной работа</option>
       <option value="workspace" disabled={view.queueAvailable!==true}>Вся доступная рабочая область</option>
     </select></label>
     <p className="muted">{scoped?'Читаются записи точных подписанных поручений с действующими адресными правами.':'Показываются исходные записи в пределах действующего права просмотра рабочей области.'}</p>
   </div>}
   {overviewAvailable&&<section className="card padded" data-testid="management-original-overview">
     <div className="section-head"><h2>Поручения и решения</h2></div>
     {results?.state==='READ'&&results.firstPending&&<div className="v8-evidence-next">
       <div><strong>Следующее действие: проверить результат</strong>
         <p>{results.counts.PENDING} {results.complete?'в этом журнале':'на прочитанной странице'} ожидают решения.</p></div>
       <button type="button" className="primary" disabled={busy||reading}
         onClick={()=>onOpenResult(results.firstPending)}>Открыть результат на проверку</button>
     </div>}
     <div className="v8-evidence-catalogues">
       {view.taskAvailable===true&&view.taskInventoryAvailable===true&&<div className="v8-evidence-catalogue">
         <div className="section-head"><h3>Мои поручения</h3><strong className="v8-evidence-total">{taskEvidence?.total??'·'}</strong></div>
         <p className="muted">{taskEvidence?pageLabel(tasks):tasks?.state==='SOURCE_CHANGED'?'Каталог изменился. Обновите сведения.':'Каталог ещё не прочитан.'}</p>
         {taskEvidence&&<EvidenceBar value={taskEvidence} label="Состояния подписанных поручений"/>}
         <button type="button" className="secondary" disabled={busy||reading} onClick={onOpenTasks}>Поручения</button>
       </div>}
       {view.resultAvailable===true&&<div className="v8-evidence-catalogue">
         <div className="section-head"><h3>Полученные пакеты результатов</h3><strong className="v8-evidence-total">{resultEvidence?.total??'·'}</strong></div>
         <p className="muted">{resultEvidence?pageLabel(results):'Журнал ещё не прочитан.'}</p>
         {resultEvidence&&<EvidenceBar value={resultEvidence} label="Решения по полученным пакетам"/>}
         <button type="button" className="secondary" disabled={busy||reading} onClick={onOpenResults}>Результаты</button>
       </div>}
     </div>
     <div className="nested-form" data-testid="management-action-queue">
       <h3>Текущие действия</h3>
       {results?.state==='READ'&&<>
         <details open><summary>Результаты на приёмку · {pendingActions.length}</summary>
           {pendingActions.length===0&&<p className="muted">В прочитанной части журнала нет пакетов, ожидающих решения.</p>}
           {pendingActions.map(r=><div className="simple-row" key={r.packageSha256}>
             <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{r.title||r.taskId}</strong><small>{r.executorId}</small></div>
             <button className="secondary" type="button" disabled={busy||reading} onClick={()=>onOpenResult(r.packageSha256)}>Проверить</button>
           </div>)}
         </details>
         <details><summary>Отклонённые результаты · {rejectedActions.length}</summary>
           {rejectedActions.length===0&&<p className="muted">Нет подтверждённых отклонений на прочитанной странице.</p>}
           {rejectedActions.map(r=><div className="simple-row" key={r.packageSha256}>
             <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{r.title||r.taskId}</strong><small>{r.executorId}</small></div>
             <button className="secondary" type="button" disabled={busy||reading} onClick={()=>onOpenResult(r.packageSha256)}>Открыть решение</button>
           </div>)}
         </details>
       </>}
       {tasks?.state==='READ'&&actions&&<details><summary>Подписанные поручения · {taskActions.length}</summary>
         {taskActions.map(t=><div className="simple-row" key={t.taskId}>
           <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{t.title||t.taskId}</strong><small>{t.recipientId}</small>
             {results?.state==='READ'&&<small>{observedManagementResults(actions,t).length?'Есть сопоставленные пакеты в прочитанном журнале':'Нет сопоставленного пакета на прочитанной странице'}</small>}</div>
           <button className="secondary" type="button" disabled={busy||reading} onClick={()=>onOpenTask(t.taskId)}>Открыть поручение</button>
         </div>)}
       </details>}
       {canReadCorrections&&<div className="nested-form" data-testid="management-correction-queue">
         <div className="section-head"><h3>Поручения на доработку</h3>
           <button className="secondary" type="button" disabled={busy||reading} onClick={scanCorrections}>{corrections?'Обновить доработки':'Проверить доработки'}</button></div>
         <p className="muted">Проверяются подписанные поручения первой страницы и точные решения об отклонении. Не более 16 поручений за проверку.</p>
         {corrections&&<>
           <p role="status">Проверено поручений: {corrections.checked}. Подтверждённых ссылок на отклонение: {corrections.rows.length}. Требуют уточнения: {corrections.hold}. Без подтверждённой ссылки: {corrections.withoutVerifiedReference}.</p>
           {corrections.rows.map(row=><div className="nested-form" key={row.task.taskId}>
             <strong style={{overflowWrap:'anywhere'}}>{row.task.title||row.task.taskId}</strong>
             <small style={{overflowWrap:'anywhere'}}>{row.task.recipientId}</small>
             <div className="actions">
               <button className="secondary" type="button" disabled={busy||reading} onClick={()=>onOpenTask(row.task.taskId)}>Открыть поручение</button>
               <button className="secondary" type="button" disabled={busy||reading} onClick={()=>onOpenResult(row.originalResultHash)}>Основание отклонения</button>
             </div>
             {row.observedResults.length===0?<p className="muted">В прочитанном журнале нет сопоставленного пакета этой доработки. Исполнение не подтверждено.</p>:<>
               <small>Сопоставленные пакеты в прочитанном журнале</small>
               {row.observedResults.map(r=><div className="simple-row" key={r.packageSha256}>
                 <div><strong>{decisionLabel[r.decisionState]}</strong><small style={{overflowWrap:'anywhere'}}>{r.title||r.taskId}</small></div>
                 <button className="secondary" type="button" disabled={busy||reading} onClick={()=>onOpenResult(r.packageSha256)}>Открыть результат</button>
               </div>)}
             </>}
           </div>)}
         </>}
       </div>}
       {correctionNotice&&<p role="status">{correctionNotice}</p>}
       <p className="muted">Действия относятся к прочитанным страницам, а не ко всем работам организации. Сопоставление пакетов по поручению и исполнителю не заменяет проверку точной редакции при открытии.</p>
     </div>
     <p className="muted">Это разные исходные каталоги. Подписание поручения не подтверждает доставку, а приёмка результата не означает его применение.</p>
   </section>}
   {people&&<ManagementPeoplePanel data={people} busy={busy||reading} workspaceDisabled={disabled}
     onOpenTask={onOpenTask} onOpenResult={onOpenResult} onOpenRecipient={onOpenRecipient}
     onOpenWorkspacePerson={chooseExecutor} onWorkspacePage={offset=>next({executorOffset:offset})}/>}
   {!queueSupported&&<section className="card padded"><p>Установленный оригинальный T3 пока не предоставляет рабочую очередь. Доступ к прежней Workspace сохранён.</p></section>}
   {queueSupported&&!queueAvailable&&!ready&&!reading&&<section className="card padded">
     <h2>Подключите данные организации</h2>
     <p>{scoped&&h.groupStates?.issue!=='SIGNED_ACTIVE'?'Для адресного просмотра необходимо действующее право назначения поручений. Обновите доступ или выберите другой разрешённый просмотр.':'Откройте рабочую область, затем вернитесь на рабочий стол. Будут прочитаны только доступные исходные записи.'}</p>
     <div className="actions">
       {scoped&&view.taskScopedConnectAvailable===true&&<button type="button" className="primary" disabled={busy} onClick={onConnectTaskScope}>Подключить порученную работу</button>}
       {view.workspaceAvailable===true&&<button type="button" className="primary" disabled={busy} onClick={onOpenWorkspace}>Открыть рабочую область</button>}
       <button type="button" className="secondary" disabled={busy} onClick={onRefreshAccess}>Проверить подключение</button>
     </div>
   </section>}
   {reading&&<p className="notice" role="status">Читаем исходные поручения, результаты и их события. Повторный запрос не нужен.</p>}
   {queueAvailable&&data&&!ready&&<section className="card padded" role="status">
     <h2>Требуется обновление</h2><p>{issues[data.status]}</p>
     <button type="button" className="secondary" disabled={disabled} onClick={()=>load(resetQuery())}>Прочитать заново</button>
   </section>}
   {ready&&<>
     {workEvidence&&<section className="card padded" data-testid="management-work-evidence">
       <div className="section-head"><h2>{scoped?'Записи по моим поручениям':'Работы в прочитанной Workspace'}</h2>
         <strong className="v8-evidence-total">{workEvidence.total}</strong></div>
       <p className="muted">Исполнителей: {data.counts.executors}. Выберите состояние, чтобы открыть соответствующие работы.</p>
       <EvidenceBar value={workEvidence} label="Состояния исходных рабочих записей"
         filter={query.filter} onFilter={chooseFilter} disabled={disabled}/>
       {query.filter!=='ALL'&&<button type="button" className="quiet" disabled={disabled} onClick={()=>chooseFilter('ALL')}>Все состояния</button>}
       <p className="muted">Это наличие подтверждённых записей, а не текущая стадия исполнения.</p>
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
       {data.rows.length===0&&<p className="muted">{scoped?'В Workspace пока нет записей по подтверждённым поручениям с этим фильтром.':'В прочитанной рабочей области нет записей по этому фильтру.'}</p>}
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
         {!scoped&&<button className="secondary" disabled={busy||!view.workspaceAvailable} onClick={onOpenWorkspace}>Полные записи в Workspace</button>}
       </div>}
     </section>
     {!scoped&&data.managementAnalyses&&<section className="card padded" data-testid="management-own-analysis">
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
     <p className="muted">Отображается только содержимое этой локальной корпоративной Workspace. Запись результата не означает приёмку руководителем, завершение Task или применение результата. Личные данные и фактическая загрузка Agent не читаются.</p>
   </>}
 </section>;
}
