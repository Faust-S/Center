// Read-only qualification evidence. Reuse original K036 source inventory
// algorithm and existing Product Graph hash; do not promote or synthesize
// a replacement current graph, acceptance lock, D4 or production receipt.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,readdirSync,lstatSync,realpathSync,writeFileSync} from 'node:fs';
import {join,resolve,relative} from 'node:path';
import {pathToFileURL} from 'node:url';
const [t2,core,work]=process.argv.slice(2).map(p=>resolve(p));
const source=join(t2,'t2/current/final-successor');
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const sort=(a,b)=>Buffer.compare(Buffer.from(a),Buffer.from(b));
const digest=rows=>sha(Buffer.from(rows.map(r=>r.path+'\0'+r.sha256+'\n').join('')));
const subject=read(join(source,'kernel-successors/k036-atomic-graph/SOURCE_SUBJECT.json'));
assert.equal(subject.inventory.length,437);
assert.equal(digest(subject.inventory),subject.sourceTreeSha256);
assert.equal(subject.sourceTreeSha256,'9917c5c12790f138184100de2e7b725395fc77b1fd901c676d6e21e47acd4a1b');
const additions=['src/local-store/protected-revision.mjs','src/local-store/protected-revision.d.mts',
 'tests/protected-revision.test.ts','src/local-store/protected-exchange.mjs','src/local-store/protected-exchange.d.mts',
 'tests/same-store-event-history.test.ts','PROTECTED_HISTORY_CANDIDATE.json'];
const paths=[...subject.inventory.map(r=>r.path),...additions].sort(sort);
assert.equal(new Set(paths).size,444);
function inventory(root){
 const base=realpathSync(root),result=[];
 function walk(p){
  const s=lstatSync(p);assert(!s.isSymbolicLink(),'SOURCE_SYMLINK');
  if(s.isDirectory()){for(const n of readdirSync(p))walk(join(p,n));return;}
  assert(s.isFile()&&realpathSync(p)===p);
  const path=relative(base,p);
  const bytes=readFileSync(p);result.push({path,bytes:bytes.length,sha256:sha(bytes)});
 }
 walk(base);result.sort((a,b)=>sort(a.path,b.path));
 assert.deepEqual(result.map(r=>r.path),paths);
 const marker=read(join(base,'PROTECTED_HISTORY_CANDIDATE.json'));
 assert(marker.status==='CANDIDATE_SOURCE_ONLY'&&marker.productionActivation===false&&marker.runtimeRoutingCandidate===true&&marker.exchangeAdoption===false);
 assert.equal(marker.changedFiles.length,15);
 const map=new Map(result.map(r=>[r.path,r.sha256]));
 for(const row of marker.changedFiles)assert.equal(map.get(row.path),row.after);
 return result;
}
const first=inventory(join(work,'first/protected')),second=inventory(join(work,'second/protected'));
assert.deepEqual(first,second);
const kernelSourceSha256=digest(first);
// Verify exact platform publication bytes, not just the version label.
const platformArchive=readFileSync(join(work,'platform-inputs.zip'));
const platformManifest=readFileSync(join(work,'t3-platform-inputs.json'));
assert.equal(sha(platformArchive),'808935fcf00005387c3573c9be1f07aed1a79c39fc08e98b6b05d95b11719964');
assert.equal(sha(platformManifest),'49cec7522fa12c75933a9676d88e57998e91e57e1115fbd84395adb44b7d32e0');
const {T3_040_PROTECTED_ACTIVATION_SUBJECT,PROJECT_PROCESS_SOURCE_ACTIVATION}=await import(pathToFileURL(join(core,'src/modules/base/owners/project-process-source-owner.mjs')));
const {currentC3EvidenceDigest}=await import(pathToFileURL(join(core,'scripts/run-c3-project-process-activation-binding-plan.mjs')));
assert.equal(T3_040_PROTECTED_ACTIVATION_SUBJECT.platformArchiveSha256,sha(platformArchive));
assert.equal(T3_040_PROTECTED_ACTIVATION_SUBJECT.platformManifestSha256,sha(platformManifest));
assert.equal(PROJECT_PROCESS_SOURCE_ACTIVATION.writesAuthorized,false);
// Historical graph is authentic, but not the exact current product graph.
const {productGraphComponentsBindingSha256}=await import(pathToFileURL(join(source,'product/tools/k035-product-graph-successor.mjs')));
const historical=read(join(source,'product/K035_CURRENT_PREDECESSOR_PRODUCT_GRAPH.json'));
assert.equal(productGraphComponentsBindingSha256(historical.components),historical.componentsBindingSha256);
assert.equal(historical.authority.productGraphSha256,historical.componentsBindingSha256);
assert.equal(historical.components.find(x=>x.id==='kernel').version,'0.3.4');
assert.equal(historical.components.find(x=>x.id==='workspace').version,'0.34.0-rc.19');
// Preserve the actual previously observed qualification digests as separate
// addressed evidence, never claim their bytes were materialized in this run.
const observed={
 oneDist:{run:'https://github.com/Faust-S/Center/actions/runs/46422557190/job/141861161728',
  sha256:'0b5b86eff33e0d968d859a0989d9b269135d2587dce3be919d2f23f8aaadf128'},
 workspace:{run:'https://github.com/Faust-S/Center/actions/runs/46422557190/job/141861161728',
  sha256:'d4c4b5395e6171b94e084cbe35eaa023df425b8557bafc9b0b1dadcf87054c83'},
 installed:{run:'https://github.com/Faust-S/Center/actions/runs/46416559384/job/141840630719',
  sha256:'2396a8bc01c62643d35bf490168f30e20c43cd3b2f131e3facd642aaadcfb8b3'},
 recovery:{run:'https://github.com/Faust-S/Center/actions/runs/46420663428/job/141854679127',
  qualificationChecks:27,signedProofs:442,installedCoreRestart:false}
};
const review={status:'TECHNICAL_REVIEW_ONLY',subject:{...T3_040_PROTECTED_ACTIVATION_SUBJECT,
 coreSourceCommit:'105738cdba6c4ed6c412e989577ee01b709d50ba',coreTreeSha:'6548bed4f8387e4cb05fe77f77ac47bf5b4efb76',
 nativeSourceCommit:'c80df61ca0970b638898e099d45bc74c469d984e',agentSourceCommit:'5493587baffe29c2fb2bd2e8b43b28ded0d99911',
 kernelSourceSha256,workspaceSha256:observed.workspace.sha256,preAcceptanceDistSha256:observed.oneDist.sha256,
 productGraphSha256:null},observed,sourceFiles:first.length,independentMaterializations:2,
 originalGraph:{classification:'HISTORICAL_NOT_CURRENT',sha256:historical.componentsBindingSha256},
 missing:['current authoritative Product Graph','exact owner adoption','exact runtime acceptance','D4','installed Core saved-method recovery'],
 productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',productAccepted:false};
writeFileSync(join(work,'technical-review.json'),JSON.stringify(review,null,2)+'\n',{flag:'wx'});
console.log('ORIGINAL_SOURCE_INVENTORY_FILES='+first.length);
console.log('ORIGINAL_SOURCE_INVENTORY_REPRODUCIBLE=PASS');
console.log('K036_PROTECTED_SOURCE_TREE_SHA256='+kernelSourceSha256);
console.log('T3_PLATFORM_PUBLICATION_BYTES=PASS');
console.log('HISTORICAL_PRODUCT_GRAPH_AUTHENTIC=PASS');
console.log('CURRENT_PRODUCT_GRAPH_AUTHORITY=PENDING');
console.log('TECHNICAL_REVIEW_SHA256='+currentC3EvidenceDigest(review));
console.log('PRODUCTION_WRITE_ACTIVATED=false');
console.log('PRODUCT_ACCEPTED=false');
