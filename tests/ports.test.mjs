import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,cpSync,mkdirSync,mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createDraftRepository} from '../runtime/t3-draft-repository.mjs';
import {createT3AdminPort} from '../runtime/t3-admin-port.mjs';
import {emptyDraft,applyDraftCommand} from '../src/organization.mjs';
import {empty as emptyAtlas,createProject,createItem,editItem} from '../vendor/atlas/src/core.mjs';
// Explicit contract doubles: these tests do not qualify signatures, T3 or native persistence.
function storeDouble() {let revision=0, bytes=null;return {read:()=>({revision,bytes}),write(expected,data){if(expected!==revision)throw Error('SUBJECT_CONCURRENT_REVISION');bytes=Buffer.from(data);return {revision:++revision};},close(){}};}
test('repository delegates commit and obtains same bytes on readback',()=>{const repo=createDraftRepository(storeDouble()),data=emptyDraft('2026-11-04T00:00:00Z');const saved=repo.save(data,0);assert.equal(saved.revision,1);assert.deepEqual(repo.load().draft,data);assert.throws(()=>repo.save(data,0),/CONCURRENT_REVISION/);});
test('failed write never reports persisted success',()=>{const repo=createDraftRepository({read:()=>({revision:0,bytes:null}),write(){throw Error('disk full');}});assert.throws(()=>repo.save(emptyDraft(),0),/disk full/);});
test('readback mismatch is visible',()=>{const repo=createDraftRepository({read:()=>({revision:0,bytes:null}),write:()=>({revision:1})});assert.throws(()=>repo.save(emptyDraft(),0),/READBACK_MISMATCH/);});
function runtimeDouble() {
 const calls=[];
 const state={product:'admin',organizationId:'org',workspaceId:'work',contextEpoch:1,personId:'person',
   packages:[],receipts:[],
   application:{status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',externalContextCoreApplied:false}};
 return {product:'admin',snapshot:()=>structuredClone(state),calls,state,
   decide(hash,options){
     calls.push([hash,options]);
     const receipt={acceptanceId:'c'.repeat(64),packageSha256:hash,
       acceptanceState:options.decision==='ACCEPT'?'ACCEPTED':'REJECTED'};
     state.receipts.push(receipt);
     return receipt;
   },
   receive(){calls.push('RECEIVE');state.packages.push('a'.repeat(64));return {transportReceipt:{state:'RECEIVED',packageSha256:'a'.repeat(64)},preview:{classification:'NEW_REVISION'}};},
   review(hash){calls.push('REVIEW');return {hash,acceptanceState:'PENDING'};},
   previewApplication(args){calls.push('PREVIEW_APPLICATION');return {args,writeAllowed:false};},
   decideApplication(){calls.push('DECIDE_APPLICATION');return {status:'APPLICATION_DECISION_RECORDED',writeAllowed:false};},
   commitApplication(){calls.push('COMMIT_APPLICATION');return {status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',externalContextCoreApplied:false};}
 };
}
const binding={organizationId:'org',workspaceId:'work',contextEpoch:1};
const PACKAGE_SHA='a'.repeat(64);
const TASK_REVISION='b'.repeat(64);
test('CEN02 chooses an existing original T3 employee with exact owner context readback',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 const person={id:'staff:real-one',name:'Employee',personId:'person:staff1',workspaceId:'other-work'};
 runtime.state.staff=[person];
 runtime.selectStaff=id=>{
   runtime.calls.push(['selectStaff',id]);
   runtime.state.selectedStaffId=id;
   runtime.state.personId=person.personId;
   runtime.state.workspaceId=person.workspaceId;
   runtime.state.contextEpoch++;
   return {staffId:id,contextEpoch:runtime.state.contextEpoch};
 };
 assert.throws(()=>port.selectStaff({staffId:'staff:nonexistent',binding}),
   /T3_STAFF_NOT_IN_OWNER/);
 assert.deepEqual(runtime.calls,[]);
 const selected=port.selectStaff({staffId:person.id,binding});
 assert.equal(selected.staffId,person.id);
 assert.equal(runtime.snapshot().workspaceId,person.workspaceId);
 assert.equal(runtime.snapshot().personId,person.personId);
 assert.deepEqual(runtime.calls,[['selectStaff',person.id]]);
 assert.throws(()=>port.selectStaff({staffId:person.id,binding}),/T3_CONTEXT_CHANGED/);
});
test('CEN02 does not claim employee selection when owner readback is missing',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.state.staff=[{id:'staff:1',personId:'person:staff',workspaceId:'work'}];
 runtime.selectStaff=id=>({staffId:id,contextEpoch:runtime.state.contextEpoch+1});
 assert.throws(()=>port.selectStaff({staffId:'staff:1',binding}),
   /T3_STAFF_SELECTION_READBACK_HOLD/);
 delete runtime.selectStaff;
 assert.throws(()=>port.selectStaff({staffId:'staff:1',binding}),
   /T3_STAFF_SELECTION_NOT_CONNECTED/);
});
test('CEN02 chooses a confirmed T3 operator without inventing role or private key',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.state.operators=[{id:'operator:one',name:'Manager',personId:'person:manager'}];
 runtime.state.selectedOperatorId='operator:old';
 runtime.selectOperator=id=>{
   runtime.calls.push(['selectOperator',id]);
   runtime.state.selectedOperatorId=id;
   runtime.state.contextEpoch++;
   return {operatorId:id,contextEpoch:runtime.state.contextEpoch};
 };
 assert.throws(()=>port.selectOperator({operatorId:'operator:unknown',binding}),
   /T3_OPERATOR_NOT_IN_OWNER/);
 assert.equal(runtime.calls.length,0);
 const receipt=port.selectOperator({operatorId:'operator:one',binding});
 assert.equal(receipt.operatorId,'operator:one');
 assert.equal(runtime.snapshot().selectedOperatorId,'operator:one');
 assert.deepEqual(runtime.calls,[['selectOperator','operator:one']]);
 assert.throws(()=>port.selectOperator({operatorId:'operator:one',binding}),
   /T3_CONTEXT_CHANGED/);
});
test('CEN02 never acknowledges an operator switch on stale or mismatched readback',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.state.operators=[{id:'operator:one',personId:'person:manager'}];
 runtime.selectOperator=id=>({operatorId:id,contextEpoch:runtime.state.contextEpoch+1});
 assert.throws(()=>port.selectOperator({operatorId:'operator:one',binding}),
   /T3_OPERATOR_SELECTION_READBACK_HOLD/);
 runtime.selectOperator=id=>{
   runtime.state.organizationId='foreign';
   runtime.state.selectedOperatorId=id;
   runtime.state.contextEpoch++;
   return {operatorId:id,contextEpoch:runtime.state.contextEpoch};
 };
 assert.throws(()=>port.selectOperator({operatorId:'operator:one',binding}),
   /T3_OPERATOR_SELECTION_READBACK_HOLD/);
});
test('CEN03 acceptance requires T3 durable receipt and does not imply application',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 const r=port.decide({packageSha256:PACKAGE_SHA,previewDigest:'preview',decision:'ACCEPT',binding});
 assert.equal(r.acceptanceState,'ACCEPTED');
 assert.equal(r.acceptanceId,'c'.repeat(64));
 assert.equal(runtime.calls.length,1);
 assert.deepEqual(runtime.calls[0],[PACKAGE_SHA,{previewDigest:'preview',decision:'ACCEPT',reason:''}]);
 assert.deepEqual(runtime.snapshot().receipts,[r]);
 assert.equal(r.applied,undefined);
});
test('CEN03 owner REJECT requires durable receipt, never implies application',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 const r=port.decide({packageSha256:PACKAGE_SHA,previewDigest:'preview',
   decision:'REJECT',reason:'wrong scope',binding});
 assert.equal(r.acceptanceState,'REJECTED');
 assert.equal(r.applied,undefined);
 assert.equal(runtime.calls.length,1);
});
test('CEN03 HOLD does not retry if owner returns decision missing from Store',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.decide=(hash,options)=>{
   runtime.calls.push([hash,options]);
   return {acceptanceId:'c'.repeat(64),packageSha256:hash,acceptanceState:'ACCEPTED'};
 };
 assert.throws(()=>port.decide({packageSha256:PACKAGE_SHA,previewDigest:'preview',
   decision:'ACCEPT',binding}),/T3_DECISION_STORE_READBACK_HOLD/);
 assert.equal(runtime.calls.length,1);
 assert.deepEqual(runtime.state.receipts,[]);
});
test('CEN03 refuses conflicting owner ACCEPT and REJECT receipts',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.decide=(hash,options)=>{
   runtime.calls.push([hash,options]);
   const accepted={acceptanceId:'c'.repeat(64),packageSha256:hash,acceptanceState:'ACCEPTED'};
   runtime.state.receipts.push(accepted,{acceptanceId:'d'.repeat(64),packageSha256:hash,acceptanceState:'REJECTED'});
   return accepted;
 };
 assert.throws(()=>port.decide({packageSha256:PACKAGE_SHA,previewDigest:'preview',
   decision:'ACCEPT',binding}),/T3_DECISION_STORE_READBACK_HOLD/);
 assert.equal(runtime.calls.length,1);
});
test('CEN03 rejects invalid package SHA and malformed owner decision receipt',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 assert.throws(()=>port.decide({packageSha256:'invalid',previewDigest:'preview',
   decision:'ACCEPT',binding}),/T3_PACKAGE_SHA_REQUIRED/);
 assert.equal(runtime.calls.length,0);
 runtime.decide=(hash,options)=>{
   runtime.calls.push([hash,options]);
   return {acceptanceId:'invalid',packageSha256:hash,acceptanceState:'ACCEPTED'};
 };
 assert.throws(()=>port.decide({packageSha256:PACKAGE_SHA,previewDigest:'preview',
   decision:'ACCEPT',binding}),/T3_DECISION_RECEIPT_UNCONFIRMED/);
 assert.equal(runtime.calls.length,1);
});
test('context switch prevents a stale decision',()=>{const runtime=runtimeDouble(),port=createT3AdminPort(runtime);runtime.state.contextEpoch++;assert.throws(()=>port.decide({decision:'ACCEPT',binding}),/CONTEXT_CHANGED/);assert.equal(runtime.calls.length,0);});
test('return for changes is not silently substituted with rejection',()=>{const runtime=runtimeDouble(),port=createT3AdminPort(runtime);assert.throws(()=>port.decide({decision:'CHANGES_REQUESTED',binding}),/RETURN_OPERATION_NOT_AVAILABLE/);assert.equal(runtime.calls.length,0);});
test('CEN02 receive and CEN03 review stay separate and never imply acceptance',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 assert.throws(()=>port.inspect({bytes:Buffer.from('synthetic'),binding}),/T3_PACKAGE_SHA_REQUIRED/);
 assert.equal(runtime.calls.length,0);
 const ownerReceipt=port.receive({bytes:Buffer.from('contract-double'),binding});
 assert.equal(ownerReceipt.transportReceipt.packageSha256,PACKAGE_SHA);
 assert.equal(ownerReceipt.transportReceipt.state,'RECEIVED');
 assert.equal(ownerReceipt.acceptanceState,undefined);
 assert.equal(runtime.calls.length,1);
 assert.equal(runtime.calls[0],'RECEIVE');
 const preview=port.inspect({packageSha256:ownerReceipt.transportReceipt.packageSha256,binding});
 assert.equal(preview.acceptanceState,'PENDING');
 assert.equal(runtime.calls.length,2);
 assert.deepEqual(runtime.calls.slice(0,2),['RECEIVE','REVIEW']);
});
test('CEN02 requires the owning T3 nested transport receipt, including duplicate readback',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 const duplicate={transportReceipt:{state:'RECEIVED',packageSha256:PACKAGE_SHA},
   preview:{classification:'DUPLICATE_ARCHIVE'}};
 runtime.state.packages.push(PACKAGE_SHA);
 runtime.receive=()=>duplicate;
 const received=port.receive({bytes:Buffer.from('synthetic signed carrier'),binding});
 assert.equal(received,duplicate);
 assert.equal(received.acceptanceState,undefined);
 runtime.receive=()=>({packageSha256:PACKAGE_SHA});
 assert.throws(()=>port.receive({bytes:Buffer.from('carrier'),binding}),/T3_RECEIPT_SHAPE_UNSUPPORTED/);
 runtime.receive=()=>({transportReceipt:{packageSha256:'not-sha256'}});
 assert.throws(()=>port.receive({bytes:Buffer.from('carrier'),binding}),/T3_RECEIPT_SHAPE_UNSUPPORTED/);
});
test('CEN02 holds a receipt when original owner quarantine has no matching carrier',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 let called=0;
 runtime.receive=()=>{called++;return {transportReceipt:{state:'RECEIVED',packageSha256:PACKAGE_SHA}};};
 assert.throws(()=>port.receive({bytes:Buffer.from('opaque .iwxa'),binding}),
   /T3_RECEIVE_STORE_READBACK_HOLD/);
 assert.equal(called,1,'a failed readback must not repeat receive');
 runtime.state.packages.push('0'.repeat(64));
 assert.throws(()=>port.receive({bytes:Buffer.from('opaque .iwxa'),binding}),
   /T3_RECEIVE_STORE_READBACK_HOLD/);
 assert.equal(called,2);
 runtime.state.packages=[PACKAGE_SHA];
 assert.equal(port.receive({bytes:Buffer.from('opaque .iwxa'),binding})
   .transportReceipt.packageSha256,PACKAGE_SHA);
 assert.equal(called,3);
});
test('CEN02 holds a receipt if operator or organization context changes during receive',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.receive=()=>{
   runtime.state.packages.push(PACKAGE_SHA);
   runtime.state.personId='person:other';
   return {transportReceipt:{state:'RECEIVED',packageSha256:PACKAGE_SHA}};
 };
 assert.throws(()=>port.receive({bytes:Buffer.from('carrier'),binding}),
   /T3_RECEIVE_STORE_READBACK_HOLD/);
 runtime.state.personId='person';
 runtime.receive=()=>{
   runtime.state.contextEpoch++;
   return {transportReceipt:{state:'RECEIVED',packageSha256:PACKAGE_SHA}};
 };
 assert.throws(()=>port.receive({bytes:Buffer.from('carrier'),binding}),
   /T3_CONTEXT_CHANGED/);
});
test('CEN03 application preview, explicit decision, commit and owner readback are distinct',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 const preview=port.previewApplication({acceptanceId:'accepted',revisionIds:['rev1'],binding});
 assert.equal(preview.writeAllowed,false);
 assert.deepEqual(runtime.calls,['PREVIEW_APPLICATION']);
 const decision=port.decideApplication({previewId:'preview-id',previewDigest:'preview-digest',binding});
 assert.equal(decision.status,'APPLICATION_DECISION_RECORDED');
 assert.deepEqual(runtime.calls,['PREVIEW_APPLICATION','DECIDE_APPLICATION']);
 const acceptanceId='c'.repeat(64),revisionId='d'.repeat(64),effectKey='e'.repeat(64);
 runtime.commitApplication=()=>{
   runtime.calls.push('COMMIT_APPLICATION');
   runtime.state.product='admin';
   runtime.state.application={
     status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',externalContextCoreApplied:false,
     records:[{organizationId:'org',workspaceId:'work',taskId:'task:qualified',
       taskRevisionId:TASK_REVISION,resultRevisionId:revisionId,
       acceptanceId,executorId:'person:employee',result:'Verified result'}],
     effects:[{effectKey,status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',journalStatus:'COMMITTED'}]
   };
   return {schema:'IWXA_T3_LOCAL_APPLICATION_EFFECT_RECEIPT/1',
     status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',effectKey,sourceAcceptanceId:acceptanceId,
     target:{consumerId:'IWXA_ADMIN_CENTER',processId:'admin.applied-results',
       subjectId:'org',workspaceId:'work'},
     journalStatus:'COMMITTED',action:'application.apply',externalContextCoreApplied:false};
 };
 const committed=port.commitApplication({previewId:'preview-id',previewDigest:'preview-digest',
   acceptanceId,revisionIds:[revisionId],binding});
 assert.equal(committed.status,'LOCAL_ENCRYPTED_STORE_CONFIRMED');
 assert.deepEqual(committed.verifiedReadback.verifiedRevisionIds,[revisionId]);
 assert.equal(committed.externalContextCoreApplied,false);
 assert.deepEqual(runtime.calls,['PREVIEW_APPLICATION','DECIDE_APPLICATION','COMMIT_APPLICATION']);
 assert.equal(port.applicationState({binding}).status,'LOCAL_ENCRYPTED_STORE_CONFIRMED');
});
test('stale organization context prevents receive, review and application commits',()=>{
 const runtime=runtimeDouble(),port=createT3AdminPort(runtime);
 runtime.state.contextEpoch=2;
 assert.throws(()=>port.receive({bytes:Buffer.from('test'),binding}),/T3_CONTEXT_CHANGED/);
 assert.throws(()=>port.inspect({packageSha256:PACKAGE_SHA,binding}),/T3_CONTEXT_CHANGED/);
 assert.throws(()=>port.commitApplication({previewId:'p',previewDigest:'d',binding}),/T3_CONTEXT_CHANGED/);
 assert.deepEqual(runtime.calls,[]);
});
test('without the owning application runtime Center cannot claim an applied result',()=>{
 const runtime=runtimeDouble();
 delete runtime.commitApplication;
 assert.throws(()=>createT3AdminPort(runtime).commitApplication({previewId:'p',previewDigest:'d',binding}),/T3_APPLY_NOT_CONNECTED/);
 assert.deepEqual(runtime.calls,[]);
});
test('wrong runtime cannot be bound',()=>assert.throws(()=>createT3AdminPort({product:'control'}),/ADMIN_RUNTIME_REQUIRED/));

function issueFixture() {
  let seq=0;
  const options={id:()=>`draft-${++seq}`,now:()=>'2026-11-04T12:00:00.000Z'};
  let state=emptyDraft(options.now()),act=command=>(state=applyDraftCommand(state,command,options));
  act({type:'CREATE_ORGANIZATION',name:'Manager'});
  const organizationId=state.activeOrganizationId;
  act({type:'ADD_WORKSPACE',organizationId,name:'Delivery'});
  act({type:'ADD_PARTICIPANT',organizationId,name:'Executor',roleLabel:'Staff'});
  act({type:'ADD_PARTICIPANT',organizationId,name:'Reviewer',roleLabel:'Lead'});
  const org=state.organizations[0],workspace=org.workspaces[0];
  const assignee=org.participants[0],reviewer=org.participants[1];
  const project=createProject(emptyAtlas(),{name:'Production plan',type:'business'});
  const work=createItem(project.state,project.id,{title:'Inspect goods'});
  const ref={projectId:project.id,workId:work.id,revision:String(work.state.revision)};
  act({type:'LINK_ATLAS_WORKSPACE',organizationId,workspaceId:workspace.id,
    atlasRef:{projectId:ref.projectId,revision:ref.revision}});
  act({type:'SAVE_ASSIGNMENT',organizationId,workspaceId:workspace.id,assigneeId:assignee.id,
    reviewerId:reviewer.id,title:'Inspect goods',description:'Check the quantity',
    criteria:'Signed inspection report',dueDate:'',atlasRef:ref});
  return {organization:state.organizations[0],assignment:state.organizations[0].assignments[0],
    observed:{organizationId,generation:'native-generation',snapshot:work.state},
    binding:{organizationId:'org',workspaceId:'work',contextEpoch:1,
      draftOrganizationId:organizationId,draftWorkspaceId:workspace.id,
      draftAssigneeId:assignee.id,draftReviewerId:reviewer.id,recipientId:'person'}};
}
function issuingRuntime() {
  const runtime=runtimeDouble();
  runtime.createTask=text=>{
    runtime.calls.push({type:'createTask',text});
    runtime.state.task={id:'task:owner',taskRevisionId:TASK_REVISION};
    runtime.state.contextEpoch++;
    return Buffer.from('contract-double-not-a-real-signature');
  };
  return runtime;
}
test('T3 task issue requires native Atlas work and exact plan revision',async()=>{
  const f=issueFixture(),r=issuingRuntime();
  const port=createT3AdminPort(r,{openAtlas:async id=>{assert.equal(id,f.organization.id);return f.observed;}});
  const issued=await port.issue(f);
  assert.equal(r.calls.length,1);
  assert.match(r.calls[0].text,/Atlas work:/);
  assert.equal(issued.taskId,'task:owner');
  assert.equal(issued.taskRevisionId,TASK_REVISION);
  assert.deepEqual(issued.atlasRef,f.assignment.atlasRef);
  assert.equal(issued.deliveryState,'NOT_CONFIRMED');
});

test('CEN02 signs an independent corporate Task without Atlas in an Atlas-linked Workspace',async()=>{
  const fixture=issueFixture(),runtime=issuingRuntime();
  const independent={...fixture.assignment,atlasRef:null};
  let atlasCalls=0;
  const port=createT3AdminPort(runtime,{openAtlas:async()=>{
    atlasCalls++;
    throw Error('ATLAS_SHOULD_NOT_BE_READ_FOR_INDEPENDENT_TASK');
  }});
  const signed=await port.issue({...fixture,assignment:independent});
  assert.equal(signed.taskId,'task:owner');
  assert.equal(signed.taskRevisionId,TASK_REVISION);
  assert.equal(signed.atlasRef,null);
  assert.equal(signed.deliveryState,'NOT_CONFIRMED');
  assert.ok(signed.bytes instanceof Uint8Array);
  assert.equal(atlasCalls,0);
  assert.equal(runtime.calls.length,1);
  assert.equal(runtime.calls[0].type,'createTask');
  assert.doesNotMatch(runtime.calls[0].text,/Atlas project:|Atlas work:/);
  assert.match(runtime.calls[0].text,/Acceptance criteria:/);
  // Parent Workspace still retains its original project reference.
  assert.equal(fixture.organization.workspaces[0].atlasRef.projectId,
    fixture.assignment.atlasRef.projectId);
  assert.equal(fixture.assignment.atlasRef.workId!=null,true);
});


test('CEN02 UI issue control does not require a work link for independent Task',()=>{
 const ui=readFileSync(new URL('../src/CorporatePanel.tsx',import.meta.url),'utf8');
 const source=ui.match(/data-testid="corporate-issue" disabled=\{([^}]+)\}/)?.[1]??'';
 assert.match(source,/!organization\.assignments\.some\(a=>a\.id===selected\)/);
 assert.doesNotMatch(source,/atlasRef|workId|projectId/,
  'Any Atlas binding required by the UI would hide valid generic T3 Task');
});


test('CEN02 generic corporate signing loads with NO Atlas source model installed',async()=>{
  // A genuine isolated source tree without vendor/atlas. This prevents
  // regression to static imports of Atlas from universal T3 Admin ports.
  const root=mkdtempSync(join(tmpdir(),'iwxa-cen02-no-atlas-'));
  try{
    for(const source of [
      'runtime/t3-admin-port.mjs','runtime/cen02-exchange.mjs',
      'runtime/cen03-review.mjs','runtime/cen03-applied-results.mjs',
      'src/organization.mjs','src/management-identity-links.mjs']){
      const destination=join(root,source);
      mkdirSync(join(destination,'..'),{recursive:true});
      cpSync(fileURLToPath(new URL('../'+source,import.meta.url)),destination);
    }
    const standalone=await import(pathToFileURL(
      join(root,'runtime/t3-admin-port.mjs')).href);
    const draft=issueFixture(),owner=issuingRuntime();
    const port=standalone.createT3AdminPort(owner);
    const signed=await port.issue({
      ...draft,assignment:{...draft.assignment,atlasRef:null}
    });
    assert.equal(signed.atlasRef,null);
    assert.equal(signed.taskId,'task:owner');
    assert.equal(signed.deliveryState,'NOT_CONFIRMED');
    assert.equal(owner.calls.filter(x=>x.type==='createTask').length,1);
  }finally{
    rmSync(root,{recursive:true,force:true});
  }
});

test('CEN02 no-Atlas Task still requires original actor/recipient and a real signer',async()=>{
  const fixture=issueFixture(),runtime=issuingRuntime();
  const independent={...fixture.assignment,atlasRef:null};
  const port=createT3AdminPort(runtime);
  await assert.rejects(()=>port.issue({...fixture,assignment:independent,
    binding:{...fixture.binding,recipientId:'foreign-person'}}),/T3_RECIPIENT_CHANGED/);
  await assert.rejects(()=>port.issue({...fixture,assignment:independent,
    binding:{...fixture.binding,draftAssigneeId:'foreign-assignee'}}),/T3_DRAFT_BINDING_CHANGED/);
  assert.equal(runtime.calls.length,0);
  delete runtime.createTask;
  await assert.rejects(()=>port.issue({...fixture,assignment:independent}),
    /T3_TASK_ISSUER_NOT_CONNECTED/);
  assert.equal(runtime.calls.length,0);
});

test('T3 task issue fails closed without native source or when organization changes',async()=>{
  const f=issueFixture(),r=issuingRuntime();
  await assert.rejects(()=>createT3AdminPort(r).issue(f),/T3_ATLAS_OWNER_READER_REQUIRED/);
  await assert.rejects(()=>createT3AdminPort(r,{openAtlas:async()=>({...f.observed,organizationId:'other'})}).issue(f),
    /T3_ATLAS_ORGANIZATION_MISMATCH/);
  assert.equal(r.calls.length,0);
});
test('T3 task issue rejects stale revision, missing work and project-only link',async()=>{
  const f=issueFixture(),r=issuingRuntime(),port=createT3AdminPort(r,{openAtlas:async()=>f.observed});
  await assert.rejects(()=>port.issue({...f,assignment:{...f.assignment,
    atlasRef:{...f.assignment.atlasRef,revision:'1'}}}),/T3_ATLAS_REVISION_CHANGED/);
  await assert.rejects(()=>port.issue({...f,assignment:{...f.assignment,
    atlasRef:{...f.assignment.atlasRef,workId:'missing'}}}),/T3_ATLAS_WORK_NOT_IN_SOURCE/);
  await assert.rejects(()=>port.issue({...f,assignment:{...f.assignment,
    atlasRef:{projectId:f.assignment.atlasRef.projectId,revision:f.assignment.atlasRef.revision}}}),
    /T3_ATLAS_WORK_BINDING_REQUIRED/);
  assert.equal(r.calls.length,0);
});
test('T3 issue rechecks context epoch after native I/O and keeps reviewer binding',async()=>{
  const f=issueFixture(),r=issuingRuntime();
  const port=createT3AdminPort(r,{openAtlas:async()=>{r.state.contextEpoch++;return f.observed;}});
  await assert.rejects(()=>port.issue(f),/T3_CONTEXT_CHANGED/);
  const second=issuingRuntime(),port2=createT3AdminPort(second,{openAtlas:async()=>f.observed});
  await assert.rejects(()=>port2.issue({...f,binding:{...f.binding,draftReviewerId:'other'}}),
    /T3_DRAFT_BINDING_CHANGED/);
  assert.equal(r.calls.length,0);assert.equal(second.calls.length,0);
});

test('U05 refuses signing when native Atlas changes after assignment was linked',async()=>{
 const f=issueFixture(),r=issuingRuntime();
 let current=f.observed;
 const port=createT3AdminPort(r,{openAtlas:async()=>current});
 const sourceRef=f.assignment.atlasRef;
 const updated=editItem(f.observed.snapshot,sourceRef.projectId,sourceRef.workId,{state:'done'});
 current={...current,snapshot:updated};
 await assert.rejects(()=>port.issue(f),/T3_ATLAS_REVISION_CHANGED/);
 assert.deepEqual(r.calls,[]);
 assert.equal(f.assignment.atlasRef.revision,sourceRef.revision);
 const fresh={...f,assignment:{...f.assignment,atlasRef:{...sourceRef,revision:String(updated.revision)}}};
 const issued=await port.issue(fresh);
 assert.equal(issued.atlasRef.revision,String(updated.revision));
 assert.equal(r.calls.filter(x=>x.type==='createTask').length,1);
});
test('CEN02 exports the exact previously signed Task from T3 taskBytes without reissuing',async()=>{
  const fixture=issueFixture(),owner=issuingRuntime(),carrier=Buffer.from('owner-signed-iwxa-carrier');
  owner.taskBytes=()=>{
    owner.calls.push({type:'taskBytes'});
    return carrier;
  };
  const port=createT3AdminPort(owner,{openAtlas:async()=>fixture.observed});
  const issued=await port.issue(fixture);
  assert.equal(owner.calls.filter(c=>c.type==='createTask').length,1);
  const exported=port.exportIssuedTask({taskId:issued.taskId,taskRevisionId:issued.taskRevisionId,binding:{
    ...fixture.binding,contextEpoch:owner.state.contextEpoch
  }});
  assert.deepEqual(exported.bytes,carrier);
  assert.equal(exported.taskRevisionId,TASK_REVISION);
  assert.equal(exported.deliveryState,'NOT_CONFIRMED');
  assert.equal(owner.calls.filter(c=>c.type==='taskBytes').length,1);
  assert.equal(owner.calls.filter(c=>c.type==='createTask').length,1);
});
test('CEN02 refuses a changed selected signed Task revision before reading carrier bytes',()=>{
  const fixture=issueFixture(),owner=issuingRuntime(),port=createT3AdminPort(owner);
  owner.state.task={id:'task:existing',taskRevisionId:TASK_REVISION};
  owner.taskBytes=()=>{owner.calls.push({type:'taskBytes'});return Buffer.from('carrier');};
  assert.throws(()=>port.exportIssuedTask({taskId:'task:existing',taskRevisionId:'0'.repeat(64),
    binding:fixture.binding}),/T3_SIGNED_TASK_REVISION_NOT_SELECTED/);
  assert.equal(owner.calls.length,0);
});
test('CEN02 refuses a missing T3 owner carrier operation, not a simulated exported file',()=>{
  const fixture=issueFixture(),owner=issuingRuntime(),port=createT3AdminPort(owner);
  owner.state.task={id:'task:existing',taskRevisionId:TASK_REVISION};
  assert.throws(()=>port.exportIssuedTask({taskId:'task:existing',taskRevisionId:TASK_REVISION,
    binding:fixture.binding}),/T3_SIGNED_TASK_EXPORT_NOT_CONNECTED/);
  assert.equal(owner.calls.length,0);
});
test('CEN02 refuses a malformed owner issuance result rather than marking it signed',async()=>{
  const fixture=issueFixture(),owner=issuingRuntime();
  owner.createTask=()=>({unsigned:'not an IWXA archive'});
  const port=createT3AdminPort(owner,{openAtlas:async()=>fixture.observed});
  await assert.rejects(()=>port.issue(fixture),/T3_SIGNED_TASK_CARRIER_REQUIRED/);
});

test('CEN02 independently rechecks applied Result in original owner Store before signing follow-up',async()=>{
 const f=issueFixture(),r=issuingRuntime();
 r.state.product='admin';
 r.state.application={status:'NOT_PRESENT',records:[],externalContextCoreApplied:false};
 r.state.organizationId=f.organization.id;r.state.workspaceId=f.assignment.workspaceId;
 const binding={...f.binding,organizationId:f.organization.id,workspaceId:f.assignment.workspaceId};
 const source={organizationId:f.organization.id,workspaceId:f.assignment.workspaceId,
   taskId:'task:prior',taskRevisionId:'c'.repeat(64),resultRevisionId:'d'.repeat(64),
   acceptanceId:'acceptance:prior'};
 const assignment={...f.assignment,sourceResultRef:source};
 const port=createT3AdminPort(r,{openAtlas:async()=>f.observed});
 await assert.rejects(()=>port.issue({...f,assignment,binding}),/T3_REUSED_RESULT_NOT_IN_DURABLE_STORE/);
 assert.equal(r.calls.length,0);
 r.state.application={status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',externalContextCoreApplied:false,
   records:[{...source,executorId:'staff',result:'Signed accepted report'}]};
 await port.issue({...f,assignment,binding});
 assert.match(r.calls[0].text,/Previously applied Result reference/);
 assert.equal(r.calls.filter(x=>x.type==='createTask').length,1);
});
test('CEN02 never signs continued task with foreign-organization source Result',async()=>{
 const f=issueFixture(),r=issuingRuntime(),port=createT3AdminPort(r,{openAtlas:async()=>f.observed});
 const source={organizationId:'foreign',workspaceId:f.assignment.workspaceId,taskId:'task:prior',
   taskRevisionId:'c'.repeat(64),resultRevisionId:'d'.repeat(64),acceptanceId:'acceptance:prior'};
 await assert.rejects(()=>port.issue({...f,assignment:{...f.assignment,sourceResultRef:source}}),
   /DRAFT_SOURCE_RESULT_SCOPE_CHANGED/);
 assert.equal(r.calls.length,0);
});

test('CEN03 cannot claim Apply from a commit receipt without matching owner Store/Journal readback',()=>{
 const owner=runtimeDouble(),port=createT3AdminPort(owner);
 const acceptanceId='c'.repeat(64),revisionId='d'.repeat(64),effectKey='e'.repeat(64);
 owner.commitApplication=()=>{
   owner.calls.push('COMMIT_APPLICATION');
   return {schema:'IWXA_T3_LOCAL_APPLICATION_EFFECT_RECEIPT/1',
     status:'LOCAL_ENCRYPTED_STORE_CONFIRMED',effectKey,sourceAcceptanceId:acceptanceId,
     target:{consumerId:'IWXA_ADMIN_CENTER',processId:'admin.applied-results',
       subjectId:'org',workspaceId:'work'},
     journalStatus:'COMMITTED',action:'application.apply',externalContextCoreApplied:false};
 };
 assert.throws(()=>port.commitApplication({previewId:'p',previewDigest:'v',
   acceptanceId,revisionIds:[revisionId],binding}),/POSTCOMMIT_READBACK_HOLD/);
 assert.deepEqual(owner.calls,['COMMIT_APPLICATION']);
});
test('CEN03 requires exact source IDs before asking T3 to apply',()=>{
 const owner=runtimeDouble(),port=createT3AdminPort(owner);
 assert.throws(()=>port.commitApplication({previewId:'p',previewDigest:'v',
   acceptanceId:'invalid',revisionIds:['d'.repeat(64)],binding}),/EXPECTED_SOURCE_REQUIRED/);
 assert.throws(()=>port.commitApplication({previewId:'p',previewDigest:'v',
   acceptanceId:'c'.repeat(64),revisionIds:[],binding}),/EXPECTED_SOURCE_REQUIRED/);
 assert.deepEqual(owner.calls,[]);
});
