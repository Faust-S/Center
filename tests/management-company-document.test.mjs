import test from 'node:test';
import assert from 'node:assert/strict';
import {documentTaskSelection,verifyDocumentCatalog,verifyDocumentPage} from '../src/management-company-document.mjs';
const binding={organizationId:'org:one',workspaceId:'workspace:one',actorId:'person:manager',contextId:'context:one',contextEpoch:1};
const receipt={found:true,originalReadback:true,actorId:binding.actorId,recipientId:'person:worker',taskId:'task:one',taskRevisionId:'a'.repeat(64),packageSha256:'b'.repeat(64)};
const selection=documentTaskSelection(receipt,binding);
const flags={accepted:false,applied:false,acknowledged:false};
const row={packageSha256:'c'.repeat(64),documentRevisionId:'d'.repeat(64),artifactId:'document:TXR-one:'+'e'.repeat(64),artifactSha256:'e'.repeat(64),
 transferId:'transfer:one',mimeType:'text/plain',totalTextLength:4,title:'A🚀B',signatureVerified:true,originalSenderProvenance:true,quarantined:true,...flags};
const page={...binding,...selection,...row,schema:'IWXA_T3_MANAGEMENT_DOCUMENT_PAGE/1',state:'SIGNED_DOCUMENT_READABLE',recipientId:binding.actorId,
 offset:0,text:'A🚀B',nextOffset:null,originalReadback:true};
test('manager document readback stays bound to exact outgoing assignment and current holder',()=>{
 assert.equal(verifyDocumentPage(page,binding,selection,0,row.packageSha256),page);
 for(const patch of [{recipientId:'person:other'},{taskRevisionId:'f'.repeat(64)},{accepted:true},{signatureVerified:false},{text:'longer'},{contextEpoch:2},{document:'extra'}]){
   assert.throws(()=>verifyDocumentPage({...page,...patch},binding,selection,0,row.packageSha256));
 }
 assert.throws(()=>documentTaskSelection({...receipt,actorId:'person:other'},binding));
});
test('manager document catalog is bounded, read-only, and detects source change',()=>{
 const c={...binding,...selection,...flags,schema:'IWXA_T3_MANAGEMENT_DOCUMENT_CATALOG/1',state:'CURRENT_LOCAL_READBACK',
  catalogDigest:'f'.repeat(64),originalReadback:true,offset:0,scanned:16,held:1,rows:[row],nextOffset:16};
 assert.equal(verifyDocumentCatalog(c,binding,selection,0,null),c);
 assert.throws(()=>verifyDocumentCatalog({...c,rows:[{...row,text:'secret'}]},binding,selection,0,null));
 assert.throws(()=>verifyDocumentCatalog({...c,nextOffset:17},binding,selection,0,null));
 assert.throws(()=>verifyDocumentCatalog(c,binding,selection,0,'a'.repeat(64)));
 const changed={...c,state:'SOURCE_CHANGED',offset:16,scanned:0,held:0,rows:[],nextOffset:null};
 assert.equal(verifyDocumentCatalog(changed,binding,selection,16,'a'.repeat(64)),changed);
});
