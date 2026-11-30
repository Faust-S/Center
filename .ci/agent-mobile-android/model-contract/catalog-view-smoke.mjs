import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
const root=process.argv[2];
const {recommendedSnapshot}=await import(pathToFileURL(join(root,'product/local-model-state.mjs')));
const {filterRecommendedProfiles}=await import(pathToFileURL(join(root,'product/model-catalog-view.mjs')));
const manifest=JSON.parse(await readFile(join(root,'native/recommended-models.json'),'utf8'));
const profiles=manifest.profiles.map(p=>{
  const bytes=p.bytes+(p.projector?.bytes??0);
  return {key:p.key,name:p.name,label:p.label,id:p.id,bytes,received:0,state:'AVAILABLE',
    vision:!!p.projector,...(p.projector?{projectorBytes:p.projector.bytes}:{}),canCancel:false,
    guide:{...p.guide,ramGiB:p.ramGiB,repository:p.repository,license:p.license,
      memoryFit:p.ramGiB>12?'CLASS_LOW':'ESTIMATE_OK',installBytes:2*bytes+128*1024**2,storageReady:true}};
});
const rows=recommendedSnapshot({profiles});
assert.equal(rows.length,10);
assert.equal(filterRecommendedProfiles(rows,'device').length,8);
assert.equal(filterRecommendedProfiles(rows,'vision').length,1);
assert.equal(filterRecommendedProfiles(rows,'analysis').length,3);
assert.equal(filterRecommendedProfiles(rows,'general').length,5);
const heavy=rows.find(p=>p.key==='qwenfourteen');
assert.equal(heavy.bytes,9001752960);
assert.equal(heavy.guide.installBytes,18137723648);
assert.equal(heavy.guide.ramGiB,16);
assert.equal(heavy.guide.qualification,'EXPERIMENTAL');
const live=rows.map(p=>p===heavy?{...p,canCancel:true,state:'DOWNLOADING'}:p);
assert(filterRecommendedProfiles(live,'vision').some(p=>p.key==='qwenfourteen'));
assert(filterRecommendedProfiles(live,'device').some(p=>p.key==='qwenfourteen'));
console.log('CATALOG_PROJECTION=PASS');

// Use the exact native-manifest projection, not another catalog.
assert.equal(filterRecommendedProfiles(rows,'ready').length,8);
const noSpace=rows.map(p=>({...p,guide:{...p.guide,storageReady:false}}));
assert.equal(filterRecommendedProfiles(noSpace,'ready').length,0);
const installed=noSpace.map(p=>p.key==='balanced'?{...p,state:'INSTALLED'}:p);
assert.deepEqual(filterRecommendedProfiles(installed,'ready').map(p=>p.key),['balanced']);
assert(filterRecommendedProfiles(live,'ready').some(p=>p.key==='qwenfourteen'));
console.log('CATALOG_READINESS=PASS');

assert.deepEqual(filterRecommendedProfiles(rows,'all','Qwen 4B').map(p=>p.key),['qweninstruct','qwenfour']);
assert.deepEqual(filterRecommendedProfiles(rows,'all','Granite').map(p=>p.key),['granite']);
assert.deepEqual(filterRecommendedProfiles(rows,'all','Mistral 12B').map(p=>p.key),['mistral']);
assert(filterRecommendedProfiles(live,'vision','missing-model').some(p=>p.key==='qwenfourteen'));
const {catalogDeviceSnapshot}=await import(pathToFileURL(join(root,'product/model-catalog-view.mjs')));
const sample={totalRam:16*1024**3,availableRam:8*1024**3,freeBytes:20*1024**3,lowMemory:false};
assert.deepEqual(catalogDeviceSnapshot(sample),sample);
const ui=await readFile(join(root,'product/main.mjs'),'utf8');
const screen=ui.slice(ui.indexOf("if(state.page==='local-models')return title("),ui.indexOf("const ready=active&&continuing;"));
assert(screen.indexOf('Установленные модели')>=0&&screen.indexOf('Установленные модели')<screen.indexOf('Каталог моделей'));
assert(ui.includes('syncModelCatalog();')&&ui.includes('catalogDeviceSnapshot(raw.device)')&&ui.includes('data-model-details='));
console.log('CATALOG_DISCOVERY=PASS');
