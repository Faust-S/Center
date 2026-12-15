import {prepareManagementAnalysisFollowup} from './management-analysis-followup.mjs';
import {prepareManagementResultFollowup} from './management-result-followup.mjs';
type ResultFollowup=NonNullable<ReturnType<typeof prepareManagementResultFollowup>>;
import ManagementResultPanel from './ManagementResultPanel';
import ManagementReceiptWorkspace from './ManagementReceiptWorkspace';
import ManagementTaskPanel from './ManagementTaskPanel';
import ManagementWorkQueue from './ManagementWorkQueue';
import {useCallback,useEffect,useRef,useState} from 'react';
import type {TaskTarget} from './management-task-targets.mjs';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={invoke:Invoke;brandMark:string;initial:any;onExit:()=>void;onDraftChange:(dirty:boolean)=>void};
const groups=[
 {id:'observeAssigned',title:'Просмотр порученной работы',available:true},
 {id:'observe',title:'Просмотр работы и деятельности',available:true},
 {id:'issue',title:'Назначение поручений',available:true},
 {id:'review',title:'Приёмка результатов',available:true},
 {id:'apply',title:'Применение результатов',available:true},
 {id:'provision',title:'Подготовка служебной области',available:true},
 {id:'receive',title:'Получение рабочих областей',available:true}
];
const states:Record<string,string>={SIGNED_ACTIVE:'Подписано',NOT_RECEIVED:'Не получено',HOLD:'Требует обновления'};
export default function ManagementHolderScreen({invoke,brandMark,initial,onExit,onDraftChange}:Props){
 const [view,setView]=useState<any>(initial?.status==='D3_HOLDER_READY'?initial:null);
 const [busy,setBusy]=useState(false),[error,setError]=useState(
   initial?.status==='HOLDER_RECONNECT_REQUIRED'?'Сеанс завершён. Откройте своё корпоративное подключение снова.':'');
 const [shown,setShown]=useState(initial?.workspaceVisible===true);
 const [section,setSection]=useState<'work'|'access'|'tasks'|'results'>('work');
 const [recoveryByScope,setRecoveryByScope]=useState<Record<string,string>>({});
 const [initialNewTask,setInitialNewTask]=useState(false);
 const [initialRecipient,setInitialRecipient]=useState<{scopeKey:string;target:TaskTarget}|null>(null);
 const [initialTaskRead,setInitialTaskRead]=useState<{scopeKey:string;taskId:string}|null>(null);
 const [initialAnalysis,setInitialAnalysis]=useState<{scopeKey:string;source:ReturnType<typeof prepareManagementAnalysisFollowup>}|null>(null);
 const [initialResultHash,setInitialResultHash]=useState('');
 const [initialResultReceive,setInitialResultReceive]=useState(false);
 const [initialFollowup,setInitialFollowup]=useState<{scopeKey:string;source:ResultFollowup}|null>(null);
 const [receiptUncertainByScope,setReceiptUncertainByScope]=useState<Record<string,boolean>>({});
 const confirmedApplications=useRef(new Map<string,any>());
 const draftDirty=useRef(false);
 const reportDraft=useCallback((dirty:boolean)=>{
   draftDirty.current=dirty;onDraftChange(dirty);
 },[onDraftChange]);
 useEffect(()=>()=>onDraftChange(false),[onDraftChange]);
 const canLeave=()=>!draftDirty.current||window.confirm('Несохранённый текст будет потерян. Продолжить?');
 const [connectionGeneration,setConnectionGeneration]=useState(0);
 const locked=useRef(false),live=useRef(true);
 useEffect(()=>{
   live.current=true;
   let dispose:(()=>void)|undefined;
   void import('@tauri-apps/api/event').then(({listen})=>listen('iwxa:d3-signed-workspace-closed',()=>{
     if(live.current)setShown(false);
   })).then(unlisten=>{if(live.current)dispose=unlisten;else unlisten();}).catch(()=>{});
   return()=>{live.current=false;dispose?.();};
 },[]);
 const run=async(action:()=>Promise<void>)=>{
   if(locked.current)return;
   locked.current=true;setBusy(true);setError('');
   try{await action();}catch(error){
     // Only the local file preflight error is recoverable here, and only
     // after the original native owner confirms the exact same holder.
     const code=error instanceof Error?error.message:String(error);
     if(['CEN_D3_IWXA_SOURCE_INVALID','CEN_D3_FILE_UNREADABLE','CEN_D3_CARRIER_INVALID'].includes(code)){
       try{
         const fresh=await invoke('center_management_holder_state');
         if(view?.holder&&['organizationId','workspaceId','personId','contextId','contextEpoch'].every(k=>fresh?.holder?.[k]===view.holder[k])){
           accept(fresh);
           setError('Не удалось открыть выбранный файл .iwxa. Проверьте, что файл доступен, не пуст и не превышает допустимый размер.');
           return;
         }
       }catch{/* Fall through to reconnect when the original holder is not confirmed. */}
     }
     // Native errors can close the original host. Never continue displaying
     // the previous rights as if the holder were still connected.
     await invoke('center_management_holder_close').catch(()=>{});
     if(live.current){
       confirmedApplications.current.clear();setView(null);setShown(false);
       setError('Не удалось подтвердить корпоративный сеанс. Если выполнялось применение результата, после повторного входа проверьте сохранённую запись, не применяйте результат повторно. Если Agent использует подключение, завершите его сеанс. При истёкших правах получите обновлённое приглашение.');
     }
   }finally{locked.current=false;if(live.current)setBusy(false);}
 };
 const accept=(value:any)=>{
   if(value?.status==='CANCELLED')return;
   if(value?.status!=='D3_HOLDER_READY'||value.holder?.originalReadback!==true||
      value.holder?.independentHolder!==true||value.holder?.holderProofVerified!==true){
     setView(null);setShown(false);throw Error('CEN_MANAGEMENT_HOLDER_READBACK_REQUIRED');
   }
   setView(value);setShown(value.workspaceVisible===true);
 };
 const connect=async(receiveInvitation:boolean)=>{
   const value=await invoke('center_management_holder_open',{receiveInvitation});
   if(value?.status==='CANCELLED')return;
   accept(value);confirmedApplications.current.clear();setInitialRecipient(null);setConnectionGeneration(n=>n+1);setInitialTaskRead(null);setInitialNewTask(false);setInitialAnalysis(null);setInitialFollowup(null);setInitialResultHash('');setInitialResultReceive(false);setSection('work');
 };
 const read=async()=>{
   const value=await invoke('center_management_holder_state');
   accept(value);return value;
 };
 const connectService=(kind:'application'|'provision'|'taskScoped')=>void run(async()=>{
   await invoke('center_management_holder_workspace',{applicationOnly:true});
   setShown(false);
   // Native realm attachment is asynchronous. Re-read original state rather
   // than treating a created WebView as proof of a connected Kernel.
   for(let i=0;i<12&&live.current;i++){
     const value=await read();
     if(value?.[kind==='taskScoped'?'taskScopedQueueAvailable':kind+'Available']===true)return;
     if(value?.[kind+'ConnectAvailable']!==true){setError('Рабочая система не подтвердила подключение. Обновите доступ и проверьте действующие права.');return;}
     await new Promise(resolve=>setTimeout(resolve,400));
   }
   if(live.current)setError('Подключение ещё не подтверждено. Обновите доступ перед повторной попыткой.');
 });
 const connectApplication=()=>connectService('application');
 const connectProvision=()=>connectService('provision');
 const h=view?.holder;
 const scope=h?JSON.stringify([h.organizationId,h.workspaceId,h.personId]):'';
 const recoveryTaskId=recoveryByScope[scope]??'';
 const rememberTaskId=(id:string)=>{setRecoveryByScope(previous=>({...previous,[scope]:id}));};
 const sectionKey=h?JSON.stringify([scope,h.contextId,h.contextEpoch,connectionGeneration]):'';
 const receiptUncertain=receiptUncertainByScope[sectionKey]===true;
 const reportReceiptUncertain=(uncertain:boolean)=>setReceiptUncertainByScope(old=>({...old,[sectionKey]:uncertain}));
 const openTasks=(newTask=false)=>{setInitialRecipient(null);setInitialTaskRead(null);setInitialAnalysis(null);setInitialFollowup(null);setInitialNewTask(newTask);setSection('tasks');};
 const openRecipient=(target:TaskTarget)=>{
   if(recoveryTaskId||!view?.taskAvailable||!target.recipientId)return;
   openTasks(true);setInitialRecipient({scopeKey:sectionKey,target});
 };
 const openTask=(taskId:string)=>{
   setInitialRecipient(null);
   if(!/^task:[A-Za-z0-9-]{1,100}$/.test(taskId)||view?.taskAvailable!==true)return;
   setInitialAnalysis(null);setInitialFollowup(null);setInitialNewTask(false);setInitialTaskRead({scopeKey:sectionKey,taskId});setSection('tasks');
 };
 const openAnalysisFollowup=(source:ReturnType<typeof prepareManagementAnalysisFollowup>)=>{
   setInitialRecipient(null);
   setInitialTaskRead(null);setInitialFollowup(null);setInitialAnalysis({scopeKey:sectionKey,source});setInitialNewTask(true);setSection('tasks');
 };
 const openResultFollowup=(source:ResultFollowup)=>{
   setInitialRecipient(null);
   setInitialTaskRead(null);setInitialAnalysis(null);setInitialFollowup({scopeKey:sectionKey,source});setInitialNewTask(true);setSection('tasks');
 };
 const openResults=(hash='',receive=false)=>{setInitialResultHash(hash);setInitialResultReceive(receive);setSection('results');};
 const openWorkspace=()=>{
   // Showing the native workspace hides and unmounts the React editor.
   // Confirm before invoking native code so cancellation leaves it intact.
   if(shown||!canLeave())return;
   void run(async()=>{
     await invoke('center_management_holder_workspace');setShown(true);
   });
 };
 const openBusinessIntake=()=>void run(async()=>{
   const current=await read();
   if(current.businessReceiveAvailable!==true)return;
   await invoke('center_management_holder_workspace');setShown(true);
 });
 return <div className="app v8-app">
   <header className="v8-titlebar" aria-label="IWXA Admin Center">
     <img className="v8-logo" src={brandMark} alt="IWXA Admin Center"/>
     <span className="v8-title-divider"/>
     <strong className="v8-title">IWXA Admin Center</strong>
     <div className="v8-headspacer"/>
     <button type="button" className="v8-topicon" title="Завершить сеанс" aria-label="Завершить сеанс"
       disabled={busy} onClick={()=>void run(async()=>{if(!canLeave())return;await invoke('center_management_holder_close');onExit();})}>×</button>
   </header>
   <aside className="v8-rail v8-unified-nav" aria-label="Рабочее место руководителя">
     <nav className="v8-rail-links" aria-label="Основные разделы">
       <button type="button" className={!shown&&section==='work'?'active':''} aria-label="Рабочий стол"
         disabled={busy||!h} onClick={()=>void run(async()=>{
           if(!shown&&!canLeave())return;
            if(shown){await invoke('center_corporate_hide_signed_workspace');setShown(false);}
           setSection('work');await read();
         })}><span aria-hidden="true">▤</span><span className="v8-rail-label">Рабочий стол</span></button>
       {view?.taskAvailable===true&&<button type="button" className={!shown&&section==='tasks'?'active':''} aria-label="Поручения"
         disabled={busy} onClick={()=>void run(async()=>{
           if(!shown&&!canLeave())return;
            if(shown){await invoke('center_corporate_hide_signed_workspace');setShown(false);}
           openTasks();await read();
         })}><span aria-hidden="true">☷</span><span className="v8-rail-label">Поручения</span></button>}
       {view?.resultAvailable===true&&<button type="button" className={!shown&&section==='results'?'active':''} aria-label="Результаты"
         disabled={busy} onClick={()=>void run(async()=>{
           if(!shown&&!canLeave())return;
            if(shown){await invoke('center_corporate_hide_signed_workspace');setShown(false);}
           openResults();await read();
         })}><span aria-hidden="true">✓</span><span className="v8-rail-label">Результаты</span></button>}
       <button type="button" className={!shown&&section==='access'?'active':''} aria-label="Мой доступ"
         disabled={busy} onClick={()=>void run(async()=>{
           if(!shown&&!canLeave())return;
            if(shown){await invoke('center_corporate_hide_signed_workspace');setShown(false);}
           setSection('access');if(view)await read();
         })}><span aria-hidden="true">◉</span><span className="v8-rail-label">Мой доступ</span></button>
       <button type="button" className={shown?'active':''} aria-label="Рабочая область"
         disabled={busy||view?.workspaceAvailable!==true} onClick={openWorkspace}><span aria-hidden="true">▤</span><span className="v8-rail-label">Рабочая область</span></button>
     </nav>
     <div className="v8-rail-space"/>
     <button type="button" className="v8-rail-profile" disabled={busy} aria-label="Выйти из рабочего места"
       onClick={()=>void run(async()=>{if(!canLeave())return;await invoke('center_management_holder_close');onExit();})}>
       <img className="v8-profile-mark" src={brandMark} alt=""/>
       <span className="v8-rail-label">Завершить сеанс</span>
     </button>
   </aside>
   <main className="main">
     <header className="top"><div className="v8-page-location">
       <strong>{shown?'Рабочая область':h&&section==='work'?'Рабочий стол':h&&section==='tasks'?'Поручения':h&&section==='results'?'Результаты':'Мой доступ'}</strong>
       <small>{h?.organizationName??'Вход по корпоративному подключению'}</small></div>
       {shown?<button type="button" className="secondary" disabled={busy}
         onClick={()=>void run(async()=>{await invoke('center_corporate_hide_signed_workspace');setShown(false);setSection('work');await read();})}>К рабочему столу</button>:
         <button type="button" className="secondary" disabled={busy} onClick={()=>void run(async()=>{
           if(!canLeave())return;await invoke('center_management_holder_close');onExit();
         })}>Завершить сеанс</button>}
     </header>
     {error&&<div className="notice error" role="alert">{error}</div>}
     {!h?<section className="card padded">
       <div className="page-heading"><div><div className="eyebrow">РАБОЧЕЕ МЕСТО РУКОВОДИТЕЛЯ</div><h1>Подключение к организации</h1></div></div>
       <p>Откройте папку своего уже подключённого корпоративного профиля. Используется ваш существующий ключ Windows, а не ключ директора или администратора.</p>
       <p className="muted">Если подключение ещё не содержит управленческих прав, получите подписанный файл приглашения. Если профиль открыт в Agent, завершите его корпоративный сеанс, чтобы не открывать одно хранилище двумя владельцами.</p>
       <div className="actions">
         <button type="button" className="primary" data-testid="management-holder-connect" disabled={busy}
           onClick={()=>void run(()=>connect(false))}>
           {busy?'Подключаем...':'Открыть своё подключение'}</button>
         <button type="button" className="secondary" data-testid="management-holder-receive" disabled={busy}
           onClick={()=>void run(()=>connect(true))}>Получить приглашение .iwxa</button>
       </div>
     </section>:<>
       {!shown&&section==='work'&&(view.taskAvailable===true||view.resultAvailable===true)&&<div className="actions">
         {view.taskAvailable===true&&<button className="primary" type="button" disabled={busy} onClick={()=>openTasks(true)}>{recoveryTaskId?'Открыть поручение':'Новое поручение'}</button>}
         {view.resultAvailable===true&&<button className="secondary" type="button" disabled={busy} onClick={()=>openResults()}>Результаты на приёмку</button>}
       </div>}
       {!shown&&section==='work'&&view.resultAvailable===true&&<section className="card padded" data-testid="management-direct-result-intake">
         <div className="section-head"><h2>Получение результата работы</h2></div>
         <p>Получите подписанный результат сотрудника в файле .iwxa. Исходный T3 проверит принадлежность результата вашему поручению. Импорт всей рабочей области не требуется.</p>
         <button type="button" className="secondary" disabled={busy} onClick={()=>openResults('',true)}>Получить результат .iwxa</button>
       </section>}
       {!shown&&section==='work'&&view.businessReceiveAvailable===true&&<section className="card padded" data-testid="management-business-intake">
         <div className="section-head"><h2>Получение рабочей области</h2></div>
         <p>Если сотрудник передал рабочую область в файле .iwxa, откройте её через «Перенос данных» → «Импортировать». Затем вернитесь к рабочему столу. Приёмка подписанного результата выполняется отдельно.</p>
         <button type="button" className="secondary" disabled={busy} onClick={openBusinessIntake}>Получить Workspace .iwxa</button>
       </section>}
       {!shown&&section==='results'&&<ManagementResultPanel key={sectionKey}
         view={view} invoke={invoke} run={run} busy={busy} initialResultHash={initialResultHash} initialReceive={initialResultReceive}
         onDraftChange={reportDraft} receiptUncertain={receiptUncertain} onReceiptUncertain={reportReceiptUncertain}
          confirmedApplications={confirmedApplications.current}
          onConsumeInitialReceive={()=>setInitialResultReceive(false)}
         onConnectApplication={connectApplication} onConnectProvision={connectProvision} onResultFollowup={openResultFollowup}/>}
       {!shown&&section==='tasks'&&<ManagementTaskPanel key={sectionKey}
         view={view} invoke={invoke} run={run} busy={busy} recoveryTaskId={recoveryTaskId} onDraftChange={reportDraft}
         initialRecipient={initialRecipient?.scopeKey===sectionKey?initialRecipient.target:null} initialNewTask={initialNewTask} initialTaskRead={initialTaskRead?.scopeKey===sectionKey?initialTaskRead.taskId:''} initialAnalysis={initialAnalysis?.scopeKey===sectionKey?initialAnalysis.source:null}
         initialResultFollowup={initialFollowup?.scopeKey===sectionKey?initialFollowup.source:null}
         onRememberTaskId={rememberTaskId} onOpenOriginalResult={openResults} onClearInitialAnalysis={()=>{setInitialRecipient(null);setInitialAnalysis(null);setInitialFollowup(null);}}/>}
       {!shown&&section==='work'&&<ManagementWorkQueue key={sectionKey}
         view={view} invoke={invoke} run={run} busy={busy}
         onOpenWorkspace={openWorkspace}
         onConnectTaskScope={()=>connectService('taskScoped')}
         onRefreshAccess={()=>void run(read)} onOpenTasks={()=>openTasks()} onOpenTask={openTask} onOpenResults={()=>openResults()}
         onOpenResult={openResults} onOpenAnalysisFollowup={openAnalysisFollowup} onOpenRecipient={recoveryTaskId?undefined:openRecipient}/>}
       {!shown&&section==='access'&&<>
       <section className="card padded" data-testid="management-holder-profile">
         <div className="section-head"><h2>{h.personName}</h2><span className="status neutral">Собственное подключение</span></div>
         <p>{h.organizationName}</p>
         {view.invitationReceived===true&&<p role="status" className="muted">Подписанное приглашение получено и прочитано исходным владельцем.</p>}
         <p className="muted">Рабочая область: {h.workspaceId}. Личность подтверждена исходным ключом на момент чтения. Каждая операция проверяет полномочия заново.</p>
         <div className="actions">
           <button type="button" className="primary" disabled={busy||view.workspaceAvailable!==true}
             onClick={openWorkspace}>Открыть рабочую область</button>
           <button type="button" className="secondary" disabled={busy}
             onClick={()=>void run(read)}>Обновить доступ</button>
           <button type="button" className="secondary" disabled={busy}
             onClick={()=>void run(()=>connect(true))}>Обновить приглашение</button>
         </div>
       </section>
       <section className="card padded">
         <h2>Мои полномочия</h2>
         {groups.filter(group=>Object.hasOwn(h.groupStates??{},group.id)).map(group=><div className="simple-row" key={group.id}>
           <div><strong>{group.title}</strong>
             <small>{group.id==='observeAssigned'?'Чтение собственных подтверждённых поручений и адресованных документов, без общего просмотра рабочей области':
               group.id==='observe'?'Просмотр исходных данных в доступной рабочей области':
               group.id==='issue'?(view.taskAvailable===true?'Назначение и передача только разрешённым получателям':'Необходим действующий подписанный маршрут назначения'):
               group.id==='review'?(view.resultAvailable===true?'Приёмка результатов собственных поручений':'Необходим действующий подписанный маршрут приёмки'):
               group.id==='provision'?'Отдельное право подготовки области для исходных записей применения':
               group.id==='receive'?(view.businessReceiveAvailable===true?'Импорт полной рабочей области через исходный Exchange':'Для получения также требуется действующее право просмотра'):
               (view.applicationAvailable===true?'Отдельное применение принятых результатов и проверка исходной записи':h.groupStates?.apply==='SIGNED_ACTIVE'?'Подключите рабочую систему для применения и проверьте право приёмки':'Необходимо отдельное подписанное право применения')}</small></div>
           <span className="status neutral">{states[h.groupStates?.[group.id]]??'Не подтверждено'}</span>
         </div>)}
         <ManagementReceiptWorkspace view={view} invoke={invoke} run={run} busy={busy} onConnect={connectProvision} uncertain={receiptUncertain} onUncertain={reportReceiptUncertain}/>
         <p className="muted">Для назначения требуется отдельное право передачи конкретному исполнителю. Приёмка отделена от применения результата. Применение требует отдельного подтверждения и подключённой рабочей области.</p>
       </section>
       </>}
     </>}
   </main>
 </div>;
}
