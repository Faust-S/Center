"""Independent public source probe. Uses only public synthetic queries.
No private runtime, user data, author contact fields or full text in this run."""
import json, re, time, pathlib, statistics, urllib.request, urllib.parse, urllib.error
cases=json.loads(pathlib.Path(__file__).with_name("crossref-cases.json").read_text(encoding="utf-8"))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect())
rows=[]; stop=None
for case in cases:
    if stop:
        rows.append({"id":case["id"],"status":"NOT_RUN","reason":stop}); continue
    start=time.monotonic(); r={"id":case["id"]}
    url="https://api.crossref.org/works?"+urllib.parse.urlencode({
        "rows":10,"select":"DOI,title,container-title,published,type","query.bibliographic":case["query"]})
    try:
        req=urllib.request.Request(url,headers={"Accept":"application/json","Origin":"https://iwxa.ru","User-Agent":"IWXA-research-benchmark/0.1","Accept-Encoding":"identity"})
        with opener.open(req,timeout=8) as res:
            r["http"]=res.status; r["cors"]=res.headers.get("Access-Control-Allow-Origin")
            r["rate_limit"]=res.headers.get("X-Rate-Limit-Limit");r["concurrency"]=res.headers.get("X-Concurrency-Limit")
            raw=res.read(524289);r["bytes"]=len(raw)
            if len(raw)>524288 or "json" not in res.headers.get("Content-Type","").lower(): raise ValueError("response")
            data=json.loads(raw)
            if data.get("status")!="ok" or data.get("message-type")!="work-list":raise ValueError("shape")
            items=data.get("message",{}).get("items")
            if not isinstance(items,list) or len(items)>10:raise ValueError("items")
            seen=set();matches=[];valid=0;dates=0;unexpected=set()
            for i,item in enumerate(items):
                if not isinstance(item,dict):continue
                unexpected.update(set(item)-{"DOI","title","container-title","published","type"})
                doi=item.get("DOI");titles=item.get("title")
                if not isinstance(doi,str) or not re.fullmatch(r"10\.\d{4,9}/\S+",doi) or not isinstance(titles,list) or not titles or not isinstance(titles[0],str) or not titles[0].strip():continue
                doi=doi.lower()
                if doi in seen:continue
                seen.add(doi);valid+=1
                if doi in case["expected"]:matches.append(i+1)
                if isinstance(item.get("published"),dict) and item["published"].get("date-parts"):dates+=1
            r.update(status="OK",returned=len(items),valid=valid,dates=dates,expected_rank=min(matches) if matches else None,unexpected_field_count=len(unexpected))
    except urllib.error.HTTPError as e:
        r.update(status="HTTP_ERROR",http=e.code);e.close();stop="http_error"
    except (ValueError,TypeError,urllib.error.URLError,OSError) as e:
        r.update(status="ERROR",error_class=type(e).__name__);stop="invalid_or_unavailable"
    r["ms"]=round((time.monotonic()-start)*1000);rows.append(r)
    if not stop:time.sleep(1.2)
ok=[r for r in rows if r["status"]=="OK"]
print(json.dumps({"kind":"WS1_CROSSREF_METADATA","attempted":sum("ms" in r for r in rows),"ok":len(ok),
    "expected_top5":sum(r["expected_rank"] is not None and r["expected_rank"]<=5 for r in ok),
    "expected_top10":sum(r["expected_rank"] is not None for r in ok),"valid_dois":sum(r["valid"] for r in ok),
    "dated_records":sum(r["dates"] for r in ok),"cors_eligible":sum(r["cors"] in ("*","https://iwxa.ru") for r in ok),
    "p50_ms":statistics.median(r["ms"] for r in ok) if ok else None,"bytes":sum(r.get("bytes",0) for r in rows),"paid_requests":0,
    "rows":rows},ensure_ascii=False))
