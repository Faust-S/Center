// Disposable public-component diagnostic. No original Host, signer, Kernel,
// storage or product permission is supplied. Never included in product dist.
import {useState} from "react";
import {createRoot} from "react-dom/client";
import {WorkspaceMethodEditor} from "../../src/modules/base/features/workspace/WorkspaceMethodEditor";
import {createWorkspaceMethodDraft} from "../../src/modules/base/features/workspace/workspace-project-method.mjs";
import "../../src/styles.css";
import "../../src/styles/a11y.css";

const fixture={name:"IWXA QA Method",objective:"Compare two supplier offers",stageName:"Collect offers",instruction:"Collect two offers",multiline:"First line\nSecond line"};
const classify=(value:string,expected:string)=>value===expected?"EXACT":value===""?"EMPTY":expected.startsWith(value)?"PREFIX":"OTHER";
function App(){
 const [draft,setDraft]=useState(()=>createWorkspaceMethodDraft({allocate:p=>p+"nativeprobe"}));
 const current=draft.steps[0];
 const facts=[["NAME",draft.name,fixture.name],["OBJECTIVE",draft.objective,fixture.objective],
  ["STAGE_NAME",current.name,fixture.stageName],["INSTRUCTION",current.instruction,fixture.instruction],
  ["MULTILINE",draft.objective,fixture.multiline]];
 return <main className="p-3 max-w-5xl mx-auto">
  <aside aria-label="Synthetic controlled state"><h1>QA_CONTROLLED_STATE</h1>
   {facts.map(([key,value,expected])=><p key={key}>{`QA_STATE_${key}_${classify(value,expected)}`}</p>)}
  </aside>
  <WorkspaceMethodEditor workspaceId="workspace:synthetic" draft={draft} objects={[]} selectedObjectIds={[]}
   selectionNeedsReview={false} onChange={setDraft}/>
 </main>;
}
createRoot(document.getElementById("root")!).render(<App/>);
