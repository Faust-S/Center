import {readFileSync,writeFileSync,lstatSync} from "node:fs";
import {qualifyOwnerEvidence} from "./qualified-owner-receipt.mjs";
const expected=Object.freeze({
  "candidate": "cbda870e59d6ae83630036827d9d2890622655e9",
  "tree": "362dccf37a7944865290c279a717c216dd11d9d0",
  "original_t3": "683fcede8ca8882c70ed2e4d95ae9a11a98e2edf",
  "original_t3_tree": "5ac2508e8a4b36bade3cfc4110ae44e31570051b",
  "runId": 48394737398,
  "head": "f11ce40399f97765c07314244e0ed8aee03b7e94",
  "minimumNodeTests": 1445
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
