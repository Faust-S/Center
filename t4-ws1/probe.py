"""Bounded anonymous research probe. No raw search results are printed or retained."""
import concurrent.futures
import json
import math
import pathlib
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
CASES = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))["cases"]
ORIGIN = "https://uslugovod.ru"
SOURCES = {
    "mwmbl_research_only": ("https://api.mwmbl.org/api/v2/search/", "q", 1.2),
    "freeserp_research_only": ("https://freeserp.ai/api.php?index=web&size=10", "q", 1.2),
}
MAX_BYTES = 524288
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def canonical(value):
    try:
        p = urllib.parse.urlsplit(value)
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
            return None
        return urllib.parse.urlunsplit((p.scheme, p.netloc.lower(), p.path or "/", p.query, ""))
    except (ValueError, TypeError):
        return None

def extract(value):
    if isinstance(value, dict):
        value = value.get("results")
    if not isinstance(value, list):
        raise ValueError("unexpected_shape")
    if any(not isinstance(r, dict) for r in value):
        raise ValueError("unexpected_item")
    return value

def text_value(x):
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return " ".join(text_value(v) for v in x)
    if isinstance(x, dict):
        return " ".join(text_value(v) for v in x.values())
    return ""

def normalized(x):
    return x.casefold().replace("ё", "е")

def counts(items, markers):
    seen = set()
    matches = []
    invalid = 0
    duplicates = 0
    for r in items[:10]:
        u = canonical(r.get("url") or r.get("URL") or r.get("link"))
        if not u:
            invalid += 1
            matches.append(False)
            continue
        if u in seen:
            duplicates += 1
            matches.append(False)
            continue
        seen.add(u)
        text = normalized(" ".join(text_value(r.get(k)) for k in ("title","Title","description","Description","snippet","Snippet","content","extract","Extract","body")))
        matches.append(all(normalized(m) in text for m in markers))
    return {"returned_top10":min(len(items),10),"unique_urls":len(seen),"duplicate_urls":duplicates,
            "invalid_urls":invalid,"lexical_matches_top5":sum(matches[:5]),"lexical_matches_top10":sum(matches)}

def probe(name, spec):
    endpoint, param, delay = spec
    opener = urllib.request.build_opener(NoRedirect())
    reports = []
    stopped = None
    failures = 0
    for case in CASES:
        if stopped:
            reports.append({"id":case["id"],"status":"NOT_RUN","reason":stopped})
            continue
        start = time.monotonic()
        row = {"id":case["id"]}
        try:
            url = endpoint + ("&" if "?" in endpoint else "?") + urllib.parse.urlencode({param:case["query"]})
            request = urllib.request.Request(url, headers={"Accept":"application/json","Origin":ORIGIN,
                "User-Agent":"IWXA-WS1-Research/0.1","Accept-Encoding":"identity"})
            with opener.open(request,timeout=8) as response:
                row["http_status"] = response.status
                row["cors_allow_origin"] = response.headers.get("Access-Control-Allow-Origin")
                raw = response.read(MAX_BYTES+1)
                row["response_body_bytes"] = len(raw)
                if len(raw)>MAX_BYTES:
                    raise ValueError("response_too_large")
                if "json" not in response.headers.get("Content-Type","").lower():
                    raise ValueError("non_json_response")
                row.update(counts(extract(json.loads(raw)), case["markers"]))
                row["status"]="OK"
                failures=0
        except urllib.error.HTTPError as e:
            row.update(status="HTTP_ERROR",http_status=e.code,retry_after=e.headers.get("Retry-After"))
            e.close()
            if e.code in (401,403,429,503):
                stopped="provider_refusal_or_limit"
            elif 300<=e.code<400:
                stopped="redirect_not_followed"
            else:
                failures += 1
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            row.update(status="TRANSPORT_ERROR",error_class=type(e).__name__)
            failures += 1
        except (ValueError, UnicodeError) as e:
            row.update(status="INVALID_RESPONSE",error_class=type(e).__name__)
            stopped="invalid_response_requires_review"
        if failures>=2:
            stopped="two_failures"
        row["elapsed_ms"]=round((time.monotonic()-start)*1000)
        reports.append(row)
        if not stopped:
            time.sleep(delay)
    ok=[r for r in reports if r["status"]=="OK"]
    latency=sorted(r["elapsed_ms"] for r in reports if "elapsed_ms" in r)
    return {"source":name,"planned":len(CASES),"attempted":len(latency),"ok":len(ok),
        "nonempty":sum(r["returned_top10"]>0 for r in ok),
        "tasks_with_lexical_match":sum(r["lexical_matches_top10"]>0 for r in ok),
        "unique_urls_per_query_sum":sum(r["unique_urls"] for r in ok),
        "duplicate_urls_sum":sum(r["duplicate_urls"] for r in ok),
        "lexical_matches_top5":sum(r["lexical_matches_top5"] for r in ok),
        "lexical_matches_top10":sum(r["lexical_matches_top10"] for r in ok),
        "body_bytes":sum(r.get("response_body_bytes",0) for r in reports),
        "p50_ms":statistics.median(latency) if latency else None,
        "p95_ms":latency[math.ceil(.95*len(latency))-1] if latency else None,
        "http_errors":sum(r["status"]=="HTTP_ERROR" for r in reports),
        "cors_eligible_ok":sum(r.get("cors_allow_origin") in ("*",ORIGIN) for r in ok),
        "stop_reason":stopped,"paid_requests":0,"rows":reports}

def self_test():
    assert len(CASES)==22
    assert len({c["category"] for c in CASES})==11
    assert all(sum(c["category"]==x["category"] for x in CASES)==2 for c in CASES)
    f=[{"url":"https://example.org/a#x","title":"Электрощит Казань"},
       {"url":"https://example.org/a","title":"Электрощит Казань"},
       {"url":"file:///a","title":"Электрощит Казань"}]
    assert counts(f,["электрощит","казан"])=={"returned_top10":3,"unique_urls":1,"duplicate_urls":1,"invalid_urls":1,"lexical_matches_top5":1,"lexical_matches_top10":1}
    assert counts([{"url":"https://example.org","title":"Электрощит","content":"Услуги в Казани"}],["электрощит","казан"])["lexical_matches_top10"]==1
    assert extract({"results":[]})==[]
    try:
        extract({"error":"not results"})
    except ValueError:
        pass
    else:
        raise AssertionError("invalid shape accepted")

if __name__=="__main__":
    self_test()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda item:probe(*item),SOURCES.items()))
    print(json.dumps({"kind":"WS1_DISCOVERY_PROBE_V2",
        "utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
        "limitations":["lexical proxy, not judged precision","no primary pages fetched","no raw result data retained",
                       "CORS header observation, not browser acceptance","Mwmbl and FreeSerp research only; commercial rights not cleared",
                       "body bytes exclude headers, DNS and TLS"],"sources":results},ensure_ascii=False))
