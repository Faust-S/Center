import test from 'node:test';
import assert from 'node:assert/strict';
import {documentAuthorityBinding,documentAuthorityCommand,readDocumentPolicy,readDocumentTaskSelection,prepareDocumentGrantIssue,documentDurationChoices} from '../runtime/cen03-document-authority.mjs';
function fixture(){
 const owner={status:'D3_OWNER_READY',snapshot:{product:'admin',organizationId:'org:one',workspaceId:'ws:one',actorId:'person:director',contextId:'context:one',contextEpoch:1,d3EmployeeEnrollmentAvailable:true,d3EmployeeDocumentAuthorityAvailable:true}};
 const binding=documentAuthorityBinding(owner,'org:one');
 const selection={employeePersonId:'person:worker',enrollmentId:'enrollment:worker',assignerPersonId:'person:manager',
   assignerEnrollmentId:'enrollment:manager',taskId:'task:one',taskRevisionId:'a'.repeat(64),taskPackageSha256:'b'.repeat(64),delegationGrantId:'grant:assignment'};
 const preview={selection,taskSummary:'Prepare manufacturing instruction',signatureVerified:true,view:{organizationId:'org:one',workspaceId:'ws:one',
   executorId:selection.employeePersonId,recipientId:selection.assignerPersonId,taskId:selection.taskId,taskRevisionId:selection.taskRevisionId,
   taskPackageSha256:selection.taskPackageSha256,delegationGrantId:selection.delegationGrantId,registryDigest:'c'.repeat(64),statusSequence:2,
   recordState:'NOT_ISSUED',grantId:null,expiresAt:null,maxTtlSeconds:300,originalReadback:true,safeToReissue:false,documentSigned:false,documentDelivered:false}};
 return {owner,binding,preview};
}
test('document authority prepares native file selection and exact issue without a UI path or manual IDs',()=>{
 const {binding,preview}=fixture();
 assert.deepEqual(documentAuthorityCommand(binding,'d3EmployeeDocumentTaskSelect').input,{});
 assert.equal(readDocumentTaskSelection(preview,binding),preview);
 const issue=prepareDocumentGrantIssue(preview,binding,60);
 assert.deepEqual(issue.input,{...preview.selection,ttlSeconds:60,confirmed:true,expectedRegistryDigest:preview.view.registryDigest});
 assert.equal(Object.hasOwn(issue.input,'archivePath'),false);
});
test('changed context or absent native capability disables document authority',()=>{
 const {owner,binding}=fixture();
 for(const patch of [{contextEpoch:2},{actorId:'person:other'},{d3EmployeeDocumentAuthorityAvailable:false},{workspaceId:'ws:other'}])
   assert.throws(()=>documentAuthorityBinding({...owner,snapshot:{...owner.snapshot,...patch}},'org:one',binding));
});
test('foreign or changed signed selection and misleading delivery receipts are refused',()=>{
 for(const patch of [{recipientId:'person:other'},{taskRevisionId:'f'.repeat(64)},{documentDelivered:true},{documentSigned:true},{safeToReissue:true},{maxTtlSeconds:-1}]){
   const {binding,preview}=fixture();Object.assign(preview.view,patch);
   assert.throws(()=>readDocumentTaskSelection(preview,binding));
 }
 const {binding,preview}=fixture();preview.signatureVerified=false;
 assert.throws(()=>readDocumentTaskSelection(preview,binding));
});
test('existing or expired rights cannot be reissued; duration leaves a bounded interval',()=>{
 const {binding,preview}=fixture();
 assert.deepEqual(documentDurationChoices(300),[60,240]);
 assert.deepEqual(documentDurationChoices(10),[]);
 assert.throws(()=>prepareDocumentGrantIssue(preview,binding,300,1));
 preview.view.recordState='HOLD';assert.throws(()=>prepareDocumentGrantIssue(preview,binding,60));
});
test('policy change is not a grant; original sequence must advance',()=>{
 const {binding}=fixture();const prior={organizationId:'org:one',workspaceId:'ws:one',enabled:false,registryDigest:'c'.repeat(64),statusSequence:2,originalReadback:true,grantIssued:false};
 assert.equal(readDocumentPolicy(prior,binding),prior);
 assert.throws(()=>readDocumentPolicy({...prior,enabled:true},binding,prior));
 assert.throws(()=>readDocumentPolicy({...prior,grantIssued:true},binding));
 assert.equal(readDocumentPolicy({...prior,enabled:true,registryDigest:'d'.repeat(64),statusSequence:3},binding,prior).enabled,true);
});
