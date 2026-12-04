"""Public keyless search experiment. No SDK credentials, generation, raw page content or raw results retained."""
import json, time, urllib.request, urllib.error, urllib.parse, statistics
CASES=[
 ("K01","RFC 9309 Robots Exclusion Protocol",["rfc-editor.org","ietf.org"]),
 ("K02","Mozilla Readability GitHub documentation",["github.com/mozilla/readability"]),
 ("K03","Росстат индекс потребительских цен методология",["rosstat.gov.ru","rosstat.ru"]),
 ("K04","ФНС налог на профессиональный доход ставки",["nalog.gov.ru","npd.nalog.ru"]),
 ("K05","Victron MultiPlus II 48 5000 datasheet",["victronenergy.com"]),
 ("K06","Bibliothèque nationale de France Gallica",["bnf.fr"]),
]
URL="https://api.tavily.com/search"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect())
def parse_url(s):
    try:
        p=urllib.parse.urlsplit(s)
        if p.scheme in ("http","https") and p.hostname and not p.username and not p.password:return p
    except (ValueError,TypeError):pass
    return None
def anchor(p,anchors):
    for a in anchors:
        host,sep,path=a.partition("/")
        if (p.hostname==host or p.hostname.endswith("."+host)) and (not sep or p.path=="/"+path or p.path.startswith("/"+path+"/")):return True
    return False
preflight={}
try:
    req=urllib.request.Request(URL,method="OPTIONS",headers={"Origin":"https://iwxa.ru","Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"content-type,x-tavily-access-mode"})
    with opener.open(req,timeout=10) as res:
        preflight={"status":res.status,"origin":res.headers.get("Access-Control-Allow-Origin"),"headers":res.headers.get("Access-Control-Allow-Headers"),"methods":res.headers.get("Access-Control-Allow-Methods")}
except urllib.error.HTTPError as e:preflight={"status":e.code};e.close()
except (OSError,urllib.error.URLError) as e:preflight={"error":type(e).__name__}
rows=[];stop=None
for ident,q,anchors in CASES:
    if stop:
        rows.append({"id":ident,"status":"NOT_RUN","reason":stop});continue
    r={"id":ident};t=time.monotonic()
    payload=json.dumps({"query":q,"topic":"general","search_depth":"basic","max_results":5,"include_answer":False,"include_raw_content":False,"include_images":False,"auto_parameters":False},ensure_ascii=False).encode()
    try:
        req=urllib.request.Request(URL,data=payload,method="POST",headers={"Content-Type":"application/json","Accept":"application/json","Origin":"https://iwxa.ru","X-Tavily-Access-Mode":"keyless","User-Agent":"IWXA-T4-source-research/0.1 (+https://iwxa.ru)","Accept-Encoding":"identity"})
        with opener.open(req,timeout=20) as res:
            r.update(http=res.status,cors=res.headers.get("Access-Control-Allow-Origin"))
            raw=res.read(524289);r["bytes"]=len(raw)
            if len(raw)>524288 or "json" not in res.headers.get("Content-Type","").lower():raise ValueError("response")
            data=json.loads(raw);hits=data.get("results") if isinstance(data,dict) else None
            if not isinstance(hits,list) or len(hits)>5 or data.get("query")!=q:raise ValueError("schema")
            if data.get("answer") or any(isinstance(x,dict) and x.get("raw_content") for x in hits):raise ValueError("unexpected_generation_or_raw_content")
            valid=[];matched=[]
            for i,row in enumerate(hits,1):
                if not isinstance(row,dict):continue
                u=parse_url(row.get("url"))
                if not u or not isinstance(row.get("title"),str) or not row["title"].strip():continue
                valid.append(u)
                if anchor(u,anchors):matched.append(i)
            if hits and not valid:raise ValueError("all_invalid")
            r.update(status="OK",hits=len(hits),valid=len(valid),anchor_rank=min(matched) if matched else None,distinct_hosts=len({x.hostname for x in valid}))
    except urllib.error.HTTPError as e:
        r.update(status="HTTP_ERROR",http=e.code);e.close();stop="http_refusal_or_error"
    except (ValueError,TypeError,urllib.error.URLError,OSError) as e:
        r.update(status="ERROR",error_class=type(e).__name__);stop="transport_or_schema"
    r["ms"]=round((time.monotonic()-t)*1000);rows.append(r)
    if not stop and ident!=CASES[-1][0]:time.sleep(3)
ok=[r for r in rows if r["status"]=="OK"]
print(json.dumps({"kind":"WS1_TAVILY_KEYLESS","planned":len(CASES),"attempted":sum("ms" in r for r in rows),"ok":len(ok),"nonempty":sum(r["hits"]>0 for r in ok),"valid_links":sum(r["valid"] for r in ok),"anchor_top5":sum(r["anchor_rank"] is not None for r in ok),"cors_wildcard":sum(r["cors"]=="*" for r in ok),"p50_ms":statistics.median([r["ms"] for r in ok]) if ok else None,"paid_requests":0,"preflight":preflight,"rows":rows},ensure_ascii=False))
