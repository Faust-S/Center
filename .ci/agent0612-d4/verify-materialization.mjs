#!/usr/bin/env node
import {createHash} from 'node:crypto';
import {existsSync,lstatSync,readFileSync,readdirSync,realpathSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {collectDirectoryEntries,createStoredZip,readStoredZip} from './zip-store.mjs';
import {buildCurrentT3C3StageDSubject,currentC3EvidenceDigest,T3_CURRENT_C3_APPROVED_PREBIND_SCHEMA} from './run-c3-project-process-activation-binding-plan.mjs';
import {reviewCurrentT3C3Readiness} from './review-c3-current-t3-readiness.mjs';
import {PROJECT_PROCESS_SOURCE_ACTIVATION,assertT3ProtectedProjectProcessActivationSubject} from '../src/modules/base/owners/project-process-source-owner.mjs';

const need=(condition,code)=>{if(!condition)throw Object.assign(Error(code),{code});};
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const readJson=path=>JSON.parse(readFileSync(path,'utf8'));
const runtimePath='_iwxa/runtime/0.3.6/runtime.js';
const MAX_ARCHIVE=256*1024*1024;
const MAX_FILE_COUNT=65534;

function regularFile(path){
 const info=lstatSync(path);
 need(info.isFile()&&!info.isSymbolicLink()&&info.size>0&&info.size<=MAX_ARCHIVE,
  'CURRENT_D4_FILE_INVALID');
 return readFileSync(path);
}
function entries(dir){
 const root=resolve(dir),rootInfo=lstatSync(root);
 need(rootInfo.isDirectory()&&!rootInfo.isSymbolicLink(),'CURRENT_D4_DIRECTORY_INVALID');
 let count=0,total=0;
 function walk(path){
  const st=lstatSync(path);
  need(!st.isSymbolicLink(),'CURRENT_D4_SYMLINK');
  if(st.isDirectory()){for(const name of readdirSync(path))walk(join(path,name));}
  else{
   need(st.isFile(),'CURRENT_D4_FILE_INVALID');
   count++;total+=st.size;
   need(count<=MAX_FILE_COUNT&&total<=MAX_ARCHIVE,'CURRENT_D4_INVENTORY_LIMIT');
  }
 }
 walk(root);
 need(count>0,'CURRENT_D4_EMPTY_INVENTORY');
 const list=collectDirectoryEntries(root);
 const names=list.map(row=>row.name);
 need(list.length===count&&new Set(names.map(n=>n.toLowerCase())).size===count&&
  names.every(n=>!n.includes('\\')&&!n.includes(':')&&
   n.split('/').every(p=>p!==''&&p!=='.'&&p!=='..')),'CURRENT_D4_INVENTORY_INVALID');
 return list;
}

export function verifyCurrentD4DirectoryPair(first,second,expectedSha256){
 need(realpathSync(first)!==realpathSync(second),'CURRENT_D4_BUILD_ALIAS');
 const a=entries(first),b=entries(second);
 const za=createStoredZip(a),zb=createStoredZip(b);
 need(za.equals(zb),'CURRENT_D4_INDEPENDENT_BUILD_MISMATCH');
 need(sha(za)===expectedSha256,'CURRENT_D4_ACCEPTED_ARCHIVE_MISMATCH');
 const parsed=readStoredZip(za);
 need(parsed.size===a.length&&a.every(r=>parsed.get(r.name)?.equals(r.bytes)),
  'CURRENT_D4_ARCHIVE_ROUNDTRIP_MISMATCH');
 return {sha256:sha(za),files:a.length,bytes:za.length};
}
function matchFile(path,expected,code){
 const data=regularFile(path);
 need(sha(data)===expected,code);
 return data;
}

export function verifyCurrentT3C3StageDMaterialization({technicalReview,observations,observedGraphReview,
 materialized,approvedEvidence=null}={}){
 const currentApproved=approvedEvidence?.qualification?.schema===T3_CURRENT_C3_APPROVED_PREBIND_SCHEMA;
 const historicalReview=currentApproved?null:reviewCurrentT3C3Readiness(technicalReview,observations);
 const subject=technicalReview.currentT3Subject;
 need(currentC3EvidenceDigest(observedGraphReview)===currentC3EvidenceDigest(technicalReview),
  'CURRENT_D4_RECONSTRUCTED_SOURCE_GRAPH_MISMATCH');
 assertT3ProtectedProjectProcessActivationSubject({currentT3Subject:subject,
  kernelSourceSha256:subject?.kernelSourceSha256,workspaceSha256:subject?.workspaceSha256,
  productGraphSha256:subject?.productGraphSha256,releaseZipSha256:subject?.preAcceptanceDistSha256});
 const approved=approvedEvidence!==null;
 const executionSubject=approved?buildCurrentT3C3StageDSubject(approvedEvidence):null;
 const {recordSha256,...reviewBody}=technicalReview;
 const subjectSha256=currentC3EvidenceDigest(subject);
 if(currentApproved){
  need(technicalReview.schema==='IWXA_T3_C3_CURRENT_SUBJECT_TECHNICAL_REVIEW_V1'&&
    technicalReview.status==='CANDIDATE_GRAPH_READY_FOR_REVIEW_NOT_AUTHORIZED'&&
    technicalReview.subjectSha256===subjectSha256&&currentC3EvidenceDigest(reviewBody)===recordSha256&&
    technicalReview.productionWriteActivation===false&&technicalReview.productAccepted===false,
    'CURRENT_D4_CURRENT_REVIEW_INVALID');
  const graph=technicalReview.graph;
  need(graph?.status==='T3_041_PROTECTED_K036_SUCCESSOR_CANDIDATE_NOT_CURRENT'&&
    graph.productionActivation===false&&graph.release_ready===false&&
    graph.coreSourceCommit===subject.coreSourceCommit&&graph.coreTreeSha===subject.coreTreeSha&&
    graph.componentsBindingSha256===subject.productGraphSha256&&
    currentC3EvidenceDigest(graph.components)===subject.productGraphSha256,
    'CURRENT_D4_CURRENT_GRAPH_INVALID');
 }
 const review=historicalReview??{subjectSha256,technicalReviewSha256:recordSha256};
 if(approved)need(executionSubject.currentT3SubjectSha256===review.subjectSha256,
  'CURRENT_D4_APPROVED_SUBJECT_MISMATCH');
 need(PROJECT_PROCESS_SOURCE_ACTIVATION.writesAuthorized===false&&
  PROJECT_PROCESS_SOURCE_ACTIVATION.expectedActivationReceiptSha256===null,
  'CURRENT_D4_PREBIND_GATE_REQUIRED');
 const m=materialized??{};
 const platform=matchFile(m.platformArchive,subject.platformArchiveSha256,'CURRENT_D4_PLATFORM_ARCHIVE_MISMATCH');
 const manifest=matchFile(m.platformManifest,subject.platformManifestSha256,'CURRENT_D4_PLATFORM_MANIFEST_MISMATCH');
 const kernel=matchFile(m.kernelArchive,subject.kernelArchiveSha256,'CURRENT_D4_KERNEL_ARCHIVE_MISMATCH');
 const kernelEntries=readStoredZip(kernel);
 const originalRuntime=kernelEntries.get(runtimePath);
 need(originalRuntime&&sha(originalRuntime)===subject.kernelRuntimeSha256,
  'CURRENT_D4_KERNEL_RUNTIME_MISMATCH');
 const workspace=verifyCurrentD4DirectoryPair(m.workspaceFirst,m.workspaceSecond,subject.workspaceSha256);
 const oneDist=verifyCurrentD4DirectoryPair(m.oneDistFirst,m.oneDistSecond,subject.preAcceptanceDistSha256);
 for(const [dir,receiptPath] of [[m.oneDistFirst,m.receiptFirst],[m.oneDistSecond,m.receiptSecond]]){
  const receipt=readJson(receiptPath),list=entries(dir);
  need(receipt.original_kernel_release_accepted===false&&receipt.original_runtime_unchanged===true&&
   receipt.original_protected_history_read_registered===true&&receipt.original_protected_history_write_activated===false&&
   receipt.original_kernel_candidate_artifact===subject.kernelArtifactId&&
   receipt.original_kernel_candidate_archive_sha256===subject.kernelArchiveSha256&&
   receipt.original_runtime_sha256===subject.kernelRuntimeSha256,'CURRENT_D4_ORIGINAL_ASSEMBLY_RECEIPT_MISMATCH');
  need(list.filter(x=>x.name.endsWith('/runtime.js')).length===1&&
   list.find(x=>x.name===runtimePath)?.bytes.equals(originalRuntime),'CURRENT_D4_ORIGINAL_RUNTIME_CHANGED');
 }
 const raw={
  schema:'IWXA_T3_C3_CURRENT_D4_RAW_MATERIALIZATION_V1',
  status:approved?'POST_ACCEPTANCE_MATERIALIZATION_VERIFIED':'TECHNICAL_REHEARSAL_MATERIALIZATION_VERIFIED',
  currentT3SubjectSha256:review.subjectSha256,
  technicalReviewSha256:review.technicalReviewSha256,
  reconstructedSourceGraphVerified:true,
  executionSubjectSha256:executionSubject?.executionSubjectSha256??null,
  qualificationReceiptSha256:executionSubject?.qualificationReceiptSha256??null,
  runtimeAcceptanceReceiptSha256:executionSubject?.runtimeAcceptanceReceiptSha256??null,
  artifacts:{platformArchiveSha256:sha(platform),platformManifestSha256:sha(manifest),
   kernelArchiveSha256:sha(kernel),kernelRuntimeSha256:sha(originalRuntime),
   workspace,oneDist},
  releaseByteIdentityToPreAcceptance:true,
  fullStageDExecuted:false,stageDPassed:false,productionWriteActivation:false,
  qualificationHarnessPersistent:false,commonResultAcceptanceWrites:'FORBIDDEN',productAccepted:false,
 };
 return {...raw,materializationSha256:currentC3EvidenceDigest(raw)};
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
 try{
  const [input,output,...extra]=process.argv.slice(2);
  need(input&&output&&!extra.length&&!existsSync(output),'CURRENT_D4_MATERIALIZATION_USAGE');
  const result=verifyCurrentT3C3StageDMaterialization(readJson(input));
  writeFileSync(output,JSON.stringify(result,null,2)+'\n',{flag:'wx'});
  console.log('CURRENT_D4_MATERIALIZED_ARTIFACTS=PASS');
  console.log('CURRENT_D4_MATERIALIZATION_SHA256='+result.materializationSha256);
  console.log('D4=NOT_ACCEPTED');
  console.log('PRODUCTION_WRITE_ACTIVATED=false');
 }catch(e){
  console.error(typeof e?.code==='string'&&/^CURRENT_D4_[A-Z_]+$/.test(e.code)?e.code:'CURRENT_D4_MATERIALIZATION_FAILED');
  process.exitCode=1;
 }
}
