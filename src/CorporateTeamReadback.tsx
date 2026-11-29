import React,{useEffect,useRef,useState} from 'react';
import {prepareOriginalTeamRead,readOriginalSeatView} from '../runtime/cen03-corporate-seats.mjs';

type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={organizationId:string;invoke:Invoke|null;sourceGeneration:number;onOpenSeats:()=>void};
type Observation={view:any;observedAt:string;actorId:string;contextId:string;contextEpoch:number};
const labels:Record<string,string>={ACTIVE:'Действующее место',SUSPENDED:'Приостановлено',REVOKED:'Отозвано',SUPERSEDED:'Заменено'};

export default function CorporateTeamReadback({organizationId,invoke,sourceGeneration,onOpenSeats}:Props){
 const [observation,setObservation]=useState<Observation|null>(null);
 const [phase,setPhase]=useState<'IDLE'|'READING'|'READY'|'UNAVAILABLE'|'FAILED'|'CHANGED'>('IDLE');
 const request=useRef(0);
 const active=useRef({organizationId,sourceGeneration});
 active.current={organizationId,sourceGeneration};
 useEffect(()=>{
   request.current++;setObservation(null);setPhase('IDLE');
   return()=>{request.current++};
 },[organizationId,sourceGeneration]);
 const read=async(employeeOffset=0)=>{
   if(!invoke||phase==='READING')return;
   const seq=++request.current,expected=employeeOffset?observation:null;
   if(employeeOffset&&!expected)return;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   setObservation(null);setPhase('READING');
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
       contextId:args.binding.contextId,contextEpoch:args.binding.contextEpoch});
     setPhase('READY');
   }catch{if(current())setPhase('FAILED');}
 };
 const v=observation?.view;
 return <section className="card padded" data-testid="corporate-team-readback">
   <div className="section-head"><h2>Подключённые сотрудники и Personal Agent</h2>
     <button type="button" className="secondary" disabled={!invoke||phase==='READING'}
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
       </div>;
     })}
     {v.employeeTotal===0&&<p className="muted">В прочитанном списке нет подходящих независимых сотрудников.</p>}
     <p className="muted">Локальные имена не сопоставляются с подписанными идентификаторами автоматически. Для настройки используйте оригинальное подключение сотрудника.</p>
     <div className="actions">
       <button type="button" className="secondary" disabled={v.employeeOffset===0||phase==='READING'} onClick={()=>void read(Math.max(0,v.employeeOffset-64))}>Предыдущие</button>
       <span>{v.employeeTotal?String(v.employeeOffset+1)+'–'+String(v.employeeOffset+v.eligibleEmployees.length)+' из '+String(v.employeeTotal):'0'}</span>
       <button type="button" className="secondary" disabled={v.employeeNextOffset===null||phase==='READING'} onClick={()=>void read(v.employeeNextOffset)}>Следующие</button>
     </div>
   </div>}
   <div className="actions"><button type="button" className="secondary" onClick={onOpenSeats}>Управление подключениями и местами</button></div>
 </section>;
}
