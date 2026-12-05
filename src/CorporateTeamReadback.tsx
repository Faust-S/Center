import {useEffect,useRef,useState} from 'react';
import ManagementIdentityPanel from './ManagementIdentityPanel';
import {prepareDepartmentInvitationPlan} from './management-department-context.mjs';
import {projectDepartmentAppointments,departmentAppointmentsForGrant} from './management-department-scope.mjs';
import {prepareManagementIdentityLink,projectManagementIdentityLinks,type IdentityLink} from './management-identity-links.mjs';
import type {ManagementPlan} from './ManagementStructurePanel';
import {prepareOriginalTeamRead,readOriginalSeatView,prepareOriginalManagementRead,readOriginalManagementGrantView,prepareOriginalManagementRightsRead,readOriginalManagementRightsView,prepareOriginalManagementRightsIssue,prepareOriginalManagementInvitationExport,readOriginalManagementInvitationReceipt,prepareOriginalDelegatedTaskData,readOriginalDelegatedTaskData} from '../runtime/cen03-corporate-seats.mjs';

type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type IdentityOrganization={id:string;participants:{id:string;name:string}[];workspaces:{id:string;name:string}[];managementPlan?:ManagementPlan;managementIdentityLinks?:IdentityLink[]};
type Props={organizationId:string;organization:IdentityOrganization;command:(value:unknown)=>boolean;invoke:Invoke|null;sourceGeneration:number;onOpenSeats:()=>void};
type Observation={view:any;observedAt:string;actorId:string;contextId:string;contextEpoch:number;managementAvailable:boolean};
const labels:Record<string,string>={ACTIVE:'Действующее место',SUSPENDED:'Приостановлено',REVOKED:'Отозвано',SUPERSEDED:'Заменено'};

const managementGroups=[
 {id:'observeAssigned',name:'Просматривать порученную работу',description:'Собственные подписанные поручения и адресованные документы. Не открывает всю рабочую область или деятельность.'},
 {id:'observe',name:'Просматривать всю рабочую область',description:'Чтение рабочей области и деятельности'},
 {id:'issue',name:'Назначать поручения',description:'Назначение, без автоматического права передачи Task'},
 {id:'review',name:'Принимать результаты',description:'Приёмка или отклонение результата'},
 {id:'apply',name:'Применять результаты',description:'Отдельное действие после приёмки'},
 {id:'provision',name:'Подготавливать служебную область',description:'Отдельное создание области для записей применения'},
 {id:'receive',name:'Получать рабочие области',description:'Подготовка выбранной бизнес-Workspace и получение полного пакета через Exchange. Используется вместе с правом просмотра.'}
];
const groupLabels:Record<string,string>={NOT_ISSUED:'Не выдано',POLICY_UNAVAILABLE:'Не предусмотрено исходной политикой',HOLD:'Требует проверки реестра',SIGNED_ACTIVE:'Подписано'};
function durationChoices(max:number){
 const upper=Math.max(0,Math.floor((max-60)/60)*60);
 return [...new Set([60,300,900,3600,28800,86400,604800,2592000,upper])]
  .filter(n=>n>0&&n<=upper).sort((a,b)=>a-b);
}
function durationLabel(seconds:number){
 const d=Math.floor(seconds/86400),h=Math.floor(seconds%86400/3600),m=Math.floor(seconds%3600/60);
 return [d?d+' дн.':'',h?h+' ч.':'',m?m+' мин.':''].filter(Boolean).join(' ');
}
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
export default function CorporateTeamReadback({organizationId,organization,command,invoke,sourceGeneration,onOpenSeats}:Props){
 const [linkBusy,setLinkBusy]=useState(false),[linkNotice,setLinkNotice]=useState('');
 const latestPlan=useRef({organization,command});latestPlan.current={organization,command};
 const [observation,setObservation]=useState<Observation|null>(null);
 const [phase,setPhase]=useState<'IDLE'|'READING'|'READY'|'UNAVAILABLE'|'FAILED'|'CHANGED'>('IDLE');
 const [grantView,setGrantView]=useState<any>(null);
 const [grantTarget,setGrantTarget]=useState('');
 const [grantPhase,setGrantPhase]=useState<'IDLE'|'READING'|'READY'|'FAILED'|'CHANGED'>('IDLE');
 const [groups,setGroups]=useState<string[]>([]);
 const [ttl,setTtl]=useState(0);
 const [grantNotice,setGrantNotice]=useState('');
 const [grantAction,setGrantAction]=useState<'READ'|'ISSUE'|'EXPORT'|'DELEGATE'>('READ');
 const [delegateRecipient,setDelegateRecipient]=useState('');
 const [delegateView,setDelegateView]=useState<any>(null);
 const [delegateAvailable,setDelegateAvailable]=useState(false);
 const request=useRef(0);
 const managementBusy=useRef(false);
 const active=useRef({organizationId,sourceGeneration});
 active.current={organizationId,sourceGeneration};
 useEffect(()=>{
   request.current++;setObservation(null);setPhase('IDLE');setLinkBusy(false);setLinkNotice('');
   setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');setGroups([]);setTtl(0);setGrantNotice('');setDelegateRecipient('');setDelegateView(null);setDelegateAvailable(false);
   managementBusy.current=false;
   return()=>{request.current++;managementBusy.current=false};
 },[organizationId,sourceGeneration]);
 const read=async(employeeOffset=0)=>{
   if(!invoke||phase==='READING'||grantPhase==='READING'||managementBusy.current)return;
   const seq=++request.current,expected=employeeOffset?observation:null;
   if(employeeOffset&&!expected)return;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   setObservation(null);setPhase('READING');setLinkNotice('');
   setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');setGroups([]);setTtl(0);setGrantNotice('');setDelegateRecipient('');setDelegateView(null);setDelegateAvailable(false);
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
   if(!invoke||!observation?.managementAvailable||phase!=='READY'||grantPhase==='READING'||managementBusy.current)return;
   managementBusy.current=true;
   const prior=observation,seq=++request.current;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   setGrantTarget(employeePersonId);setGrantView(null);setGrantPhase('READING');setGrantAction('READ');
   setGroups([]);setTtl(0);setGrantNotice('');setDelegateRecipient('');setDelegateView(null);setDelegateAvailable(false);
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     if(owner?.snapshot?.contextId!==prior.contextId||owner?.snapshot?.contextEpoch!==prior.contextEpoch||
        owner?.snapshot?.actorId!==prior.actorId||owner?.snapshot?.workspaceId!==prior.view.workspaceId||
        owner?.snapshot?.organizationId!==organizationId){
       setObservation(null);setPhase('CHANGED');setGrantPhase('CHANGED');return;
     }
     const extended=owner.snapshot.d3EmployeeManagementRightsAvailable===true;
     const args=extended?prepareOriginalManagementRightsRead(owner,prior,employeePersonId):
       prepareOriginalManagementRead(owner,prior,employeePersonId);
     const result=await invoke('center_corporate_action',args);
     const value=extended?readOriginalManagementRightsView(result,args):readOriginalManagementGrantView(result,args);
     if(!current())return;
     setGrantView(value);setGrantPhase('READY');
     setDelegateAvailable(owner.snapshot.d3EmployeeDelegatedTaskDataAvailable===true);
     if(extended)setTtl(durationChoices(value.maxTtlSeconds).filter(n=>n<=86400).at(-1)??0);
   }catch{if(current())setGrantPhase('FAILED');}
   finally{if(current())managementBusy.current=false;}
 };
 const changeManagement=async(kind:'ISSUE'|'EXPORT',withDepartments=false)=>{
   if(!invoke||!observation||!grantView?.groupStates||grantPhase!=='READY'||managementBusy.current)return;
   const proposal=withDepartments?prepareDepartmentInvitationPlan({identity:projectManagementIdentityLinks(organization,observation),plan:organization.managementPlan,grant:grantView}):null;
   if(withDepartments&&!proposal)return;
   managementBusy.current=true;
   const prior=observation,view=grantView,seq=++request.current;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   setGrantView(null);setGrantPhase('READING');setGrantAction(kind);setGrantNotice('');
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     const args=kind==='ISSUE'?prepareOriginalManagementRightsIssue(owner,prior,view,groups,ttl):
       prepareOriginalManagementInvitationExport(owner,prior,view,Date.now(),proposal);
     const result=await invoke('center_corporate_action',args);
     if(!current())return;
     if(result?.status==='CANCELLED'){
       setGrantView(view);setGrantPhase('READY');setGrantNotice('Действие отменено.');
       return;
     }
     if(kind==='ISSUE'){
       const value=readOriginalManagementRightsView(result,args);
       if(value.statusSequence<=view.statusSequence)throw Error('CEN_D3_MANAGEMENT_ISSUE_SEQUENCE_CHANGED');
       setGrantView(value);setGroups([]);
       setTtl(durationChoices(value.maxTtlSeconds).filter(n=>n<=86400).at(-1)??0);
       setGrantNotice('Права подписаны в исходном реестре. Сохраните обновлённое приглашение для сотрудника.');
     }else{
       readOriginalManagementInvitationReceipt(result,args,view);
       setGrantView(view);
       setGrantNotice(proposal?'Приглашение со сведениями о подразделениях сохранено. Передайте файл руководителю. Получение пока не подтверждено.':'Приглашение сохранено. Передайте файл сотруднику. Получение пока не подтверждено.');
     }
     setGrantPhase('READY');
   }catch{
     if(current()){
       setGrantPhase('FAILED');setGroups([]);setTtl(0);
       setGrantNotice(kind==='ISSUE'?'Результат выдачи не подтверждён. Сначала снова прочитайте исходные полномочия.':
         'Сохранение приглашения не подтверждено. Обновите сведения о правах.');
     }
   }finally{if(current())managementBusy.current=false;}
 };
 const changeDelegate=async(write:boolean)=>{
   if(!invoke||!observation||!grantView||!delegateRecipient||managementBusy.current||
      grantPhase!=='READY'||(write&&!delegateView))return;
   const prior=observation,view=grantView,recipient=delegateRecipient,previous=delegateView,
     seq=++request.current;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   managementBusy.current=true;setGrantPhase('READING');setGrantAction('DELEGATE');setGrantNotice('');
   setGrantView(null);setDelegateView(null);
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     const args=prepareOriginalDelegatedTaskData(owner,prior,view,recipient,write?previous:null);
     const result=await invoke('center_corporate_action',args);
     if(!current())return;
     if(result?.status==='CANCELLED'){
       setGrantView(view);setDelegateView(previous);setGrantPhase('READY');return;
     }
     const received=readOriginalDelegatedTaskData(result,args);
     setDelegateView(received);
     if(write){
       // Reread the original management set after the separate registry write.
       // Saving a new invitation must bind the new exact registry digest.
       const fresh=await invoke('center_corporate_state',{organizationId});
       const read=prepareOriginalManagementRightsRead(fresh,prior,view.employeePersonId);
       const next=readOriginalManagementRightsView(await invoke('center_corporate_action',read),read);
       if(!current())return;
       if(next.registryDigest!==received.registryDigest)throw Error('CEN_D3_DELEGATED_REGISTRY_CHANGED');
       setGrantView(next);setGroups([]);setTtl(durationChoices(next.maxTtlSeconds).filter(n=>n<=86400).at(-1)??0);
       setGrantNotice('Право передачи поручений этому сотруднику подписано. Сохраните обновлённое приглашение руководителя; получателю также потребуется актуальный реестр через прежний обмен.');
     }else setGrantView(view);
     setGrantPhase('READY');
   }catch{
     if(current()){setGrantView(null);setDelegateView(null);setGrantPhase('FAILED');
       setGrantNotice('Состояние отдельного права не подтверждено. Сначала перечитайте исходные полномочия.');}
   }finally{if(current())managementBusy.current=false;}
 };
 const linkContact=async(participantId:string,personId:string)=>{
   if(!invoke||!observation||phase!=='READY'||grantPhase==='READING'||managementBusy.current)return;
   const prior=observation,seq=++request.current;
   const current=()=>seq===request.current&&active.current.organizationId===organizationId&&active.current.sourceGeneration===sourceGeneration;
   managementBusy.current=true;setLinkBusy(true);setLinkNotice('');
   setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');setGroups([]);setTtl(0);setGrantNotice('');setDelegateRecipient('');setDelegateView(null);setDelegateAvailable(false);
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     const args=prepareOriginalTeamRead(owner,organizationId,prior.view.employeeOffset);
     if(args.binding.workspaceId!==prior.view.workspaceId||args.binding.actorId!==prior.actorId||
       args.binding.contextId!==prior.contextId||args.binding.contextEpoch!==prior.contextEpoch)throw Error('MANAGEMENT_IDENTITY_SOURCE_CHANGED');
     const v=readOriginalSeatView(await invoke('center_corporate_action',args),organizationId,args.binding.workspaceId);
     if(!current())return;
     const fresh={view:v,observedAt:new Date().toISOString(),actorId:args.binding.actorId,
       contextId:args.binding.contextId,contextEpoch:args.binding.contextEpoch,
       managementAvailable:owner.snapshot.d3EmployeeManagementGrantReadbackAvailable===true};
     const next=prepareManagementIdentityLink({organization:latestPlan.current.organization,prior,fresh,participantId,personId});
     if(!current())return;
     setObservation(fresh);
     if(latestPlan.current.command(next))setLinkNotice('Связь добавлена в план. Сохраните изменения организации.');
   }catch{if(current()){setObservation(null);setPhase('CHANGED');setLinkNotice('Связь не изменена. Обновите исходный реестр и проверьте выбранный контакт.');}}
   finally{if(current()){managementBusy.current=false;setLinkBusy(false);}}
 };
 const unlinkContact=(link:IdentityLink)=>{
   if(linkBusy||managementBusy.current||phase!=='READY'||!observation||link.workspaceId!==observation.view.workspaceId)return;
   if(latestPlan.current.command({type:'UNLINK_MANAGEMENT_IDENTITY',organizationId,...link}))
     setLinkNotice('Связь удалена из плана. Подписанные права не изменены. Сохраните изменения организации.');
 };
 const v=observation?.view;
 const identity=projectManagementIdentityLinks(organization,observation);
 const departmentAppointments=projectDepartmentAppointments(identity,organization.managementPlan);
 const grantAppointments=departmentAppointmentsForGrant(departmentAppointments,grantView);
 const plannedRecipients=new Set(grantAppointments.flatMap(a=>a.plannedPersonIds));
 const departmentProposal=prepareDepartmentInvitationPlan({identity,plan:organization.managementPlan,grant:grantView});
 return <section className="card padded" data-testid="corporate-team-readback">
   <div className="section-head"><h2>Подключённые сотрудники и Personal Agent</h2>
     <button type="button" className="secondary" disabled={!invoke||linkBusy||phase==='READING'||grantPhase==='READING'}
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
     {identity&&<ManagementIdentityPanel key={JSON.stringify([organizationId,identity.workspaceId,observation?.contextId,observation?.contextEpoch])} data={identity} appointments={departmentAppointments} busy={linkBusy||grantPhase==='READING'||phase!=='READY'} managementAvailable={observation?.managementAvailable===true}
       onLink={(contact,person)=>void linkContact(contact,person)} onUnlink={unlinkContact} onReadManagement={person=>void readManagement(person)}/>}
     {v.eligibleEmployees.map((employee:any)=>{
       const seat=v.assignments.find((row:any)=>row.personId===employee.personId&&row.enrollmentId===employee.enrollmentId&&row.reserved);
       const contact=identity?.employees.find(row=>row.personId===employee.personId);
       return <div key={employee.personId} className="simple-row">
         <div><strong>{contact?.name||employee.personId}</strong>{contact?.name&&<small style={{overflowWrap:'anywhere'}}>{employee.personId}</small>}<small>Подключение: {employee.enrollmentId}</small></div>
         <span className="status neutral">{seat?labels[seat.status]??'Статус места прочитан':employee.reserved?'Место зарезервировано':'Место не зарезервировано'}</span>
         {observation?.managementAvailable&&<button type="button" className="secondary"
           data-testid={'employee-management-grants-'+employee.personId} disabled={linkBusy||grantPhase==='READING'}
           onClick={()=>void readManagement(employee.personId)}>Проверить полномочия</button>}
       </div>;
     })}
     {v.employeeTotal===0&&<p className="muted">В прочитанном списке нет подходящих независимых сотрудников.</p>}

     {!observation?.managementAvailable&&<p className="muted">Установленный оригинальный T3 пока не предоставляет обзор подписанных управленческих прав.</p>}
     {grantPhase==='READING'&&<p role="status">{grantAction==='ISSUE'?'Подтверждение и запись полномочий':grantAction==='EXPORT'?'Сохранение приглашения':grantAction==='DELEGATE'?'Чтение или выдача права передачи':'Чтение полномочий'}: {grantTarget}.</p>}
     {grantNotice&&<p role="status">{grantNotice}</p>}
     {grantPhase==='FAILED'&&<p role="alert">Не удалось подтвердить полномочия сотрудника {grantTarget}. Прежние сведения не показаны.</p>}
     {grantView&&<section className="nested-form" data-testid="employee-management-grant-view">
       <div className="section-head"><h3>Подписанные права сотрудника</h3>
         <button type="button" className="quiet" onClick={()=>{setGrantView(null);setGrantTarget('');setGrantPhase('IDLE');setGroups([]);setGrantNotice('');}}>Закрыть</button></div>
       <p><strong>{grantView.employeePersonId}</strong> · роль членства {grantView.membershipRoleId}</p>
       <p className="muted">Рабочая область {grantView.workspaceId}. Сведения на {new Date(grantView.observedAt).toLocaleString('ru-RU')}. Для выполнения операции требуется независимый подписанный сеанс и проверка в момент действия.</p>
       {grantView.groupStates&&<div className="nested-form">
         <h3>Управленческие полномочия</h3>
         <p className="muted">Для руководителя, который только назначает работу и принимает результаты, общие права сотрудника на чтение и перенос Workspace не требуются. Уже выданные отдельные права сотрудника не отзываются этим выбором.</p>
         <p className="muted">Выберите один вид просмотра: порученная работа или вся рабочая область. Адресный просмотр использует действующие права передачи конкретным исполнителям и собственные подписанные поручения. Организационный план сам по себе права не выдаёт.</p>
         {grantAppointments.map(a=><div key={a.appointmentId} className="inspector-card">
           <strong>{a.title}: {a.unitNames.join(', ')}</strong>
           <p>{a.workspacePlanned?'Область указана в плане назначения.':'Область не входит в план этого назначения.'} Организационный план не меняет подписанные права.</p>
           {a.otherUnitNames.length>0&&<p>Эта область также указана у других подразделений: {a.otherUnitNames.join(', ')}.</p>}
           <small>По прочитанной странице: {a.plannedPersonIds.length} исполнителей по плану; {a.unmatchedMembers} контактов плана не сопоставлены на странице; {a.outsideOrUnlinkedOnPage} других или несопоставленных подключений. Это не граница прав.</small>
         </div>)}
         {managementGroups.filter(group=>Object.hasOwn(grantView.groupStates,group.id)).map(group=><div key={group.id} className="simple-row">
           <label>
             <input type="checkbox" checked={groups.includes(group.id)}
               disabled={grantView.groupStates[group.id]!=='NOT_ISSUED'||
                 (group.id==='observe'&&(groups.includes('observeAssigned')||![undefined,'NOT_ISSUED','POLICY_UNAVAILABLE'].includes(grantView.groupStates.observeAssigned)))||
                 (group.id==='observeAssigned'&&(groups.includes('observe')||!['NOT_ISSUED','POLICY_UNAVAILABLE'].includes(grantView.groupStates.observe)))}
               onChange={event=>setGroups(old=>event.target.checked?[...old,group.id]:old.filter(id=>id!==group.id))}/>
             <strong>{group.name}</strong>
             <small>{group.description}</small>
           </label>
           <span className="status neutral">{groupLabels[grantView.groupStates[group.id]]}</span>
         </div>)}
         <div className="actions">
           <label>Срок действия <select value={ttl} disabled={!groups.length||!ttl} onChange={event=>setTtl(Number(event.target.value))}>
             {!ttl&&<option value={0}>Срок недоступен</option>}
             {durationChoices(grantView.maxTtlSeconds).map(n=><option key={n} value={n}>{durationLabel(n)}</option>)}
           </select></label>
           <button type="button" className="primary" data-testid="management-rights-issue"
             disabled={!groups.length||!ttl} onClick={()=>void changeManagement('ISSUE')}>Выдать права на область</button>
           <button type="button" className="secondary" data-testid="management-invitation-export"
             disabled={!grantView.managementGrantIds.length} onClick={()=>void changeManagement('EXPORT')}>Сохранить приглашение</button>
           {departmentProposal&&<button type="button" className="secondary" data-testid="management-department-invitation-export" onClick={()=>void changeManagement('EXPORT',true)}>Сохранить с подразделениями</button>}
         </div>
         {departmentProposal&&<div className="muted" data-testid="management-department-invitation-preview"><p>В приглашение можно включить подразделения по плану: {departmentProposal.units.map(u=>u.name).join(', ')}.</p><p>Связанных записей сотрудников: {departmentProposal.units.reduce((n,u)=>n+u.members.length,0)}. T3 включит имена только при подтверждении действующих прав передачи поручений. Сохранение обычного приглашения не включает этот снимок.</p></div>}
         {delegateAvailable&&grantView.groupStates.issue==='SIGNED_ACTIVE'&&<div className="nested-form">
           <h3>Кому руководитель может поручать работу</h3>
           <p className="muted">Отдельное право передачи подписанной Task. Выберите независимо подключённого исполнителя в этой рабочей области.</p>
           <div className="actions"><label>Исполнитель <select value={delegateRecipient}
             onChange={e=>{setDelegateRecipient(e.target.value);setDelegateView(null);}}>
             <option value="">Выберите сотрудника</option>
             {v.eligibleEmployees.filter((e:any)=>e.personId!==grantView.employeePersonId&&e.personId!==observation?.actorId)
               .map((e:any)=><option value={e.personId} key={e.personId}>{identity?.employees.find(p=>p.personId===e.personId)?.name??e.personId}{grantAppointments.length?(plannedRecipients.has(e.personId)?' · по плану подразделения':' · вне плана или не сопоставлено'):''}</option>)}
           </select></label><button type="button" className="secondary" disabled={!delegateRecipient}
             onClick={()=>void changeDelegate(false)}>Проверить право</button></div>
           {delegateView&&<div className="simple-row"><div><strong>{({SIGNED_ACTIVE:'Подписано',NOT_ISSUED:'Не выдано',
             HOLD:'Требует проверки',ASSIGNMENT_REQUIRED:'Нет права назначения',POLICY_UNAVAILABLE:'Не предусмотрено исходной политикой'} as Record<string,string>)[delegateView.recordState]}</strong>
             {delegateView.expiresAt&&<small>До {new Date(delegateView.expiresAt).toLocaleString('ru-RU')}</small>}</div>
             <button type="button" className="primary" disabled={delegateView.recordState!=='NOT_ISSUED'}
               onClick={()=>void changeDelegate(true)}>Разрешить передачу</button></div>}
         </div>}
         <p className="muted">Подписанное право не является доставкой приглашения или поручения.</p>
       </div>}
       <details><summary>Все подписанные права и сроки</summary>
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
       </details>
       <p className="muted">{grantView.groupStates?'Самостоятельный вход доступен в корпоративном режиме. Отзыв прав из этого раздела пока не подключён.':'Самостоятельный управленческий сеанс сотрудника пока не подключён. Для выдачи прав требуется обновлённый оригинальный T3.'}</p>
     </section>}
     <p className="muted">Имена показаны только по явно заданной связи плана и совпавшему исходному подключению. Подписанные полномочия проверяются отдельно.</p>
     <div className="actions">
       <button type="button" className="secondary" disabled={linkBusy||v.employeeOffset===0||phase==='READING'||grantPhase==='READING'} onClick={()=>void read(Math.max(0,v.employeeOffset-64))}>Предыдущие</button>
       <span>{v.employeeTotal?String(v.employeeOffset+1)+'–'+String(v.employeeOffset+v.eligibleEmployees.length)+' из '+String(v.employeeTotal):'0'}</span>
       <button type="button" className="secondary" disabled={linkBusy||v.employeeNextOffset===null||phase==='READING'||grantPhase==='READING'} onClick={()=>void read(v.employeeNextOffset)}>Следующие</button>
     </div>
   </div>}
   {linkNotice&&<p role="status">{linkNotice}</p>}
   <div className="actions"><button type="button" className="secondary" disabled={linkBusy} onClick={onOpenSeats}>Управление подключениями и местами</button></div>
 </section>;
}
