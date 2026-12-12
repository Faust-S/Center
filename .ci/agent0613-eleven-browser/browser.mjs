// Canonical-origin synthetic documents; never request real domain sites.
// Unmodified public AgentLocalModelAdapter is served from exact owner bytes.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {join} from 'node:path';

const s=JSON.parse(process.env.IWXA_ELEVEN_WITNESS||'null');
assert.ok(s&&['ungranted','warm','cold','changed'].includes(s.phase));
assert.equal(s.sites.length,11);
const allowed=new Set(s.sites.map(x=>x.origin));
assert.equal(allowed.size,11);
assert.match(s.agent,/^http:\/\/127\.0\.0\.1:[0-9]+$/);
const require=createRequire(join(s.core,'package.json'));
const {chromium}=require('playwright');
const policy=readFileSync(join(s.core,'integration-sources/bli1/policy.mjs'));
const context=await chromium.launchPersistentContext(s.profile,{
  headless:true,serviceWorkers:'block',
  args:['--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
        '--disable-background-networking','--disable-dns-prefetch'],
});
const outside=[];
let localRequests=0;
const pageBody='<!doctype html><html><head><meta charset="utf-8"><title>IWXA synthetic transport witness</title></head><body><main>LOCAL QA FIXTURE — NOT A LIVE SITE</main></body></html>';
try{
  await context.route('**/*',async route=>{
    const req=route.request(),u=new URL(req.url());
    if(allowed.has(u.origin)&&req.method()==='GET'){
      const headers={'cache-control':'no-store','x-content-type-options':'nosniff'};
      if(u.pathname==='/'&&!u.search)
        return route.fulfill({status:200,contentType:'text/html; charset=utf-8',headers,body:pageBody});
      if(u.pathname==='/qa-original-policy.mjs'&&!u.search)
        return route.fulfill({status:200,contentType:'text/javascript',headers,body:policy});
      if(u.pathname==='/favicon.ico'&&!u.search)
        return route.fulfill({status:204,headers});
    }
    if(u.origin===s.agent&&!u.search&&
        ['/api/t3-local-model/status','/api/t3-local-model/invoke'].includes(u.pathname)&&
        ['POST','OPTIONS'].includes(req.method())){
      const h=await req.allHeaders();
      if(h['x-iwxa-session-token']||h.cookie||h.authorization){
        outside.push('unexpected_authority_header');
        return route.abort();
      }
      if(!allowed.has(h.origin)){
        outside.push('unexpected_origin');
        return route.abort();
      }
      localRequests++;
      return route.continue();
    }
    outside.push('unexpected_request');
    return route.abort();
  });
  let valid=0,denied=0,inferred=0;
  for(const site of s.sites){
    const page=await context.newPage();
    try{
      await page.goto(site.origin+'/',{waitUntil:'domcontentloaded'});
      assert.equal(await page.locator('main').innerText(),'LOCAL QA FIXTURE — NOT A LIVE SITE');
      assert.equal(await page.evaluate(()=>location.origin),site.origin);
      assert.equal(await page.evaluate(()=>isSecureContext),true);
      const check=async(code,shouldAllow,infer=false)=>{
        const observed=await page.evaluate(async({code,infer})=>{
          const {AgentLocalModelAdapter}=await import('/qa-original-policy.mjs');
          const adapter=new AgentLocalModelAdapter(code);
          try{
            const state=await adapter.connect();
            const answer=infer?await adapter.invoke('Reply with a short greeting.',{maxTokens:96}):null;
            return {allowed:true,model:state.model,answerPresent:infer?typeof answer==='string'&&answer.trim().length>0:null};
          }catch(error){
            return {allowed:false,code:error?.code||'UNKNOWN'};
          }finally{adapter.dispose();}
        },{code,infer});
        if(shouldAllow){
          assert.deepEqual(observed,{allowed:true,model:s.model,answerPresent:infer?true:null},'expected original adapter success');
          valid++;
          if(infer)inferred++;
        }else{
          assert.deepEqual(observed,{allowed:false,code:'AGENT_LOCAL_UNAVAILABLE'},'expected original adapter denial');
          denied++;
        }
      };
      if(s.phase==='ungranted'){
        await check(site.code,false);
      }else if(s.phase==='warm'){
        for(const other of s.sites){
          await check(other.code,other.id===site.id,other.id===site.id);
        }
      }else if(s.phase==='cold'){
        await check(site.code,true);
      }else{
        await check(site.code,site.id!=='D04',site.id==='D01'||site.id==='D02');
        if(site.id==='D02')await check(s.oldCode,false);
      }
    }finally{await page.close();}
  }
  assert.equal(outside.length,0,'only synthetic documents and narrow loopback routes allowed');
  if(s.phase!=='ungranted')assert.ok(localRequests>0,'actual loopback request required');
  const expected={ungranted:[0,11,0],warm:[11,110,11],cold:[11,0,0],changed:[10,2,2]}[s.phase];
  assert.deepEqual([valid,denied,inferred],expected);
  console.log({ungranted:'ELEVEN_BROWSER_UNGRANTED_11_DENIED',warm:'ELEVEN_BROWSER_WARM_121_MATRIX_PASS',
    cold:'ELEVEN_BROWSER_COLD_11_PASS',changed:'ELEVEN_BROWSER_CHANGED_12_PASS'}[s.phase]);
}finally{await context.close();}
