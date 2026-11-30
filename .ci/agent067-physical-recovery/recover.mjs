// Execute the EXISTING signed original-owner witness using real browser
// storage and full WebView2 process termination at its reconnect points.
// The Node qualification coordinator and temporary test authority stay alive.
// No product Host, installed Core, release approval or production write gate.
import assert from 'node:assert/strict';
import {createHash,randomBytes} from 'node:crypto';
import {spawn,execFileSync} from 'node:child_process';
import {createServer} from 'node:http';
import {readFileSync,writeFileSync,existsSync,mkdirSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [coreArg,distArg,launcherArg,rootArg,mode]=process.argv.slice(2);
assert(['checkpoint','resume'].includes(mode),'QA_MODE_INVALID');
const core=resolve(coreArg),dist=resolve(distArg),launcher=resolve(launcherArg),root=resolve(rootArg);
const fixture=resolve(import.meta.dirname);
const {qualifyPersonalSignedProtectedWrite,resumePersonalSignedProtectedWrite}=await import(pathToFileURL(join(core,'scripts/qualify-k036-personal-signed-protected-write.mjs')));
const {PROJECT_PROCESS_PROTECTED_DECLARATIONS,PROJECT_PROCESS_PROTECTED_SCHEMA_IDS}=await import(pathToFileURL(join(core,'src/modules/base/owners/project-process-protected-declarations.mjs')));
const hash=b=>createHash('sha256').update(b).digest('hex');
const runtimeBytes=readFileSync(join(dist,'_iwxa/runtime/0.3.6/runtime.js'));
assert.equal(hash(runtimeBytes),'3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa');
const origin='http://127.0.0.1:4174',serviceId='iwxa.personal-agent.workspace',anchorSchema='qualification.c3.anchor',schemaVersion='1.0.0';
const ids=[anchorSchema,...PROJECT_PROCESS_PROTECTED_SCHEMA_IDS];
const passport={service_id:serviceId,service_version:schemaVersion,base_path:'/writer/',supported_levels:['T0','T1','T2'],
 input_object_types:ids,output_object_types:ids,
 schemas:{[anchorSchema]:{schema_version:schemaVersion,preserve_unknown:true,json_schema:{type:'object'},embedded:{}},...PROJECT_PROCESS_PROTECTED_DECLARATIONS},
 permissions:{operations:['t1.commitObjectGraph','t1.getObjectRevision'],
 workspace:{list:true,read:true,create:true,soft_delete:false,restore:false,purge:false},
 objects:{read:ids,write:ids,delete:[]},events:{read_scope:'workspace'},
 packages:{export:true,import:true,export_scope:'readable_objects',import_scope:'writable_objects'}}};
const domain={config_schema_version:'1.0.0',config_version:'1.1.0',status:'active',domain_id:'qualification.iwxa.test',
 origin,local_store_name:'iwxa-local',workspace_profile:'personal',brand:{name:'Qualification'},runtime:{engine:'iwxa-kernel'},
 modules:[{service_id:serviceId,base_path:'/writer/'}],enabled_profiles:['production'],enabled_capabilities:['T0','T1','T2'],
 handoff:{enabled:false,receive_path:'/iwxa/handoff/receive',allowed_origins:[],require_preview:true,default_expiry_seconds:3600},
 service_worker:{mode:'disabled',future_path:'/iwxa-sw.js',future_scope:'/'},diagnostics:{enabled:true},security:{},release:{}};
const plane={schema_version:'0.3.1',snapshot_id:'qualification-c3-mapping',resolver_id:'iwxa.test.control-plane',
 trusted_issuers:[],issuance_policies:[],services:[{schema_version:'0.3.1',service_id:serviceId,
 capability_control:'NONE',capability_ceiling:[],activation_any_of:[],operation_guards:[]}]};
const current={runtime_version:'0.3.6',contract_version:'1.3.0',status:'active'};
const pageIds=new Set(),browserIds=new Set(),windowIds=new Set(),checks=[];
const profile=join(root,'physical-profile');
const checkpointPath=join(root,'retained-request.json');
if(mode==='checkpoint'){
 assert(!existsSync(profile)&&!existsSync(checkpointPath),'QA_PROFILE_OR_CHECKPOINT_ALREADY_EXISTS');
 mkdirSync(profile,{recursive:true});
}else{
 assert(existsSync(profile)&&existsSync(checkpointPath),'QA_EXISTING_PROFILE_REQUIRED');
}
let session=null,seq=0,activeChild=null,activeBrowser=0,phase='SERVER',coldRestarts=0,closed=0;
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const wait=async(fn,ms,code)=>{
 const deadline=Date.now()+ms;
 while(Date.now()<deadline){const value=fn();if(value)return value;await delay(50);}
 throw Object.assign(Error(code),{code});
};
const send=(res,statusCode,body,type='application/json')=>{
 res.writeHead(statusCode,{'content-type':type,'cache-control':'no-store','x-content-type-options':'nosniff'});
 res.end(type==='application/json'?JSON.stringify(body):body);
};
const body=async req=>{
 const chunks=[];let n=0;for await(const b of req){n+=b.length;if(n>2_000_000)throw Error('QA_BODY_LIMIT');chunks.push(b);}
 return JSON.parse(Buffer.concat(chunks).toString('utf8')||'{}');
};
const server=createServer(async(req,res)=>{
 try{
  if(req.headers.host!=='127.0.0.1:4174')return send(res,403,{});
  const path=new URL(req.url,origin).pathname;
  if(req.method==='GET'){
   if(path==='/outer.html')return send(res,200,readFileSync(join(fixture,'outer.html')),'text/html; charset=utf-8');
   if(path==='/browser.mjs')return send(res,200,readFileSync(join(fixture,'browser.mjs')),'text/javascript; charset=utf-8');
   if(path==='/_iwxa/runtime/0.3.6/runtime.js')return send(res,200,runtimeBytes,'text/javascript; charset=utf-8');
   if(path==='/_iwxa/security/capability-control-plane.json')return send(res,200,plane);
   if(path==='/_iwxa/services/'+serviceId+'.json')return send(res,200,passport);
   return send(res,404,{});
  }
  const s=session;
  if(req.method!=='POST'||!s||req.headers['x-qa-session']!==s.token)return send(res,403,{});
  const x=await body(req);
  if(s!==session)return send(res,409,{});
  if(path==='/qa/config')return send(res,200,{domain,current,origin});
  if(path==='/qa/ready'){
   if(s.ready||x.substrate!=='WEBVIEW2_NATIVE_INDEXEDDB'||x.secureContext!==true||
    typeof x.pageId!=='string'||pageIds.has(x.pageId)||x.runtime_version!=='0.3.6'||x.contract_version!=='1.3.0'||
    x.mode!=='full'||x.service?.service_id!==serviceId||!Array.isArray(x.granted_operations)||
    !x.granted_operations.includes('t1.commitObjectGraph')||!x.granted_operations.includes('t1.getObjectRevision')){
      s.fault='QA_CONNECTION_IDENTITY';return send(res,409,{});
   }
   pageIds.add(x.pageId);s.ready=x;return send(res,200,{});
  }
  if(path==='/qa/poll'){
   if(!s.ready)return send(res,409,{});
   const next=s.queue.shift();
   if(next){s.pending.set(next.id,next);return send(res,200,{command:{id:next.id,method:next.method,args:next.args}});}
   return send(res,200,{command:null});
  }
  if(path==='/qa/result'){
   const p=s.pending.get(x.id);if(!p)return send(res,409,{});
   s.pending.delete(x.id);clearTimeout(p.timer);
   if(x.ok===true)p.resolve(x.value);
   else p.reject(Object.assign(Error('QA_ORIGINAL_OPERATION_REJECTED'),{code:typeof x.code==='string'?x.code:'QA_BROWSER_OPERATION_FAILED'}));
   return send(res,200,{});
  }
  if(path==='/qa/fault'){s.fault='QA_BROWSER_CONNECT_OR_TRANSPORT';return send(res,200,{});}
  return send(res,404,{});
 }catch{if(!res.headersSent)send(res,500,{});else res.end();}
});
function rpc(method,...args){
 const s=session;
 assert(s?.ready&&!s.fault,'QA_RPC_SESSION');
 return new Promise((resolve,reject)=>{
  const id=++seq;
  const p={id,method,args,resolve,reject,timer:setTimeout(()=>{
   s.pending.delete(id);s.queue=s.queue.filter(x=>x.id!==id);reject(Object.assign(Error('QA_RPC_TIMEOUT'),{code:'QA_RPC_TIMEOUT'}));
  },60000)};
  s.queue.push(p);
 });
}
function isAlive(pid){try{process.kill(pid,0);return true;}catch(e){return e.code!=='ESRCH';}}
async function launch(){
 phase='WEBVIEW2_LAUNCH';
 assert(!activeChild,'QA_OLD_WINDOW_PRESENT');
 session={token:randomBytes(32).toString('hex'),ready:null,fault:null,queue:[],pending:new Map()};
 const marker=join(root,mode+'-browser-'+(pageIds.size+1)+'.pid');
 assert(!existsSync(marker),'QA_STALE_BROWSER_MARKER');
 const child=spawn(launcher,[profile,origin+'/outer.html#'+session.token,marker],{stdio:'ignore',windowsHide:false});
 activeChild=child;
 let childError=null;child.on('error',()=>{childError='QA_WINDOW_SPAWN';});
 await wait(()=>{
  if(childError||child.exitCode!==null)throw Error('QA_WINDOW_EXITED_BEFORE_READY');
  if(session.fault)throw Error(session.fault);
  return session.ready&&existsSync(marker);
 },90000,'QA_BROWSER_READY_TIMEOUT');
 const pid=Number(readFileSync(marker,'utf8'));
 assert(Number.isSafeInteger(pid)&&pid>0&&isAlive(pid)&&!browserIds.has(pid),'QA_BROWSER_PROCESS_IDENTITY');
 assert(Number.isSafeInteger(child.pid)&&!windowIds.has(child.pid),'QA_WINDOW_PROCESS_IDENTITY');
 browserIds.add(pid);windowIds.add(child.pid);activeBrowser=pid;
 const metadata=session.ready;
 return {...metadata,t1:Object.fromEntries(['createWorkspace','commitObjectGraph','getObject','listObjects','listEventsSince','getObjectRevision']
  .map(method=>[method,(...args)=>rpc(method,...args)]))};
}
async function close(){
 phase='WEBVIEW2_CLOSE';
 const child=activeChild,pid=activeBrowser;
 assert(child&&pid&&session?.ready,'QA_CLOSE_MISSING');
 assert.equal(await rpc('qa.close'),true);
 await wait(()=>child.exitCode!==null,30000,'QA_WINDOW_EXIT_TIMEOUT');
 assert.equal(child.exitCode,0,'QA_WINDOW_EXIT_CODE');
 await wait(()=>!isAlive(pid),30000,'QA_BROWSER_EXIT_TIMEOUT');
 assert.equal(session.pending.size,0,'QA_PENDING_AFTER_CLOSE');
 assert.equal(session.queue.length,0,'QA_QUEUED_AFTER_CLOSE');
 activeChild=null;activeBrowser=0;session=null;closed++;
}
async function reconnect(){
 await close();
 const writer=await launch();
 coldRestarts++;
 phase='SIGNED_OWNER_REOPEN';
 return writer;
}
const check=(name,condition)=>{assert.ok(condition,name);checks.push(name);};
const same=(name,actual,expected)=>{assert.deepEqual(actual,expected,name);check(name,true);};
try{
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(4174,'127.0.0.1',resolve);});
 const writer=await launch();
 phase='SIGNED_OWNER_RECOVERY';
 if(mode==='checkpoint'){
  const result=await qualifyPersonalSignedProtectedWrite({writer,reconnect,anchorSchema,schemaVersion,serviceId,check,same,
   listDatabases:()=>rpc('qa.databases'),stopAtPartial:true});
  assert(result.status==='PARTIAL_CHECKPOINT'&&result.graphDispatches===5&&
   result.qualificationHarnessOnly===true&&result.productionWriteActivation===false&&result.productionGrant===false,
   'QA_CHECKPOINT_INCOMPLETE');
  assert.equal(checks.length,15,'QA_CHECKPOINT_CHECK_COUNT');
  assert.equal(coldRestarts,1);assert.equal(pageIds.size,2);assert.equal(browserIds.size,2);assert.equal(windowIds.size,2);
  assert.match(result.attemptDigest,/^[a-f0-9]{64}$/);
  // Persist only the original request and attempt digest. No signer, owner,
  // browser transport state, catalog, or serialized database crosses phases.
  writeFileSync(checkpointPath,JSON.stringify({request:result.request,attemptDigest:result.attemptDigest})+'\n',{flag:'wx',flush:true});
  await close();assert.equal(closed,2);
  console.log('CHECKPOINT_SIGNED_CHECKS='+checks.length);
  console.log('CHECKPOINT_SIGNED_PROOFS='+result.realSignedPersonalProofs);
  console.log('CHECKPOINT_GRAPH_DISPATCHES='+result.graphDispatches);
  console.log('CHECKPOINT_BROWSER_EXITS='+closed);
  console.log('CHECKPOINT_COMPLETE=PASS');
 }else{
  const checkpoint=JSON.parse(readFileSync(checkpointPath,'utf8'));
  const result=await resumePersonalSignedProtectedWrite({writer,checkpoint,serviceId,check,same,listDatabases:()=>rpc('qa.databases')});
  assert(result.status==='PASS'&&result.graphDispatches===2&&result.qualificationHarnessOnly===true&&
   result.productionWriteActivation===false&&result.productionGrant===false,'QA_RESUME_INCOMPLETE');
  assert.equal(checks.length,12,'QA_RESUME_CHECK_COUNT');
  assert.equal(pageIds.size,1);assert.equal(browserIds.size,1);assert.equal(windowIds.size,1);
  await close();assert.equal(closed,1);
  console.log('RESUME_SIGNED_CHECKS='+checks.length);
  console.log('RESUME_SIGNED_PROOFS='+result.realSignedPersonalProofs);
  console.log('RESUME_GRAPH_DISPATCHES='+result.graphDispatches);
  console.log('RESUME_BROWSER_EXITS='+closed);
  console.log('ACTUAL_NATIVE_INDEXEDDB=PASS');
  console.log('FRESH_COORDINATOR_RECOVERY=PASS');
 }
}catch(e){
 console.log('PHYSICAL_MODE='+mode);
 console.log('PHYSICAL_PHASE='+phase);
 console.log('PHYSICAL_COMPLETED_CHECKS='+checks.length);
 const safe=['QA_RPC_TIMEOUT','QA_BROWSER_READY_TIMEOUT','QA_BROWSER_EXIT_TIMEOUT','QA_WINDOW_EXIT_TIMEOUT','QA_BROWSER_OPERATION_FAILED','PERMISSION_DENIED','CONFLICT','ERR_ASSERTION','T3_PROTECTED_OWNER_PRECONDITION_DENIED','PROJECT_PROCESS_SOURCE_HEAD_MISMATCH','T3_KERNEL_REVISION_RECEIPT_MISMATCH'];
 if(safe.includes(e?.code))console.log('PHYSICAL_REASON='+e.code);
 console.log('PHYSICAL_SAVED_METHOD_RECOVERY=FAIL');
 process.exitCode=1;
}finally{
 if(activeChild){
  try{execFileSync('taskkill.exe',['/PID',String(activeChild.pid),'/T','/F'],{stdio:'ignore'});}catch{}
 }
 if(activeBrowser&&isAlive(activeBrowser)){
  try{execFileSync('taskkill.exe',['/PID',String(activeBrowser),'/T','/F'],{stdio:'ignore'});}catch{}
 }
 for(const p of session?.pending?.values()??[])clearTimeout(p.timer);
 for(const p of session?.queue??[])clearTimeout(p.timer);
 server.closeAllConnections();
 await new Promise(r=>server.close(r));
}
