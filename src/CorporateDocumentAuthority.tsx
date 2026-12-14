import {useEffect,useRef,useState} from 'react';
import {documentAuthorityBinding,documentAuthorityCommand,readDocumentPolicy,readDocumentTaskSelection,
 readDocumentGrant,prepareDocumentGrantIssue,documentDurationChoices} from '../runtime/cen03-document-authority.mjs';
type Invoke=(command:string,args?:Record<string,unknown>)=>Promise<any>;
type Props={organizationId:string;sourceGeneration:number;invoke:Invoke|null};
const duration=(n:number)=>n>=3600?(Math.floor(n/3600)+' ч. '+(n%3600?Math.floor(n%3600/60)+' мин.':'')):Math.floor(n/60)+' мин.';
const labels:Record<string,string>={NOT_ISSUED:'Не выдано',SIGNED_ACTIVE:'Действует',POLICY_UNAVAILABLE:'Не предусмотрено политикой',HOLD:'Требует проверки'};
export default function CorporateDocumentAuthority({organizationId,sourceGeneration,invoke}:Props){
 const [policy,setPolicy]=useState<any>(null),[preview,setPreview]=useState<any>(null);
 const [ttl,setTtl]=useState(0),[busy,setBusy]=useState(false),[notice,setNotice]=useState('');
 const [error,setError]=useState(false);
 const session=useRef<any>(null),seq=useRef(0),locked=useRef(false),selectedAt=useRef(0);
 const scope=useRef({organizationId,sourceGeneration});
 scope.current={organizationId,sourceGeneration};
 useEffect(()=>{seq.current++;locked.current=false;session.current=null;setPolicy(null);setPreview(null);setTtl(0);
   setBusy(false);setNotice('');setError(false);return()=>{seq.current++;locked.current=false;session.current=null;};
 },[organizationId,sourceGeneration]);
 const act=async(kind:'POLICY'|'ENABLE'|'SELECT'|'ISSUE')=>{
   if(!invoke||locked.current||(kind==='ENABLE'&&!policy)||(kind==='ISSUE'&&(!preview||!ttl)))return;
   const previousPolicy=policy,previousPreview=preview,previousTtl=ttl;
   const turn=++seq.current;
   const current=()=>turn===seq.current&&scope.current.organizationId===organizationId&&scope.current.sourceGeneration===sourceGeneration;
   locked.current=true;setBusy(true);setError(false);setNotice('');
   if(kind==='POLICY'||kind==='ENABLE'||kind==='SELECT'){setPreview(null);setTtl(0);}
   try{
     const owner=await invoke('center_corporate_state',{organizationId});
     if(!current())return;
     const binding=documentAuthorityBinding(owner,organizationId,kind==='POLICY'?null:session.current);
     session.current=binding;
     const args=kind==='ISSUE'?prepareDocumentGrantIssue(previousPreview,binding,previousTtl,
       Math.max(0,Math.ceil((Date.now()-selectedAt.current)/1000))):
       documentAuthorityCommand(binding,kind==='POLICY'?'d3EmployeeDocumentPolicyReadback':
        kind==='ENABLE'?'d3EmployeeDocumentPolicyEnable':'d3EmployeeDocumentTaskSelect',
        kind==='ENABLE'?{confirmed:true,expectedRegistryDigest:previousPolicy.registryDigest}:{});
     const value=await invoke('center_corporate_action',args);
     if(!current())return;
     if(value?.status==='CANCELLED'){
       setPolicy(previousPolicy);
       if(kind==='SELECT'||kind==='ISSUE'){setPreview(previousPreview);setTtl(previousTtl);}
       setNotice('Действие отменено.');return;
     }
     if(kind==='POLICY'||kind==='ENABLE'){
       setPolicy(readDocumentPolicy(value,binding,kind==='ENABLE'?previousPolicy:null));
       if(kind==='ENABLE')setNotice('Возможность выдачи прав подключена. Выберите подписанное поручение.');
     }else if(kind==='SELECT'){
       const read=readDocumentTaskSelection(value,binding);
       setPreview(read);selectedAt.current=Date.now();
       const choices=documentDurationChoices(read.view.maxTtlSeconds);
       setTtl(choices.filter(n=>n<=86400).at(-1)??choices[0]??0);
     }else{
       const view=readDocumentGrant(value,previousPreview.selection,binding);
       if(view.recordState!=='SIGNED_ACTIVE'||view.registryDigest===previousPreview.view.registryDigest||
          view.statusSequence<=previousPreview.view.statusSequence)throw Error('CEN_D3_DOCUMENT_GRANT_OUTCOME_UNKNOWN');
       setPreview({...previousPreview,view});setTtl(0);
       setNotice('Право подписано. Участникам требуется актуальный подписанный реестр через существующий обмен. Документы ещё не переданы.');
     }
   }catch{
     if(current()){setPreview(null);setTtl(0);setPolicy(null);session.current=null;setError(true);
       setNotice(kind==='ISSUE'||kind==='ENABLE'?
        'Запись не подтверждена. Снова прочитайте исходную политику и выберите поручение. Не повторяйте выдачу без проверки.':
        'Не удалось подтвердить подписанные сведения. Откройте исходную корпоративную Workspace и повторите чтение.');}
   }finally{if(current()){locked.current=false;setBusy(false);}}
 };
 const view=preview?.view;
 return <section className="card padded" data-testid="corporate-document-authority">
   <div className="section-head"><h2>Передача рабочих документов</h2>
     <button type="button" className="secondary" disabled={!invoke||busy} onClick={()=>void act('POLICY')}>Проверить возможность</button></div>
   <p className="muted">Разрешение относится к одному подписанному поручению. Оно не даёт права читать личную область сотрудника или принимать его результат.</p>
   {notice&&<p role={error?'alert':'status'}>{notice}</p>}
   {busy&&<p role="status">Чтение исходного реестра или подтверждение действия.</p>}
   {policy&&!policy.enabled&&<div className="simple-row"><div><strong>Выдача прав не подключена</strong>
     <small>Существующие права не изменятся.</small></div>
     <button type="button" className="primary" disabled={busy} onClick={()=>void act('ENABLE')}>Подключить</button></div>}
   {policy?.enabled&&<div className="actions"><button type="button" className="secondary" disabled={busy}
     onClick={()=>void act('SELECT')}>Выбрать подписанное поручение</button></div>}
   {preview&&view&&<div className="nested-form" data-testid="document-authority-task">
     <h3>{preview.taskSummary}</h3>
     <div className="simple-row"><div><small>Сотрудник</small><strong>{view.executorId}</strong></div>
       <div><small>Получатель</small><strong>{view.recipientId}</strong></div></div>
     <p><span className="status neutral">{labels[view.recordState]}</span>{view.expiresAt&&' · до '+new Date(view.expiresAt).toLocaleString('ru-RU')}</p>
     {view.recordState==='NOT_ISSUED'&&<div className="actions">
       <label>Срок разрешения<select value={ttl} disabled={busy||!ttl} onChange={e=>setTtl(Number(e.target.value))}>
         {!ttl&&<option value={0}>Нет доступного срока</option>}
         {documentDurationChoices(view.maxTtlSeconds).map(n=><option value={n} key={n}>{duration(n)}</option>)}
       </select></label>
       <button type="button" className="primary" disabled={busy||!ttl} onClick={()=>void act('ISSUE')}>Разрешить передачу</button></div>}
     {view.recordState==='HOLD'&&<p className="muted">Существующее право требует проверки. Новое разрешение не выдаётся.</p>}
     <details><summary>Подписанная редакция поручения</summary><p>{view.taskId}</p><p>{view.taskRevisionId}</p></details>
   </div>}
   {!invoke&&<p className="muted">Доступно в установленной программе.</p>}
 </section>;
}
