import {useEffect,useState} from 'react';
import {MANAGEMENT_ACTIONS,MANAGEMENT_ROLES,managementRoleTemplate,managementUnitView} from './organization.mjs';

type Item={id:string;name:string};
export type ManagementUnit={id:string;name:string;parentId:string|null;participantIds:string[];workspaceIds:string[]};
type ScopeKind='ORGANIZATION'|'DEPARTMENT'|'WORKSPACE';
type ManagementRole=keyof typeof MANAGEMENT_ROLES;
export type ManagementAppointment={id:string;participantId:string;role:ManagementRole;title:string;
 scope:{kind:ScopeKind;ids:string[]};requestedActions:string[]};
export type ManagementPlan={units:ManagementUnit[];appointments:ManagementAppointment[]};
type Org={id:string;participants:Item[];workspaces:Item[];managementPlan?:ManagementPlan};
type Props={organization:Org;command:(value:unknown)=>boolean;onOpenPerson:(id:string)=>void;focusUnitId?:string|null;onEditingChange?:(editing:boolean)=>void};
const unitBlank=():ManagementUnit=>({id:'',name:'',parentId:null,participantIds:[],workspaceIds:[]});
const appointmentBlank=():ManagementAppointment=>({id:'',participantId:'',role:'DEPARTMENT_HEAD',
 title:MANAGEMENT_ROLES.DEPARTMENT_HEAD,scope:{kind:'DEPARTMENT',ids:[]},
 requestedActions:managementRoleTemplate('DEPARTMENT_HEAD')});
const toggle=(ids:string[],id:string)=>ids.includes(id)?ids.filter(v=>v!==id):[...ids,id];
function Checklist({label,items,selected,onChange}:{label:string;items:Item[];selected:string[];onChange:(ids:string[])=>void}){
 return <fieldset className="v8-management-options"><legend>{label}</legend>
  {items.length?items.map(item=><label key={item.id} className="v8-management-check">
    <input type="checkbox" checked={selected.includes(item.id)} onChange={()=>onChange(toggle(selected,item.id))}/>
    <span>{item.name}</span></label>):<p className="muted">Сначала добавьте соответствующие записи.</p>}
 </fieldset>;
}
export default function ManagementStructurePanel({organization,command,onOpenPerson,focusUnitId=null,onEditingChange}:Props){
 const plan=organization.managementPlan??{units:[],appointments:[]};
 const [unit,setUnit]=useState<ManagementUnit|null>(null);
 const [appointment,setAppointment]=useState<ManagementAppointment|null>(null);
 useEffect(()=>{
   const found=organization.managementPlan?.units.find(row=>row.id===focusUnitId);
   if(found){setAppointment(null);setUnit({...found,participantIds:[...found.participantIds],workspaceIds:[...found.workspaceIds]});}
 },[organization.id,focusUnitId]);
 const dirtyUnit=unit!==null&&JSON.stringify(unit)!==JSON.stringify(unit.id?plan.units.find(row=>row.id===unit.id):unitBlank());
 const dirtyAppointment=appointment!==null&&JSON.stringify(appointment)!==JSON.stringify(appointment.id?
   plan.appointments.find(row=>row.id===appointment.id):appointmentBlank());
 const hasDraft=dirtyUnit||dirtyAppointment;
 useEffect(()=>{onEditingChange?.(hasDraft);return()=>onEditingChange?.(false);},[hasDraft,onEditingChange]);
 const mayReplace=(dirty:boolean)=>!dirty||window.confirm('Закрыть редактор структуры без сохранения изменений?');
 const editUnit=(next:ManagementUnit)=>{
   if(!mayReplace(hasDraft))return;
   setAppointment(null);setUnit(next);
 };
 const editAppointment=(next:ManagementAppointment)=>{
   if(!mayReplace(hasDraft))return;
   setUnit(null);setAppointment(next);
 };
 const send=(value:Record<string,unknown>)=>command({...value,organizationId:organization.id});
 const names=(ids:string[],items:Item[])=>ids.map(id=>items.find(x=>x.id===id)?.name??id).join(', ');
 const scopeName=(ap:ManagementAppointment)=>ap.scope.kind==='ORGANIZATION'?'Вся организация':
   (ap.scope.kind==='DEPARTMENT'?'Подразделения: ':'Рабочие области: ')+
   names(ap.scope.ids,ap.scope.kind==='DEPARTMENT'?plan.units:organization.workspaces);
 const unitPath=(u:ManagementUnit)=>managementUnitView(organization,u.id)?.path??u.name;
 const insideEditedUnit=(candidate:ManagementUnit)=>{let current:ManagementUnit|undefined=candidate;
  while(current){if(current.id===unit?.id)return true;const parentId:string|null=current.parentId;
   current=plan.units.find(x=>x.id===parentId);}
  return false;
 };
 const changeRole=(role:ManagementRole)=>setAppointment(old=>old?{...old,role,
   title:MANAGEMENT_ROLES[role],requestedActions:managementRoleTemplate(role),
   scope:{kind:role==='DIRECTOR'||role==='ADMINISTRATOR'?'ORGANIZATION':'DEPARTMENT',ids:[]}}:null);
 return <section className="card padded v8-management-panel" data-testid="management-structure">
  <div className="section-head"><h2>Организация и управленческие назначения</h2><span className="status neutral">План структуры</span></div>
  <p className="muted">Подразделения, ответственность и запрашиваемые полномочия сохраняются вместе с организацией. Назначение должности не выдаёт подписанные права. Реальные допуски проверяет оригинальный T3.</p>
  <div className="section-head"><h3>Подразделения</h3><button className="secondary" type="button" onClick={()=>editUnit(unitBlank())}>Добавить подразделение</button></div>
  {plan.units.map(row=><div className="simple-row" key={row.id}>
    <div><strong>{unitPath(row)}</strong><small>{row.participantIds.length} сотрудников · {row.workspaceIds.length} рабочих областей</small>
      <small>{names(row.participantIds,organization.participants)||'Сотрудники не указаны'}</small></div>
    <button className="secondary" type="button" onClick={()=>editUnit({...row,participantIds:[...row.participantIds],workspaceIds:[...row.workspaceIds]})}>Изменить</button>
  </div>)}
  {!plan.units.length&&<p className="muted">Явная структура подразделений пока не задана. Рабочая область не считается отделом автоматически.</p>}
  {unit&&<form className="nested-form v8-management-form" onSubmit={e=>{e.preventDefault();
    if(send({type:'SAVE_MANAGEMENT_UNIT',unitId:unit.id||undefined,name:unit.name,parentId:unit.parentId,
       participantIds:unit.participantIds,workspaceIds:unit.workspaceIds}))setUnit(null);}}>
    <div className="section-head"><h3>{unit.id?'Изменить подразделение':'Новое подразделение'}</h3>
      <button className="quiet" type="button" onClick={()=>{if(mayReplace(dirtyUnit))setUnit(null);}}>Закрыть</button></div>
    <label>Название<input autoFocus required maxLength={160} value={unit.name} onChange={e=>setUnit({...unit,name:e.target.value})}/></label>
    <label>Вышестоящее подразделение<select value={unit.parentId??''} onChange={e=>setUnit({...unit,parentId:e.target.value||null})}>
      <option value="">Организация</option>{plan.units.filter(row=>!insideEditedUnit(row)).map(row=><option key={row.id} value={row.id}>{unitPath(row)}</option>)}</select></label>
    <Checklist label="Сотрудники" items={organization.participants} selected={unit.participantIds} onChange={ids=>setUnit({...unit,participantIds:ids})}/>
    <Checklist label="Рабочие области" items={organization.workspaces} selected={unit.workspaceIds} onChange={ids=>setUnit({...unit,workspaceIds:ids})}/>
    <div className="actions"><button className="primary">Сохранить подразделение</button>
      {unit.id&&<button className="secondary" type="button" onClick={()=>{if(window.confirm('Удалить подразделение из плана структуры?')&&send({type:'REMOVE_MANAGEMENT_UNIT',unitId:unit.id}))setUnit(null);}}>Удалить</button>}</div>
  </form>}
  <div className="section-head"><h3>Управленческие назначения</h3><button className="secondary" type="button" disabled={!organization.participants.length}
   onClick={()=>editAppointment(appointmentBlank())}>Добавить назначение</button></div>
  {plan.appointments.map(ap=><div className="simple-row" key={ap.id}>
   <div><strong>{organization.participants.find(p=>p.id===ap.participantId)?.name} · {ap.title}</strong>
    <small>{scopeName(ap)} · {ap.requestedActions.length} запрошенных действий</small><small>Права не выданы этим назначением</small></div>
   <div className="actions"><button className="secondary" type="button" onClick={()=>editAppointment({...ap,scope:{...ap.scope,ids:[...ap.scope.ids]},requestedActions:[...ap.requestedActions]})}>Изменить</button>
    <button className="secondary" type="button" onClick={()=>onOpenPerson(ap.participantId)}>Сотрудник</button></div>
  </div>)}
  {!plan.appointments.length&&<p className="muted">Укажите директора, администратора, заместителей и руководителей отделов. Один сотрудник может совмещать несколько назначений.</p>}
  {appointment&&<form className="nested-form v8-management-form" onSubmit={e=>{e.preventDefault();
   if(send({type:'SAVE_MANAGEMENT_APPOINTMENT',appointmentId:appointment.id||undefined,participantId:appointment.participantId,
     role:appointment.role,title:appointment.title,scope:appointment.scope,requestedActions:appointment.requestedActions}))setAppointment(null);}}>
    <div className="section-head"><h3>{appointment.id?'Изменить назначение':'Новое управленческое назначение'}</h3>
      <button className="quiet" type="button" onClick={()=>{if(mayReplace(dirtyAppointment))setAppointment(null);}}>Закрыть</button></div>
    <div className="form-grid">
      <label>Сотрудник<select required value={appointment.participantId} onChange={e=>setAppointment({...appointment,participantId:e.target.value})}><option value="">Выберите сотрудника</option>
       {organization.participants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <label>Шаблон роли<select value={appointment.role} onChange={e=>changeRole(e.target.value as ManagementRole)}>
       {Object.entries(MANAGEMENT_ROLES).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>
      <label>Название должности<input required maxLength={160} value={appointment.title} onChange={e=>setAppointment({...appointment,title:e.target.value})}/></label>
      <label>Область ответственности<select value={appointment.scope.kind} onChange={e=>setAppointment({...appointment,scope:{kind:e.target.value as ScopeKind,ids:[]}})}>
        <option value="ORGANIZATION">Вся организация</option><option value="DEPARTMENT">Выбранные подразделения</option><option value="WORKSPACE">Выбранные рабочие области</option></select></label>
    </div>
    {appointment.scope.kind!=='ORGANIZATION'&&<Checklist label="Область ответственности"
      items={appointment.scope.kind==='DEPARTMENT'?plan.units.map(u=>({id:u.id,name:unitPath(u)})):organization.workspaces}
      selected={appointment.scope.ids} onChange={ids=>setAppointment({...appointment,scope:{...appointment.scope,ids}})}/>}
    <Checklist label="Запрашиваемые полномочия" items={Object.entries(MANAGEMENT_ACTIONS).map(([id,name])=>({id,name}))}
     selected={appointment.requestedActions} onChange={ids=>setAppointment({...appointment,requestedActions:ids})}/>
    <p className="muted">Это подготовка назначения для директора или уполномоченного администратора. Сохранение не выдаёт grant и не меняет права программы.</p>
    <div className="actions"><button className="primary" disabled={!appointment.participantId||(appointment.scope.kind!=='ORGANIZATION'&&!appointment.scope.ids.length)}>Сохранить назначение</button>
     {appointment.id&&<button className="secondary" type="button" onClick={()=>{if(window.confirm('Удалить назначение из плана? Подписанные права этим не отзываются.')&&send({type:'REMOVE_MANAGEMENT_APPOINTMENT',appointmentId:appointment.id}))setAppointment(null);}}>Удалить из плана</button>}</div>
  </form>}
 </section>;
}
