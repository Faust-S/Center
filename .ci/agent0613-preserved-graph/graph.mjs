// Qualification-only: exact, original public Factory2 seals and canonical
// subject validator. This script does not create an owner decision, activation
// receipt, release, or new graph authority.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {readFileSync,writeFileSync,lstatSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
const [core,agent,restored,request,output]=process.argv.slice(2).map(x=>resolve(x));
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const hash=b=>createHash('sha256').update(b).digest('hex');
const git=(root,...args)=>execFileSync('git',['-C',root,...args],{maxBuffer:32*1024*1024,stdio:['ignore','pipe','ignore']});
const pin=read(request), inputs=join(agent,'qualification/agent0613/original-inputs');
const receipt=read(join(inputs,'protected-prebinding/receipt.json'));
const kernel=read(join(inputs,'original-k036-receipt.json'));
const obs=read(join(restored,'observation.json'));
const originalDecision=read(join(core,'docs/K036_COMBINED_PROTECTED_COMPONENT_ACCEPTANCE_2026_12_09.json'));
const {buildFactory2ProductSeal,FACTORY2_PRODUCT_SEAL_SPECS}=await import(pathToFileURL(join(core,'scripts/factory2-product-seal.mjs')));
const {currentC3EvidenceDigest,T3_CURRENT_C3_CHECKS,T3_CURRENT_C3_PREBIND_CHECKS}=await import(pathToFileURL(join(core,'scripts/run-c3-project-process-activation-binding-plan.mjs')));
const {T3_044_PROTECTED_ACTIVATION_SUBJECT:fixed,T3_044_PROTECTED_KERNEL_SOURCE_SHA256:kernelSource,PROJECT_PROCESS_SOURCE_ACTIVATION:gate,assertT3ProtectedProjectProcessActivationSubject:validate}=await import(pathToFileURL(join(core,'src/modules/base/owners/project-process-source-owner.mjs')));
const corePrefix='packages/t3-core/';
assert.equal(git(core,'rev-parse','HEAD').toString().trim(),pin.source);
assert.equal(git(core,'rev-parse','HEAD^{tree}').toString().trim(),pin.tree);
assert.equal(git(core,'rev-parse','HEAD:'+corePrefix+'scripts/factory2-product-seal.mjs').toString().trim(),pin.originalSealAlgorithmBlob);
assert.equal(read(join(core,'package.json')).version,'0.4.4');
assert.equal(receipt.source,pin.source); assert.equal(receipt.sourceTree,pin.tree);
assert.equal(receipt.agent,pin.preservedAssemblyAgent);
assert.equal(receipt.observationSha256,obs.observationSha256);
assert.equal(receipt.privateGitFullByteReadback.status,'PASS_FULL_BYTE_READBACK_FROM_COMMITTED_GITHUB_PARTS');
assert.equal(gate.writesAuthorized,false); assert.equal(gate.expectedActivationReceiptSha256,null);
assert.equal(originalDecision.releaseAccepted,true); assert.equal(originalDecision.productionActivation,false);
assert.equal(kernel.sourceTreeSha256,kernelSource);
assert.equal(kernel.archiveSha256,fixed.kernelArchiveSha256);
assert.equal(hash(readFileSync(join(restored,'platform-inputs.zip'))),fixed.platformArchiveSha256);
assert.equal(hash(readFileSync(join(restored,'t3-platform-inputs.json'))),fixed.platformManifestSha256);
assert.equal(hash(readFileSync(join(restored,'workspace.zip'))),pin.workspaceSha);
assert.equal(hash(readFileSync(join(restored,'oneDist.zip'))),pin.oneDistSha);
// The original T2 canonical component-binding algorithm was compared via
// GitHub with this original Core canonical evidence digest. Validate the
// exact public predecessor fixture against the original T2 predecessor hash.
// This deliberately avoids another closed T2/T3 checkout in public CI.
const fixture=readFileSync(join(core,'tests/k035-product-graph-current-authority.test.mjs'),'utf8');
const m=fixture.match(/const COMPONENTS=\[([\s\S]*?)\];/);
assert(m,'ORIGINAL_PUBLIC_PREDECESSOR_FIXTURE_MISSING');
const matches=[...m[1].matchAll(/\{id:'([^']+)',version:'([^']+)',sha256:'([a-f0-9]{64})'\}/g)];
const predecessor=matches.map(([,id,version,sha256])=>({id,version,sha256}));
const ids=['commonModules','domainEngineering','domainKeys','kernel','studio','workspace'];
assert.deepEqual(predecessor.map(c=>c.id),ids);
assert.equal(currentC3EvidenceDigest(predecessor),pin.originalPredecessorBinding);
const sealIds={commonModules:'common-modules',domainEngineering:'domain-engineering',domainKeys:'domain-keys',studio:'domain-studio'};
const seals={};
for(const [id,sealId] of Object.entries(sealIds)){
  const seal=buildFactory2ProductSeal(sealId,{cwd:core});
  const spec=FACTORY2_PRODUCT_SEAL_SPECS[sealId];
  const {fileCount,sealSha256,...body}=seal;
  assert.equal(hash(Buffer.from(JSON.stringify(body))),sealSha256);
  assert.equal(seal.schema,'IWXA_T2_FACTORY2_PRODUCT_FILE_SEAL_V1');
  assert.equal(seal.productId,sealId);assert.equal(seal.generation,2);
  assert.equal(fileCount,seal.files.length);
  const tracked=git(core,'ls-files','-z','--',...spec.roots).toString().split('\0').filter(Boolean).sort();
  assert.deepEqual(seal.files.map(row=>row.path),tracked);
  for(const row of seal.files){
    const path=join(core,row.path);
    assert(lstatSync(path).isFile()&&!lstatSync(path).isSymbolicLink());
    assert.equal(hash(git(core,'show','HEAD:'+corePrefix+row.path)),row.sha256);
  }
  assert.deepEqual(buildFactory2ProductSeal(sealId,{cwd:core}),seal);
  seals[id]=seal;
}
assert.equal(Object.values(seals).reduce((a,s)=>a+s.fileCount,0),65);
const components=ids.map(id=>({id,version:id==='kernel'?'0.3.6':'0.4.4',sha256:id==='kernel'?kernelSource:id==='workspace'?pin.workspaceSha:seals[id].sealSha256}));
const binding=currentC3EvidenceDigest(components);
assert.notEqual(binding,pin.originalPredecessorBinding);
const subject={...fixed,coreSourceCommit:pin.source,coreTreeSha:pin.tree,nativeSourceCommit:pin.nativeSource,agentSourceCommit:receipt.agent,kernelSourceSha256:kernelSource,workspaceSha256:pin.workspaceSha,preAcceptanceDistSha256:pin.oneDistSha,productGraphSha256:binding};
const arg={currentT3Subject:subject,kernelSourceSha256:kernelSource,workspaceSha256:pin.workspaceSha,productGraphSha256:binding,releaseZipSha256:pin.oneDistSha};
assert.equal(validate(arg),true);
const controls=[];
for(let index=0;index<components.length;index++){
  const changed=structuredClone(components);
  changed[index].sha256='0'.repeat(64);
  assert.notEqual(currentC3EvidenceDigest(changed),binding);
  controls.push('component:'+components[index].id);
}
for(const [key,value] of [['productGraphSha256',pin.originalPredecessorBinding],['releaseZipSha256','0'.repeat(64)]]){
  assert.throws(()=>validate({...arg,[key]:value}),{code:'PROJECT_PROCESS_T3_CURRENT_SUBJECT_MISMATCH'});
  controls.push('outer:'+key);
}
for(const key of ['kernelSourceSha256','platformArchiveSha256','platformManifestSha256','kernelArchiveSha256','kernelRuntimeSha256']){
  const changed={...subject,[key]:'0'.repeat(64)};
  assert.throws(()=>validate({...arg,currentT3Subject:changed,...(key==='kernelSourceSha256'?{kernelSourceSha256:changed[key]}:{})}),{code:'PROJECT_PROCESS_T3_CURRENT_SUBJECT_MISMATCH'});
  controls.push('fixed:'+key);
}
assert.equal(controls.length,13);
const record={schema:'IWXA_AGENT0613_T3_044_CURRENT_GRAPH_CANDIDATE_V1',status:'EXACT_GRAPH_CANDIDATE_QUALIFIED_NOT_AUTHORIZED',
 source:pin.source,sourceTree:pin.tree,preservationCommit:pin.agent,observationSha256:pin.observationSha,
 graph:{schema:'IWXA_T2_PRODUCT_GRAPH_CANDIDATE_V1',status:'T3_044_PROTECTED_K036_SUCCESSOR_CANDIDATE_NOT_CURRENT',components,componentsBindingSha256:binding,componentsBindingAlgorithm:'SHA256_CANONICAL_COMPONENT_IDENTITIES_JSON_V1',packageAuthority:'NOT_CLOSED',release_ready:false,productionActivation:false},
 originalAuthority:{graphAlgorithmBlob:pin.originalGraphAlgorithmBlob,sealAlgorithmBlob:pin.originalSealAlgorithmBlob,predecessorBlob:pin.originalPredecessorBlob,predecessorBinding:pin.originalPredecessorBinding,originalPublicPredecessorFixtureVerified:true},
 currentT3Subject:subject,subjectSha256:currentC3EvidenceDigest(subject),seals,
 checks:{sourceFiles:65,sourceSeals:4,componentIdentities:6,negativeControls:controls.length,controlIds:controls,originalFullModuleSubjectValidation:'PASS',canonicalPredecessorDigest:'PASS',nativeSourceIdentityOnly:true},
 originalFullChecks:[...T3_CURRENT_C3_CHECKS],originalPrebindingChecks:[...T3_CURRENT_C3_PREBIND_CHECKS],
 pending:['OWNER_EXPLICIT_EXACT_SUBJECT_DECISION','NATIVE_RECOVERY_AND_INSTALLED_READ_ONLY_WITNESS','CURRENT_RUNTIME_ACCEPTANCE','CURRENT_D4','FINAL_INSTALLED_QUALIFICATION'],
 productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',stageDPassed:false,productAccepted:false,publicationAuthorized:false};
writeFileSync(output,JSON.stringify({...record,recordSha256:currentC3EvidenceDigest(record)},null,2)+'\n',{flag:'wx'});
