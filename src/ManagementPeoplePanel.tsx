import {useState} from 'react';
import {projectManagementDepartmentWork,type PeopleView} from './management-people.mjs';
import type {TaskTarget} from './management-task-targets.mjs';
import {departmentRecipientLabel} from './management-department-context.mjs';
type Props={data:PeopleView;busy:boolean;workspaceDisabled:boolean;onOpenTask:(id:string)=>void;
 onOpenRecipient?:(target:TaskTarget)=>void;onOpenResult:(hash:string)=>void;onOpenWorkspacePerson:(id:string)=>void;onWorkspacePage:(offset:number)=>void};
const decisions={PENDING:'На приёмку',ACCEPTED:'Принят',REJECTED:'Отклонён'};
const page=(s:PeopleView['tasks'])=>s?`прочитано ${s.examined} из ${s.total}${s.hold?', не подтверждено: '+s.hold:''}`:'не подтверждён';
export default function ManagementPeoplePanel({data,busy,workspaceDisabled,onOpenTask,onOpenResult,onOpenWorkspacePerson,onWorkspacePage,onOpenRecipient}:Props){
 const [selectedId,setSelectedId]=useState('');
 const [unitId,setUnitId]=useState('');
 const unit=data.departments?.units.find(u=>u.id===unitId)??null;
 const departments=projectManagementDepartmentWork(data);
 const unitWork=departments.find(u=>u.id===unit?.id)??null;
 const candidates=unit?data.people.filter(p=>unit.members.some(m=>m.executorId===p.executorId)):data.people;
 const selected=candidates.find(p=>p.executorId===selectedId)??candidates[0];
 const personLabel=(personId:string)=>departmentRecipientLabel(data.departments,personId);
 const pending=selected?.results?.filter(r=>r.decisionState==='PENDING')??[];
 const accepted=selected?.results?.filter(r=>r.decisionState==='ACCEPTED')??[];
 const rejected=selected?.results?.filter(r=>r.decisionState==='REJECTED')??[];
 const corrections=new Set(selected?.corrections?.map(t=>t.taskId)??[]);
 const w=data.workspace;
 return <section className="card padded" data-testid="management-people-panel">
   <div className="section-head"><h2>Работа по сотрудникам</h2><small>В прочитанных данных: {data.people.length}</small></div>
   <p className="muted">Поручения: {page(data.tasks)}. Пакеты результатов: {page(data.results)}. Записи Workspace: {w?('исполнителей на странице '+w.examined+' из '+w.total):'источник не подтверждён'}.</p>
   <p className="muted">Получатели поручений: {data.targets?('прочитано '+data.targets.examined+' из '+data.targets.total):'не подтверждены'}. Список получателей не равнозначен штатному составу подразделения.</p>
   {w&&w.ambiguous>0&&<p className="muted">Работ с неоднозначным исполнителем: {w.ambiguous}. Они не отнесены к отдельным сотрудникам.</p>}
   {data.departments&&<div className="nested-form" data-testid="management-department-filter">
     <label>Подразделение<select value={unit?.id??''} disabled={busy} onChange={e=>{setUnitId(e.target.value);setSelectedId('');}}>
       <option value="">Все доступные исполнители</option>{departments.map(u=><option key={u.id} value={u.id}>{u.name} ({u.confirmedMembers}){u.results?.pending?' · на приёмку: '+u.results.pending:''}</option>)}
     </select></label>
     <small>Сведения из приглашения от {new Date(data.departments.observedAt).toLocaleString('ru-RU')}. Выбор подразделения не меняет полномочия.</small>
     {unitWork&&<div data-testid="management-department-work">
       <h3>{unitWork.name}: работа подразделения</h3>
       <p>Подтверждённые получатели: {unitWork.confirmedMembers} из {unitWork.memberTotal} связанных записей плана.</p>
       <dl className="v8-result-progress" aria-label="Сведения по подразделению на прочитанных страницах">
         <div><dt>Подписанные поручения</dt><dd>{unitWork.tasks??'Нет сведений'}</dd></div>
         <div><dt>Пакеты на приёмку / приняты / отклонены</dt><dd>{unitWork.results?unitWork.results.pending+' / '+unitWork.results.accepted+' / '+unitWork.results.rejected:'Нет сведений'}</dd></div>
         <div><dt>Поручения с проверенной ссылкой на доработку</dt><dd>{unitWork.corrections??'Не проверены'}</dd></div>
       </dl>
       <small>Только подтверждённые получатели и записи прочитанных страниц, не весь штат и не общая загрузка.{unitWork.sharedMembers?' Также входят в другие подразделения: '+unitWork.sharedMembers+'. Итоги подразделений нельзя складывать.':''}</small>
       {unitWork.pendingRows&&unitWork.pendingRows.length>0&&<details key={unitWork.id} data-testid="management-department-pending"><summary>Ожидают приёмки ({unitWork.pendingRows.length})</summary>
         {unitWork.pendingRows.map(r=><div className="simple-row" key={r.packageSha256}>
           <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{r.title||r.taskId}</strong><small>{personLabel(r.executorId)}</small></div>
           <button className="secondary" type="button" disabled={busy} onClick={()=>onOpenResult(r.packageSha256)}>Проверить</button>
         </div>)}
       </details>}
     </div>}
   </div>}
   {selected?<>
     <label>Исполнитель<select value={selected.executorId} disabled={busy} onChange={e=>setSelectedId(e.target.value)}>
       {candidates.map(p=><option key={p.executorId} value={p.executorId}>{personLabel(p.executorId)}{p.results?.some(r=>r.decisionState==='PENDING')?' (на приёмку: '+p.results.filter(r=>r.decisionState==='PENDING').length+')':''}</option>)}
     </select></label>
     <div key={selected.executorId} className="nested-form">
       {selected.target?<div className="actions"><span>Передача поручений подтверждена на момент чтения.</span>{onOpenRecipient&&<button type="button" className="primary" disabled={busy} onClick={()=>onOpenRecipient(selected.target!)}>Поручить работу</button>}</div>:<p className="muted">Право передачи поручения этому сотруднику на прочитанной странице не подтверждено.</p>}
       <dl className="v8-result-progress" aria-label="Сведения по выбранному сотруднику">
         <div><dt>Подписанные поручения на странице</dt><dd>{selected.tasks?.length??'Нет сведений'}</dd></div>
         <div><dt>Пакеты на приёмку / приняты / отклонены</dt><dd>{selected.results===null?'Нет сведений':pending.length+' / '+accepted.length+' / '+rejected.length}</dd></div>
         <div><dt>Поручения с проверенной ссылкой на доработку</dt><dd>{selected.corrections?.length??'Не проверены'}</dd></div>
       </dl>
       {selected.results!==null&&<details open={pending.length>0}><summary>Результаты ({selected.results.length})</summary>
         {selected.results.length===0&&<p className="muted">На прочитанной странице нет пакетов этого исполнителя.</p>}
         {[...pending,...rejected,...accepted].map(r=><div className="simple-row" key={r.packageSha256}>
           <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{r.title||r.taskId}</strong><small>{decisions[r.decisionState]}</small></div>
           <button className="secondary" type="button" disabled={busy} onClick={()=>onOpenResult(r.packageSha256)}>{r.decisionState==='PENDING'?'Проверить':'Открыть решение'}</button>
         </div>)}
       </details>}
       {selected.tasks!==null&&<details><summary>Поручения ({selected.tasks.length})</summary>
         {selected.tasks.length===0&&<p className="muted">На прочитанной странице нет поручений этому исполнителю.</p>}
         {selected.tasks.map(t=><div className="simple-row" key={t.taskId}>
           <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{t.title||t.taskId}</strong><small>{corrections.has(t.taskId)?'Подтверждённая ссылка на доработку':'Подписано'}</small></div>
           <button className="secondary" type="button" disabled={busy} onClick={()=>onOpenTask(t.taskId)}>Открыть</button>
         </div>)}
       </details>}
       <h3>Рабочие записи Workspace</h3>
       {selected.workspace?<><p>Работ: {selected.workspace.observedTasks}. С записью результата: {selected.workspace.resultPresent}. Требуют уточнения: {selected.workspace.needsEvidenceReview}.</p>
         <button className="secondary" type="button" disabled={busy||workspaceDisabled} onClick={()=>onOpenWorkspacePerson(selected.executorId)}>Показать работы сотрудника</button></>:<p className="muted">Сведения этого исполнителя на текущей странице Workspace не подтверждены.</p>}
     </div>
   </>:<p className="muted">{unit?'На прочитанной странице нет подтверждённых исполнителей этого подразделения.':'В подтверждённых прочитанных сведениях исполнители не найдены.'}</p>}
   {w&&w.total>16&&<div className="actions" aria-label="Страницы исполнителей Workspace">
     <button className="quiet" type="button" disabled={busy||workspaceDisabled||w.offset===0} onClick={()=>onWorkspacePage(Math.max(0,w.offset-16))}>Назад</button>
     <small>{w.offset+1}–{w.offset+w.examined} из {w.total}</small>
     <button className="quiet" type="button" disabled={busy||workspaceDisabled||w.offset+16>=w.total} onClick={()=>onWorkspacePage(w.offset+16)}>Далее</button>
   </div>}
   <p className="muted">Исполнители сопоставлены по исходному идентификатору, а не имени или должности. Это не штатный состав, загрузка Agent или показатель завершённости. Названия и подразделения, если они получены, отражают сведения из подписанного приглашения, а не полный актуальный штат.</p>
 </section>;
}
