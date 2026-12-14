import {useEffect,useRef,useState} from 'react';
import {documentTaskSelection,verifyDocumentCatalog,verifyDocumentPage} from './management-company-document.mjs';
type Props={receipt:any;binding:any;invoke:(command:string,args?:Record<string,unknown>)=>Promise<any>;
 run:(action:()=>Promise<void>)=>Promise<void>;busy:boolean};
export default function ManagementDocumentPanel({receipt,binding,invoke,run,busy}:Props){
 const [catalog,setCatalog]=useState<any>(null),[page,setPage]=useState<any>(null);
 const [notice,setNotice]=useState(''),[history,setHistory]=useState<number[]>([]);
 const active=useRef(true);
 useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
 const selection=documentTaskSelection(receipt,binding);
 const command=(operation:string,input:Record<string,unknown>)=>invoke('center_management_holder_document',{
   operation,binding,input:{...selection,...input}});
 const load=(offset=0,digest:string|null=null)=>void run(async()=>{
   setPage(null);setHistory([]);setCatalog(null);setNotice('');
   const r=verifyDocumentCatalog(await command('d3ManagementDocumentCatalog',{offset,expectedCatalogDigest:digest}),binding,selection,offset,digest);
   if(!active.current)return;
   if(r.state==='SOURCE_HOLD'){setNotice('Не удалось подтвердить исходные документы. Проверьте действующие права и обновите приглашение.');return;}
   if(r.state==='SOURCE_CHANGED'){setNotice('Состав полученных пакетов изменился. Обновите список с начала.');return;}
   setCatalog(r);
 });
 const receive=()=>void run(async()=>{
   setNotice('');
   const r=await command('d3ManagementDocumentReceive',{});
   if(!active.current)return;
   if(r?.status==='CANCELLED'){setNotice('Выбор файла отменён.');return;}
   setCatalog(null);setPage(null);setHistory([]);
   const p=verifyDocumentPage(r,binding,selection,0,null);
   if(p.state==='SOURCE_HOLD'){setNotice('Документ не подтверждён. Проверьте поручение, получателя и актуальность подписанного приглашения.');return;}
   setPage(p);setNotice('Документ получен и прочитан из исходного Exchange. Это не приёмка результата.');
 });
 const read=(hash:string,offset=0,previous:any=null,back=false)=>void run(async()=>{
   setNotice('');setPage(null);
   const p=verifyDocumentPage(await command('d3ManagementDocumentReadback',{packageSha256:hash,offset}),binding,selection,offset,hash,previous);
   if(!active.current)return;
   if(p.state==='SOURCE_HOLD'){setHistory([]);setCatalog(null);setNotice('Документ больше не подтверждён текущими полномочиями.');return;}
   setPage(p);
   setHistory(old=>!previous?[]:back?old.slice(0,-1):[...old,previous.offset]);
 });
 return <section className="nested-form" data-testid="management-task-documents">
   <div className="section-head"><h3>Рабочие документы поручения</h3></div>
   <p className="muted">Получайте документы, адресованные вам исполнителем этого поручения. Чтение не означает принятия результата или изменения рабочей области.</p>
   <div className="actions">
     <button type="button" className="primary" disabled={busy} onClick={receive}>Получить документ .iwxa</button>
     <button type="button" className="secondary" disabled={busy} onClick={()=>load()}>Полученные документы</button>
   </div>
   {notice&&<p role="status">{notice}</p>}
   {catalog&&<div>
     {catalog.rows.length===0&&<p className="muted">{catalog.nextOffset===null&&catalog.offset===0&&catalog.held===0?'Подтверждённых документов по этому поручению не найдено.':'В этой части списка нет подтверждённых документов.'}</p>}
     {catalog.held>0&&<p className="muted">Не удалось подтвердить некоторые пакеты в прочитанной части: {catalog.held}.</p>}
     {catalog.rows.map((row:any)=><div className="simple-row" key={row.packageSha256}>
       <div style={{minWidth:0,flex:1,overflowWrap:'anywhere'}}><strong>{row.title||'Рабочий документ'}</strong>
         <small>Подписанная редакция · {row.totalTextLength} символов</small></div>
       <button type="button" className="secondary" disabled={busy} onClick={()=>read(row.packageSha256)}>Прочитать</button>
     </div>)}
     {(catalog.offset>0||catalog.nextOffset!==null)&&<div className="actions">
       <button className="quiet" disabled={busy||catalog.offset===0} onClick={()=>load(Math.max(0,catalog.offset-16),catalog.catalogDigest)}>Назад</button>
       <button className="quiet" disabled={busy||catalog.nextOffset===null} onClick={()=>load(catalog.nextOffset,catalog.catalogDigest)}>Далее</button>
     </div>}
   </div>}
   {page&&<div className="nested-form" data-testid="management-document-page">
     <div className="section-head"><h4>Подписанный документ</h4><button className="quiet" disabled={busy} onClick={()=>{setPage(null);setHistory([]);}}>Закрыть</button></div>
     <p className="muted">Исполнитель: {page.executorId} · Подпись подтверждена</p>
     <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',font:'inherit',margin:0}}>{page.text}</pre>
     <div className="actions">
       <button className="quiet" disabled={busy||history.length===0} onClick={()=>read(page.packageSha256,history[history.length-1],page,true)}>Назад</button>
       <small>{page.offset+1}–{page.offset+page.text.length} из {page.totalTextLength}</small>
       <button className="quiet" disabled={busy||page.nextOffset===null} onClick={()=>read(page.packageSha256,page.nextOffset,page)}>Далее</button>
     </div>
     <details><summary>Исходная редакция и пакет</summary>
       <p style={{overflowWrap:'anywhere'}}>{page.documentRevisionId}</p><p style={{overflowWrap:'anywhere'}}>{page.packageSha256}</p>
     </details>
   </div>}
 </section>;
}
