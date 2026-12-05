// UI projection only: original signed holder and native boundary authorize.
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const check=ok=>{if(!ok)throw Error('CEN_MANAGEMENT_DOCUMENT_READBACK_REQUIRED')};
const fields=['taskId','taskRevisionId','taskPackageSha256','executorId'];
/** @param {any} receipt @param {any} binding */
export function documentTaskSelection(receipt,binding){
 check(receipt?.found===true&&receipt.originalReadback===true&&receipt.actorId===binding.actorId&&
   /^task:[A-Za-z0-9-]{1,100}$/.test(receipt.taskId)&&hex(receipt.taskRevisionId)&&
   hex(receipt.packageSha256)&&id(receipt.recipientId)&&receipt.recipientId!==binding.actorId);
 return {taskId:receipt.taskId,taskRevisionId:receipt.taskRevisionId,taskPackageSha256:receipt.packageSha256,executorId:receipt.recipientId};
}
/** @param {any} r @param {any} binding @param {any} selection */
export function verifyDocumentScope(r,binding,selection){
 check(r&&Object.entries(binding).every(([k,v])=>r[k]===v)&&fields.every(k=>r[k]===selection[k])&&
   r.accepted===false&&r.applied===false&&r.acknowledged===false);
 if(r.state==='SOURCE_HOLD'){
   check(r.schema==='IWXA_T3_MANAGEMENT_DOCUMENT_HOLD/1'&&r.originalReadback===false&&
     !Object.hasOwn(r,'text')&&!Object.hasOwn(r,'rows'));
 }else check(r.originalReadback===true);
 return r;
}
function summary(r){
 check(hex(r.packageSha256)&&hex(r.documentRevisionId)&&hex(r.artifactSha256)&&
   id(r.artifactId)&&r.artifactId.endsWith(':'+r.artifactSha256)&&id(r.transferId)&&
   ['text/plain','text/markdown','application/json'].includes(r.mimeType)&&
   count(r.totalTextLength)&&r.totalTextLength>0&&r.totalTextLength<=1024*1024&&
   typeof r.title==='string'&&r.title.length<=160&&r.signatureVerified===true&&r.originalSenderProvenance===true&&
   r.quarantined===true&&r.accepted===false&&r.applied===false&&r.acknowledged===false);
}
/** @param {any} r @param {any} binding @param {any} selection @param {number} offset @param {string|null} digest */
export function verifyDocumentCatalog(r,binding,selection,offset,digest){
 verifyDocumentScope(r,binding,selection);
 if(r.state==='SOURCE_HOLD')return r;
 check(r.schema==='IWXA_T3_MANAGEMENT_DOCUMENT_CATALOG/1'&&r.offset===offset&&
   hex(r.catalogDigest)&&count(r.scanned)&&r.scanned<=16&&count(r.held)&&r.held<=r.scanned&&
   Array.isArray(r.rows)&&r.rows.length<=r.scanned-r.held);
 if(r.state==='SOURCE_CHANGED'){
   check(digest!==null&&digest!==r.catalogDigest&&r.scanned===0&&r.held===0&&r.rows.length===0&&r.nextOffset===null);
 }else{
   check(r.state==='CURRENT_LOCAL_READBACK'&&(digest===null||r.catalogDigest===digest)&&
    (r.nextOffset===null||(r.scanned===16&&r.nextOffset===offset+r.scanned)));
   const seen=new Set();
   for(const row of r.rows){summary(row);check(Object.keys(row).length===14&&!Object.hasOwn(row,'text')&&
     !Object.hasOwn(row,'document')&&!seen.has(row.packageSha256));seen.add(row.packageSha256);}
 }
 return r;
}
/** @param {any} r @param {any} binding @param {any} selection @param {number} offset @param {string|null} hash @param {any} [previous] */
export function verifyDocumentPage(r,binding,selection,offset,hash,previous=null){
 verifyDocumentScope(r,binding,selection);
 if(r.state==='SOURCE_HOLD')return r;
 summary(r);
 check(r.schema==='IWXA_T3_MANAGEMENT_DOCUMENT_PAGE/1'&&r.state==='SIGNED_DOCUMENT_READABLE'&&
   r.recipientId===binding.actorId&&r.offset===offset&&(hash===null||r.packageSha256===hash)&&
   typeof r.text==='string'&&r.text.length>0&&r.text.length<=8000&&offset+r.text.length<=r.totalTextLength&&
   r.nextOffset===(offset+r.text.length<r.totalTextLength?offset+r.text.length:null)&&
   !Object.hasOwn(r,'document'));
 if(previous)check(['packageSha256','documentRevisionId','artifactSha256','artifactId','totalTextLength']
   .every(k=>previous[k]===r[k]));
 return r;
}
