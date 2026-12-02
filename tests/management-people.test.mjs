import test from 'node:test';
import assert from 'node:assert/strict';
import {projectManagementPeople} from '../src/management-people.mjs';
const hash=n=>n.toString(16).padStart(64,'0');
function fixture(){
 const holder={organizationId:'org:one',workspaceId:'workspace:one',personId:'person:manager',contextId:'context:one',contextEpoch:2,
   originalReadback:true,independentHolder:true,holderProofVerified:true,groupStates:{issue:'SIGNED_ACTIVE',review:'SIGNED_ACTIVE',observe:'SIGNED_ACTIVE'}};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,taskInventoryAvailable:true,resultAvailable:true,queueAvailable:true};
 const task=(n,recipientId)=>({taskId:'task:'+n,recipientId,taskRevisionId:hash(n+10),packageSha256:hash(n+20),title:'Task '+n,private:'SECRET'});
 const result=(n,taskNo,executorId,decisionState)=>({taskId:'task:'+taskNo,executorId,packageSha256:hash(n+30),decisionState,title:'Result '+n,body:'SECRET'});
 const a='person:alice',b='person:bob',c='person:charlie',d='person:dana';
 const taskRows=[task(1,a),task(2,b),task(3,b)];
 const resultRows=[result(1,1,a,'ACCEPTED'),result(2,2,b,'PENDING'),result(3,2,b,'REJECTED'),result(4,8,c,'PENDING')];
 const overview={actions:{binding,tasks:taskRows,results:resultRows},tasks:{state:'READ',total:4,examined:4,complete:true,verified:3,hold:1},
   results:{state:'READ',total:20,examined:16,complete:false,counts:{PENDING:2,ACCEPTED:1,REJECTED:1,HOLD:12}}};
 const workspace={...binding,schema:'IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1',status:'CURRENT_LOCAL_READBACK',originalKernelReadback:true,
   signedReceiptVerified:false,completeOrganizationInventory:false,executionStateVerified:false,sourceDigest:hash(200),executorTotal:3,executorOffset:0,
   counts:{tasks:9,executors:3,ambiguousExecutorTasks:1},executors:[{executorId:a,observedTasks:2,resultPresent:1,needsEvidenceReview:1},
     {executorId:b,observedTasks:4,resultPresent:2,needsEvidenceReview:0},{executorId:d,observedTasks:2,resultPresent:1,needsEvidenceReview:0}]};
 const corrections={checked:3,hold:1,withoutVerifiedReference:1,rows:[{task:taskRows[1],originalResultHash:hash(300),observedResults:[]}]};
 const f={view,overview,workspace,corrections,holder,binding,taskRows,resultRows,a,b,c,d};
 f.read=extra=>projectManagementPeople({...f,...extra});return f;
}
test('join only exact executor identity across three observed sources and prioritize pending decisions',()=>{
 const f=fixture(),v=f.read();assert.deepEqual(v.people.map(x=>x.executorId),[f.b,f.c,f.a,f.d]);
 const [b,c,a,d]=v.people;assert.deepEqual([b.tasks.length,b.results.length,b.corrections.length,b.workspace.observedTasks],[2,2,1,4]);
 assert.deepEqual([c.tasks.length,c.results.length,c.workspace],[0,1,null]);
 assert.deepEqual([a.tasks.length,a.results.length,a.workspace.resultPresent],[1,1,1]);
 assert.deepEqual([d.tasks.length,d.results.length,d.workspace.observedTasks],[0,0,2]);
 assert.ok(!JSON.stringify(v).includes('SECRET'));assert.equal(v.workspace.ambiguous,1);
});
test('catalogues retain independent coverage including unread and held records',()=>{
 const f=fixture(),v=f.read();assert.deepEqual(v.tasks,{total:4,examined:4,complete:true,hold:1});
 assert.deepEqual(v.results,{total:20,examined:16,complete:false,hold:12});assert.deepEqual(v.workspace,{total:3,offset:0,examined:3,ambiguous:1});
 assert.equal(v.people.flatMap(p=>p.results).length,4);
});
test('rights independently hide their data and unavailable is not zero',()=>{
 const f=fixture();f.holder.groupStates.issue='HOLD';let v=f.read();assert.equal(v.tasks,null);assert.ok(v.people.every(p=>p.tasks===null&&p.corrections===null));
 f.holder.groupStates.review='HOLD';v=f.read();assert.equal(v.results,null);assert.ok(v.people.every(p=>p.results===null));
 f.holder.groupStates.observe='HOLD';assert.equal(f.read(),null);
});
test('foreign or stale context cannot leak previous source rows',()=>{
 const f=fixture();f.overview.actions.binding={...f.binding,contextEpoch:3};let v=f.read();assert.equal(v.tasks,null);assert.equal(v.results,null);assert.deepEqual(v.people.map(x=>x.executorId),[f.a,f.b,f.d]);
 f.workspace.actorId='person:other';assert.equal(f.read(),null);
 for(const field of ['originalReadback','independentHolder','holderProofVerified']){const g=fixture();g.holder[field]=false;assert.equal(g.read(),null);}
});
test('same task id across different executors or packages does not merge results',()=>{
 const f=fixture();f.resultRows[0].taskId='task:2';const v=f.read();assert.equal(v.people.find(p=>p.executorId===f.a).results.length,1);
 assert.equal(v.people.find(p=>p.executorId===f.b).results.length,2);
});
test('correction count only uses exact currently observed Task revision and package',()=>{
 const f=fixture();f.corrections.rows[0].task={...f.taskRows[1],taskRevisionId:hash(999)};
 assert.ok(f.read().people.every(p=>p.corrections===null));
 const g=fixture();assert.ok(g.read({corrections:null}).people.every(p=>p.corrections===null));
 g.corrections.checked=4;assert.ok(g.read().people.every(p=>p.corrections===null));
});
test('invalid task or result pages fail closed independently',()=>{
 for(const edit of [f=>f.taskRows[1].recipientId=f.holder.personId,f=>f.taskRows.push(f.taskRows[0]),f=>f.overview.tasks.verified=4]){
   const f=fixture();edit(f);assert.equal(f.read().tasks,null);assert.notEqual(f.read().results,null);}
 for(const edit of [f=>f.resultRows[0].decisionState='APPLIED',f=>f.resultRows[0].packageSha256=f.resultRows[1].packageSha256,f=>f.overview.results.counts.PENDING=3]){
   const f=fixture();edit(f);assert.equal(f.read().results,null);assert.notEqual(f.read().tasks,null);}
});
test('invalid or stale Workspace cannot add people or invented current execution counts',()=>{
 for(const edit of [f=>f.workspace.status='SOURCE_CHANGED',f=>f.workspace.executionStateVerified=true,f=>f.workspace.executors[0].resultPresent=3,
   f=>f.workspace.executors[1].executorId=f.a,f=>f.workspace.executorOffset=3,f=>f.workspace.counts.ambiguousExecutorTasks=10]){
   const f=fixture();edit(f);const v=f.read();assert.equal(v.workspace,null);assert.ok(!v.people.some(p=>p.executorId===f.d));assert.ok(v.people.every(p=>p.workspace===null));}
});
test('empty verified sources differ from missing sources, Workspace page absence is unknown',()=>{
 const f=fixture();f.overview.actions.tasks=[];f.overview.tasks={state:'READ',total:0,examined:0,complete:true,verified:0,hold:0};
 f.overview.actions.results=[];f.overview.results={state:'READ',total:0,examined:0,complete:true,counts:{PENDING:0,ACCEPTED:0,REJECTED:0,HOLD:0}};
 const v=f.read({workspace:null,corrections:null});assert.deepEqual(v.people,[]);assert.equal(v.tasks.total,0);assert.equal(v.results.total,0);assert.equal(v.workspace,null);
 assert.equal(f.read({overview:null,workspace:null}),null);
});
