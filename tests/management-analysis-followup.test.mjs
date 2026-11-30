import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareManagementAnalysisFollowup,recheckManagementAnalysisFollowup,managementAnalysisReference,managementFollowupTaskText} from '../src/management-analysis-followup.mjs';
const H='a'.repeat(64);
function fixture(){
 const holder={organizationId:'org:factory',workspaceId:'workspace:factory',personId:'person:manager',
   contextId:'context:manager',contextEpoch:3,originalReadback:true,independentHolder:true,holderProofVerified:true,
   groupStates:{observe:'SIGNED_ACTIVE',issue:'SIGNED_ACTIVE'}};
 const binding={organizationId:holder.organizationId,workspaceId:holder.workspaceId,actorId:holder.personId,
   contextId:holder.contextId,contextEpoch:holder.contextEpoch};
 const view={status:'D3_HOLDER_READY',holder,taskAvailable:true,queueAvailable:true};
 const row={objectId:'company:analysis:'+H,eventId:'event:analysis',personId:'person:director',
   agentTaskId:'TASK-CHAT-'+'b'.repeat(24),resultId:'RES-analysis',contentSha256:'c'.repeat(64),
   sourceCount:2,title:'Согласовать объём закупки',titleTruncated:false};
 const data={...binding,schema:'IWXA_T3_COMPANY_MANAGEMENT_QUEUE/1',status:'CURRENT_LOCAL_READBACK',
   originalKernelReadback:true,signedReceiptVerified:false,completeOrganizationInventory:false,
   executionStateVerified:false,sourceDigest:H,managementAnalyses:{total:1,rows:[row]}};
 const calls=[];
 const invoke=async(command,args)=>{calls.push({command,args});return data;};
 const source=()=>prepareManagementAnalysisFollowup(view,data,row.objectId);
 return {view,holder,binding,row,data,calls,invoke,source};
}
test('verified original management document supplies a stable reference in an ordinary Task, not the document body',()=>{
 const f=fixture(),source=f.source(),ref=managementAnalysisReference(source);
 assert.equal(source.binding.actorId,f.holder.personId);
 assert.equal(source.row.personId,f.row.personId);
 const text=managementFollowupTaskText('  Проверить остаток и подготовить заказ.  ',source);
 assert.equal(text,'Проверить остаток и подготовить заказ.'+ref);
 for(const token of [f.holder.workspaceId,f.row.objectId,f.row.resultId,f.row.contentSha256])assert.ok(text.includes(token));
 assert.ok(!text.includes(f.row.title));assert.ok(!text.includes(f.row.personId));
 assert.equal(managementFollowupTaskText(' Обычное поручение ',null),'Обычное поручение');
 assert.throws(()=>managementFollowupTaskText(' ',source),/TASK_REQUIRED/);
 assert.equal(managementFollowupTaskText('Я'.repeat(10000-ref.length),source).length,10000);
 assert.throws(()=>managementFollowupTaskText('Я'.repeat(10001-ref.length),source),/TOO_LONG/);
 assert.ok(Object.isFrozen(source)&&Object.isFrozen(source.row));
});
test('the source must be on the exact current original page within both signed capabilities',()=>{
 for(const mutate of [
   f=>f.view.taskAvailable=false,f=>f.view.queueAvailable=false,f=>f.holder.groupStates.issue='HOLD',
   f=>f.holder.groupStates.observe='HOLD',f=>f.holder.holderProofVerified=false,
   f=>f.data.actorId='person:foreign',f=>f.data.workspaceId='workspace:foreign',
   f=>f.data.contextEpoch=4,f=>f.data.status='SOURCE_CHANGED',
   f=>f.data.originalKernelReadback=false,f=>f.data.signedReceiptVerified=true,
   f=>f.data.managementAnalyses.rows=[],f=>{f.data.managementAnalyses.rows.push(f.row);f.data.managementAnalyses.total=2;},
   f=>f.row.contentSha256='invalid',f=>f.row.sourceCount=9,f=>f.row.title='',
   f=>f.row.objectId='company:work:'+H,
 ]){
  const f=fixture();mutate(f);assert.throws(f.source,/CEN_ANALYSIS_FOLLOWUP_/);
 }
});
test('refresh before signing reads only the original queue, unaffected by unrelated source digest change',async()=>{
 const f=fixture(),source=f.source();f.data.sourceDigest='d'.repeat(64);
 assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),true);
 assert.deepEqual(f.calls,[{command:'center_management_holder_queue',args:{binding:f.binding,query:{}}}]);
});
test('changed or absent immutable record, unavailable rights and holder switch never permit continuation',async()=>{
 for(const mutate of [
   f=>f.row.contentSha256='d'.repeat(64),f=>f.row.resultId='RES-other',f=>f.row.eventId='event:other',
   f=>f.row.personId='person:other',f=>f.row.title='Изменённая цель',
   f=>{f.data.managementAnalyses={total:0,rows:[]};},
   f=>f.data.status='ACCESS_REQUIRED',f=>f.data.status='SOURCE_READ_HOLD',
   f=>f.holder.groupStates.observe='HOLD',f=>f.holder.contextEpoch=4,f=>f.view.taskAvailable=false
 ]){
  const f=fixture(),source=f.source();mutate(f);
  assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),false);
 }
});
test('a stale async readback after leaving the page cannot sign a new Task',async()=>{
 const f=fixture(),source=f.source();let active=true;
 assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,isCurrent:()=>active,invoke:async(...args)=>{
   const result=await f.invoke(...args);active=false;return result;
 }}),false);
 assert.equal(f.calls.length,1);
 assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,isCurrent:()=>active,invoke:f.invoke}),false);
 assert.equal(f.calls.length,1);
});
test('a different binding or fabricated successful page is not usable as a current source',async()=>{
 for(const mutate of [
  f=>f.data.contextId='context:foreign',f=>f.data.organizationId='org:foreign',
  f=>f.data.executionStateVerified=true,f=>f.data.managementAnalyses.total=2
 ]){
  const f=fixture(),source=f.source();mutate(f);
  await assert.rejects(()=>recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),/READBACK_REQUIRED/);
 }
});

test('document on the third page becomes a verified reference and is reread on that same page',async()=>{
 const f=fixture();f.data.managementAnalyses={total:29,offset:24,rows:Array.from({length:5},(_,i)=>({
   ...f.row,objectId:'company:analysis:'+String(i+1).padStart(64,'0'),eventId:'event:'+i,
   resultId:'RES-'+i,title:'Work '+i}))};
 const row=f.data.managementAnalyses.rows[4];
 const source=prepareManagementAnalysisFollowup(f.view,f.data,row.objectId);
 assert.equal(source.analysisOffset,24);
 assert.ok(managementFollowupTaskText('Prepare follow-up',source).includes(row.objectId));
 assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),true);
 assert.deepEqual(f.calls,[{command:'center_management_holder_queue',args:{binding:f.binding,query:{analysisOffset:24}}}]);
 // A page response cannot be substituted for the page that was selected.
 f.data.managementAnalyses.offset=12;f.data.managementAnalyses.total=17;
 await assert.rejects(()=>recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),/READBACK_REQUIRED/);
});
test('malformed offsets, incomplete pages and a shifted or lost source cannot start a follow-up',async()=>{
 for(const offset of [-12,1,13,24,1.5,'12']){
   const f=fixture();f.data.managementAnalyses.offset=offset;
   assert.throws(f.source,/READBACK_REQUIRED/);
 }
 const f=fixture();f.data.managementAnalyses.offset=12;f.data.managementAnalyses.total=13;
 const source=f.source();
 f.data.managementAnalyses.rows=[{...f.row,objectId:'company:analysis:'+'e'.repeat(64)}];
 assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),false);
 f.data.status='SOURCE_READ_HOLD';
 assert.equal(await recheckManagementAnalysisFollowup({view:f.view,source,invoke:f.invoke}),false);
});
