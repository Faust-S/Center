// Canonical-origin synthetic documents; never request real domain sites.
// Unmodified public AgentLocalModelAdapter is served from exact owner bytes.
import assert from 'node:assert/strict';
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
assert.ok(Number.isInteger(s.fixturePort)&&s.fixturePort>0&&s.fixturePort<=65535);
assert.match(s.tlsSpki,/^[A-Za-z0-9+/]{43}=$/);
const hosts=s.sites.map(row=>new URL(row.origin).hostname);
assert.ok(hosts.every(host=>/^[a-z0-9.-]+$/.test(host)));
const rules=hosts.map(host=>'MAP '+host+' 127.0.0.1:'+s.fixturePort)
  .concat(['MAP * ~NOTFOUND','EXCLUDE 127.0.0.1']).join(', ');
const context=await chromium.launchPersistentContext(s.profile,{
  headless:true,serviceWorkers:'block',
  args:['--no-proxy-server','--host-resolver-rules='+rules,
        '--ignore-certificate-errors-spki-list='+s.tlsSpki,
        '--disable-background-networking','--disable-dns-prefetch','--disable-quic'],
});
const outside=[];
try{
  // Do not fulfill documents with Playwright: use real loopback TLS and
  // browser-generated CORS/Origin/permission behavior, without header changes.
  await context.route('**/*',route=>{
    const req=route.request(),u=new URL(req.url());
    if(allowed.has(u.origin)&&req.method()==='GET'&&!u.search&&
        ['/','/qa-original-policy.mjs','/favicon.ico'].includes(u.pathname))
      return route.continue();
    if(u.origin===s.agent&&!u.search&&
        ['/api/t3-local-model/status','/api/t3-local-model/invoke'].includes(u.pathname)&&
        ['POST','OPTIONS'].includes(req.method()))
      return route.continue();
    outside.push('unexpected_request');
    return route.abort();
  });
  let valid=0,denied=0,inferred=0;
  for(const site of s.sites){
    const page=await context.newPage();
    try{
      await page.goto(site.origin+'/',{waitUntil:'domcontentloaded'});
      assert.equal(await page.locator('main').innerText(),'LOCAL QA FIXTURE - NOT A LIVE SITE');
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
  const expected={ungranted:[0,11,0],warm:[11,110,11],cold:[11,0,0],changed:[10,2,2]}[s.phase];
  assert.deepEqual([valid,denied,inferred],expected);
  console.log({ungranted:'ELEVEN_BROWSER_UNGRANTED_11_DENIED',warm:'ELEVEN_BROWSER_WARM_121_MATRIX_PASS',
    cold:'ELEVEN_BROWSER_COLD_11_PASS',changed:'ELEVEN_BROWSER_CHANGED_12_PASS'}[s.phase]);
}finally{await context.close();}
