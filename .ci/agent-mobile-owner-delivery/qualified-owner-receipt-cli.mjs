import {readFileSync,writeFileSync,lstatSync} from "node:fs";
import {qualifyOwnerEvidence} from "./qualified-owner-receipt.mjs";
const expected=Object.freeze({
  "candidate": "60fbd472a2ef610a36e723cbef8a8cb0194f1a67",
  "tree": "50628d4bf6d2dc51df0c4c230014f5896d211709",
  "original_t3": "70596406435db66d6fda82ea735906f43fa1025d",
  "original_t3_tree": "0455a845e88a334a75aaa2e60d87569aff652959",
  "runId": 47774276784,
  "head": "153ca4c578b97b8b2373308c68eabbd76e518a7b",
  "minimumNodeTests": 1437
});
const [runPath,requestPath,logPath,outputPath]=process.argv.slice(2);
if(process.argv.length!==6)throw Error("OWNER_QUALIFICATION_ARGUMENTS");
// Read bounded ordinary files only; never print their contents.
function bounded(path,limit){
  const st=lstatSync(path);
  if(!st.isFile()||st.size<1||st.size>limit)throw Error("OWNER_EVIDENCE_FILE");
  return readFileSync(path,"utf8");
}
const receipt=qualifyOwnerEvidence({run:JSON.parse(bounded(runPath,1024*1024)),request:JSON.parse(bounded(requestPath,8192)),log:bounded(logPath,20*1024*1024),expected});
writeFileSync(outputPath,JSON.stringify(receipt,null,2)+"\n",{flag:"wx",mode:0o600});
console.log("EXACT_INSTALLED_QUALIFICATION=PASS");
console.log("OWNER_QUALIFIED_NODE_TESTS="+receipt.nodeTests);
console.log("OWNER_QUALIFIED_T3_FILES="+receipt.t3Files);
