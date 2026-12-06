// Derive candidate component identities from existing original authorities.
// No current graph promotion, acceptance decision or gate mutation.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,lstatSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [t2,core,work]=process.argv.slice(2).map(x=>resolve(x));
const orig=join(t2,'t2/current/final-successor');
const sha=b=>createHash('sha256').update(b).digest('hex');
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const {T3_041_PROTECTED_ACTIVATION_SUBJECT:fixed}=await import(pathToFileURL(join(core,'src/modules/base/owners/project-process-source-owner.mjs')));
const a=read(join(process.env.RUNNER_TEMP,'agent-next-source-first.json'));
const b=read(join(process.env.RUNNER_TEMP,'agent-next-source-second.json'));
assert.deepEqual(a,b);
assert.ok(a.length>0);
const compare=(a,b)=>Buffer.compare(Buffer.from(a),Buffer.from(b));
const rows=a.slice().sort((a,b)=>compare(a.path,b.path));
assert.equal(new Set(rows.map(r=>r.path)).size,rows.length);
const sourceRoot=join(process.env.RUNNER_TEMP,'personal-protected-k036/protected');
for(const row of rows){
 assert(/^[a-f0-9]{64}$/.test(row.sha256)&&typeof row.path==='string'&&!row.path.includes('..')&&!row.path.startsWith('/'));
 assert.equal(sha(readFileSync(join(sourceRoot,row.path))),row.sha256);
}
const kernelSourceSha256=sha(Buffer.from(rows.map(r=>r.path+'\0'+r.sha256+'\n').join('')));
const actual=read(join(work,'observed-dist-digests.json'));
// Source repair changed only Windows packaging and its regression test.
// Re-read the actual compiled bytes, and assert unchanged One Dist.
assert.equal(actual.workspaceSha256,'3cc020f0b3fba614870801f60df4dd39650837d59ace591d8c6829373135b5c3');
assert.equal(actual.preAcceptanceDistSha256,'55cc21462004696fb68d457408a182fab2447f0a558c01d55ed9aa667e3d1381');
assert.equal(fixed.platformVersion,'0.4.1');
assert.equal(fixed.platformArchiveSha256,'26b66018765d9e14a4188dc37eafbfba95c364463d9970515d2b470671a1e172');
assert.equal(fixed.platformManifestSha256,'33fabbae62a0681614841f63cca2fcb4dde9a7bd0eed7726592c9972404cbded');
// Platform artifact was read back in its original promotion run; this run
// does not claim to have downloaded it again. Current subject uses the
// newly materialized combined kernel source, not the ordinary platform kernel.
const observed={
 platform:{run:'https://github.com/Faust-S/knowledge/actions/runs/47304096596/job/144942598953',
 archiveSha256:fixed.platformArchiveSha256,manifestSha256:fixed.platformManifestSha256,classification:'PRIOR_OBSERVED_PROMOTION'},
 combinedLifecycle:{run:'https://github.com/Faust-S/Center/actions/runs/47661658504/job/146120335206',
 status:'PASS',writerChecks:25,lifecycleChecks:98},
 compiled:{run:'https://github.com/Faust-S/Center/actions/runs/'+process.env.GITHUB_RUN_ID,workspaceSha256:actual.workspaceSha256,oneDistSha256:actual.preAcceptanceDistSha256},
 installed:{run:'https://github.com/Faust-S/Center/actions/runs/47663763174',status:'RESULT_NOT_ADMITTED'}
};
const review={status:'TECHNICAL_REVIEW_ONLY',subject:{...fixed,
 coreSourceCommit:'cba2c4b6d09f0665ae07091f632602b280ed222a',coreTreeSha:'c5463fea39700196c506158d38c16be06065a151',
 nativeSourceCommit:'98755b1214e6b0cf4ca775370c62805a505b60c7',agentSourceCommit:'ca535aa4f8f3b7f81fff9586d7b6ac8c9766a8b7',
 kernelSourceSha256,workspaceSha256:actual.workspaceSha256,preAcceptanceDistSha256:actual.preAcceptanceDistSha256,productGraphSha256:null},
 observed,sourceFiles:rows.length,independentMaterializations:2,productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',productAccepted:false};
console.log('COMBINED_KERNEL_SOURCE_FILES='+rows.length);
console.log('COMBINED_KERNEL_SOURCE_SHA256='+kernelSourceSha256);
const originalSeal=join(orig,'canonical-source/scripts/factory2-product-seal.mjs');
const consolidatedSeal=join(core,'scripts/factory2-product-seal.mjs');
assert(readFileSync(originalSeal).equals(readFileSync(consolidatedSeal)),'ORIGINAL_SEAL_ALGORITHM_CHANGED');
const {buildFactory2ProductSeal,FACTORY2_PRODUCT_SEAL_SPECS}=await import(pathToFileURL(consolidatedSeal));
const {productGraphComponentsBindingSha256}=await import(pathToFileURL(join(orig,'product/tools/k035-product-graph-successor.mjs')));
const {currentC3EvidenceDigest,T3_CURRENT_C3_CHECKS}=await import(pathToFileURL(join(core,'scripts/run-c3-project-process-activation-binding-plan.mjs')));
const {assertT3ProtectedProjectProcessActivationSubject,PROJECT_PROCESS_SOURCE_ACTIVATION}=await import(pathToFileURL(join(core,'src/modules/base/owners/project-process-source-owner.mjs')));
assert.equal(PROJECT_PROCESS_SOURCE_ACTIVATION.writesAuthorized,false);
const pkg=read(join(core,'package.json'));
assert.equal(pkg.version,'0.4.1');
const hist=read(join(orig,'product/K035_CURRENT_PREDECESSOR_PRODUCT_GRAPH.json'));
assert.equal(productGraphComponentsBindingSha256(hist.components),hist.componentsBindingSha256);
const componentIds=['commonModules','domainEngineering','domainKeys','kernel','studio','workspace'];
assert.deepEqual(hist.components.map(c=>c.id),componentIds);
const sealIds={commonModules:'common-modules',domainEngineering:'domain-engineering',domainKeys:'domain-keys',studio:'domain-studio'};
const git=(...args)=>execFileSync('git',args,{cwd:core,maxBuffer:32*1024*1024,stdio:['ignore','pipe','ignore']});
const corePrefix='packages/t3-core/';
assert.equal(git('rev-parse','HEAD').toString().trim(),review.subject.coreSourceCommit);
assert.equal(git('rev-parse','HEAD^{tree}').toString().trim(),review.subject.coreTreeSha);
const seals={};
for(const [id,sealId] of Object.entries(sealIds)){
 const seal=buildFactory2ProductSeal(sealId,{cwd:core});
 const spec=FACTORY2_PRODUCT_SEAL_SPECS[sealId];
 assert.equal(seal.schema,'IWXA_T2_FACTORY2_PRODUCT_FILE_SEAL_V1');
 assert.equal(seal.productId,sealId);assert.equal(seal.generation,2);
 const {fileCount,sealSha256,...body}=seal;
 assert.equal(sha(Buffer.from(JSON.stringify(body))),sealSha256);
 assert.equal(fileCount,seal.files.length);
 const tracked=git('ls-files','-z','--',...spec.roots).toString().split('\0').filter(Boolean).sort();
 assert.deepEqual(seal.files.map(row=>row.path),tracked,'SEAL_SCOPE_NOT_EXACT_TRACKED_SOURCE');
 for(const row of seal.files){
  const path=join(core,row.path);
  assert(lstatSync(path).isFile()&&!lstatSync(path).isSymbolicLink());
  const bytes=git('show','HEAD:'+corePrefix+row.path);
  assert.equal(sha(bytes),row.sha256,'SEALED_SOURCE_DIFFERS_FROM_GIT');
 }
 assert.deepEqual(buildFactory2ProductSeal(sealId,{cwd:core}),seal);
 seals[id]={productId:sealId,fileCount,sha256:sealSha256,identityKind:'ORIGINAL_FACTORY2_SOURCE_FILE_SEAL'};
}
const components=componentIds.map(id=>({id,
 // For consolidated components the version is the actual integrated T3
 // source release, not a claim of separate historical module releases.
 version:id==='kernel'?'0.3.6':pkg.version,
 sha256:id==='kernel'?review.subject.kernelSourceSha256:id==='workspace'?review.subject.workspaceSha256:seals[id].sha256}));
const identityKinds={...Object.fromEntries(Object.keys(seals).map(id=>[id,'ORIGINAL_FACTORY2_SOURCE_FILE_SEAL'])),
 kernel:'ORIGINAL_PROTECTED_SOURCE_TREE_SHA256',workspace:'REPRODUCIBLE_COMPILED_WORKSPACE_ZIP_SHA256'};
const graph={schema:'IWXA_T2_PRODUCT_GRAPH_CANDIDATE_V1',
 status:'T3_041_COMBINED_PROTECTED_K036_SUCCESSOR_CANDIDATE_NOT_CURRENT',
 components,componentsBindingSha256:productGraphComponentsBindingSha256(components),
 componentsBindingAlgorithm:'SHA256_CANONICAL_COMPONENT_IDENTITIES_JSON_V1',
 componentIdentityKinds:identityKinds,consolidatedComponentVersionMeaning:'T3_PLATFORM_COMPOSITION_VERSION',
 coreSourceCommit:review.subject.coreSourceCommit,coreTreeSha:review.subject.coreTreeSha,
 originalPredecessorReferenceSha256:hist.componentsBindingSha256,
 historicalAuthorityTransfer:false,packageAuthority:'NOT_CLOSED',release_ready:false,productionActivation:false};
assert.notEqual(graph.componentsBindingSha256,hist.componentsBindingSha256);
const subject={...review.subject,productGraphSha256:graph.componentsBindingSha256};
assertT3ProtectedProjectProcessActivationSubject({currentT3Subject:subject,kernelSourceSha256:subject.kernelSourceSha256,
 workspaceSha256:subject.workspaceSha256,productGraphSha256:subject.productGraphSha256,releaseZipSha256:subject.preAcceptanceDistSha256});
const checkSubject={currentT3Subject:subject,kernelSourceSha256:subject.kernelSourceSha256,workspaceSha256:subject.workspaceSha256,
 productGraphSha256:subject.productGraphSha256,releaseZipSha256:subject.preAcceptanceDistSha256};
// Negative controls: substitutions must change the binding; the inherited
// current subject parser must also reject mismatch with outer fields.
for(const index of components.keys()){
 const changed=structuredClone(components);
 changed[index].sha256=changed[index].sha256==='0'.repeat(64)?'1'.repeat(64):'0'.repeat(64);
 assert.notEqual(productGraphComponentsBindingSha256(changed),graph.componentsBindingSha256);
}
assert.throws(()=>assertT3ProtectedProjectProcessActivationSubject({...checkSubject,productGraphSha256:hist.componentsBindingSha256}),
 {code:'PROJECT_PROCESS_T3_CURRENT_SUBJECT_MISMATCH'});
assert.throws(()=>assertT3ProtectedProjectProcessActivationSubject({...checkSubject,releaseZipSha256:'0'.repeat(64)}),
 {code:'PROJECT_PROCESS_T3_CURRENT_SUBJECT_MISMATCH'});
const record={schema:'IWXA_T3_C3_CURRENT_SUBJECT_TECHNICAL_REVIEW_V1',status:'CANDIDATE_GRAPH_READY_FOR_REVIEW_NOT_AUTHORIZED',
 graph,currentT3Subject:subject,subjectSha256:currentC3EvidenceDigest(subject),seals,
 evidenceReviewSha256:currentC3EvidenceDigest(review),observed:review.observed,requiredChecks:[...T3_CURRENT_C3_CHECKS],
 pending:['CURRENT_GRAPH_OWNER_ADOPTION','INSTALLED_CORE_SAVED_METHOD_RECOVERY','CURRENT_RUNTIME_ACCEPTANCE','CURRENT_D4'],
 productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',productAccepted:false};
const recordSha256=currentC3EvidenceDigest(record);
writeFileSync(join(work,'candidate-current-subject-review.json'),JSON.stringify({...record,recordSha256},null,2)+'\n',{flag:'wx'});
console.log('ORIGINAL_FACTORY2_SEAL_ALGORITHM=PASS');
for(const c of components)console.log('COMPONENT_'+c.id+'='+c.version+':'+c.sha256);
for(const [id,seal] of Object.entries(seals))console.log('SEAL_FILES_'+id+'='+seal.fileCount);
console.log('SIX_COMPONENT_CANDIDATE_BINDING=PASS');
console.log('PRODUCT_GRAPH_CANDIDATE_SHA256='+graph.componentsBindingSha256);
console.log('CURRENT_CANDIDATE_SUBJECT_SHA256='+record.subjectSha256);
console.log('CURRENT_CANDIDATE_SUBJECT='+JSON.stringify(subject));
console.log('CURRENT_CANDIDATE_REVIEW_SHA256='+recordSha256);
console.log('GRAPH_SUBSTITUTION_CONTROLS=8/8');
console.log('CURRENT_GRAPH_OWNER_ADOPTION=PENDING');
console.log('PRODUCTION_WRITE_ACTIVATED=false');
console.log('PRODUCT_ACCEPTED=false');
