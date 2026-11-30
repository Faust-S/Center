const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const id=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$/.test(x);
const taskId=x=>typeof x==='string'&&/^task:[A-Za-z0-9-]{1,100}$/.test(x);
const check=(ok,code)=>{if(!ok)throw Error(code);};
/** @param {any} view @param {any} data @param {any} record */
export function prepareWorkspaceResultReview(view,data,record){
 const h=view?.holder;
 check(view?.workspaceResultAvailable===true&&view.resultAvailable===true&&
   view.queueAvailable===true&&h?.groupStates?.observe==='SIGNED_ACTIVE'&&h.groupStates.review==='SIGNED_ACTIVE'&&
   data?.status==='CURRENT_LOCAL_READBACK'&&data.originalKernelReadback===true&&data.signedReceiptVerified===false&&
   ['organizationId','workspaceId','contextId','contextEpoch'].every(k=>data[k]===h[k])&&data.actorId===h.personId&&
   data.selected&&taskId(data.selected.taskId)&&record?.kind==='RESULT'&&
   Array.isArray(data.selected.records)&&data.selected.records.filter(r=>r.objectId===record.objectId).length===1&&
   data.selected.records.includes(record)&&id(record.executorId)&&
   record.executorId!==h.personId&&hex(record.taskRevisionId)&&hex(record.taskPackageSha256)&&
   hex(record.sha256)&&/^company:work:[a-f0-9]{64}$/.test(record.objectId??''),
   'CEN_WORKSPACE_RESULT_SELECTION_REQUIRED');
 return {binding:{organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
    contextId:h.contextId,contextEpoch:h.contextEpoch},operation:'d3ManagementResultWorkspaceReceive',
    input:{taskId:data.selected.taskId,taskRevisionId:record.taskRevisionId,taskPackageSha256:record.taskPackageSha256,
      executorId:record.executorId,objectId:record.objectId,artifactSha256:record.sha256}};
}
/** @param {any} result @param {any} args */
export function readWorkspaceResultReview(result,args){
 check(Object.entries(args.binding).every(([k,v])=>result?.[k]===v)&&
   result.companyWideDecisionVerified===false&&result.externalContextCoreApplied===false,
   'CEN_WORKSPACE_RESULT_READBACK_REQUIRED');
 if(result.schema==='IWXA_T3_MANAGEMENT_RESULT_HOLD/1'){
   check(result.status==='SOURCE_HOLD'&&result.originalReadback===false,'CEN_WORKSPACE_RESULT_READBACK_REQUIRED');
   return null;
 }
 check(result.schema==='IWXA_T3_MANAGEMENT_RESULT_REVIEW/1'&&result.originalReadback===true&&
   result.signatureVerified===true&&result.organizationRecipient===true&&
   ['taskId','taskRevisionId','executorId'].every(k=>result[k]===args.input[k])&&
   hex(result.packageSha256)&&hex(result.resultRevisionId)&&result.offset===0&&
   ['PENDING','ACCEPTED','REJECTED'].includes(result.decisionState),
   'CEN_WORKSPACE_RESULT_READBACK_REQUIRED');
 return result.packageSha256;
}
