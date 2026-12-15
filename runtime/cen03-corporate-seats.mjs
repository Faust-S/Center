// Read-only native projection and bound UI command preparation. Not an IAM,
// seat ledger or license evaluator. The original signed T3 owner decides.
const ID=/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/;
const SHA=/^[a-f0-9]{64}$/;
const id=v=>typeof v==='string'&&ID.test(v);
const sha=v=>typeof v==='string'&&SHA.test(v);
const count=v=>Number.isSafeInteger(v)&&v>=0;
const nullableCount=v=>v===null||count(v);
const states=['VERIFIED_CAPACITY_CANDIDATE','LINEAGE_INCOMPLETE','MULTIPLE_CURRENT_LICENSES',
 'NO_CURRENT_LICENSE','LICENSE_SOURCE_UNAVAILABLE'];
const statuses=['ACTIVE','SUSPENDED','REVOKED','SUPERSEDED'];
const check=(ok,code='CEN_D3_CORPORATE_SEAT_READBACK_INVALID')=>{if(!ok)throw Error(code);};
export function readOriginalSeatView(value,organizationId,workspaceId){
 const v=value;
 check(id(organizationId)&&id(workspaceId)&&v?.schema==='IWXA_T3_ORIGINAL_CORPORATE_SEAT_VIEW/1'&&
  v.organizationId===organizationId&&v.workspaceId===workspaceId&&v.originalReadback===true&&
  v.productionActivation===false&&sha(v.registryDigest)&&states.includes(v.licenseState)&&
  (v.licenseEvidenceDigest===null||sha(v.licenseEvidenceDigest))&&
  typeof v.seatPolicyReady==='boolean'&&typeof v.withinLimits==='boolean'&&
  typeof v.existingLineageMatches==='boolean'&&count(v.reservedSeats)&&
  count(v.independentlyEnrolledEmployees)&&count(v.availableSeats)&&
  nullableCount(v.seatLimit)&&nullableCount(v.employeeLimit)&&nullableCount(v.overSeatLimit)&&
  nullableCount(v.overEmployeeLimit)&&count(v.assignmentTotal)&&count(v.assignmentOffset)&&
  v.assignmentOffset<=v.assignmentTotal&&v.reservedSeats<=v.assignmentTotal&&
  Array.isArray(v.assignments)&&v.assignments.length<=64&&
  v.assignments.length===Math.min(64,v.assignmentTotal-v.assignmentOffset)&&
  v.assignmentNextOffset===(v.assignmentOffset+64<v.assignmentTotal?v.assignmentOffset+64:null)&&
  count(v.employeeTotal)&&v.employeeTotal<=v.independentlyEnrolledEmployees&&count(v.employeeOffset)&&
  v.employeeOffset<=v.employeeTotal&&Array.isArray(v.eligibleEmployees)&&
  v.eligibleEmployees.length===Math.min(64,v.employeeTotal-v.employeeOffset)&&
  v.employeeNextOffset===(v.employeeOffset+64<v.employeeTotal?v.employeeOffset+64:null));
 const c=v.candidate;
 if(c===null){
  check(v.licenseState!=='VERIFIED_CAPACITY_CANDIDATE'&&v.availableSeats===0&&
   v.withinLimits===false&&v.seatLimit===null&&v.employeeLimit===null&&
   v.overSeatLimit===null&&v.overEmployeeLimit===null);
 }else{
  check(v.licenseState==='VERIFIED_CAPACITY_CANDIDATE'&&sha(v.licenseEvidenceDigest)&&
   id(c?.licenseId)&&id(c?.lineageId)&&sha(c?.lineageDigest)&&sha(c?.licenseDigest)&&
   count(c?.seatLimit)&&count(c?.employeeLimit)&&
   typeof c.expiresAt==='string'&&Number.isFinite(Date.parse(c.expiresAt))&&
   typeof c.statusValidUntil==='string'&&Number.isFinite(Date.parse(c.statusValidUntil))&&
   c.seatLimit===v.seatLimit&&
   c.employeeLimit===v.employeeLimit&&
   v.overSeatLimit===Math.max(0,v.reservedSeats-v.seatLimit)&&
   v.overEmployeeLimit===Math.max(0,v.independentlyEnrolledEmployees-v.employeeLimit)&&
   (!v.withinLimits||(v.existingLineageMatches&&v.overSeatLimit===0&&v.overEmployeeLimit===0))&&
   v.availableSeats===(v.seatPolicyReady&&v.withinLimits?Math.max(0,v.seatLimit-v.reservedSeats):0));
 }
 const grants=new Set(),reservedPeople=new Set();
 for(const [index,row] of v.assignments.entries()){
  check(row&&id(row.grantId)&&id(row.personId)&&id(row.enrollmentId)&&id(row.workGrantId)&&
   id(row.credentialKeyId)&&sha(row.lineageDigest)&&sha(row.licenseDigest)&&
   typeof row.expiresAt==='string'&&Number.isFinite(Date.parse(row.expiresAt))&&
   statuses.includes(row.status)&&typeof row.reserved==='boolean'&&!grants.has(row.grantId)&&
   row.reserved===(index+v.assignmentOffset<v.reservedSeats)&&
   (!row.reserved||(['ACTIVE','SUSPENDED'].includes(row.status)&&!reservedPeople.has(row.personId))));
  grants.add(row.grantId);if(row.reserved)reservedPeople.add(row.personId);
 }
 const roster=new Set();
 for(const m of v.eligibleEmployees){
  check(id(m?.personId)&&id(m?.enrollmentId)&&typeof m.reserved==='boolean'&&
    !roster.has(m.personId));
  const row=v.assignments.find(r=>r.personId===m.personId&&r.reserved);
  check(!row||m.reserved);
  if(v.assignmentOffset===0&&v.assignmentNextOffset===null)check(m.reserved===!!row);
  roster.add(m.personId);
 }
 return v;
}
// Select only a unique employee from a complete original roster. The choice
// is a UI locator, never an enrollment, license, permission or dispatch.
export function defaultOriginalEmployeeRosterChoice(view,actorId){
 if(view?.originalReadback!==true||typeof actorId!=='string'||!actorId||
    view.employeeOffset!==0||view.employeeNextOffset!==null||
    !Array.isArray(view.eligibleEmployees)||view.employeeTotal!==view.eligibleEmployees.length)return '';
 const available=view.eligibleEmployees.filter(row=>row.personId!==actorId);
 return available.length===1?available[0].personId:'';
}
// Keep a choice while paging the other list only when the fresh signed
// projection confirms the same registry, license and exact visible row.
export function reconcileOriginalSeatPageChoices(before,after,source,employee,delivery){
 const empty={source:'',employee:'',delivery:''};
 if(before?.originalReadback!==true||after?.originalReadback!==true||
    before.organizationId!==after.organizationId||before.workspaceId!==after.workspaceId||
    before.registryDigest!==after.registryDigest||before.licenseEvidenceDigest!==after.licenseEvidenceDigest)
  return empty;
 const previousSeat=before.assignments.find(row=>row.grantId===source&&row.reserved);
 if(previousSeat&&after.assignments.some(row=>row.grantId===source&&row.reserved&&
    row.personId===previousSeat.personId&&row.enrollmentId===previousSeat.enrollmentId))
  empty.source=source;
 const sameEmployee=(personId,unreserved)=>{
  const old=before.eligibleEmployees.find(row=>row.personId===personId);
  return !!old&&after.eligibleEmployees.some(row=>row.personId===personId&&
   row.enrollmentId===old.enrollmentId&&(!unreserved||!row.reserved));
 };
 if(sameEmployee(employee,true))empty.employee=employee;
 if(sameEmployee(delivery,false))empty.delivery=delivery;
 return empty;
}
// Return a fresh command bound to the exact independently-read native state.
// No price/seat calculations, actor selection, or proof keys are sent by UI.
/** @param {any} view @param {string} kind @param {string} commandId
 * @param {{personId:string,enrollmentId:string}|null} employee @param {string|null} [fromGrantId] */
export function prepareOriginalSeatCommand(view,kind,commandId,employee,fromGrantId=null){
 check(view?.originalReadback===true&&id(commandId)&&['ASSIGN','RELEASE','TRANSFER'].includes(kind),
  'CEN_D3_CORPORATE_SEAT_COMMAND_INVALID');
 const assign=kind!=='RELEASE',release=kind!=='ASSIGN';
 const from=release?view.assignments.find(r=>r.grantId===fromGrantId&&r.reserved):null;
 check(!release||!!from,'CEN_D3_CORPORATE_SEAT_SOURCE_REQUIRED');
 check(release||fromGrantId===null,'CEN_D3_CORPORATE_SEAT_SOURCE_REQUIRED');
 if(assign){
  check(id(employee?.personId)&&id(employee?.enrollmentId)&&
   view.seatPolicyReady===true&&view.withinLimits===true&&sha(view.licenseEvidenceDigest)&&
   (kind!=='ASSIGN'||view.availableSeats>0)&&
   !view.assignments.some(r=>r.personId===employee.personId&&r.reserved)&&
   !view.eligibleEmployees.some(r=>r.personId===employee.personId&&
    (r.reserved||r.enrollmentId!==employee.enrollmentId)),
   'CEN_D3_CORPORATE_SEAT_ASSIGNMENT_NOT_AVAILABLE');
 }
 return {confirmed:true,kind,commandId,expectedRegistryDigest:view.registryDigest,
  expectedLicenseDigest:view.licenseEvidenceDigest,
  employeePersonId:assign?employee.personId:null,enrollmentId:assign?employee.enrollmentId:null,
  fromGrantId:release?fromGrantId:null};
}
// Delivery is a read-only selection from the original independently enrolled
// roster. Existing invitation export re-reads the native signed registry;
// this command does not assign, release or issue a grant.
export function prepareOriginalSeatDelivery(view,personId){
 check(view?.originalReadback===true&&id(personId),
  'CEN_D3_CORPORATE_SEAT_DELIVERY_SCOPE_INVALID');
 const employee=view.eligibleEmployees.find(row=>row.personId===personId);
 check(employee&&id(employee.enrollmentId),'CEN_D3_CORPORATE_SEAT_DELIVERY_EMPLOYEE_REQUIRED');
 return {employeePersonId:employee.personId,enrollmentId:employee.enrollmentId};
}
export function readOriginalSeatDelivery(receipt,request,workspaceId){
 if(receipt?.status==='CANCELLED')return null;
 check(id(workspaceId)&&id(request?.employeePersonId)&&id(request?.enrollmentId)&&
  receipt?.schema==='IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1'&&
  receipt.state==='SIGNED_INVITATION_EXPORTED_NOT_DELIVERED'&&
  receipt.employeePersonId===request.employeePersonId&&receipt.recipientId===request.employeePersonId&&
  receipt.enrollmentId===request.enrollmentId&&receipt.workspaceId===workspaceId&&
  receipt.originalSigned===true&&receipt.originalKernelReadback===true&&
  receipt.invitationDelivered===false&&receipt.automaticTransfer===false&&
  count(receipt.statusSequence)&&receipt.statusSequence>0&&sha(receipt.packageSha256)&&
  count(receipt.bytes)&&receipt.bytes>0,
  'CEN_D3_CORPORATE_SEAT_DELIVERY_READBACK_INVALID');
 return Object.freeze({employeePersonId:request.employeePersonId,statusSequence:receipt.statusSequence,
  packageSha256:receipt.packageSha256,invitationDelivered:false});
}
export function readOriginalSeatChange(result,command,organizationId,workspaceId){
 check(result?.originalReadback===true&&['COMMITTED','ALREADY_COMMITTED'].includes(result.outcome)&&
  result.commandId===command.commandId&&
  (command.kind==='RELEASE'?result.grantId===null:id(result.grantId))&&
  result.releasedGrantId===command.fromGrantId,'CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN');
 return readOriginalSeatView(result.view,organizationId,workspaceId);
}
export function readOriginalSeatPolicy(result,organizationId,workspaceId){
 check(result?.originalReadback===true&&['ENABLED','ALREADY_ENABLED'].includes(result.outcome),
  'CEN_D3_CORPORATE_SEAT_POLICY_OUTCOME_UNKNOWN');
 const view=readOriginalSeatView(result.view,organizationId,workspaceId);
 check(view.seatPolicyReady,'CEN_D3_CORPORATE_SEAT_POLICY_OUTCOME_UNKNOWN');return view;
}

export function readOriginalSeatCommandRecovery(result,command,organizationId,workspaceId){
 check(result?.originalReadback===true&&result.automaticRetryAllowed===false&&
   result.commandId===command.commandId&&['ALREADY_COMMITTED','NOT_COMMITTED','OUTCOME_UNKNOWN'].includes(result.outcome),
   'CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN');
 if(result.outcome==='ALREADY_COMMITTED')
   return {outcome:result.outcome,view:readOriginalSeatChange(result,command,organizationId,workspaceId)};
 check(result.grantId===null&&result.releasedGrantId===null,'CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN');
 const view=readOriginalSeatView(result.view,organizationId,workspaceId);
 check(result.outcome!=='NOT_COMMITTED'||view.registryDigest===command.expectedRegistryDigest,
   'CEN_D3_CORPORATE_SEAT_OUTCOME_UNKNOWN');
 return {outcome:result.outcome,view};
}

// UI continuation only. Never stores a roster, license, proof, assignment,
// or decision. The original owner determines the command outcome.
export function seatIntentKey(organizationId,workspaceId,actorId){
 check([organizationId,workspaceId,actorId].every(id),'CEN_D3_CORPORATE_SEAT_INTENT_SCOPE_INVALID');
 return 'iwxa.center.pending-seat.v1:'+JSON.stringify([organizationId,workspaceId,actorId]);
}
export function validateSeatIntent(v){
 check(v&&Object.keys(v).sort().join(',')==='commandId,confirmed,employeePersonId,enrollmentId,expectedLicenseDigest,expectedRegistryDigest,fromGrantId,kind'&&
  v.confirmed===true&&id(v.commandId)&&sha(v.expectedRegistryDigest)&&
  (v.expectedLicenseDigest===null||sha(v.expectedLicenseDigest))&&
  ['ASSIGN','RELEASE','TRANSFER'].includes(v.kind),'CEN_D3_CORPORATE_SEAT_INTENT_INVALID');
 const assign=v.kind!=='RELEASE',release=v.kind!=='ASSIGN';
 check(assign?(id(v.employeePersonId)&&id(v.enrollmentId)&&sha(v.expectedLicenseDigest)):
  (v.employeePersonId===null&&v.enrollmentId===null),'CEN_D3_CORPORATE_SEAT_INTENT_INVALID');
 check(release?id(v.fromGrantId):v.fromGrantId===null,'CEN_D3_CORPORATE_SEAT_INTENT_INVALID');
 return v;
}
export function readSeatIntent(storage,key){
 const raw=storage.getItem(key);
 return raw===null?null:validateSeatIntent(JSON.parse(raw));
}
export function saveSeatIntent(storage,key,command){
 const v=validateSeatIntent(command);
 check(storage.getItem(key)===null,'CEN_D3_CORPORATE_SEAT_INTENT_ALREADY_PENDING');
 storage.setItem(key,JSON.stringify(v));
 check(JSON.stringify(readSeatIntent(storage,key))===JSON.stringify(v),'CEN_D3_CORPORATE_SEAT_INTENT_NOT_SAVED');
 return v;
}
export function clearSeatIntent(storage,key,command){
 const current=readSeatIntent(storage,key);
 check(current===null||JSON.stringify(current)===JSON.stringify(validateSeatIntent(command)),
  'CEN_D3_CORPORATE_SEAT_INTENT_CHANGED');
 if(current!==null)storage.removeItem(key);
}

// Read-only first-use navigation over capabilities already reported by the
// signed native Owner. This never opens a Workspace or initializes a registry.
export function corporateSeatRouteStage({nativeHost,ownerReadFailed,d3Ready,snapshot}){
 if(!nativeHost)return 'NATIVE_REQUIRED';
 if(ownerReadFailed)return 'OWNER_READ_FAILED';
 if(!d3Ready)return 'CONNECT_ORGANIZATION';
 if(snapshot?.d3EmployeeEnrollmentAvailable===true&&
    snapshot?.d3EmployeeCorporateSeatsAvailable===true)return 'SEATS';
 if(snapshot?.d3EmployeeEnrollmentAvailable===true)return 'SEAT_CONTRACT_UNAVAILABLE';
 if(snapshot?.d3EmployeeRegistryReadbackAvailable===true)return 'READ_REGISTRY';
 if(snapshot?.originalSignedWorkspaceAvailable===true)return 'OPEN_WORKSPACE';
 return 'KERNEL_UNAVAILABLE';
}
export function readOriginalEmployeeRegistryReceipt(receipt,organizationId,workspaceId){
 const confirmed=receipt?.state==='ORIGINAL_KERNEL_REGISTRY_CONFIRMED';
 check(id(organizationId)&&id(workspaceId)&&
  receipt?.schema==='IWXA_T3_ORIGINAL_EMPLOYEE_REGISTRY_READBACK/1'&&
  (confirmed||['ORIGINAL_KERNEL_REGISTRY_NOT_FOUND','ORIGINAL_KERNEL_WORKSPACE_NOT_READY'].includes(receipt?.state))&&
  receipt.organizationId===organizationId&&receipt.workspaceId===workspaceId&&
  receipt.originalReadback===true&&receipt.originalKernel===true&&
  receipt.signatureVerified===confirmed&&receipt.automaticRetryAllowed===false,
  'CEN_D3_EMPLOYEE_REGISTRY_READBACK_INVALID');
 // New installed owners report physical placement. Older confirmed
 // receipts remain readable, but never imply the registry is separated.
 if(receipt.registryStorageMode!==undefined||receipt.registrySeparated!==undefined)
  check(['NOT_CREATED','LEGACY','SEPARATE'].includes(receipt.registryStorageMode)&&
   receipt.registrySeparated===(receipt.registryStorageMode==='SEPARATE')&&
   (!confirmed||receipt.registryStorageMode!=='NOT_CREATED'),
   'CEN_D3_EMPLOYEE_REGISTRY_READBACK_INVALID');
 return confirmed?'CONFIRMED':receipt.state==='ORIGINAL_KERNEL_WORKSPACE_NOT_READY'?'WORKSPACE_NOT_READY':'NOT_FOUND';
}

// A bounded read-only continuation of the SAME original native owner.
// Merely attaching a WebView does not prove the selected Workspace exists.
// No bootstrap, assignment, signer or registry write can enter this loop.
export function originalSeatRegistryScopeMatches(owner,scope){
 const s=owner?.snapshot;
 return owner?.status==='D3_OWNER_READY'&&s?.product==='admin'&&
  s?.d3RecipientAvailable===true&&s?.productionActivation===false&&s?.T3_READY===false&&
  ['organizationId','workspaceId','actorId','contextId'].every(key=>id(scope?.[key])&&s[key]===scope[key])&&
  Number.isSafeInteger(scope.contextEpoch)&&scope.contextEpoch>0&&s.contextEpoch===scope.contextEpoch;
}
/** @param {{scope:any,readOwner:()=>Promise<any>,readRegistry:(owner:any)=>Promise<any>,
 * isCurrent:()=>boolean,wait:()=>Promise<void>,maxReads?:number}} options */
export async function observeOriginalEmployeeRegistry({scope,readOwner,readRegistry,isCurrent,wait,maxReads=80}){
 check(Number.isSafeInteger(maxReads)&&maxReads>=1&&maxReads<=120,
  'CEN_D3_EMPLOYEE_REGISTRY_READ_LIMIT_INVALID');
 for(let attempt=0;attempt<maxReads;attempt++){
  if(!isCurrent())return 'CANCELLED';
  const owner=await readOwner();
  if(!isCurrent())return 'CANCELLED';
  check(originalSeatRegistryScopeMatches(owner,scope),
    'CEN_D3_EMPLOYEE_REGISTRY_SCOPE_CHANGED');
  if(owner.snapshot.d3EmployeeRegistryReadbackAvailable===true){
   const receipt=await readRegistry(owner);
   if(!isCurrent())return 'CANCELLED';
   const observed=readOriginalEmployeeRegistryReceipt(receipt,scope.organizationId,scope.workspaceId);
   if(observed!=='WORKSPACE_NOT_READY')return observed;
  }else check(owner.snapshot.originalSignedWorkspaceAvailable===true,
    'CEN_D3_ORIGINAL_EMPLOYEE_OWNER_NOT_CONNECTED');
  // Retry ONLY attachment/confirmed missing Workspace. A denied read,
  // malformed receipt or changed scope throws and stops immediately.
  if(attempt+1<maxReads)await wait();
 }
 return 'TIMEOUT';
}


/** Prepare only the already supported original read, with no new authority.
 * @param {any} owner @param {string} organizationId @param {number} employeeOffset */
export function prepareOriginalTeamRead(owner,organizationId,employeeOffset=0){
 const snapshot=owner?.snapshot;
 check(id(organizationId)&&snapshot?.organizationId===organizationId&&
   originalSeatRegistryScopeMatches(owner,snapshot)&&
   snapshot.d3EmployeeEnrollmentAvailable===true&&
   snapshot.d3EmployeeCorporateSeatsAvailable===true,
   'CEN_D3_CORPORATE_TEAM_SOURCE_UNAVAILABLE');
 check(count(employeeOffset)&&employeeOffset%64===0,'CEN_D3_CORPORATE_TEAM_OFFSET_INVALID');
 const binding={organizationId,workspaceId:snapshot.workspaceId,
   actorId:snapshot.actorId,contextId:snapshot.contextId,contextEpoch:snapshot.contextEpoch};
 return {organizationId,operation:'d3EmployeeSeatView',input:{offset:0,employeeOffset},binding};
}

/** Exact original roster identity, never a login or permission decision.
 * @param {any} owner @param {any} observation @param {string} employeePersonId */
export function prepareOriginalManagementRead(owner,observation,employeePersonId){
 const prior=observation?.view;
 const scope={organizationId:prior?.organizationId,workspaceId:prior?.workspaceId,
   actorId:observation?.actorId,contextId:observation?.contextId,contextEpoch:observation?.contextEpoch};
 check(prior?.originalReadback===true&&id(employeePersonId)&&employeePersonId!==scope.actorId&&
   originalSeatRegistryScopeMatches(owner,scope)&&owner.snapshot.d3EmployeeEnrollmentAvailable===true&&
   owner.snapshot.d3EmployeeManagementGrantReadbackAvailable===true,'CEN_D3_MANAGEMENT_SOURCE_UNAVAILABLE');
 const employee=prior.eligibleEmployees?.find(row=>row.personId===employeePersonId);
 check(id(employee?.enrollmentId),'CEN_D3_MANAGEMENT_EMPLOYEE_REQUIRED');
 return {organizationId:scope.organizationId,operation:'d3EmployeeManagementGrantReadback',
   input:{employeePersonId,enrollmentId:employee.enrollmentId},binding:scope};
}
const managementKeys=['schema','organizationId','workspaceId','actorId','contextId','contextEpoch',
 'employeePersonId','enrollmentId','credentialKeyId','membershipRoleId','registryDigest','statusSequence',
 'observedAt','statusValidUntil','total','unverifiedCount','truncated','grants','originalReadback',
 'authorizationEstablished','independentManagementSession','grantIssued','productionActivation'];
const managementRowKeys=['grantId','roleId','rightClass','actions','resources','purposes',
 'expiresAt','remainingDepth','recordState'];
const exactManagement=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&
 keys.every(k=>Object.hasOwn(v,k));
const managementUtc=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(v)&&
 Number.isFinite(Date.parse(v))&&new Date(v).toISOString()===v;
const managementIdList=v=>Array.isArray(v)&&v.length>0&&v.length<=128&&v.every(id)&&new Set(v).size===v.length;
/** @param {any} value @param {any} args */
export function readOriginalManagementGrantView(value,args){
 const code='CEN_D3_MANAGEMENT_ORIGINAL_READBACK_INVALID',b=args?.binding,v=value;
 check(args?.operation==='d3EmployeeManagementGrantReadback'&&
   exactManagement(v,managementKeys)&&v.schema==='IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_VIEW/1'&&
   ['organizationId','workspaceId','actorId','contextId'].every(k=>id(b?.[k])&&v[k]===b[k])&&
   Number.isSafeInteger(b?.contextEpoch)&&b.contextEpoch>0&&v.contextEpoch===b.contextEpoch&&
   id(v.employeePersonId)&&v.employeePersonId===args.input?.employeePersonId&&v.employeePersonId!==b.actorId&&
   id(v.enrollmentId)&&v.enrollmentId===args.input?.enrollmentId&&id(v.credentialKeyId)&&id(v.membershipRoleId)&&
   sha(v.registryDigest)&&count(v.statusSequence)&&v.statusSequence>0&&
   managementUtc(v.observedAt)&&managementUtc(v.statusValidUntil)&&Date.parse(v.statusValidUntil)>Date.parse(v.observedAt)&&
   count(v.total)&&count(v.unverifiedCount)&&v.total+v.unverifiedCount<=4096&&
   v.truncated===(v.total>64)&&Array.isArray(v.grants)&&v.grants.length===Math.min(v.total,64)&&
   v.originalReadback===true&&v.authorizationEstablished===false&&v.independentManagementSession===false&&
   v.grantIssued===false&&v.productionActivation===false,code);
 const seen=new Set();
 for(const g of v.grants){
   check(exactManagement(g,managementRowKeys)&&id(g.grantId)&&!seen.has(g.grantId)&&id(g.roleId)&&
     ['ENTITLEMENT','DATA','ACTION','ACCEPTANCE','ADMINISTRATION'].includes(g.rightClass)&&
     managementIdList(g.actions)&&managementIdList(g.resources)&&managementIdList(g.purposes)&&managementUtc(g.expiresAt)&&count(g.remainingDepth)&&
     g.remainingDepth<=8&&['SIGNED_ACTIVE','SUSPENDED','REVOKED','SUPERSEDED','EXPIRED'].includes(g.recordState)&&
     (g.recordState!=='SIGNED_ACTIVE'||Date.parse(g.expiresAt)>Date.parse(v.observedAt)),code);
   seen.add(g.grantId);
 }
 return v;
}

const managementGroupSizes=Object.freeze({observe:2,observeAssigned:1,issue:1,review:1,apply:1,provision:1,receive:2});
const managementGroupKeys=Object.keys(managementGroupSizes);
const managementSetSchema='IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_SET_VIEW/1';
/** @param {any} owner @param {any} observation @param {string} employeePersonId */
export function prepareOriginalManagementRightsRead(owner,observation,employeePersonId){
 const args=prepareOriginalManagementRead(owner,observation,employeePersonId);
 check(owner.snapshot.d3EmployeeManagementRightsAvailable===true,'CEN_D3_MANAGEMENT_SET_UNAVAILABLE');
 return {...args,operation:'d3EmployeeManagementRightsReadback'};
}
/** @param {any} value @param {any} args */
export function readOriginalManagementRightsView(value,args){
 const code='CEN_D3_MANAGEMENT_GRANT_SET_READBACK_INVALID',write=args?.operation==='d3EmployeeManagementRightsIssue';
 const observedGroups=managementGroupKeys.filter(k=>!['provision','receive','observeAssigned'].includes(k)||Object.hasOwn(value?.groupStates??{},k));
 check((write||args?.operation==='d3EmployeeManagementRightsReadback')&&
   exactManagement(value,[...managementKeys,'groupStates','managementGrantIds','maxTtlSeconds'])&&
   value.schema===managementSetSchema&&value.grantIssued===write&&
   exactManagement(value.groupStates,observedGroups)&&observedGroups.every(k=>
     ['NOT_ISSUED','POLICY_UNAVAILABLE','HOLD','SIGNED_ACTIVE'].includes(value.groupStates[k]))&&
   !(value.groupStates.observe==='SIGNED_ACTIVE'&&value.groupStates.observeAssigned==='SIGNED_ACTIVE')&&
   count(value.maxTtlSeconds)&&Array.isArray(value.managementGrantIds)&&
   value.managementGrantIds.length===observedGroups.reduce((sum,k)=>
     sum+(value.groupStates[k]==='SIGNED_ACTIVE'?managementGroupSizes[k]:0),0)&&
   value.managementGrantIds.every(id)&&new Set(value.managementGrantIds).size===value.managementGrantIds.length,code);
 const {groupStates,managementGrantIds,maxTtlSeconds,...base}=value;
 readOriginalManagementGrantView({...base,schema:'IWXA_T3_ORIGINAL_MANAGEMENT_GRANT_VIEW/1',grantIssued:false},
   {...args,operation:'d3EmployeeManagementGrantReadback'});
 check(managementGrantIds.every(grantId=>{
   const row=value.grants.find(g=>g.grantId===grantId);
   return row?row.recordState==='SIGNED_ACTIVE':value.truncated===true;
 }),code);
 if(write)check(value.registryDigest!==args.input.expectedRegistryDigest&&
   args.input.groups.every(k=>groupStates[k]==='SIGNED_ACTIVE'),code);
 return value;
}
/** @param {any} owner @param {any} observation @param {any} view @param {number} now */
function currentManagementRights(owner,observation,view,now){
 const args=prepareOriginalManagementRightsRead(owner,observation,view?.employeePersonId);
 readOriginalManagementRightsView({...view,grantIssued:false},args);
 check(Number.isSafeInteger(now)&&now<Date.parse(view.statusValidUntil),'CEN_D3_MANAGEMENT_VIEW_EXPIRED');
 return args;
}
/** @param {any} owner @param {any} observation @param {any} view
 * @param {string[]} groups @param {number} ttlSeconds @param {number} [now] */
export function prepareOriginalManagementRightsIssue(owner,observation,view,groups,ttlSeconds,now=Date.now()){
 const args=currentManagementRights(owner,observation,view,now);
 const elapsed=Math.max(0,Math.ceil((now-Date.parse(view.observedAt))/1000));
 check(Array.isArray(groups)&&groups.length>0&&groups.length<=managementGroupKeys.length&&new Set(groups).size===groups.length&&
   groups.every(k=>managementGroupKeys.includes(k)&&view.groupStates[k]==='NOT_ISSUED')&&
   !(groups.includes('observe')&&groups.includes('observeAssigned'))&&
   (!groups.includes('observe')||[undefined,'NOT_ISSUED','POLICY_UNAVAILABLE'].includes(view.groupStates.observeAssigned))&&
   (!groups.includes('observeAssigned')||['NOT_ISSUED','POLICY_UNAVAILABLE'].includes(view.groupStates.observe))&&
   Number.isSafeInteger(ttlSeconds)&&ttlSeconds>0&&ttlSeconds<=view.maxTtlSeconds-elapsed,
   'CEN_D3_MANAGEMENT_INTENT_INVALID');
 return {...args,operation:'d3EmployeeManagementRightsIssue',
   input:{...args.input,groups:[...groups],ttlSeconds,expectedRegistryDigest:view.registryDigest,confirmed:true}};
}
/** @param {any} owner @param {any} observation @param {any} view @param {number} [now] @param {import('../src/management-department-context.mjs').DepartmentPlan|null} [departmentPlan] */
export function prepareOriginalManagementInvitationExport(owner,observation,view,now=Date.now(),departmentPlan=null){
 const args=currentManagementRights(owner,observation,view,now);
 check(view.managementGrantIds.length>0,'CEN_D3_MANAGEMENT_INVITATION_NO_ACTIVE_RIGHTS');
 return {...args,operation:'d3EmployeeExportInvite',
   input:{...args.input,includeManagementRights:true,expectedManagementRegistryDigest:view.registryDigest,
     ...(departmentPlan?{managementDepartmentPlan:departmentPlan}:{})}};
}
/** @param {any} receipt @param {any} args @param {any} view */
export function readOriginalManagementInvitationReceipt(receipt,args,view){
 const v=receipt,code='CEN_D3_MANAGEMENT_INVITATION_READBACK_INVALID';
 check(args?.operation==='d3EmployeeExportInvite'&&args.input?.includeManagementRights===true&&
   exactManagement(v,['schema','state','employeePersonId','enrollmentId','recipientId','workspaceId','originalSigned',
     'originalKernelReadback','statusSequence','packageSha256','bytes','invitationDelivered','automaticTransfer',
     'managementGrantIds','managementRegistryDigest','managementRightsIncluded','independentManagementSession',
     ...(args.input.managementDepartmentPlan?['managementDepartmentContextDigest']:[])])&&
   (!args.input.managementDepartmentPlan||sha(v.managementDepartmentContextDigest))&&
   v.schema==='IWXA_T3_ORIGINAL_EMPLOYEE_INVITATION_EXPORT/1'&&v.state==='SIGNED_INVITATION_EXPORTED_NOT_DELIVERED'&&
   v.employeePersonId===args.input.employeePersonId&&v.recipientId===v.employeePersonId&&
   v.enrollmentId===args.input.enrollmentId&&v.workspaceId===args.binding.workspaceId&&
   v.managementRegistryDigest===args.input.expectedManagementRegistryDigest&&v.managementRegistryDigest===view.registryDigest&&
   v.statusSequence===view.statusSequence&&v.originalSigned===true&&v.originalKernelReadback===true&&
   v.invitationDelivered===false&&v.automaticTransfer===false&&v.managementRightsIncluded===true&&
   v.independentManagementSession===false&&sha(v.packageSha256)&&count(v.bytes)&&v.bytes>0&&v.bytes<=32*1024*1024&&
   Array.isArray(v.managementGrantIds)&&v.managementGrantIds.length===view.managementGrantIds.length&&
   new Set(v.managementGrantIds).size===v.managementGrantIds.length&&v.managementGrantIds.every(id=>view.managementGrantIds.includes(id)),code);
 return v;
}

/** @param {any} owner @param {any} observation @param {any} view @param {string} recipientId @param {any} [prior] */
export function prepareOriginalDelegatedTaskData(owner,observation,view,recipientId,prior=null,now=Date.now()){
 const args=currentManagementRights(owner,observation,view,now);
 const target=observation.view.eligibleEmployees.find(row=>row.personId===recipientId);
 check(owner.snapshot.d3EmployeeDelegatedTaskDataAvailable===true&&
   view.groupStates.issue==='SIGNED_ACTIVE'&&id(recipientId)&&recipientId!==view.employeePersonId&&
   recipientId!==args.binding.actorId&&id(target?.enrollmentId),'CEN_D3_DELEGATED_TASK_DATA_SCOPE_INVALID');
 const input={assignerPersonId:view.employeePersonId,assignerEnrollmentId:view.enrollmentId,
   employeePersonId:recipientId,enrollmentId:target.enrollmentId};
 const read={...args,operation:'d3EmployeeDelegatedTaskGrantReadback',input};
 if(prior===null)return read;
 readOriginalDelegatedTaskData(prior,read);
 check(prior.recordState==='NOT_ISSUED','CEN_D3_DELEGATED_TASK_DATA_INTENT_INVALID');
 return {...read,operation:'d3EmployeeDelegatedTaskGrantIssue',
   input:{...input,expectedRegistryDigest:prior.registryDigest,confirmed:true}};
}
/** @param {any} value @param {any} args */
export function readOriginalDelegatedTaskData(value,args){
 const write=args?.operation==='d3EmployeeDelegatedTaskGrantIssue',v=value,
   code='CEN_D3_DELEGATED_TASK_DATA_READBACK_INVALID';
 const active=v?.recordState==='SIGNED_ACTIVE';
 check((write||args?.operation==='d3EmployeeDelegatedTaskGrantReadback')&&
   exactManagement(v,['schema','organizationId','workspaceId','assignerPersonId','assignerEnrollmentId',
    'employeePersonId','enrollmentId','registryDigest','statusSequence','recordState','assignmentGrantId',
    'grantId','expiresAt','originalReadback','taskSigned','taskDelivered'])&&
   v.schema==='IWXA_T3_DELEGATED_TASK_DATA_VIEW/1'&&v.organizationId===args.binding.organizationId&&
   v.workspaceId===args.binding.workspaceId&&
   ['assignerPersonId','assignerEnrollmentId','employeePersonId','enrollmentId'].every(k=>v[k]===args.input[k])&&
   sha(v.registryDigest)&&count(v.statusSequence)&&v.statusSequence>0&&
   ['HOLD','NOT_ISSUED','POLICY_UNAVAILABLE','ASSIGNMENT_REQUIRED','SIGNED_ACTIVE'].includes(v.recordState)&&
   (v.assignmentGrantId===null||id(v.assignmentGrantId))&&
   (active?id(v.assignmentGrantId)&&id(v.grantId)&&managementUtc(v.expiresAt):v.grantId===null&&v.expiresAt===null)&&
   v.originalReadback===true&&v.taskSigned===false&&v.taskDelivered===false&&
   (!write||(active&&v.registryDigest!==args.input.expectedRegistryDigest)),code);
 return v;
}
