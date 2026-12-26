// Independent public HTML fixture, no product source, private credentials or data.
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const {chromium}=await import(pathToFileURL(process.argv[2]).href);
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE,headless:true,args:['--no-sandbox']});
try{
 for(const [width,height] of [[320,568],[360,800],[640,360],[1440,900]]){
  const page=await browser.newPage({viewport:{width,height},isMobile:width<700,hasTouch:width<700});
  await page.setContent('<style>body{margin:0;font:16px system-ui} main{display:grid;grid-template-rows:40% 60%;height:100vh}textarea{width:90%;min-height:44px}details[open]{position:fixed;inset:0;background:white;padding:16px}summary{min-height:44px}</style><main><section><p id="status">Unknown</p></section><section id="editor"><textarea aria-label="Example draft"></textarea></section></main><div id="modal"></div>');
  const result=await page.evaluate(()=>{
    const input=document.querySelector('textarea');input.value='Synthetic draft';input.focus();input.setSelectionRange(2,7);
    const start=performance.now();
    for(let i=0;i<200;i++)document.querySelector('#status').textContent='Observation '+i;
    return {sameElement:input===document.querySelector('textarea'),focused:input===document.activeElement,
      selection:[input.selectionStart,input.selectionEnd],draft:input.value,elapsedMs:performance.now()-start};
  });
  assert.equal(result.sameElement,true);assert.equal(result.focused,true);assert.deepEqual(result.selection,[2,7]);assert.equal(result.draft,'Synthetic draft');
  await page.evaluate(()=>{
    const container=document.querySelector('#modal');
    container.addEventListener('keydown',event=>{if(event.key==='Escape'){container.querySelector('details').open=false;event.preventDefault();}});
    container.innerHTML='<details><summary>Close example</summary><p>Independent dialog</p></details>';
    const details=container.querySelector('details');details.open=true;details.querySelector('summary').focus({preventScroll:true});
  });
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#modal details').evaluate(el=>el.open),false);
  console.log(JSON.stringify({scope:'PUBLIC_SYNTHETIC_CHROMIUM',width,height,identifierPreserved:true,selectionPreserved:true,escapeClosed:true,updates:200,elapsedMs:result.elapsedMs}));
  await page.close();
 }
}finally{await browser.close()}
