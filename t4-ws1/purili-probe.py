"""Public documented Purili search preview. Retain no returned titles, text or URLs."""
import json, time, urllib.request, urllib.error, urllib.parse, statistics
CASES=[
 ("E01","RFC 6585 HTTP 429 Retry-After",["rfc-editor.org","ietf.org"]),
 ("E02","Mozilla Readability GitHub",["github.com/mozilla/readability"]),
 ("E03","European Central Bank key interest rates",["ecb.europa.eu"]),
 ("E04","Victron MultiPlus II 48 5000 datasheet",["victronenergy.com"]),
 ("R01","ФНС налог на профессиональный доход ставки",["nalog.gov.ru","npd.nalog.ru"]),
 ("R02","Росстат индекс потребительских цен",["rosstat.gov.ru","rosstat.ru"]),
 ("R03","Банк России ключевая ставка",["cbr.ru"]),
 ("R04","Государственная Третьяковская галерея билеты",["tretyakovgallery.ru"]),
 ("F01","Bibliothèque nationale de France Gallica",["bnf.fr"]),
 ("F02","INSEE indice des prix à la consommation",["insee.fr"]),
 ("F03","Service public France carte nationale identité",["service-public.fr","service-public.gouv.fr"]),
 ("F04","Météo France vigilance météorologique",["meteofrance.com"]),
]
URL="https://puri.li/api/search"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect())
def safe_url(s):
    try:
        p=urllib.parse.urlsplit(s)
        if p.scheme in ("http","https") and p.hostname and not p.username and not p.password:return p
    except (TypeError,ValueError):pass
    return None
def expected(p,anchors):
    for a in anchors:
        host,_,path=a.partition("/")
        if (p.hostname==host or p.hostname.endswith("."+host)) and (not path or p.path=="/"+path or p.path.startswith("/"+path+"/")):return True
    return False
rows=[];stop=None
for ident,q,anchors in CASES:
    if stop:
        rows.append({"id":ident,"status":"NOT_RUN","reason":stop});continue
    row={"id":ident};start=time.monotonic()
    try:
        params=urllib.parse.urlencode({"q":q,"page":1,"exact":1})
        req=urllib.request.Request(URL+"?"+params,headers={"Accept":"application/json","Origin":"https://iwxa.ru","User-Agent":"IWXA-T4-Research/0.1 (+https://iwxa.ru)","Accept-Encoding":"identity"})
        with opener.open(req,timeout=20) as res:
            row.update(http=res.status,cors=res.headers.get("Access-Control-Allow-Origin"))
            raw=res.read(524289);row["bytes"]=len(raw)
            if len(raw)>524288 or "json" not in res.headers.get("Content-Type","").lower():raise ValueError("response")
            data=json.loads(raw);hits=data.get("results") if isinstance(data,dict) else None
            if not isinstance(hits,list) or len(hits)>100 or data.get("page")!=1:raise ValueError("schema")
            if isinstance(data.get("correction"),dict) and data["correction"].get("type")=="showing":raise ValueError("query_changed")
            valid=[];ranks=[]
            for rank,hit in enumerate(hits[:10],1):
                if not isinstance(hit,dict) or not isinstance(hit.get("title"),str) or not hit["title"].strip():continue
                p=safe_url(hit.get("url"))
                if not p:continue
                valid.append(p)
                if expected(p,anchors):ranks.append(rank)
            if hits and not valid:raise ValueError("all_invalid")
            row.update(status="OK",hits=len(hits),valid_top10=len(valid),expected_rank=min(ranks) if ranks else None,distinct_hosts=len({p.hostname for p in valid}),source_crawled=sum(isinstance(x,dict) and x.get("source")=="crawled" for x in hits[:10]))
    except urllib.error.HTTPError as e:
        row.update(status="HTTP_ERROR",http=e.code);e.close();stop="http_refusal_or_error"
    except (ValueError,TypeError,OSError,urllib.error.URLError) as e:
        row.update(status="ERROR",error_class=type(e).__name__);stop="transport_or_schema"
    row["ms"]=round((time.monotonic()-start)*1000);rows.append(row)
    if not stop and ident!=CASES[-1][0]:time.sleep(2)
ok=[r for r in rows if r["status"]=="OK"]
print(json.dumps({"kind":"WS1_PURILI_PUBLIC","planned":len(CASES),"attempted":sum("ms" in r for r in rows),"ok":len(ok),"nonempty":sum(r["hits"]>0 for r in ok),"valid_top10":sum(r["valid_top10"] for r in ok),"expected_top5":sum(r["expected_rank"] is not None and r["expected_rank"]<=5 for r in ok),"expected_top10":sum(r["expected_rank"] is not None for r in ok),"cors_wildcard":sum(r["cors"]=="*" for r in ok),"p50_ms":statistics.median([r["ms"] for r in ok]) if ok else None,"paid_requests":0,"rows":rows},ensure_ascii=False))
