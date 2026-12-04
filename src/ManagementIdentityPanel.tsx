import {useState} from 'react';
import type {IdentityProjection,IdentityLink} from './management-identity-links.mjs';
import type {projectDepartmentAppointments} from './management-department-scope.mjs';
type Props={data:IdentityProjection;appointments:ReturnType<typeof projectDepartmentAppointments>;busy:boolean;managementAvailable:boolean;
 onLink:(participantId:string,personId:string)=>void;onUnlink:(link:IdentityLink)=>void;onReadManagement:(personId:string)=>void};
const states={UNLINKED:'Связь не задана',ON_READ_PAGE:'Подключение найдено',ENROLLMENT_CHANGED:'Изменилось подключение',NOT_OBSERVED:'На прочитанной странице не найдено'};
export default function ManagementIdentityPanel({data,appointments,busy,managementAvailable,onLink,onUnlink,onReadManagement}:Props){
 const [contactId,setContactId]=useState(''),[personId,setPersonId]=useState(''),[unitId,setUnitId]=useState('');
 const contact=data.contacts.find(c=>c.participantId===contactId);
 const employee=data.employees.find(e=>e.personId===personId);
 const unit=data.units.find(u=>u.id===unitId);
 const members=unit?data.contacts.filter(c=>unit.participantIds.includes(c.participantId)):[];
 const linkedPeople=new Set(data.contacts.filter(c=>c.link).map(c=>c.link!.personId));
 const linkedEnrollments=new Set(data.contacts.filter(c=>c.link).map(c=>c.link!.enrollmentId));
 const available=data.employees.filter(e=>!linkedPeople.has(e.personId)&&!linkedEnrollments.has(e.enrollmentId));
 return <section className="nested-form" data-testid="management-identity-links">
   <h3>Подключения сотрудников по плану организации</h3>
   <p className="muted">Свяжите контакт с точно выбранным подключением T3 в этой рабочей области. Перед сохранением исходный реестр перечитывается. Связь хранится в плане, не является подписанным членством подразделения и не выдаёт права.</p>
   <div className="form-grid">
     <label>Контакт в организации<select value={contactId} disabled={busy} onChange={e=>{setContactId(e.target.value);setPersonId('');}}>
       <option value="">Выберите контакт</option>{data.contacts.map(c=><option key={c.participantId} value={c.participantId}>{c.name} · {states[c.status]}</option>)}
     </select></label>
     {contact&&!contact.link&&<label>Подключение T3<select value={personId} disabled={busy} onChange={e=>setPersonId(e.target.value)}>
       <option value="">Выберите исходную запись</option>{available.map(e=><option key={e.personId} value={e.personId}>{e.personId}</option>)}
     </select></label>}
   </div>
   {contact&&<p role="status">{contact.name}: {states[contact.status]}.</p>}
   {contact?.link?<div className="actions">
     <small style={{overflowWrap:'anywhere'}}>{contact.link.personId} · {contact.link.enrollmentId}</small>
     <button className="secondary" type="button" disabled={busy} onClick={()=>{if(window.confirm('Убрать только связь из плана? Подписанное подключение и права останутся неизменными.'))onUnlink(contact.link!);}}>Убрать связь</button>
   </div>:<button className="secondary" type="button" disabled={busy||!contact||!employee||!available.some(e=>e.personId===personId)}
     onClick={()=>onLink(contactId,personId)}>Связать с контактом</button>}
   {data.units.length>0&&<div className="nested-form">
     <h3>Подразделения по плану</h3>
     <label>Подразделение<select value={unitId} disabled={busy} onChange={e=>setUnitId(e.target.value)}>
       <option value="">Выберите подразделение</option>{data.units.map(u=><option key={u.id} value={u.id}>{u.name} ({u.participantIds.length})</option>)}
     </select></label>
     {unit&&<>
       <p className="muted">{unit.workspacePlanned?'Эта рабочая область указана в плане подразделения.':'Эта рабочая область не указана в плане подразделения.'} Подключения найдены на прочитанной странице: {members.filter(c=>c.status==='ON_READ_PAGE').length} из {members.length} контактов.</p>
       {members.map(c=><div className="simple-row" key={c.participantId}>
         <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{c.name}</strong><small>{states[c.status]}</small></div>
         {c.status==='ON_READ_PAGE'&&managementAvailable&&c.link&&<button className="secondary" type="button" disabled={busy} onClick={()=>onReadManagement(c.link!.personId)}>Проверить права</button>}
       </div>)}
       {!members.length&&<p className="muted">В плане нет непосредственно указанных сотрудников.</p>}
       <h4>Назначенные руководители</h4>
       {appointments.filter(a=>a.unitIds.includes(unit.id)).map(a=><div className="simple-row" key={a.appointmentId}>
         <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{a.name} · {a.title}</strong><small>{a.personId?'Подключение найдено на прочитанной странице':'Подключение руководителя не подтверждено на странице'}</small></div>
         {unit.workspacePlanned&&a.personId&&managementAvailable&&<button className="secondary" type="button" disabled={busy} onClick={()=>onReadManagement(a.personId!)}>Проверить права</button>}
       </div>)}
       {!appointments.some(a=>a.unitIds.includes(unit.id))&&<p className="muted">Руководители подразделения не назначены в плане.</p>}
       <p className="muted">Назначение в плане не выдаёт права и не ограничивает доступ к общей рабочей области.</p>
     </>}
   </div>}
 </section>;
}
