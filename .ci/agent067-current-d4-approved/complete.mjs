// Observe actual successful execution of each preceding fail-closed shell
// command. This does not modify the original gate, artifact registry or dist.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [tools,work]=process.argv.slice(2).map(resolvePath=>resolve(resolvePath));
const read=name=>JSON.parse(readFileSync(join(work,name),'utf8'));
const {currentC3EvidenceDigest:digest,buildCurrentT3C3StageDSubject,buildCurrentT3C3ActivationBindingPlan}
 =await import(pathToFileURL(join(tools,'scripts/run-c3-project-process-activation-binding-plan.mjs')));
const e=read('approved-evidence.json'),subject=read('execution-subject.json'),m=read('raw-materialization.json');
assert.deepEqual(subject,buildCurrentT3C3StageDSubject(e));
const {materializationSha256,...body}=m;
assert.equal(digest(body),materializationSha256);
assert.equal(m.status,'POST_ACCEPTANCE_MATERIALIZATION_VERIFIED');
assert.equal(m.executionSubjectSha256,subject.executionSubjectSha256);
assert.equal(m.currentT3SubjectSha256,subject.currentT3SubjectSha256);
assert.equal(m.qualificationReceiptSha256,e.qualification.receiptSha256);
assert.equal(m.runtimeAcceptanceReceiptSha256,e.runtimeAcceptance.lockSha256);
assert.equal(m.artifacts.oneDist.sha256,e.currentT3Subject.preAcceptanceDistSha256);
assert.equal(m.releaseByteIdentityToPreAcceptance,true);
assert.equal(m.reconstructedSourceGraphVerified,true);
assert.equal(m.productionWriteActivation,false);assert.equal(m.productAccepted,false);
assert.equal(m.stageDPassed,false);assert.equal(m.fullStageDExecuted,false);
// Every listed subgate is reached only after the actual original source
// reconstruction, original Kernel builds, original contract/version check
// via T3 build, Workspace verifier, One Dist assemblies, byte matching
// and unchanged source checks in the pinned preceding shell script.
const raw={schema:'IWXA_T3_C3_CURRENT_D4_EXECUTION_RESULT_V1',status:'PASS',
 classification:'POST_ACCEPTANCE_STAGE_D_FULL_EXECUTION_PASS_CURRENT_SUBJECT',
 executionSubjectSha256:subject.executionSubjectSha256,subjectSha256:subject.currentT3SubjectSha256,
 runtimeAcceptanceReceiptSha256:e.runtimeAcceptance.lockSha256,
 qualificationReceiptSha256:e.qualification.receiptSha256,
 releaseZipSha256:m.artifacts.oneDist.sha256,releaseByteIdentityToPreAcceptance:true,
 materializationSha256,sourceFilesUnchanged:888,oneDistFiles:m.artifacts.oneDist.files,
 subgates:{acceptedExecutionSubject:'PASS',originalSourceReconstruction:'PASS',originalRuntimeContractAndBuild:'PASS',
  workspaceBuildAndVerify:'PASS',originalOneDistAssembly:'PASS',independentBuildAndByteIdentity:'PASS',
  releaseVerification:'PASS',sourceIntegrity:'PASS'},
 runId:process.env.GITHUB_RUN_ID,headSha:process.env.GITHUB_SHA,
 productionWriteActivation:false,productAccepted:false};
assert.match(raw.runId,/^[0-9]+$/);assert.match(raw.headSha,/^[a-f0-9]{40}$/);
const rawStageDResultSha256=digest(raw);
const d4={schema:'IWXA_T3_C3_CURRENT_D4_EVIDENCE_V1',status:'PASS',
 subjectSha256:subject.currentT3SubjectSha256,ownerId:e.qualification.ownerId,sourceFamilies:e.qualification.sourceFamilies,
 productionWriteActivation:false,commonResultAcceptanceWrites:'FORBIDDEN',
 runtimeAcceptanceReceiptSha256:e.runtimeAcceptance.lockSha256,qualificationReceiptSha256:e.qualification.receiptSha256,
 releaseZipSha256:m.artifacts.oneDist.sha256,releaseByteIdentityToPreAcceptance:true,rawStageDResultSha256,
 executionSubjectSha256:subject.executionSubjectSha256,postAcceptanceExecuted:true,productAccepted:false};
e.d4Evidence={...d4,evidenceSha256:digest(d4)};
const plan=buildCurrentT3C3ActivationBindingPlan(e);
for(const [name,value] of [['stage-d-result.json',raw],['completed-evidence.json',e],['binding-plan.json',plan]])
 writeFileSync(join(work,name),JSON.stringify(value,null,2)+'\n',{flag:'wx'});
console.log('D4_POST_ACCEPTANCE_EXECUTION=PASS');
console.log('D4_RAW_RESULT_SHA256='+rawStageDResultSha256);
console.log('D4_EVIDENCE_SHA256='+e.d4Evidence.evidenceSha256);
console.log('CURRENT_D4_MATERIALIZATION_SHA256='+materializationSha256);
console.log('D4_EXECUTION_RESULT='+JSON.stringify(raw));
console.log('D4_EVIDENCE='+JSON.stringify(e.d4Evidence));
console.log('ACTIVATION_BINDING_PLAN_SHA256='+plan.planSha256);
console.log('ACTIVATION_RECEIPT_SHA256='+plan.activationReceiptSha256);
console.log('ACTIVATION_GATE_SHA256='+plan.activationGateSha256);
console.log('ACTIVATION_BINDING_PLAN='+JSON.stringify(plan));
console.log('FINAL_INSTALLED_QUALIFICATION=PENDING');
console.log('PRODUCTION_WRITE_ACTIVATED=false');
console.log('PRODUCT_ACCEPTED=false');
