// Non-promoting observation of the existing original 0.4.1 subject.
// Use the same original source inventory digest and ZIP implementation as
// the prior source review. Never issue an owner decision or activation receipt.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,lstatSync,realpathSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
const [t2,core,work,distWork,agent,native]=process.argv.slice(2).map(resolvePath);
function resolvePath(p){return resolve(p)}
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const git=(root,...args)=>execFileSync('git',args,{cwd:root,encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();
const pins={
 core:'cba2c4b6d09f0665ae07091f632602b280ed222a',
 coreTree:'c5463fea39700196c506158d38c16be06065a151',
 t2:'2a85af7bb28c84eba3e2a69f4191707d3347c107',
 t2Tree:'d90cdfea6604e303e87aa97304a95d3173386d24',
 agent:'70b6c7d16d82fab202ac327485ca4eb1d05ed426',
 agentTree:'6a404e7c97d854836f5110d896e31415740aa062',
 native:'98755b1214e6b0cf4ca775370c62805a505b60c7',
 nativeTree:'d33299f7c7b84d1a208863402286921e38dfdccc'
};
for(const [key,root] of Object.entries({core,t2,agent,native})){
 assert.equal(git(root,'rev-parse','HEAD'),pins[key]);assert.equal(git(root,'rev-parse','HEAD^{tree}'),pins[key+'Tree']);
}
const sort=(a,b)=>Buffer.compare(Buffer.from(a.path),Buffer.from(b.path));
function inventory(file,root){
 const rows=read(file);
 assert(Array.isArray(rows)&&rows.length>0&&new Set(rows.map(r=>r.path)).size===rows.length);
 for(const row of rows){
  assert(/^[A-Za-z0-9_.@/-]+$/.test(row.path)&&!row.path.split('/').some(x=>x===''||x==='.'||x==='..'));
  const path=join(root,row.path);assert(lstatSync(path).isFile()&&realpathSync(path)===path);
  assert.equal(sha(readFileSync(path)),row.sha256);
 }
 return rows.sort(sort);
}
const first=inventory(join(work,'first-source-inventory.json'),join(resolve(process.env.RUNNER_TEMP),'personal-protected-k036/protected'));
const second=inventory(join(work,'second-source-inventory.json'),join(work,'rebuilt/protected'));
assert.deepEqual(first,second);
const kernelSourceSha256=sha(Buffer.from(first.map(r=>r.path+'\0'+r.sha256+'\n').join('')));
const {T3_041_PROTECTED_ACTIVATION_SUBJECT:fixed,PROJECT_PROCESS_SOURCE_ACTIVATION:gate}=await import(pathToFileURL(join(core,'src/modules/base/owners/project-process-source-owner.mjs')));
const {currentC3EvidenceDigest}=await import(pathToFileURL(join(core,'scripts/run-c3-project-process-activation-binding-plan.mjs')));
const {collectDirectoryEntries,createStoredZip,readStoredZip}=await import(pathToFileURL(join(core,'scripts/zip-store.mjs')));
assert.equal(gate.writesAuthorized,false);assert.equal(gate.expectedActivationReceiptSha256,null);
const platform=read(join(work,'platform/candidate-receipt.json'));
const platformBytes=readFileSync(join(work,'platform/platform-inputs.zip'));
assert.equal(platform.version,fixed.platformVersion);
assert.equal(platform.sourceCommit,fixed.platformSourceCommit);
assert.equal(sha(platformBytes),fixed.platformArchiveSha256);
assert.equal(platform.archiveSha256,fixed.platformArchiveSha256);
const manifest=readStoredZip(platformBytes).get('t3-platform-inputs.json');
assert(manifest);assert.equal(sha(manifest),fixed.platformManifestSha256);
assert.equal(platform.manifestSha256,fixed.platformManifestSha256);
const zip=readFileSync(join(distWork,'qualification-only-one-dist.zip'));
const sortedEntries=root=>collectDirectoryEntries(root).sort((a,b)=>a.name<b.name?-1:a.name>b.name?1:0);
assert(zip.equals(createStoredZip(sortedEntries(join(distWork,'dist')))));
assert(zip.equals(createStoredZip(sortedEntries(join(distWork,'dist-second')))));
const ws1=createStoredZip(sortedEntries(join(distWork,'first-compiled'))),ws2=createStoredZip(sortedEntries(join(core,'dist')));
assert(ws1.equals(ws2));
const receipt=read(join(distWork,'receipt.json'));
assert.equal(receipt.original_kernel_candidate_artifact,fixed.kernelArtifactId);
assert.equal(receipt.original_kernel_candidate_archive_sha256,fixed.kernelArchiveSha256);
assert.equal(receipt.original_runtime_sha256,fixed.kernelRuntimeSha256);
assert.equal(receipt.original_protected_history_write_activated,false);
assert.equal(receipt.original_kernel_release_accepted,false);
const oneDistSha=sha(zip),workspaceSha=sha(ws1);
const run='https://github.com/Faust-S/Center/actions/runs/'+process.env.GITHUB_RUN_ID;
const observed={oneDist:{run,sha256:oneDistSha},workspace:{run,sha256:workspaceSha},
 platform:{run,sha256:fixed.platformArchiveSha256,manifestSha256:fixed.platformManifestSha256},
 installed:{run:'https://github.com/Faust-S/Center/actions/runs/47790250069/job/146530432812',sha256:'cb55f53aca3e0d4f3933e224db9b477dc26a057763995f33996d5837cad29312',readOnly:true,historical:true,agentSourceCommit:'873622a02fcf06b4380d90023242d905ee2656d5'},
 installedCurrent:{status:'NOT_RUN'},
 originalWriter:{run:'https://github.com/Faust-S/Center/actions/runs/47661658504/job/146120335206',componentQualificationOnly:true}};
const review={status:'TECHNICAL_REVIEW_ONLY',subject:{...fixed,coreSourceCommit:pins.core,coreTreeSha:pins.coreTree,nativeSourceCommit:pins.native,agentSourceCommit:pins.agent,kernelSourceSha256,workspaceSha256:workspaceSha,preAcceptanceDistSha256:oneDistSha,productGraphSha256:null},
 observed,sourceFiles:first.length,independentMaterializations:2,productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',productAccepted:false};
writeFileSync(join(work,'technical-review.json'),JSON.stringify(review,null,2)+'\n',{flag:'wx'});
console.log('ORIGINAL_SOURCE_INVENTORY_FILES='+first.length);
console.log('ORIGINAL_SOURCE_INVENTORY_REPRODUCIBLE=PASS');
console.log('K036_PROTECTED_SOURCE_TREE_SHA256='+kernelSourceSha256);
console.log('T3_PLATFORM_041_EXACT_REBUILD=PASS');
console.log('CURRENT_041_ONE_DIST_SHA256='+oneDistSha);
console.log('CURRENT_041_WORKSPACE_SHA256='+workspaceSha);
console.log('TECHNICAL_REVIEW_SHA256='+currentC3EvidenceDigest(review));
console.log('PRODUCTION_WRITE_ACTIVATED=false');
console.log('PRODUCT_ACCEPTED=false');
