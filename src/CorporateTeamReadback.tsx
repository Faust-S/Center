import React,{useEffect,useRef,useState} from 'react';
import {prepareOriginalTeamRead,readOriginalSeatView,prepareOriginalManagementRead,readOriginalManagementGrantView} from '../runtime/cen03-corporate-seats.mjs';

type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={organizationId:string;invoke:Invoke|null;sourceGeneration:number;onOpenSeats:()=>void};
type Observation={view:any;observedAt:string;actorId:string;contextId:string;contextEpoch:number;managementAvailable:boolean};
const labels:Record<string,string>={ACTIVE:'Действующее место',SUSPENDED:'Приостановлено',REVOKED:'Отозвано',SUPERSEDED:'Заменено'};

const grantLabels:Record<string,string>={SIGNED_ACTIVE:'Действует на момент чтения',SUSPENDED:'Приостановлено',REVOKED:'Отозвано',SUPERSEDED:'Заменено',EXPIRED:'Истёк срок'};
const actionLabels:Record<string,string>={
 'work.prepare':'Подготовка работы','task.assign':'Назначение поручений','package.accept':'Приёмка результата',
 'package.reject':'Отклонение результата','application.apply':'Применение результата',
 'application.recover':'Восстановление применения','activity.read':'Чтение деятельности',
 'workspace.read':'Чтение рабочей области','workspace.create':'Создание рабочей области',
 'workspace.exchange.import':'Получение рабочей области','workspace.exchange.export':'Передача рабочей области',
 'object.write':'Сохранение объекта','package.export':'Подписанная передача пакета',
 'grant.issue':'Выдача полномочий','grant.revoke':'Отзыв полномочий'
};
export default function CorporateTeamReadback({organizationId,invoke,sourceGeneration,onOpenSeats}:Props){
 const [observation,setObservation]=useState<Observation|null>(null);
 const [phase,setPhase]=useState<'IDLE'|'READING'|'READY'|'UNAVAILABLE'|'FAILED'|'CHANGED'>('IDLE');
 const [grantView,setGrantView]=useState<any>(null);
 const [grantTarget,setGrantTarget]=useState('');
 const [grantPhase,setGrantPhase]=useState<'IDLE'|'READING'|'READY'|'FAILED'|'CHANGED'>('IDLE');
 const request=useRef(0);
 const active=useRef({organizationId,sourceGeneration});
 active.current={organizationId,sourceGeneration};
 useEffect(()=>{
   request.current++;setObservation(null);setPhase('IDLE');
   setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');
   return()=>{request.current++};
 },[organizationId,sourceGeneration]);
 const read=async(employeeOffset=0)=>{
   if(!invoke||phase==='READING'||grantPhase==='READING')return;
   const seq=++request.current,expected=employeeOffset?observation:null;
   if(employeeOffset&&!expected)return;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   setObservation(null);setPhase('READING');
   setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     if(owner?.snapshot?.d3EmployeeEnrollmentAvailable!==true||
        owner?.snapshot?.d3EmployeeCorporateSeatsAvailable!==true){
       setPhase('UNAVAILABLE');return;
     }
     const args=prepareOriginalTeamRead(owner,organizationId,employeeOffset);
     const v=readOriginalSeatView(await invoke('center_corporate_action',args),organizationId,args.binding.workspaceId);
     if(!current())return;
     if(expected&&(v.registryDigest!==expected.view.registryDigest||v.licenseEvidenceDigest!==expected.view.licenseEvidenceDigest||
       args.binding.actorId!==expected.actorId||args.binding.contextId!==expected.contextId||
       args.binding.contextEpoch!==expected.contextEpoch||v.workspaceId!==expected.view.workspaceId)){
       setPhase('CHANGED');return;
     }
     if(v.employeeOffset!==employeeOffset||v.assignmentOffset!==0)throw Error('CEN_D3_CORPORATE_TEAM_PAGE_CHANGED');
     setObservation({view:v,observedAt:new Date().toISOString(),actorId:args.binding.actorId,
       contextId:args.binding.contextId,contextEpoch:args.binding.contextEpoch,
       managementAvailable:owner.snapshot.d3EmployeeManagementGrantReadbackAvailable===true});
     setPhase('READY');
   }catch{if(current())setPhase('FAILED');}
 };
 const readManagement=async(employeePersonId:string)=>{
   if(!invoke||!observation?.managementAvailable||phase!=='READY'||grantPhase==='READING')return;
   const prior=observation,seq=++request.current;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   setGrantTarget(employeePersonId);setGrantView(null);setGrantPhase('READING');
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     if(owner?.snapshot?.contextId!==prior.contextId||owner?.snapshot?.contextEpoch!==prior.contextEpoch||
        owner?.snapshot?.actorId!==prior.actorId||owner?.snapshot?.workspaceId!==prior.view.workspaceId||
        owner?.snapshot?.organizationId!==organizationId){
       setObservation(null);setPhase('CHANGED');setGrantPhase('CHANGED');return;
     }
     const args=prepareOriginalManagementRead(owner,prior,employeePersonId);
     const value=readOriginalManagementGrantView(await invoke('center_corporate_action',args),args);
     if(!current())return;
     setGrantView(value);setGrantPhase('READY');
   }catch{if(current())setGrantPhase('FAILED');}
 };
 const v=observation?.view;
 return <section className="card padded" data-testid="corporate-team-readback">
   <div className="section-head"><h2>Подключённые сотрудники и Personal Agent</h2>
     <button type="button" className="secondary" disabled={!invoke||phase==='READING'||grantPhase==='READING'}
       onClick={()=>void read()}>{phase==='READING'?'Обновляем...':'Обновить подключения'}</button>
   </div>
   <p className="muted">Оригинальный реестр показывает независимо подключённых сотрудников и места организации. Это не список личных моделей, агентов или данных человека.</p>
   {!invoke&&<p className="muted">Доступно в установленной программе.</p>}
   {phase==='UNAVAILABLE'&&<p role="status">Корпоративный реестр не подключён или эта рабочая область ещё не поддерживает чтение мест.</p>}
   {phase==='FAILED'&&<p role="alert">Не удалось подтвердить состояние реестра. Прежние сведения не показаны.</p>}
   {phase==='CHANGED'&&<p role="status">Реестр или корпоративная сессия изменились. Обновите список с первой страницы.</p>}
   {v&&<div>
     <p className="muted">Рабочая область: {v.workspaceId} · прочитано {new Date(observation!.observedAt).toLocaleTimeString('ru-RU')}.</p>
     <div className="v8-summary-grid">
       <div className="v8-summary-stat"><span>Независимых подключений</span><strong>{v.independentlyEnrolledEmployees}</strong><small>Оригинальный реестр</small></div>
       <div className="v8-summary-stat"><span>Мест зарезервировано</span><strong>{v.reservedSeats}</strong><small>Не означает, что Agent сейчас онлайн</small></div>
       <div className="v8-summary-stat"><span>Доступных мест</span><strong>{v.licenseState==='VERIFIED_CAPACITY_CANDIDATE'&&v.seatPolicyReady&&v.withinLimits?v.availableSeats:'—'}</strong><small>По исходной лицензии и политике</small></div>
     </div>
     {v.eligibleEmployees.map((employee:any)=>{
       const seat=v.assignments.find((row:any)=>row.personId===employee.personId&&row.enrollmentId===employee.enrollmentId&&row.reserved);
       return <div key={employee.personId} className="simple-row">
         <div><strong>{employee.personId}</strong><small>Подключение: {employee.enrollmentId}</small></div>
         <span className="status neutral">{seat?labels[seat.status]??'Статус места прочитан':employee.reserved?'Место зарезервировано':'Место не зарезервировано'}</span>
         {observation?.managementAvailable&&<button type="button" className="secondary"
           data-testid={'employee-management-grants-'+employee.personId} disabled={grantPhase==='READING'}
           onClick={()=>void readManagement(employee.personId)}>Проверить полномочия</button>}
       </div>;
     })}
     {v.employeeTotal===0&&<p className="muted">В прочитанном списке нет подходящих независимых сотрудников.</p>}

     {!observation?.managementAvailable&&<p className="muted">Установленный оригинальный T3 пока не предоставляет обзор подписанных управленческих прав.</p>}
     {grantPhase==='READING'&&<p role="status">Читаем полномочия сотрудника {grantTarget}.</p>}
     {grantPhase==='FAILED'&&<p role="alert">Не удалось подтвердить полномочия сотрудника {grantTarget}. Прежние сведения не показаны.</p>}
     {grantView&&<section className="nested-form" data-testid="employee-management-grant-view">
       <div className="section-head"><h3>Подписанные права сотрудника</h3>
         <button type="button" className="quiet" onClick={()=>{setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');}}>Закрыть</button></div>
       <p><strong>{grantView.employeePersonId}</strong> · роль членства {grantView.membershipRoleId}</p>
       <p className="muted">Рабочая область {grantView.workspaceId}. Сведения на {new Date(grantView.observedAt).toLocaleString('ru-RU')}. Для выполнения операции требуется независимый подписанный сеанс и проверка в момент действия.</p>
       {grantView.grants.map((g:any)=><div className="inspector-card" key={g.grantId}>
         <strong>{g.actions.map((action:string)=>actionLabels[action]??action).join(', ')}</strong>
         <p><span className="status neutral">{grantLabels[g.recordState]}</span></p>
         <small>Класс {g.rightClass} · роль {g.roleId} · до {new Date(g.expiresAt).toLocaleDateString('ru-RU')}</small>
         <details><summary>Область и исходное право</summary>
           <p>Идентификатор: {g.grantId}</p><p>Ресурсы: {g.resources.join(', ')}</p>
           <p>Назначение: {g.purposes.join(', ')}</p><p>Глубина делегирования: {g.remainingDepth}</p>
         </details>
       </div>)}
       {!grantView.grants.length&&<p className="muted">В этой области нет прочитанных проверенных записей прав.</p>}
       {(grantView.unverifiedCount>0||grantView.truncated)&&<p className="muted">Не все записи подтверждены или показаны. Обзор неполный.</p>}
       <p className="muted">Самостоятельный управленческий сеанс сотрудника пока не подключён. Выдача и отзыв прав из этого обзора не выполняются.</p>
     </section>}
     <p className="muted">Локальные имена не сопоставляются с подписанными идентификаторами автоматически. Для настройки используйте оригинальное подключение сотрудника.</p>
     <div className="actions">
       <button type="button" className="secondary" disabled={v.employeeOffset===0||phase==='READING'||grantPhase==='READING'} onClick={()=>void read(Math.max(0,v.employeeOffset-64))}>Предыдущие</button>
       <span>{v.employeeTotal?String(v.employeeOffset+1)+'–'+String(v.employeeOffset+v.eligibleEmployees.length)+' из '+String(v.employeeTotal):'0'}</span>
       <button type="button" className="secondary" disabled={v.employeeNextOffset===null||phase==='READING'||grantPhase==='READING'} onClick={()=>void read(v.employeeNextOffset)}>Следующие</button>
     </div>
   </div>}
   <div className="actions"><button type="button" className="secondary" onClick={onOpenSeats}>Управление подключениями и местами</button></div>
 </section>;
}
