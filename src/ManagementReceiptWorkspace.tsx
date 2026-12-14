import {useEffect,useRef,useState} from 'react';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={view:any;invoke:Invoke;run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean;onConnect:()=>void;uncertain:boolean;onUncertain:(uncertain:boolean)=>void};
export default function ManagementReceiptWorkspace({view,invoke,run,busy,onConnect,uncertain,onUncertain}:Props){
 const [receipt,setReceipt]=useState<any>(null);
 const active=useRef(true),h=view.holder;
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 const available=view.provisionAvailable===true&&h.groupStates?.provision==='SIGNED_ACTIVE';
 const execute=(write:boolean)=>void run(async()=>{
   if(!available||(write&&(receipt?.status!=='NOT_CREATED'||uncertain)))return;
   const binding={organizationId:h.organizationId,workspaceId:h.workspaceId,actorId:h.personId,
     contextId:h.contextId,contextEpoch:h.contextEpoch};
   const r=await invoke('center_management_holder_result',{binding,
     operation:write?'d3ManagementResultWorkspaceInitialize':'d3ManagementResultWorkspaceReadback',
     input:write?{confirmed:true}:{}});
   if(!active.current||r?.status==='CANCELLED')return;
   if(r?.schema!=='IWXA_T3_MANAGEMENT_PROVISION_READBACK/1'||
      !Object.entries(binding).every(([k,v])=>r[k]===v)||
      !/^workspace:registry:[a-f0-9]{64}$/.test(r.receiptWorkspaceId??'')||
      r.receiptWorkspaceId===h.workspaceId||r.registryInitialized!==false||
      r.resultApplied!==false||r.companyWideDecisionVerified!==false||
      r.externalContextCoreApplied!==false||r.automaticRetryAllowed!==false||
      typeof r.createDispatched!=='boolean'||
      r.originalKernelReadback!==(r.status!=='OUTCOME_UNKNOWN')||
      (write?!['READY','OUTCOME_UNKNOWN'].includes(r.status)||
         (r.status==='OUTCOME_UNKNOWN'&&!r.createDispatched):
         !['READY','NOT_CREATED'].includes(r.status)||r.createDispatched))
     throw Error('CEN_MANAGEMENT_PROVISION_READBACK_REQUIRED');
   if(r.status==='OUTCOME_UNKNOWN')onUncertain(true);
   else if(r.status==='READY')onUncertain(false);
   setReceipt(r);
 });
 if(h.groupStates?.provision!=='SIGNED_ACTIVE')return null;
 return <section className="nested-form" data-testid="management-receipt-workspace">
   <div className="section-head"><h3>Служебная рабочая область</h3>
     {available&&receipt?.status==='READY'&&<span className="status neutral">Подготовлена</span>}</div>
   <p className="muted">Область хранит исходные записи применения результатов. Её подготовка не меняет рабочие документы, план Atlas или права сотрудников.</p>
   {!available?<div className="actions">
     <button type="button" className="secondary" disabled={busy||view.provisionConnectAvailable!==true}
       onClick={onConnect}>Подключить рабочую систему</button>
   </div>:<>
     {receipt?.status==='NOT_CREATED'&&<p role="status">Служебная область ещё не создана.</p>}
     {receipt?.status==='OUTCOME_UNKNOWN'&&<p role="status">Создание было отправлено, но состояние не подтверждено. Сначала проверьте исходную область. Автоматического повтора не будет.</p>}
     {uncertain&&receipt?.status==='NOT_CREATED'&&<p role="status">Область пока не подтверждена. Завершите сеанс и повторно подключитесь для проверки, прежде чем готовить её заново.</p>}
     <div className="actions">
       <button type="button" className="secondary" disabled={busy} onClick={()=>execute(false)}>Проверить область</button>
       <button type="button" className="primary" disabled={busy||uncertain||receipt?.status!=='NOT_CREATED'}
         onClick={()=>execute(true)}>Подготовить область</button>
     </div>
   </>}
 </section>;
}
