"""Small public GDELT availability experiment. No private code, raw results or page text."""
import datetime as dt, json, statistics, time, urllib.request, urllib.error, urllib.parse
cases=[("N01","solar power"),("N02","central bank interest rates"),("N03","electric vehicles"),("N04","container shipping"),("N05","artificial intelligence education"),("N06","heat pumps")]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect())
def safe_link(s):
    try:
        p=urllib.parse.urlsplit(s)
        return p.scheme in ("http","https") and p.hostname and not p.username and not p.password
    except (ValueError,TypeError): return False
def seen_date(s,now):
    try:
        d=dt.datetime.strptime(s,"%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        age=(now-d).total_seconds()/3600
        return round(age,1) if age>=0 else None
    except (ValueError,TypeError): return None
rows=[];stop=None
for ident,q in cases:
    if stop:
        rows.append({"id":ident,"status":"NOT_RUN","reason":stop});continue
    t=time.monotonic();r={"id":ident};now=dt.datetime.now(dt.timezone.utc)
    url="https://api.gdeltproject.org/api/v2/doc/doc?"+urllib.parse.urlencode({"query":q,"mode":"ArtList","format":"json","maxrecords":10,"timespan":"7d","sort":"HybridRel"})
    try:
        req=urllib.request.Request(url,headers={"Accept":"application/json","Origin":"https://iwxa.ru","User-Agent":"IWXA-T4-source-research/0.1 (+https://iwxa.ru)","Accept-Encoding":"identity"})
        with opener.open(req,timeout=20) as res:
            r.update(http=res.status,cors=res.headers.get("Access-Control-Allow-Origin"))
            raw=res.read(524289);r["bytes"]=len(raw)
            if len(raw)>524288 or "json" not in res.headers.get("Content-Type","").lower():raise ValueError("response")
            data=json.loads(raw);a=data.get("articles") if isinstance(data,dict) else None
            if not isinstance(a,list) or len(a)>10:raise ValueError("schema")
            links=[x for x in a if isinstance(x,dict) and safe_link(x.get("url")) and isinstance(x.get("title"),str) and x["title"].strip()]
            dates=[seen_date(x.get("seendate"),now) for x in links];dates=[x for x in dates if x is not None]
            hosts={urllib.parse.urlsplit(x["url"]).hostname for x in links}
            r.update(status="OK",hits=len(a),valid=len(links),distinct_hosts=len(hosts),seen_age_hours=dates)
            if a and not links:raise ValueError("all_invalid")
    except urllib.error.HTTPError as e:
        r.update(status="HTTP_ERROR",http=e.code);e.close();stop="http_refusal_or_error"
    except (ValueError,TypeError,urllib.error.URLError,OSError) as e:
        r.update(status="ERROR",error_class=type(e).__name__);stop="transport_or_schema"
    r["ms"]=round((time.monotonic()-t)*1000);rows.append(r)
    if not stop and ident!=cases[-1][0]:time.sleep(6)
ok=[r for r in rows if r["status"]=="OK"]; ages=[x for r in ok for x in r["seen_age_hours"]]
print(json.dumps({"kind":"WS1_GDELT_NEWS_DISCOVERY","planned":len(cases),"attempted":sum("ms" in r for r in rows),"ok":len(ok),"nonempty":sum(r["hits"]>0 for r in ok),"valid_links":sum(r["valid"] for r in ok),"cors_wildcard":sum(r["cors"]=="*" for r in ok),"median_seen_age_hours":statistics.median(ages) if ages else None,"p50_ms":statistics.median([r["ms"] for r in ok]) if ok else None,"paid_requests":0,"rows":rows},ensure_ascii=False))
