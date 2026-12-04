import {projectManagementTaskTargets} from './management-task-targets.mjs';
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const taskId=x=>typeof x==='string'&&/^task:[A-Za-z0-9-]{1,100}$/.test(x);
const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const same=(a,b)=>['organizationId','workspaceId','actorId','contextId','contextEpoch'].every(k=>a?.[k]===b?.[k]);
const cleanTitle=x=>typeof x==='string'&&x.length<=160?x:'';
const unique=(rows,key)=>new Set(rows.map(r=>r?.[key])).size===rows.length;
const validPage=(s,rows,n)=>s?.state==='READ'&&count(s.total)&&count(s.examined)&&s.examined===Math.min(s.total,16)&&
 s.complete===(s.examined===s.total)&&Array.isArray(rows)&&rows.length===n&&count(n)&&n<=s.examined;
const states=['PENDING','ACCEPTED','REJECTED'];
const order=(a,b)=>a<b?-1:a>b?1:0;
/** @typedef {{taskId:string,recipientId:string,taskRevisionId:string,packageSha256:string,title:string}} PeopleTask */
/** @typedef {{taskId:string,executorId:string,packageSha256:string,decisionState:'PENDING'|'ACCEPTED'|'REJECTED',title:string}} PeopleResult */
/** @typedef {{executorId:string,observedTasks:number,resultPresent:number,needsEvidenceReview:number}} WorkspacePerson */
/** @typedef {{executorId:string,tasks:PeopleTask[]|null,results:PeopleResult[]|null,corrections:PeopleTask[]|null,workspace:WorkspacePerson|null,target:import('./management-task-targets.mjs').TaskTarget|null}} PersonWork */
/** @typedef {{total:number,examined:number,complete:boolean,hold:number}} Coverage */
/** @typedef {{people:PersonWork[],departments:import('./management-department-context.mjs').DepartmentView|null,targets:{total:number,examined:number,truncated:boolean}|null,tasks:Coverage|null,results:Coverage|null,workspace:{total:number,offset:number,examined:number,ambiguous:number}|null}} PeopleView */
/** Read-only grouping of bounded original observations. No directory, role inference or delivery/execution claim.
 * @param {{view:any,overview:any,workspace?:any,corrections?:any,targets?:any}} options @returns {PeopleView|null} */
export function projectManagementPeople({view,overview,workspace,corrections,targets}){
 const h=view?.holder;
 if(view?.status!=='D3_HOLDER_READY'||h?.originalReadback!==true||h.independentHolder!==true||h.holderProofVerified!==true||
    ![h.organizationId,h.workspaceId,h.personId,h.contextId].every(id)||!count(h.contextEpoch))return null;
 const binding={organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,contextId:h.contextId,contextEpoch:h.contextEpoch};
 const action=overview?.actions,ts=overview?.tasks,rs=overview?.results;
 const actionBound=same(action?.binding,binding);
 const taskAvailable=actionBound&&view.taskAvailable===true&&view.taskInventoryAvailable===true&&h.groupStates?.issue==='SIGNED_ACTIVE';
 const resultAvailable=actionBound&&view.resultAvailable===true&&h.groupStates?.review==='SIGNED_ACTIVE';
 const t=taskAvailable&&validPage(ts,action.tasks,ts?.verified)&&count(ts.hold)&&ts.verified+ts.hold===ts.examined&&
   unique(action.tasks,'taskId')&&action.tasks.every(r=>taskId(r?.taskId)&&id(r.recipientId)&&r.recipientId!==binding.actorId&&hash(r.taskRevisionId)&&hash(r.packageSha256));
 const r=resultAvailable&&count(rs?.counts?.HOLD)&&validPage(rs,action.results,rs.examined-rs.counts.HOLD)&&
   unique(action.results,'packageSha256')&&action.results.every(x=>taskId(x?.taskId)&&id(x.executorId)&&x.executorId!==binding.actorId&&hash(x.packageSha256)&&states.includes(x.decisionState))&&
   states.every(s=>count(rs.counts[s])&&rs.counts[s]===action.results.filter(x=>x.decisionState===s).length);
 const w=workspace;
 const wValid=view.queueAvailable===true&&h.groupStates?.observe==='SIGNED_ACTIVE'&&same(w,binding)&&
   w?.schema==='IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1'&&w.status==='CURRENT_LOCAL_READBACK'&&w.originalKernelReadback===true&&
   w.signedReceiptVerified===false&&w.completeOrganizationInventory===false&&w.executionStateVerified===false&&hash(w.sourceDigest)&&
   count(w.executorTotal)&&count(w.executorOffset)&&(w.executorOffset===0||w.executorOffset<w.executorTotal)&&
   count(w.counts?.tasks)&&count(w.counts.ambiguousExecutorTasks)&&w.counts.ambiguousExecutorTasks<=w.counts.tasks&&
   w.counts.executors===w.executorTotal&&w.executorTotal<=w.counts.tasks-w.counts.ambiguousExecutorTasks&&
   Array.isArray(w.executors)&&w.executors.length===Math.min(16,w.executorTotal-w.executorOffset)&&unique(w.executors,'executorId')&&
   w.executors.every(p=>id(p?.executorId)&&count(p.observedTasks)&&p.observedTasks>0&&p.observedTasks<=w.counts.tasks&&
     count(p.resultPresent)&&count(p.needsEvidenceReview)&&p.resultPresent+p.needsEvidenceReview<=p.observedTasks);
 const targetPage=projectManagementTaskTargets(view,targets);
 if(!t&&!r&&!wValid&&!targetPage)return null;
 const taskRows=t?action.tasks:[],resultRows=r?action.results:[];
 const c=corrections;
 const correctionsValid=t&&r&&c?.checked===taskRows.length&&count(c.hold)&&count(c.withoutVerifiedReference)&&Array.isArray(c.rows)&&
   c.rows.length+c.hold+c.withoutVerifiedReference===c.checked&&unique(c.rows.map(x=>x?.task),'taskId')&&c.rows.every(x=>{
     const actual=taskRows.find(y=>y.taskId===x?.task?.taskId);
     return actual&&['recipientId','taskRevisionId','packageSha256'].every(k=>actual[k]===x.task[k])&&hash(x.originalResultHash);
   });
 const correctionIds=correctionsValid?new Set(c.rows.map(x=>x.task.taskId)):null;
 /** @type {Map<string,PersonWork>} */
 const groups=new Map();
 /** @param {string} executorId @returns {PersonWork} */
 const person=executorId=>{
   if(!groups.has(executorId))groups.set(executorId,{executorId,tasks:t?[]:null,results:r?[]:null,corrections:correctionIds?[]:null,workspace:null,target:null});
   return groups.get(executorId);
 };
 for(const row of taskRows){const p=person(row.recipientId),task={taskId:row.taskId,recipientId:row.recipientId,taskRevisionId:row.taskRevisionId,packageSha256:row.packageSha256,title:cleanTitle(row.title)};
   p.tasks?.push(task);if(correctionIds?.has(task.taskId))p.corrections?.push(task);}
 for(const row of resultRows){person(row.executorId).results?.push({taskId:row.taskId,executorId:row.executorId,packageSha256:row.packageSha256,decisionState:row.decisionState,title:cleanTitle(row.title)});}
 if(wValid)for(const p of w.executors)person(p.executorId).workspace={executorId:p.executorId,observedTasks:p.observedTasks,resultPresent:p.resultPresent,needsEvidenceReview:p.needsEvidenceReview};
 if(targetPage)for(const row of targetPage.rows)person(row.recipientId).target=row;
 const coverage=(s,hold)=>({total:s.total,examined:s.examined,complete:s.complete,hold});
 const people=[...groups.values()].sort((a,b)=>(b.results?.filter(x=>x.decisionState==='PENDING').length??0)-(a.results?.filter(x=>x.decisionState==='PENDING').length??0)||order(a.executorId,b.executorId));
 return {people,departments:targetPage?.departments??null,targets:targetPage?{total:targetPage.total,examined:targetPage.rows.length,truncated:targetPage.truncated}:null,tasks:t?coverage(ts,ts.hold):null,results:r?coverage(rs,rs.counts.HOLD):null,
   workspace:wValid?{total:w.executorTotal,offset:w.executorOffset,examined:w.executors.length,ambiguous:w.counts.ambiguousExecutorTasks}:null};
}

/** @typedef {{id:string,name:string,memberTotal:number,confirmedMembers:number,sharedMembers:number,tasks:number|null,results:{pending:number,accepted:number,rejected:number}|null,pendingRows:PeopleResult[]|null,corrections:number|null}} DepartmentWork */
/** Aggregate only verified recipients and records already read on the current pages. Units may overlap; their counts must never be added into an organization total.
 * @param {PeopleView} data @returns {DepartmentWork[]} */
export function projectManagementDepartmentWork(data){
 const units=data.departments?.units??[];
 const people=new Map(data.people.filter(p=>p.target?.recipientId===p.executorId).map(p=>[p.executorId,p]));
 const memberships=new Map();
 const confirmed=units.map(u=>({unit:u,ids:[...new Set(u.members.map(m=>m.executorId))].filter(id=>people.has(id))}));
 for(const {ids} of confirmed)for(const id of ids)memberships.set(id,(memberships.get(id)??0)+1);
 return confirmed.map(({unit,ids})=>{
   const members=ids.map(id=>/** @type {PersonWork} */(people.get(id)));
   const tasks=members.length&&data.tasks&&members.every(p=>p.tasks!==null)?members.reduce((n,p)=>n+(p.tasks?.length??0),0):null;
   const resultRows=members.length&&data.results&&members.every(p=>p.results!==null)?members.flatMap(p=>p.results??[]):null;
   const pendingRows=resultRows?.filter(r=>r.decisionState==='PENDING')??null;
   const corrections=members.length&&data.tasks&&data.results&&members.every(p=>p.corrections!==null)?members.reduce((n,p)=>n+(p.corrections?.length??0),0):null;
   return {id:unit.id,name:unit.name,memberTotal:unit.memberTotal,confirmedMembers:members.length,
     sharedMembers:ids.filter(id=>(memberships.get(id)??0)>1).length,tasks,
     pendingRows,results:resultRows?{pending:pendingRows?.length??0,
       accepted:resultRows.filter(r=>r.decisionState==='ACCEPTED').length,
       rejected:resultRows.filter(r=>r.decisionState==='REJECTED').length}:null,corrections};
 }).sort((a,b)=>(b.results?.pending??-1)-(a.results?.pending??-1));
}
