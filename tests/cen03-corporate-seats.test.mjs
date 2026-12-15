import test from 'node:test';
import assert from 'node:assert/strict';
import {readOriginalSeatView,defaultOriginalEmployeeRosterChoice,prepareOriginalSeatCommand,readOriginalSeatChange,readOriginalSeatPolicy,readOriginalSeatCommandRecovery,seatIntentKey,readSeatIntent,saveSeatIntent,clearSeatIntent,prepareOriginalSeatDelivery,readOriginalSeatDelivery,reconcileOriginalSeatPageChoices,corporateSeatRouteStage,readOriginalEmployeeRegistryReceipt,observeOriginalEmployeeRegistry,originalSeatRegistryScopeMatches,prepareOriginalTeamRead,prepareOriginalManagementRead,readOriginalManagementGrantView,prepareOriginalManagementRightsRead,readOriginalManagementRightsView,prepareOriginalManagementRightsIssue,prepareOriginalManagementInvitationExport,readOriginalManagementInvitationReceipt,prepareOriginalDelegatedTaskData,readOriginalDelegatedTaskData}
 from '../runtime/cen03-corporate-seats.mjs';
const H='a'.repeat(64),org='org:one',ws='workspace:one';
const member={personId:'person:one',enrollmentId:'enrollment:one'};
const row={grantId:'grant:seat:one',personId:'person:two',enrollmentId:'enrollment:two',
 workGrantId:'grant:work:two',credentialKeyId:'key:two',lineageDigest:H,licenseDigest:H,
 status:'ACTIVE',reserved:true,expiresAt:'2030-01-01T00:00:00.000Z'};
const view=()=>({schema:'IWXA_T3_ORIGINAL_CORPORATE_SEAT_VIEW/1',organizationId:org,workspaceId:ws,
 originalReadback:true,productionActivation:false,registryDigest:H,licenseState:'VERIFIED_CAPACITY_CANDIDATE',
 licenseEvidenceDigest:H,seatPolicyReady:true,withinLimits:true,existingLineageMatches:true,
 reservedSeats:1,independentlyEnrolledEmployees:2,availableSeats:1,seatLimit:2,employeeLimit:5,
 overSeatLimit:0,overEmployeeLimit:0,assignmentTotal:1,assignmentOffset:0,assignmentNextOffset:null,
 eligibleEmployees:[{...member,reserved:false},{personId:row.personId,enrollmentId:row.enrollmentId,reserved:true}],
 employeeTotal:2,employeeOffset:0,employeeNextOffset:null,
 candidate:{licenseId:'license:one',lineageId:'lineage:one',lineageDigest:H,licenseDigest:H,
 seatLimit:2,employeeLimit:5,expiresAt:'2030-01-01T00:00:00.000Z',statusValidUntil:'2029-12-31T00:00:00.000Z'},assignments:[{...row}]});
const read=v=>readOriginalSeatView(v,org,ws);
test('only exact original organization and workspace projection is accepted',()=>{
 assert.equal(read(view()).reservedSeats,1);
 for(const bad of [{workspaceId:'workspace:two'},{organizationId:'org:two'},
  {originalReadback:false},{productionActivation:true},{availableSeats:5},{assignmentTotal:2},
  {registryDigest:'x'},{reservedSeats:0}]){
  assert.throws(()=>read({...view(),...bad}),/READBACK_INVALID/);
 }
});
test('only a unique employee from the complete original roster may be preselected',()=>{
 const manager='person:manager',v=read(view());
 assert.equal(defaultOriginalEmployeeRosterChoice(v,manager),'');
 assert.equal(defaultOriginalEmployeeRosterChoice(v,row.personId),member.personId);
 const unique=read({...view(),employeeTotal:1,eligibleEmployees:[{...member,reserved:false}]});
 assert.equal(defaultOriginalEmployeeRosterChoice(unique,manager),member.personId);
 assert.equal(defaultOriginalEmployeeRosterChoice(unique,member.personId),'');
 assert.equal(defaultOriginalEmployeeRosterChoice({...unique,employeeOffset:64,employeeTotal:65},manager),'');
 assert.equal(defaultOriginalEmployeeRosterChoice({...unique,employeeNextOffset:64,employeeTotal:65},manager),'');
 assert.equal(defaultOriginalEmployeeRosterChoice({...unique,originalReadback:false},manager),'');
 assert.equal(defaultOriginalEmployeeRosterChoice(null,manager),'');
});
test('paging only one original seat list preserves verified visible choices in the other list',()=>{
 const base=view();
 const employees=[...base.eligibleEmployees,...Array.from({length:63},(_,i)=>({
  personId:'person:extra-'+i,enrollmentId:'enrollment:extra-'+i,reserved:false
 }))];
 const assignments=[...base.assignments,...Array.from({length:64},(_,i)=>({
  ...row,grantId:'grant:seat:history-'+i,status:'REVOKED',reserved:false
 }))];
 const before=read({...base,independentlyEnrolledEmployees:65,employeeLimit:100,
  candidate:{...base.candidate,employeeLimit:100},employeeTotal:65,employeeNextOffset:64,
  eligibleEmployees:employees.slice(0,64),assignmentTotal:65,assignmentNextOffset:64,
  assignments:assignments.slice(0,64)});
 const ids=[row.grantId,member.personId,row.personId];
 assert.deepEqual(reconcileOriginalSeatPageChoices(before,before,...ids),
  {source:row.grantId,employee:member.personId,delivery:row.personId});
 const rosterTail=read({...before,employeeOffset:64,employeeNextOffset:null,eligibleEmployees:employees.slice(64)});
 assert.deepEqual(reconcileOriginalSeatPageChoices(before,rosterTail,...ids),
  {source:row.grantId,employee:'',delivery:''});
 const assignmentTail=read({...before,assignmentOffset:64,assignmentNextOffset:null,assignments:assignments.slice(64)});
 assert.deepEqual(reconcileOriginalSeatPageChoices(before,assignmentTail,...ids),
  {source:'',employee:member.personId,delivery:row.personId});
 for(const changed of [{registryDigest:'b'.repeat(64)},{licenseEvidenceDigest:null},
  {organizationId:'org:other'},{workspaceId:'workspace:other'},{originalReadback:false}])
  assert.deepEqual(reconcileOriginalSeatPageChoices(before,{...before,...changed},...ids),
   {source:'',employee:'',delivery:''});
 const changedRow={...before,eligibleEmployees:[{...member,enrollmentId:'enrollment:new',reserved:false}]};
 assert.deepEqual(reconcileOriginalSeatPageChoices(before,changedRow,...ids),
  {source:row.grantId,employee:'',delivery:''});
});
test('assign and transfer bind exact registry, commercial digest, and enrolled person',()=>{
 const v=read(view());
 const a=prepareOriginalSeatCommand(v,'ASSIGN','seat:one',member);
 assert.deepEqual(a,{confirmed:true,kind:'ASSIGN',commandId:'seat:one',expectedRegistryDigest:H,
  expectedLicenseDigest:H,employeePersonId:member.personId,enrollmentId:member.enrollmentId,fromGrantId:null});
 assert.equal(prepareOriginalSeatCommand(v,'TRANSFER','seat:two',member,row.grantId).fromGrantId,row.grantId);
 assert.throws(()=>prepareOriginalSeatCommand(v,'ASSIGN','seat:one',null),/NOT_AVAILABLE/);
 assert.throws(()=>prepareOriginalSeatCommand(v,'ASSIGN','seat:one',{personId:row.personId,enrollmentId:row.enrollmentId}),/NOT_AVAILABLE/);
 assert.throws(()=>prepareOriginalSeatCommand(v,'TRANSFER','seat:one',member,'grant:other'),/SOURCE_REQUIRED/);
});
test('release remains available without an active license and no new employee identity is sent',()=>{
 const v=read({...view(),licenseState:'LICENSE_SOURCE_UNAVAILABLE',licenseEvidenceDigest:null,
  candidate:null,availableSeats:0,seatLimit:null,employeeLimit:null,overSeatLimit:null,overEmployeeLimit:null,
  withinLimits:false,existingLineageMatches:false});
 const r=prepareOriginalSeatCommand(v,'RELEASE','seat:release',member,row.grantId);
 assert.equal(r.employeePersonId,null);assert.equal(r.enrollmentId,null);assert.equal(r.expectedLicenseDigest,null);
 assert.throws(()=>prepareOriginalSeatCommand(v,'ASSIGN','seat:a',member),/NOT_AVAILABLE/);
});
test('policy and seat results require exact native receipt; unknown cannot be marked committed',()=>{
 const v=read(view()),a=prepareOriginalSeatCommand(v,'ASSIGN','seat:one',member);
 const receipt={originalReadback:true,outcome:'COMMITTED',commandId:a.commandId,
  grantId:'grant:seat:new',releasedGrantId:null,view:v};
 assert.equal(readOriginalSeatChange(receipt,a,org,ws),v);
 assert.throws(()=>readOriginalSeatChange({...receipt,commandId:'seat:other'},a,org,ws),/OUTCOME_UNKNOWN/);
 assert.throws(()=>readOriginalSeatChange({...receipt,originalReadback:false},a,org,ws),/OUTCOME_UNKNOWN/);
 assert.equal(readOriginalSeatPolicy({originalReadback:true,outcome:'ENABLED',view:v},org,ws),v);
 assert.throws(()=>readOriginalSeatPolicy({originalReadback:true,outcome:'ENABLED',
  view:{...v,seatPolicyReady:false,availableSeats:0}},org,ws),/OUTCOME_UNKNOWN/);
});
test('old policy, over-capacity and non-reserved history cannot authorize new assignment',()=>{
 const v=read({...view(),seatPolicyReady:false,availableSeats:0});
 assert.throws(()=>prepareOriginalSeatCommand(v,'ASSIGN','seat:a',member),/NOT_AVAILABLE/);
 const over=read({...view(),candidate:{...view().candidate,seatLimit:0},seatLimit:0,
  overSeatLimit:1,withinLimits:false,availableSeats:0});
 assert.throws(()=>prepareOriginalSeatCommand(over,'TRANSFER','seat:a',member,row.grantId),/NOT_AVAILABLE/);
 assert.equal(prepareOriginalSeatCommand(over,'RELEASE','seat:r',null,row.grantId).fromGrantId,row.grantId);
});

test('verified roster selection and uncertain command recovery require exact original scope',()=>{
 const v=read(view()),a=prepareOriginalSeatCommand(v,'ASSIGN','seat:recovery',member);
 assert.throws(()=>read({...view(),eligibleEmployees:[{...member,reserved:true},{personId:row.personId,enrollmentId:row.enrollmentId,reserved:true}]}),/READBACK_INVALID/);
 assert.throws(()=>prepareOriginalSeatCommand(v,'ASSIGN','seat:bad',{...member,enrollmentId:'enrollment:wrong'}),/NOT_AVAILABLE/);
 const recovered={outcome:'ALREADY_COMMITTED',commandId:a.commandId,originalReadback:true,
  automaticRetryAllowed:false,grantId:'grant:seat:received',releasedGrantId:null,view:v};
 assert.equal(readOriginalSeatCommandRecovery(recovered,a,org,ws).outcome,'ALREADY_COMMITTED');
 const absent={...recovered,outcome:'NOT_COMMITTED',grantId:null};
 assert.equal(readOriginalSeatCommandRecovery(absent,a,org,ws).outcome,'NOT_COMMITTED');
 assert.throws(()=>readOriginalSeatCommandRecovery({...absent,view:{...v,registryDigest:'b'.repeat(64)}},a,org,ws),/OUTCOME_UNKNOWN/);
 assert.equal(readOriginalSeatCommandRecovery({...absent,outcome:'OUTCOME_UNKNOWN'},a,org,ws).outcome,'OUTCOME_UNKNOWN');
 assert.throws(()=>readOriginalSeatCommandRecovery({...recovered,automaticRetryAllowed:true},a,org,ws),/OUTCOME_UNKNOWN/);
});

test('pending UI intent persists across remounts, isolates actors, and never overwrites unknown command',()=>{
 const values=new Map(),storage={getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
 const key=seatIntentKey(org,ws,'person:manager'),other=seatIntentKey(org,ws,'person:other');
 const a=prepareOriginalSeatCommand(read(view()),'ASSIGN','seat:uncertain',member);
 assert.equal(readSeatIntent(storage,key),null);saveSeatIntent(storage,key,a);
 assert.deepEqual(readSeatIntent(storage,key),a);assert.equal(readSeatIntent(storage,other),null);
 assert.throws(()=>saveSeatIntent(storage,key,{...a,commandId:'seat:second'}),/ALREADY_PENDING/);
 assert.throws(()=>clearSeatIntent(storage,key,{...a,commandId:'seat:other'}),/CHANGED/);
 assert.throws(()=>saveSeatIntent(storage,other,{...a,employeePersonId:null}),/INTENT_INVALID/);
 clearSeatIntent(storage,key,a);assert.equal(readSeatIntent(storage,key),null);
 storage.setItem(key,'{"confirmed":true}');assert.throws(()=>readSeatIntent(storage,key),/INTENT_INVALID/);
});

test('seat delivery uses existing signed invitation export for both reserved and unreserved enrolled employees',()=>{
 const v=read(view());
 for(const employee of v.eligibleEmployees){
  const request=prepareOriginalSeatDelivery(v,employee.personId);
  assert.deepEqual(request,{employeePersonId:employee.personId,enrollmentId:employee.enrollmentId});
  const receipt={schema:'IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1',
   state:'SIGNED_INVITATION_EXPORTED_NOT_DELIVERED',employeePersonId:employee.personId,
   recipientId:employee.personId,enrollmentId:employee.enrollmentId,workspaceId:ws,
   originalSigned:true,originalKernelReadback:true,invitationDelivered:false,
   automaticTransfer:false,statusSequence:5,packageSha256:H,bytes:300};
  assert.equal(readOriginalSeatDelivery(receipt,request,ws).invitationDelivered,false);
  for(const change of [{recipientId:'person:foreign'},{enrollmentId:'enrollment:foreign'},
   {workspaceId:'workspace:foreign'},{invitationDelivered:true},{originalSigned:false},
   {originalKernelReadback:false},{automaticTransfer:true},{packageSha256:'x'}]){
   assert.throws(()=>readOriginalSeatDelivery({...receipt,...change},request,ws),/DELIVERY_READBACK_INVALID/);
  }
  assert.equal(readOriginalSeatDelivery({status:'CANCELLED'},request,ws),null);
 }
 assert.throws(()=>prepareOriginalSeatDelivery(v,'person:foreign'),/DELIVERY_EMPLOYEE_REQUIRED/);
 assert.throws(()=>prepareOriginalSeatDelivery({...v,originalReadback:false},member.personId),/DELIVERY_SCOPE_INVALID/);
});

test('seat route automatically selects only a read-only next stage from the existing native owner',()=>{
 const route=(snapshot,more={})=>corporateSeatRouteStage({nativeHost:true,ownerReadFailed:false,d3Ready:true,snapshot,...more});
 assert.equal(route({}, {nativeHost:false}),'NATIVE_REQUIRED');
 assert.equal(route({}, {ownerReadFailed:true}),'OWNER_READ_FAILED');
 assert.equal(route({}, {d3Ready:false}),'CONNECT_ORGANIZATION');
 assert.equal(route({}),'KERNEL_UNAVAILABLE');
 assert.equal(route({originalSignedWorkspaceAvailable:true}),'OPEN_WORKSPACE');
 assert.equal(route({originalSignedWorkspaceAvailable:true,d3EmployeeRegistryReadbackAvailable:true}),'READ_REGISTRY');
 assert.equal(route({d3EmployeeEnrollmentAvailable:true}),'SEAT_CONTRACT_UNAVAILABLE');
 assert.equal(route({d3EmployeeCorporateSeatsAvailable:true}),'KERNEL_UNAVAILABLE');
 assert.equal(route({d3EmployeeEnrollmentAvailable:true,d3EmployeeCorporateSeatsAvailable:true}),'SEATS');
});
test('cold registry read distinguishes exact signed registry from genuine absence; never authorizes a replay',()=>{
 const receipt={schema:'IWXA_T3_ORIGINAL_EMPLOYEE_REGISTRY_READBACK/1',state:'ORIGINAL_KERNEL_REGISTRY_CONFIRMED',
  organizationId:org,workspaceId:ws,originalReadback:true,originalKernel:true,
  signatureVerified:true,automaticRetryAllowed:false};
 assert.equal(readOriginalEmployeeRegistryReceipt(receipt,org,ws),'CONFIRMED');
 const missing={...receipt,state:'ORIGINAL_KERNEL_REGISTRY_NOT_FOUND',signatureVerified:false};
 assert.equal(readOriginalEmployeeRegistryReceipt(missing,org,ws),'NOT_FOUND');
 for(const bad of [{workspaceId:'workspace:other'},{organizationId:'org:other'},
  {originalReadback:false},{originalKernel:false},{automaticRetryAllowed:true},
  {state:'ORIGINAL_KERNEL_REGISTRY_NOT_FOUND'},{signatureVerified:false}]){
  assert.throws(()=>readOriginalEmployeeRegistryReceipt({...receipt,...bad},org,ws),/READBACK_INVALID/);
 }
});

const scope={organizationId:org,workspaceId:ws,actorId:'person:manager',contextId:'context:one',contextEpoch:7};
const owner=(attached=true,extra={})=>({status:'D3_OWNER_READY',snapshot:{product:'admin',...scope,
 d3RecipientAvailable:true,productionActivation:false,T3_READY:false,originalSignedWorkspaceAvailable:true,
 d3EmployeeRegistryReadbackAvailable:attached,...extra}});
const registryReceipt=state=>({schema:'IWXA_T3_ORIGINAL_EMPLOYEE_REGISTRY_READBACK/1',state,
 organizationId:org,workspaceId:ws,originalReadback:true,originalKernel:true,
 signatureVerified:state==='ORIGINAL_KERNEL_REGISTRY_CONFIRMED',automaticRetryAllowed:false});
test('original registry recovery waits for attachment and verified Workspace, without writes or arbitrary sleeps',async()=>{
 const events=[],owners=[owner(false),owner(),owner()];
 const receipts=[registryReceipt('ORIGINAL_KERNEL_WORKSPACE_NOT_READY'),registryReceipt('ORIGINAL_KERNEL_REGISTRY_NOT_FOUND')];
 const state=await observeOriginalEmployeeRegistry({scope,isCurrent:()=>true,
  readOwner:async()=>{events.push('state');return owners.shift()},
  readRegistry:async()=>{events.push('registry-read');return receipts.shift()},
  wait:async()=>{events.push('wait')},maxReads:3});
 assert.equal(state,'NOT_FOUND');
 assert.deepEqual(events,['state','wait','state','registry-read','wait','state','registry-read']);
 assert.equal(readOriginalEmployeeRegistryReceipt(registryReceipt('ORIGINAL_KERNEL_WORKSPACE_NOT_READY'),org,ws),'WORKSPACE_NOT_READY');
});
test('cold registry recovery confirms the exact scope and stops after a single valid receipt',async()=>{
 let reads=0;
 assert.equal(await observeOriginalEmployeeRegistry({scope,isCurrent:()=>true,
  readOwner:async()=>owner(),readRegistry:async()=>{reads++;return registryReceipt('ORIGINAL_KERNEL_REGISTRY_CONFIRMED')},
  wait:async()=>assert.fail('unexpected retry')}),'CONFIRMED');
 assert.equal(reads,1);
 for(const bad of [{contextEpoch:8},{contextId:'context:other'},{workspaceId:'workspace:other'},{actorId:'person:other'},{organizationId:'org:other'}]){
  assert.equal(originalSeatRegistryScopeMatches(owner(true,bad),scope),false);
  await assert.rejects(observeOriginalEmployeeRegistry({scope,isCurrent:()=>true,readOwner:async()=>owner(true,bad),
   readRegistry:async()=>assert.fail('foreign read'),wait:async()=>assert.fail('foreign retry')}),/SCOPE_CHANGED/);
 }
});
test('read-only recovery stops on error, cancellation and bounded timeout without classifying them as missing',async()=>{
 let calls=0,active=true;
 const base={scope,isCurrent:()=>active,readOwner:async()=>owner(),wait:async()=>{}};
 await assert.rejects(observeOriginalEmployeeRegistry({...base,readRegistry:async()=>{calls++;throw Error('permission_denied')}}),/permission_denied/);
 assert.equal(calls,1);
 assert.equal(await observeOriginalEmployeeRegistry({...base,readRegistry:async()=>{active=false;return registryReceipt('ORIGINAL_KERNEL_REGISTRY_NOT_FOUND')}}),'CANCELLED');
 active=true;
 assert.equal(await observeOriginalEmployeeRegistry({...base,maxReads:3,readOwner:async()=>owner(false),
  readRegistry:async()=>assert.fail('unattached Kernel read')}),'TIMEOUT');
 assert.equal(calls,1);
});

test('original registry placement is explicit and contradictory readbacks are refused',()=>{
 const value={schema:'IWXA_T3_ORIGINAL_EMPLOYEE_REGISTRY_READBACK/1',
  state:'ORIGINAL_KERNEL_REGISTRY_CONFIRMED',organizationId:'org:placement',
  workspaceId:'ws:placement',originalReadback:true,originalKernel:true,
  signatureVerified:true,automaticRetryAllowed:false};
 const read=v=>readOriginalEmployeeRegistryReceipt(v,value.organizationId,value.workspaceId);
 assert.equal(read({...value,registryStorageMode:'SEPARATE',registrySeparated:true}),'CONFIRMED');
 assert.equal(read({...value,registryStorageMode:'LEGACY',registrySeparated:false}),'CONFIRMED');
 for(const fields of [{registryStorageMode:'SEPARATE',registrySeparated:false},
   {registryStorageMode:'LEGACY',registrySeparated:true},{registryStorageMode:'NOT_CREATED',registrySeparated:false},
   {registrySeparated:true},{registryStorageMode:'OTHER',registrySeparated:false}])
  assert.throws(()=>read({...value,...fields}),/READBACK_INVALID/);
});

test('team dashboard reuses exact read-only original seat operation and scope',()=>{
 const snapshot={product:'admin',organizationId:org,workspaceId:ws,actorId:'person:manager',contextId:'context:current',contextEpoch:7,
  d3RecipientAvailable:true,productionActivation:false,T3_READY:false,d3EmployeeEnrollmentAvailable:true,d3EmployeeCorporateSeatsAvailable:true};
 const owner={status:'D3_OWNER_READY',snapshot};
 assert.deepEqual(prepareOriginalTeamRead(owner,org,64),{organizationId:org,operation:'d3EmployeeSeatView',
  input:{offset:0,employeeOffset:64},binding:{organizationId:org,workspaceId:ws,actorId:snapshot.actorId,contextId:snapshot.contextId,contextEpoch:7}});
 assert.throws(()=>prepareOriginalTeamRead(owner,'org:other'),/SOURCE_UNAVAILABLE/);
 assert.throws(()=>prepareOriginalTeamRead(owner,org,1),/OFFSET_INVALID/);
 assert.throws(()=>prepareOriginalTeamRead({...owner,snapshot:{...snapshot,d3EmployeeCorporateSeatsAvailable:false}},org),/SOURCE_UNAVAILABLE/);
 assert.throws(()=>prepareOriginalTeamRead({...owner,snapshot:{...snapshot,contextEpoch:0}},org),/SOURCE_UNAVAILABLE/);
});

test('management readback binds roster person, current native context and signed record evidence',()=>{
 const snapshot={product:'admin',organizationId:org,workspaceId:ws,actorId:'person:manager',contextId:'context:current',contextEpoch:7,
  d3RecipientAvailable:true,productionActivation:false,T3_READY:false,d3EmployeeEnrollmentAvailable:true,d3EmployeeManagementGrantReadbackAvailable:true};
 const owner={status:'D3_OWNER_READY',snapshot};
 const observation={view:read(view()),actorId:snapshot.actorId,contextId:snapshot.contextId,contextEpoch:snapshot.contextEpoch};
 const args=prepareOriginalManagementRead(owner,observation,member.personId);
 assert.equal(args.operation,'d3EmployeeManagementGrantReadback');
 assert.deepEqual(args.input,{employeePersonId:member.personId,enrollmentId:member.enrollmentId});
 assert.throws(()=>prepareOriginalManagementRead(owner,observation,'person:local-draft'),/EMPLOYEE_REQUIRED/);
 assert.throws(()=>prepareOriginalManagementRead({...owner,snapshot:{...snapshot,contextEpoch:8}},observation,member.personId),/SOURCE_UNAVAILABLE/);
 assert.throws(()=>prepareOriginalManagementRead({...owner,snapshot:{...snapshot,d3EmployeeManagementGrantReadbackAvailable:false}},observation,member.personId),/SOURCE_UNAVAILABLE/);
 const receipt={schema:'IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_VIEW/1',...args.binding,...args.input,
  credentialKeyId:'key:employee',membershipRoleId:'worker',registryDigest:H,statusSequence:7,
  observedAt:'2026-11-29T12:00:00.000Z',statusValidUntil:'2026-11-30T12:00:00.000Z',
  total:1,unverifiedCount:0,truncated:false,grants:[{grantId:'grant:worker:one',roleId:'worker',rightClass:'ACTION',
    actions:['work.prepare'],resources:[ws],purposes:['work'],expiresAt:'2026-11-30T12:00:00.000Z',remainingDepth:0,recordState:'SIGNED_ACTIVE'}],
  originalReadback:true,authorizationEstablished:false,independentManagementSession:false,grantIssued:false,productionActivation:false};
 assert.equal(readOriginalManagementGrantView(receipt,args).grants[0].recordState,'SIGNED_ACTIVE');
 for(const bad of [{employeePersonId:'person:other'},{contextEpoch:8},{authorizationEstablished:true},{independentManagementSession:true},{grantIssued:true},{total:2},{privateKey:'no'},{statusValidUntil:receipt.observedAt}]){
  assert.throws(()=>readOriginalManagementGrantView({...receipt,...bad},args),/READBACK_INVALID/);
 }
 assert.throws(()=>readOriginalManagementGrantView({...receipt,grants:[{...receipt.grants[0],expiresAt:receipt.observedAt}]},args),/READBACK_INVALID/);
});

test('management issue and invitation stay bound to the exact original readback',()=>{
 const snapshot={product:'admin',organizationId:org,workspaceId:ws,actorId:'person:manager',contextId:'context:current',contextEpoch:7,
  d3RecipientAvailable:true,productionActivation:false,T3_READY:false,d3EmployeeEnrollmentAvailable:true,
  d3EmployeeManagementGrantReadbackAvailable:true,d3EmployeeManagementRightsAvailable:true};
 const owner={status:'D3_OWNER_READY',snapshot};
 const observation={view:read(view()),actorId:snapshot.actorId,contextId:snapshot.contextId,contextEpoch:snapshot.contextEpoch};
 const args=prepareOriginalManagementRightsRead(owner,observation,member.personId);
 const time='2026-11-29T12:00:00.000Z',until='2026-11-30T12:00:00.000Z';
 const initial={schema:'IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_SET_VIEW/1',...args.binding,...args.input,
  credentialKeyId:'key:employee',membershipRoleId:'worker',registryDigest:H,statusSequence:7,
  observedAt:time,statusValidUntil:until,total:0,unverifiedCount:0,truncated:false,grants:[],
  groupStates:{observe:'NOT_ISSUED',issue:'NOT_ISSUED',review:'NOT_ISSUED',apply:'POLICY_UNAVAILABLE'},
  managementGrantIds:[],maxTtlSeconds:3600,
  originalReadback:true,authorizationEstablished:false,independentManagementSession:false,grantIssued:false,productionActivation:false};
 assert.equal(readOriginalManagementRightsView(initial,args),initial);
 const scopedInitial={...initial,groupStates:{...initial.groupStates,observeAssigned:'NOT_ISSUED'}};
 const scopedIssue=prepareOriginalManagementRightsIssue(owner,observation,scopedInitial,['observeAssigned','issue'],900,Date.parse(time));
 assert.deepEqual(scopedIssue.input.groups,['observeAssigned','issue']);
 assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,scopedInitial,['observeAssigned','observe'],900,Date.parse(time)),/INTENT_INVALID/);
 assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,initial,['observeAssigned'],900,Date.parse(time)),/INTENT_INVALID/);
 // Old issuer views must continue to work without inventing the new right.
 assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,initial,['receive'],900,Date.parse(time)),/INTENT_INVALID/);
 const receiveInitial={...initial,groupStates:{...initial.groupStates,receive:'NOT_ISSUED'}};
 assert.equal(readOriginalManagementRightsView(receiveInitial,args),receiveInitial);
 const receiveIssue=prepareOriginalManagementRightsIssue(owner,observation,receiveInitial,['receive'],900,Date.parse(time));
 const receiveGrants=[
   {grantId:'grant:create:one',roleId:'reviewer',rightClass:'ACTION',actions:['workspace.create'],
    resources:[ws],purposes:['workspace.onboarding'],expiresAt:until,remainingDepth:0,recordState:'SIGNED_ACTIVE'},
   {grantId:'grant:import:one',roleId:'reviewer',rightClass:'ACTION',actions:['workspace.exchange.import'],
    resources:[ws],purposes:['workspace.exchange.import'],expiresAt:until,remainingDepth:0,recordState:'SIGNED_ACTIVE'}
 ];
 const receiveIssued={...receiveInitial,registryDigest:'8'.repeat(64),statusSequence:8,grantIssued:true,
   total:2,grants:receiveGrants,groupStates:{...receiveInitial.groupStates,receive:'SIGNED_ACTIVE'},
   managementGrantIds:receiveGrants.map(r=>r.grantId)};
 assert.equal(readOriginalManagementRightsView(receiveIssued,receiveIssue),receiveIssued);
 assert.throws(()=>readOriginalManagementRightsView({...receiveIssued,managementGrantIds:[receiveGrants[0].grantId]},receiveIssue),/SET_READBACK_INVALID/);
 // A current issuer may supply all six groups in one explicit selection.
 const allGroups=['observe','issue','review','apply','provision','receive'];
 const fullInitial={...initial,groupStates:Object.fromEntries(allGroups.map(group=>[group,'NOT_ISSUED']))};
 const fullIssue=prepareOriginalManagementRightsIssue(owner,observation,fullInitial,allGroups,900,Date.parse(time));
 assert.deepEqual(fullIssue.input,{...args.input,groups:allGroups,ttlSeconds:900,expectedRegistryDigest:H,confirmed:true});
 for(const groups of [[...allGroups,'receive'],[...allGroups.slice(0,-1),'unrecognized'],[],['observe','observe']])
   assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,fullInitial,groups,900,Date.parse(time)),/INTENT_INVALID/);
 const fullGrants=[
   {grantId:'grant:read:one',roleId:'reviewer',rightClass:'ACTION',actions:['workspace.read'],resources:[ws],purposes:['workspace.read']},
   {grantId:'grant:activity:one',roleId:'reviewer',rightClass:'ACTION',actions:['activity.read'],resources:[ws],purposes:['activity.read']},
   {grantId:'grant:assign:one',roleId:'assigner',rightClass:'ACTION',actions:['task.assign'],resources:[ws],purposes:['assignment']},
   {grantId:'grant:review:one',roleId:'reviewer',rightClass:'ACCEPTANCE',actions:['package.accept','package.reject'],resources:['workspace:'+ws],purposes:['package-reconciliation']},
   {grantId:'grant:apply:one',roleId:'reviewer',rightClass:'ACTION',actions:['application.apply','application.recover'],resources:[ws],purposes:['application']},
   {grantId:'grant:provision:one',roleId:'reviewer',rightClass:'ACTION',actions:['workspace.create'],resources:[ws],purposes:['workspace.onboarding']},
   ...receiveGrants
 ].map(row=>({...row,expiresAt:until,remainingDepth:0,recordState:'SIGNED_ACTIVE'}));
 const fullIssued={...fullInitial,registryDigest:'7'.repeat(64),statusSequence:8,grantIssued:true,
   total:8,grants:fullGrants,groupStates:Object.fromEntries(allGroups.map(group=>[group,'SIGNED_ACTIVE'])),
   managementGrantIds:fullGrants.map(row=>row.grantId)};
 assert.equal(readOriginalManagementRightsView(fullIssued,fullIssue),fullIssued);
 const fullExport=prepareOriginalManagementInvitationExport(owner,observation,fullIssued,Date.parse(time));
 const fullInvite={schema:'IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1',state:'SIGNED_INVITATION_EXPORTED_NOT_DELIVERED',
   employeePersonId:member.personId,recipientId:member.personId,enrollmentId:member.enrollmentId,workspaceId:ws,
   originalSigned:true,originalKernelReadback:true,statusSequence:fullIssued.statusSequence,packageSha256:H,bytes:1024,
   invitationDelivered:false,automaticTransfer:false,managementGrantIds:fullIssued.managementGrantIds,
   managementRegistryDigest:fullIssued.registryDigest,managementRightsIncluded:true,independentManagementSession:false};
 assert.equal(readOriginalManagementInvitationReceipt(fullInvite,fullExport,fullIssued),fullInvite);
 for(const ids of [fullInvite.managementGrantIds.slice(0,6),[...fullInvite.managementGrantIds,'grant:foreign'],
    [...fullInvite.managementGrantIds.slice(0,7),fullInvite.managementGrantIds[0]],[]])
   assert.throws(()=>readOriginalManagementInvitationReceipt({...fullInvite,managementGrantIds:ids},fullExport,fullIssued),/INVITATION_READBACK_INVALID/);
 const issue=prepareOriginalManagementRightsIssue(owner,observation,initial,['review'],900,Date.parse(time));
 assert.equal(issue.operation,'d3EmployeeManagementRightsIssue');
 assert.deepEqual(issue.input,{...args.input,groups:['review'],ttlSeconds:900,expectedRegistryDigest:H,confirmed:true});
 assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,initial,['apply'],900,Date.parse(time)),/INTENT_INVALID/);
 assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,initial,['review'],3601,Date.parse(time)),/INTENT_INVALID/);
 assert.throws(()=>prepareOriginalManagementRightsIssue(owner,observation,initial,['review'],900,Date.parse(until)),/VIEW_EXPIRED/);
 assert.throws(()=>prepareOriginalManagementInvitationExport(owner,observation,initial,Date.parse(time)),/NO_ACTIVE_RIGHTS/);
 const grant={grantId:'grant:review:one',roleId:'reviewer',rightClass:'ACCEPTANCE',actions:['package.accept','package.reject'],
  resources:['workspace:'+ws],purposes:['package-reconciliation'],expiresAt:until,remainingDepth:0,recordState:'SIGNED_ACTIVE'};
 const next={...initial,registryDigest:'9'.repeat(64),statusSequence:8,grantIssued:true,total:1,grants:[grant],
  groupStates:{...initial.groupStates,review:'SIGNED_ACTIVE'},managementGrantIds:[grant.grantId]};
 assert.equal(readOriginalManagementRightsView(next,issue),next);
 assert.throws(()=>readOriginalManagementRightsView({...next,registryDigest:H},issue),/SET_READBACK_INVALID/);
 assert.throws(()=>readOriginalManagementRightsView({...next,managementGrantIds:[]},issue),/SET_READBACK_INVALID/);
 const exportArgs=prepareOriginalManagementInvitationExport(owner,observation,next,Date.parse(time));
 assert.equal(exportArgs.input.expectedManagementRegistryDigest,next.registryDigest);
 assert.equal(exportArgs.input.includeManagementRights,true);
 const receipt={schema:'IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1',state:'SIGNED_INVITATION_EXPORTED_NOT_DELIVERED',
  employeePersonId:member.personId,recipientId:member.personId,enrollmentId:member.enrollmentId,workspaceId:ws,
  originalSigned:true,originalKernelReadback:true,statusSequence:next.statusSequence,packageSha256:H,bytes:1024,
  invitationDelivered:false,automaticTransfer:false,managementGrantIds:next.managementGrantIds,
  managementRegistryDigest:next.registryDigest,managementRightsIncluded:true,independentManagementSession:false};
 assert.equal(readOriginalManagementInvitationReceipt(receipt,exportArgs,next),receipt);
 for(const bad of [{invitationDelivered:true},{managementRegistryDigest:H},{managementGrantIds:[]},{recipientId:'person:other'},{independentManagementSession:true}]){
  assert.throws(()=>readOriginalManagementInvitationReceipt({...receipt,...bad},exportArgs,next),/INVITATION_READBACK_INVALID/);
 }
});

test('delegate Task disclosure to exact independently enrolled recipient only after original readback',()=>{
 const snapshot={product:'admin',organizationId:org,workspaceId:ws,actorId:'person:manager',contextId:'context:current',contextEpoch:7,
  d3RecipientAvailable:true,productionActivation:false,T3_READY:false,d3EmployeeEnrollmentAvailable:true,
  d3EmployeeManagementGrantReadbackAvailable:true,d3EmployeeManagementRightsAvailable:true,d3EmployeeDelegatedTaskDataAvailable:true};
 const owner={status:'D3_OWNER_READY',snapshot};
 const observation={view:read(view()),actorId:snapshot.actorId,contextId:snapshot.contextId,contextEpoch:snapshot.contextEpoch};
 const args=prepareOriginalManagementRightsRead(owner,observation,member.personId);
 const time='2026-11-29T12:00:00.000Z',until='2026-11-30T12:00:00.000Z',now=Date.parse(time);
 const grant={grantId:'grant:assign:one',roleId:'assigner',rightClass:'ACTION',actions:['task.assign'],resources:[ws],
  purposes:['assignment'],expiresAt:until,remainingDepth:0,recordState:'SIGNED_ACTIVE'};
 const rights={schema:'IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_SET_VIEW/1',...args.binding,...args.input,
  credentialKeyId:'key:employee',membershipRoleId:'worker',registryDigest:H,statusSequence:7,
  observedAt:time,statusValidUntil:until,total:1,unverifiedCount:0,truncated:false,grants:[grant],
  groupStates:{observe:'NOT_ISSUED',issue:'SIGNED_ACTIVE',review:'NOT_ISSUED',apply:'POLICY_UNAVAILABLE'},
  managementGrantIds:[grant.grantId],maxTtlSeconds:3600,
  originalReadback:true,authorizationEstablished:false,independentManagementSession:false,grantIssued:false,productionActivation:false};
 const readArgs=prepareOriginalDelegatedTaskData(owner,observation,rights,row.personId,null,now);
 assert.equal(readArgs.operation,'d3EmployeeDelegatedTaskGrantReadback');
 assert.deepEqual(readArgs.input,{assignerPersonId:member.personId,assignerEnrollmentId:member.enrollmentId,
  employeePersonId:row.personId,enrollmentId:row.enrollmentId});
 for(const recipient of [member.personId,'person:foreign','person:manager'])assert.throws(
  ()=>prepareOriginalDelegatedTaskData(owner,observation,rights,recipient,null,now),/SCOPE_INVALID/);
 const receipt={schema:'IWXA_T3_DELEGATED_TASK_DATA_VIEW/1',organizationId:org,workspaceId:ws,...readArgs.input,
  registryDigest:H,statusSequence:7,recordState:'NOT_ISSUED',assignmentGrantId:grant.grantId,
  grantId:null,expiresAt:null,originalReadback:true,taskSigned:false,taskDelivered:false};
 assert.equal(readOriginalDelegatedTaskData(receipt,readArgs),receipt);
 const issue=prepareOriginalDelegatedTaskData(owner,observation,rights,row.personId,receipt,now);
 assert.equal(issue.input.expectedRegistryDigest,H);
 assert.equal(issue.input.confirmed,true);
 const issued={...receipt,recordState:'SIGNED_ACTIVE',registryDigest:'b'.repeat(64),statusSequence:8,
  grantId:'grant:send',expiresAt:until};
 assert.equal(readOriginalDelegatedTaskData(issued,issue),issued);
 assert.throws(()=>readOriginalDelegatedTaskData({...issued,registryDigest:H},issue),/READBACK_INVALID/);
 assert.throws(()=>readOriginalDelegatedTaskData({...issued,employeePersonId:'person:foreign'},issue),/READBACK_INVALID/);
 assert.throws(()=>readOriginalDelegatedTaskData({...issued,taskDelivered:true},issue),/READBACK_INVALID/);
 assert.throws(()=>prepareOriginalDelegatedTaskData(owner,observation,rights,row.personId,issued,now),/INTENT_INVALID/);
});
