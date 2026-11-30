// Exact public editor, disposable synthetic inputs. This fixture deliberately
// exposes a constrained cross-origin viewport like installed Agent. It is not
// a Host, Kernel, persistence owner, signer or product release.
import {useState} from "react";
import {createRoot} from "react-dom/client";
import {WorkspaceMethodEditor} from "../../src/modules/base/features/workspace/WorkspaceMethodEditor";
import {createWorkspaceMethodDraft,prepareWorkspaceMethodPreview} from "../../src/modules/base/features/workspace/workspace-project-method.mjs";
import "../../src/styles.css";
import "../../src/styles/a11y.css";
const match=(value:string|undefined,expected:string)=>value===expected?"EXACT":!value?"EMPTY":expected.startsWith(value)?"PREFIX":"OTHER";
function App(){
 const [draft,setDraft]=useState(()=>createWorkspaceMethodDraft({allocate:p=>p+"nativeprobe"}));
 const [open,setOpen]=useState(false);
 const one=draft.steps[0],two=draft.steps[1];
 const checks=[["NAME",draft.name,"IWXA QA Method"],["OBJECTIVE",draft.objective,"Compare two supplier offers"],
 ["FIRST_NAME",one?.name,"Collect offers"],["FIRST_INSTRUCTION",one?.instruction,"Collect two offers"],
 ["SECOND_NAME",two?.name,"Compare offers"],["SECOND_INSTRUCTION",two?.instruction,"Compare cost and lead time"]];
 let valid=false;
 try{
  const model=prepareWorkspaceMethodPreview({workspaceId:"workspace:synthetic",objects:[],draft});
  valid=model.waves.length===2&&model.waves[0].length===1&&model.waves[1].length===1&&
    model.waves[0][0]===one.id&&model.waves[1][0]===two?.id&&
    checks.every(([,value,expected])=>value===expected);
 }catch{}
 return <main className="p-3 min-w-0">
  <header className="p-3 border border-slate-700 rounded"><h1>QA original Workspace</h1>
    <div className="h-20" aria-hidden="true"/>
    <button type="button" className="min-h-[44px] px-3 border rounded" onClick={()=>setOpen(v=>!v)}>{open?"Скрыть методику":"Методика"}</button>
  </header>
  {open&&<WorkspaceMethodEditor workspaceId="workspace:synthetic" draft={draft} objects={[]} selectedObjectIds={[]}
   selectionNeedsReview={false} onChange={setDraft}/>}
  <aside aria-label="Synthetic controlled state" className="p-2">
   {checks.map(([key,value,expected])=><p key={key}>{`QA_STATE_${key}_${match(value,expected!)}`}</p>)}
   <p>{valid?"QA_MODEL_EXACT":"QA_MODEL_INCOMPLETE"}</p>
  </aside>
 </main>;
}
createRoot(document.getElementById("root")!).render(<App/>);
