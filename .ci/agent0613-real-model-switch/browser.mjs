// Canonical-origin synthetic documents; never request real domain sites.
// Unmodified public AgentLocalModelAdapter is served from exact owner bytes.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {join} from 'node:path';

const s=JSON.parse(process.env.IWXA_ELEVEN_WITNESS||'null');
assert.ok(s&&['first','second','cold','returned'].includes(s.phase));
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
  const stale=typeof s.staleIdentity==='string';
  assert.equal(stale,['second','returned'].includes(s.phase));
  for(const site of s.sites){
    const page=await context.newPage();
    try{
      await page.goto(site.origin+'/',{waitUntil:'domcontentloaded'});
      assert.equal(await page.locator('main').innerText(),'LOCAL QA FIXTURE - NOT A LIVE SITE');
      assert.equal(await page.evaluate(()=>location.origin),site.origin);
      assert.equal(await page.evaluate(()=>isSecureContext),true);
      const infer=['D01','D02'].includes(site.id);
      const observed=await page.evaluate(async({code,infer,agent,staleIdentity})=>{
        const {AgentLocalModelAdapter}=await import('/qa-original-policy.mjs');
        const adapter=new AgentLocalModelAdapter(code);
        try{
          // Direct stale identity request is a separate negative witness;
          // it must actually reach the Core with the old pinned identity.
          let refused=null;
          if(infer&&staleIdentity){
            const token=code.split(':').at(-1);
            const response=await fetch(agent+'/api/t3-local-model/invoke',{
              method:'POST',mode:'cors',credentials:'omit',cache:'no-store',
              redirect:'error',targetAddressSpace:'loopback',referrerPolicy:'no-referrer',
              headers:{'Content-Type':'application/json','X-IWXA-Model-Token':token},
              body:JSON.stringify({prompt:'Stale identity must not invoke.',max_tokens:32,
                model_identity:staleIdentity})
            });
            refused=response.status;
          }
          const state=await adapter.connect();
          const answer=infer?await adapter.invoke('Reply with a short greeting.',{maxTokens:96}):null;
          return {allowed:true,model:state.model,refused,answerPresent:infer?typeof answer==='string'&&answer.trim().length>0:null};
        }catch(error){
          return {allowed:false,code:error?.code||'UNKNOWN'};
        }finally{adapter.dispose();}
      },{code:site.code,infer,agent:s.agent,staleIdentity:s.staleIdentity});
      assert.deepEqual(observed,{allowed:true,model:s.model,refused:infer&&stale?409:null,
        answerPresent:infer?true:null},'expected original adapter success after selection');
      valid++;
      if(infer)inferred++;
      if(infer&&stale)denied++;
    }finally{await page.close();}
  }
  assert.equal(outside.length,0,'only synthetic documents and narrow loopback routes allowed');
  assert.deepEqual([valid,denied,inferred],[11,stale?2:0,2]);
  console.log('MODEL_SWITCH_BROWSER_PHASE_PASS');
}finally{await context.close();}
