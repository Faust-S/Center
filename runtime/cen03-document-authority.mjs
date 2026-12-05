// Presentation only. Original native owner verifies all signed data and rights.
const id=v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(v);
const sha=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const count=v=>Number.isSafeInteger(v)&&v>=0;
const require=ok=>{if(!ok)throw Error('CEN_D3_DOCUMENT_AUTHORITY_READBACK_INVALID')};
const selectionFields=['employeePersonId','enrollmentId','assignerPersonId','assignerEnrollmentId',
 'taskId','taskRevisionId','taskPackageSha256','delegationGrantId'];
const exact=(v,fields)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===fields.length&&fields.every(k=>Object.hasOwn(v,k));
const bindingKeys=['organizationId','workspaceId','actorId','contextId','contextEpoch'];
/** @param {any} owner @param {string} organizationId @param {any} [prior] */
export function documentAuthorityBinding(owner,organizationId,prior=null){
 const s=owner?.snapshot;
 require(owner?.status==='D3_OWNER_READY'&&s?.organizationId===organizationId&&
  s.product==='admin'&&s.d3EmployeeEnrollmentAvailable===true&&s.d3EmployeeDocumentAuthorityAvailable===true&&
  ['organizationId','workspaceId','actorId','contextId'].every(k=>id(s[k]))&&count(s.contextEpoch)&&s.contextEpoch>0);
 const binding=Object.fromEntries(bindingKeys.map(k=>[k,s[k]]));
 require(prior===null||bindingKeys.every(k=>binding[k]===prior[k]));
 return binding;
}
/** @param {any} binding @param {string} operation @param {any} [input] */
export function documentAuthorityCommand(binding,operation,input={}){
 require(['d3EmployeeDocumentPolicyReadback','d3EmployeeDocumentPolicyEnable','d3EmployeeDocumentTaskSelect','d3EmployeeDocumentGrantIssue'].includes(operation));
 return {organizationId:binding.organizationId,binding,operation,input};
}
/** @param {any} value @param {any} binding @param {any} [previous] */
export function readDocumentPolicy(value,binding,previous=null){
 require(value?.organizationId===binding.organizationId&&value.workspaceId===binding.workspaceId&&
  value.originalReadback===true&&value.grantIssued===false&&typeof value.enabled==='boolean'&&
  sha(value.registryDigest)&&count(value.statusSequence)&&value.statusSequence>0&&
  (previous===null||(value.enabled===true&&value.registryDigest!==previous.registryDigest&&value.statusSequence>previous.statusSequence)));
 return value;
}
/** @param {any} view @param {any} selection @param {any} binding */
export function readDocumentGrant(view,selection,binding){
 require(exact(selection,selectionFields)&&selectionFields.filter(k=>!['taskRevisionId','taskPackageSha256'].includes(k)).every(k=>id(selection[k]))&&
  /^task:[A-Za-z0-9-]{1,100}$/.test(selection.taskId)&&sha(selection.taskRevisionId)&&sha(selection.taskPackageSha256)&&
  selection.employeePersonId!==selection.assignerPersonId&&selection.employeePersonId!==binding.actorId&&selection.assignerPersonId!==binding.actorId&&
  view?.organizationId===binding.organizationId&&view.workspaceId===binding.workspaceId&&
  view.executorId===selection.employeePersonId&&view.recipientId===selection.assignerPersonId&&
  ['taskId','taskRevisionId','taskPackageSha256','delegationGrantId'].every(k=>view[k]===selection[k])&&
  view.originalReadback===true&&view.safeToReissue===false&&view.documentSigned===false&&view.documentDelivered===false&&
  sha(view.registryDigest)&&count(view.statusSequence)&&view.statusSequence>0&&count(view.maxTtlSeconds)&&view.maxTtlSeconds<=315360000&&
  ['NOT_ISSUED','POLICY_UNAVAILABLE','HOLD','SIGNED_ACTIVE'].includes(view.recordState)&&
  (view.recordState==='SIGNED_ACTIVE'?id(view.grantId)&&typeof view.expiresAt==='string'&&Number.isFinite(Date.parse(view.expiresAt)):
    view.grantId===null&&view.expiresAt===null));
 return view;
}
/** @param {any} value @param {any} binding */
export function readDocumentTaskSelection(value,binding){
 require(exact(value,['selection','taskSummary','signatureVerified','view'])&&value.signatureVerified===true&&
  typeof value.taskSummary==='string'&&!!value.taskSummary.trim()&&value.taskSummary.length<=240);
 readDocumentGrant(value.view,value.selection,binding);
 return value;
}
/** @param {any} preview @param {any} binding @param {number} ttlSeconds @param {number} [elapsed] */
export function prepareDocumentGrantIssue(preview,binding,ttlSeconds,elapsed=0){
 readDocumentTaskSelection(preview,binding);
 require(preview.view.recordState==='NOT_ISSUED'&&count(ttlSeconds)&&ttlSeconds>0&&count(elapsed)&&ttlSeconds<=preview.view.maxTtlSeconds-elapsed);
 return documentAuthorityCommand(binding,'d3EmployeeDocumentGrantIssue',{...preview.selection,
  ttlSeconds,confirmed:true,expectedRegistryDigest:preview.view.registryDigest});
}
/** @param {number} maximum */
export function documentDurationChoices(maximum){
 if(!count(maximum))return [];
 const upper=Math.floor((maximum-10)/60)*60;
 return [...new Set([60,300,900,3600,28800,86400,upper])].filter(n=>n>0&&n<=upper).sort((a,b)=>a-b);
}
