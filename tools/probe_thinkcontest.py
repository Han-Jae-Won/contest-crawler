"""씽굿 목록 API 찾기용 1회성 진단 스크립트 (DB 안 씀)."""
import json, re, time
import requests
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (compatible; contest-digest/1.0)", "Accept-Language": "ko-KR"})
B = "https://www.thinkcontest.com"
idx = B + "/thinkgood/user/contest/index.do"
html = S.get(idx, timeout=20).text
for sid in ("sidx", "sord"):
    m = re.search(rf'<select[^>]*id="{sid}"[^>]*>(.*?)</select>', html, re.S)
    print("SELECT", sid, re.findall(r'<option[^>]*value="([^"]*)"', m.group(1)) if m else None)
base = {"recordsPerPage": 10, "currentPageNo": 1, "contest_field": "", "host_organ": "",
        "enter_qualified": "", "award_size": "", "searchStatus": "Y"}
H = {"Content-Type": "application/json; charset=utf-8", "X-Requested-With": "XMLHttpRequest", "Referer": idx,
     "Accept": "application/json, text/javascript, */*; q=0.01"}
for extra in ({"sidx": "", "sord": ""}, {"sidx": "regdate", "sord": "desc"}, {}, {"sidx": "", "sord": "", "searchStatus": ""}):
    time.sleep(3)
    body = {**base, **extra}
    r = S.post(B + "/thinkgood/user/contest/subList.do", data=json.dumps(body), headers=H, timeout=20)
    j = r.json() if "json" in r.headers.get("content-type", "") else {}
    print("=== TRY", extra, r.status_code, j.get("status"), j.get("msg"), "totalcnt", j.get("totalcnt"))
    data = j.get("listJsonData") or []
    if data:
        print("KEYS", sorted(data[0].keys()))
        for el in data[:3]:
            print("ITEM", json.dumps({k: el.get(k) for k in el if not str(k).startswith("file")}, ensure_ascii=False)[:900])
        break
