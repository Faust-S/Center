"""Documented public targeted index and CC0 entity-link retrieval. No returned source text in logs."""
import json, time, urllib.request, urllib.error, urllib.parse
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect())
headers={"Accept":"application/json","Origin":"https://iwxa.ru","User-Agent":"IWXA-T4-Research/0.1 (+https://iwxa.ru)","Accept-Encoding":"identity"}
def get(endpoint,params):
    start=time.monotonic()
    try:
        req=urllib.request.Request(endpoint+"?"+urllib.parse.urlencode(params),headers=headers)
        with opener.open(req,timeout=15) as res:
            raw=res.read(524289)
            row={"http":res.status,"cors":res.headers.get("Access-Control-Allow-Origin"),"bytes":len(raw),"ms":round((time.monotonic()-start)*1000)}
            if len(raw)>524288 or "json" not in res.headers.get("Content-Type","").lower():raise ValueError("response")
            return row,json.loads(raw)
    except urllib.error.HTTPError as e:
        row={"http":e.code,"status":"HTTP_ERROR","ms":round((time.monotonic()-start)*1000)};e.close();return row,None
    except (OSError,ValueError,TypeError,urllib.error.URLError) as e:
        return {"status":"ERROR","class":type(e).__name__,"ms":round((time.monotonic()-start)*1000)},None
def matches(url,anchor):
    try:
        p=urllib.parse.urlsplit(url);host,_,path=anchor.partition("/")
        return p.scheme in ("http","https") and p.hostname and not p.username and not p.password and (p.hostname==host or p.hostname.endswith("."+host)) and (not path or p.path=="/"+path or p.path.startswith("/"+path+"/"))
    except (TypeError,ValueError):return False
wiki=[
 ("W01","en","European Central Bank",["ecb.europa.eu"]),
 ("W02","en","Mozilla Foundation",["mozilla.org"]),
 ("W03","ru","Банк России",["cbr.ru"]),
 ("W04","ru","Федеральная налоговая служба",["nalog.gov.ru"]),
 ("W05","ru","Федеральная служба государственной статистики",["rosstat.gov.ru","rosstat.ru","gks.ru"]),
 ("W06","fr","Bibliothèque nationale de France",["bnf.fr"]),
 ("W07","fr","Institut national de la statistique et des études économiques",["insee.fr"]),
 ("W08","fr","Météo-France",["meteofrance.com","meteo.fr"])
]
endpoint="https://www.wikidata.org/w/api.php";rows=[];stop=False
import re
for ident,lang,q,anchors in wiki:
    if stop:rows.append({"id":ident,"status":"NOT_RUN"});continue
    row,data=get(endpoint,{"action":"wbsearchentities","search":q,"language":lang,"uselang":lang,"type":"item","limit":5,"format":"json","origin":"*","maxlag":5})
    row["id"]=ident
    if data is None:stop=True
    elif not isinstance(data,dict) or data.get("success")!=1 or not isinstance(data.get("search"),list):row["status"]="API_ERROR";stop=True
    else:
        hits=data["search"];row.update(status="OK",entities=len(hits))
        first=hits[0].get("id") if hits and isinstance(hits[0],dict) else None
        if isinstance(first,str) and re.fullmatch(r"Q[1-9]\d{0,15}",first):
            time.sleep(1.5)
            details,body=get(endpoint,{"action":"wbgetclaims","entity":first,"property":"P856","format":"json","formatversion":2,"origin":"*","maxlag":5})
            row["claim_http"]=details.get("http");row["claim_ms"]=details["ms"];row["claim_cors"]=details.get("cors")
            if body is None:row["status"]="CLAIM_ERROR";stop=True
            elif not isinstance(body,dict) or body.get("error") or body.get("success",1)!=1 or not isinstance(body.get("claims"),(dict,list)):
                row["status"]="CLAIM_API_ERROR";stop=True
                if isinstance(body,dict):
                    row["has_claims"]="claims" in body
                    row["has_success"]="success" in body
                    row["has_error"]="error" in body
                    code=body.get("error",{}).get("code") if isinstance(body.get("error"),dict) else None
                    row["error_code"]=code if code in ("maxlag","ratelimited","badvalue","no-such-item","nosuchentity","invalid-entity-id","unknown_action","unknownerror") else "other_or_none"
            else:
                claims=body["claims"].get("P856",[]) if isinstance(body["claims"],dict) else ([] if not body["claims"] else None)
                if not isinstance(claims,list):row["status"]="CLAIM_SCHEMA_ERROR";stop=True
                else:
                    sites=[c.get("mainsnak",{}).get("datavalue",{}).get("value") for c in claims if isinstance(c,dict) and c.get("rank") in ("preferred","normal") and c.get("mainsnak",{}).get("snaktype")=="value"]
                    sites=[x for x in sites if isinstance(x,str)]
                    row.update(site_count=len(sites),expected_site=any(matches(site,anchor) for site in sites for anchor in anchors))
    rows.append(row)
    if not stop:time.sleep(1.5)
print(json.dumps({"kind":"WS1_WIKIDATA_ENTITY_SITES","rows":rows,"paid_requests":0},ensure_ascii=False),flush=True)
