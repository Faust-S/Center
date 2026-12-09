import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
const [admit,graph,dist,core,kernel,work]=process.argv.slice(2);
const read=(dir,name)=>JSON.parse(readFileSync(join(dir,name),'utf8'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const put=(name,obj)=>writeFileSync(join(work,name),JSON.stringify(obj,null,2)+'\n',{flag:'wx'});
const ref=join(admit,'canonical/scripts');
const {verifyCurrentT3C3StageDMaterialization:verify}=await import(pathToFileURL(join(ref,'verify-c3-current-stage-d-materialization.mjs')));
const {buildCurrentT3C3StageDSubject:build,currentC3EvidenceDigest:digest}=await import(pathToFileURL(join(ref,'run-c3-project-process-activation-binding-plan.mjs')));
const {readStoredZip}=await import(pathToFileURL(join(ref,'zip-store.mjs')));
const subject=read(admit,'stage.json'), evidence=read(admit,'evidence.json');
assert.deepEqual(subject,build(evidence));
const checkoutGraph=read(graph,'candidate-current-subject-review.json');
const approved=subject.currentT3Subject;
assert.deepEqual(checkoutGraph.currentT3Subject,approved);
assert.equal(checkoutGraph.subjectSha256,subject.currentT3SubjectSha256);
const platformArchive=join(graph,'platform/platform-inputs.zip');
const manifest=readStoredZip(readFileSync(platformArchive)).get('t3-platform-inputs.json');
assert(manifest);
const platformManifest=join(work,'platform-manifest.json');
writeFileSync(platformManifest,manifest,{flag:'wx'});
const raw=verify({technicalReview:checkoutGraph,observedGraphReview:checkoutGraph,approvedEvidence:evidence,
 materialized:{platformArchive,platformManifest,kernelArchive:kernel,workspaceFirst:join(dist,'first-compiled'),
 workspaceSecond:join(core,'dist'),oneDistFirst:join(dist,'dist'),oneDistSecond:join(dist,'dist-second'),
 receiptFirst:join(dist,'receipt.json'),receiptSecond:join(dist,'receipt-second.json')}});
assert.equal(raw.status,'POST_ACCEPTANCE_MATERIALIZATION_VERIFIED');
assert.equal(raw.executionSubjectSha256,subject.executionSubjectSha256);
assert.equal(raw.releaseByteIdentityToPreAcceptance,true);
assert.equal(raw.productionWriteActivation,false);
assert.equal(raw.productAccepted,false);
assert.equal(raw.stageDPassed,false);
assert.equal(raw.fullStageDExecuted,false);
const ledger=read(work,'ledger.json');
assert.equal(ledger.runId,process.env.GITHUB_RUN_ID);
assert.equal(ledger.headSha,process.env.GITHUB_SHA);
assert.match(ledger.runId,/^[0-9]+$/);
assert.match(ledger.headSha,/^[a-f0-9]{40}$/);
assert.deepEqual(ledger.phases,['admission','original-kernel-first-build','two-workspaces-and-one-dists','independent-reconstruction-and-graph','second-kernel-build-and-source-integrity']);
assert.equal(approved.runtimeContractVersion,subject.requiredExecution.originalRuntimeContractVersion);
assert.equal(approved.runtimeContractVersion,'1.3.0');
const kernelFiles=readStoredZip(readFileSync(kernel));
const kernelPointer=JSON.parse(kernelFiles.get('_iwxa/current.json'));
assert.equal(kernelPointer.contract_version,approved.runtimeContractVersion);
const run={schema:'IWXA_T3_C3_CURRENT_D4_EXECUTION_RESULT_V1',status:'PASS',
 classification:'POST_ACCEPTANCE_STAGE_D_FULL_EXECUTION_PASS_CURRENT_SUBJECT',
 executionSubjectSha256:subject.executionSubjectSha256,subjectSha256:subject.currentT3SubjectSha256,
 runtimeAcceptanceReceiptSha256:evidence.runtimeAcceptance.lockSha256,qualificationReceiptSha256:evidence.qualification.receiptSha256,
 releaseZipSha256:raw.artifacts.oneDist.sha256,releaseByteIdentityToPreAcceptance:raw.releaseByteIdentityToPreAcceptance,
 materializationSha256:raw.materializationSha256,ledgerFileSha256:sha(readFileSync(join(work,'ledger.json'))),
 runId:ledger.runId,headSha:ledger.headSha,productionWriteActivation:false,productAccepted:false,
 finalInstalledQualification:'PENDING'};
put('raw-materialization.json',raw);
put('stage-d-result.json',run);
const d4={schema:'IWXA_T3_C3_CURRENT_D4_EVIDENCE_V1',status:'PASS',
 subjectSha256:run.subjectSha256,ownerId:evidence.qualification.ownerId,sourceFamilies:evidence.qualification.sourceFamilies,
 productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',runtimeAcceptanceReceiptSha256:run.runtimeAcceptanceReceiptSha256,
 qualificationReceiptSha256:run.qualificationReceiptSha256,releaseZipSha256:run.releaseZipSha256,
 releaseByteIdentityToPreAcceptance:true,rawStageDResultSha256:digest(run),executionSubjectSha256:run.executionSubjectSha256,
 postAcceptanceExecuted:true,productAccepted:false};
put('d4-evidence.json',{...d4,evidenceSha256:digest(d4)});
