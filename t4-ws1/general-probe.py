"""Public synthetic benchmark, not a copy of IWXA runtime.
No raw results retained. Known source URL matches are a retrieval proxy, not accuracy."""
import json, time, pathlib, statistics, urllib.request, urllib.parse, urllib.error, datetime
tasks=json.loads(pathlib.Path(__file__).with_name("general-cases.json").read_text(encoding="utf-8"))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect())
def anchor(url, anchors):
    try:
        u=urllib.parse.urlsplit(url)
        if u.scheme not in ("http","https") or not u.hostname or u.username or u.password: return False
        for a in anchors:
            host,sep,path=a.partition("/")
            if u.hostname==host or u.hostname.endswith("."+host):
                if not sep or u.path=="/"+path or u.path.startswith("/"+path+"/"): return True
    except (ValueError,TypeError): pass
    return False
def stamp(v,now):
    if not isinstance(v,str): return None
    try:
        d=datetime.date.fromisoformat(v[:10])
        days=(now-d).days
        return days if days>=0 else None
    except ValueError: return None
def probe():
    rows=[]; stop=None; now=datetime.datetime.now(datetime.timezone.utc).date()
    for task in tasks:
        if stop:
            rows.append({"id":task["id"],"status":"NOT_RUN","reason":stop}); continue
        t=time.monotonic(); r={"id":task["id"]}; q=task["query"]
        url="https://freeserp.ai/api.php?"+urllib.parse.urlencode({"index":"web","size":10,"q":q})
        try:
            req=urllib.request.Request(url,headers={"Accept":"application/json","Origin":"https://iwxa.ru","User-Agent":"IWXA-general-research/0.1","Accept-Encoding":"identity"})
            with opener.open(req,timeout=8) as res:
                r["http"]=res.status; r["cors"]=res.headers.get("Access-Control-Allow-Origin")
                raw=res.read(524289); r["bytes"]=len(raw)
                if len(raw)>524288 or "json" not in res.headers.get("Content-Type","").lower(): raise ValueError("response")
                data=json.loads(raw)
                # Check the documented API shape, independently of the closed implementation.
                if not isinstance(data,dict) or data.get("ok") is not True or data.get("index")!="web" or data.get("query")!=q or not isinstance(data.get("results"),list) or len(data["results"])>10: raise ValueError("shape")
                hits=data["results"]; ages=[]; valid=0; matches=[]; hosts=set()
                for i,h in enumerate(hits):
                    if not isinstance(h,dict): continue
                    u=h.get("url")
                    if not isinstance(u,str) or not isinstance(h.get("title"),str) or not h["title"].strip(): continue
                    p=urllib.parse.urlsplit(u)
                    if p.scheme not in ("http","https") or not p.hostname or p.username or p.password: continue
                    valid+=1; hosts.add(p.hostname)
                    if anchor(u,task["anchors"]): matches.append(i+1)
                    source=h.get("source")
                    age=stamp(source.get("captured_at") if isinstance(source,dict) else None,now)
                    if age is None: age=stamp(h.get("crawled_at"),now)
                    if age is not None: ages.append(age)
                r.update(status="OK",hits=len(hits),valid=valid,anchor_rank=min(matches) if matches else None,distinct_hosts=len(hosts),capture_age_days=ages)
        except urllib.error.HTTPError as e:
            r.update(status="HTTP_ERROR",http=e.code); e.close();stop="source_refusal_or_http_error"
        except (ValueError,TypeError,urllib.error.URLError,OSError) as e:
            r.update(status="ERROR",error_class=type(e).__name__);stop="source_or_transport_error"
        r["ms"]=round((time.monotonic()-t)*1000);rows.append(r)
        if not stop:time.sleep(1.2)
    ok=[r for r in rows if r["status"]=="OK"]
    ages=[a for r in ok for a in r["capture_age_days"]]
    out={"kind":"WS1_GENERAL_DISCOVERY","planned":len(tasks),"attempted":sum("ms" in r for r in rows),"ok":len(ok),"nonempty":sum(r["hits"]>0 for r in ok),
         "anchor_top5":sum(r["anchor_rank"] is not None and r["anchor_rank"]<=5 for r in ok),"anchor_top10":sum(r["anchor_rank"] is not None for r in ok),
         "valid_links":sum(r["valid"] for r in ok),"cors_wildcard":sum(r["cors"]=="*" for r in ok),
         "capture_dates":len(ages),"capture_age_p50_days":statistics.median(ages) if ages else None,
         "capture_age_max_days":max(ages) if ages else None,"bytes":sum(r.get("bytes",0) for r in rows),"p50_ms":statistics.median([r["ms"] for r in ok]) if ok else None,
         "paid_requests":0,"rows":rows}
    print(json.dumps(out,ensure_ascii=False))
if __name__=="__main__":
    assert len(tasks)==16
    assert anchor("https://docs.python.org/3/tutorial/",["docs.python.org"])
    assert not anchor("https://docs.python.org.evil.org/",["docs.python.org"])
    assert anchor("https://github.com/mozilla/readability/blob/main/README.md",["github.com/mozilla/readability"])
    assert not anchor("https://github.com/another/repo",["github.com/mozilla/readability"])
    probe()
