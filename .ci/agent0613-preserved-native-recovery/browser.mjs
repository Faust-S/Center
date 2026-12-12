// Disposable loopback bridge for the existing qualification only. The
// exact original runtime is the only implementation of storage and T1.
import * as runtime from '/_iwxa/runtime/0.3.6/runtime.js';
const token=location.hash.slice(1);
const status=document.getElementById('status');
const headers={'content-type':'application/json','x-qa-session':token};
const call=async(path,value)=>{
 const r=await fetch('/qa/'+path,{method:'POST',headers,body:JSON.stringify(value??{}),cache:'no-store'});
 if(!r.ok)throw Error('QA_HTTP');
 return r.json();
};
const pause=ms=>new Promise(r=>setTimeout(r,ms));
try{
 if(!/^[a-f0-9]{64}$/.test(token)||!isSecureContext||!indexedDB||!navigator.locks)throw Error('QA_BROWSER_SUBSTRATE');
 const {domain,current,origin}=await call('config');
 const writer=await runtime.connect({service_id:'iwxa.personal-agent.workspace',required_levels:['T1','T2']},{domain,current,origin});
 await call('ready',{pageId:crypto.randomUUID(),runtime_version:writer.runtime_version,contract_version:writer.contract_version,
  mode:writer.mode,service:writer.service,granted_operations:writer.granted_operations,
  substrate:'WEBVIEW2_NATIVE_INDEXEDDB',secureContext:isSecureContext});
 status.textContent='Connected';
 const allowed=new Set(['createWorkspace','getWorkspace','commitObjectGraph','getObject','listObjects','listEventsSince','getObjectRevision']);
 for(;;){
  const c=await call('poll');
  if(!c.command){await pause(30);continue;}
  const {id,method,args}=c.command;
  let value;
  try{
   if(method==='qa.databases')value=await indexedDB.databases();
   else if(method==='qa.close')value=true;
   else {
    if(!allowed.has(method))throw Error('QA_METHOD_DENIED');
    if(typeof writer.t1[method]!=='function')throw Error('QA_METHOD_MISSING');
    value=await writer.t1[method](...args);
   }
   await call('result',{id,ok:true,value:value===undefined?null:value});
   if(method==='qa.close'){window.chrome.webview.postMessage('QA_CLOSE');break;}
  }catch(e){await call('result',{id,ok:false,code:typeof e?.code==='string'?e.code:'QA_BROWSER_OPERATION_FAILED'});}
 }
}catch(e){
 status.textContent='Qualification failed';
 try{await call('fault',{code:e?.message==='QA_BROWSER_SUBSTRATE'?'QA_BROWSER_SUBSTRATE':'QA_BROWSER_CONNECT_OR_TRANSPORT'});}catch{}
}
