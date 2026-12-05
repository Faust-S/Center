import {readFileSync,writeFileSync} from "node:fs";
import {qualifyOwnerEvidence} from "./qualified-owner-receipt.mjs";
const expected=Object.freeze({
  "candidate": "d5b62674a21327a0b18d7b358a6830169a5e5f2f",
  "tree": "4144b89489cba25c8bfb16a565d7af0fbc344018",
  "original_t3": "70596406435db66d6fda82ea735906f43fa1025d",
  "original_t3_tree": "0455a845e88a334a75aaa2e60d87569aff652959",
  "runId": 47537248282,
  "head": "c5562f903c0d283982a155ff0bc9e3c089e74fb4",
  "minimumNodeTests": 1352
});
const [runPath,requestPath,logPath,outputPath]=process.argv.slice(2);
if(process.argv.length!==6)throw Error("OWNER_QUALIFICATION_ARGUMENTS");
const receipt=qualifyOwnerEvidence({run:JSON.parse(readFileSync(runPath,"utf8")),request:JSON.parse(readFileSync(requestPath,"utf8")),log:readFileSync(logPath,"utf8"),expected});
writeFileSync(outputPath,JSON.stringify(receipt,null,2)+"\n",{flag:"wx",mode:0o600});
console.log("EXACT_INSTALLED_QUALIFICATION=PASS");
console.log("OWNER_QUALIFIED_NODE_TESTS="+receipt.nodeTests);
console.log("OWNER_QUALIFIED_T3_FILES="+receipt.t3Files);
