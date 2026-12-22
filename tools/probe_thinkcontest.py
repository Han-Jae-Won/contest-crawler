"""씽굿 목록 API 찾기용 1회성 진단 스크립트 (DB 안 씀)."""
import json, re, time
import requests
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (compatible; contest-digest/1.0)", "Accept-Language": "ko-KR"})
B = "https://www.thinkcontest.com"
idx = B + "/thinkgood/user/contest/index.do"
S.get(idx, timeout=20); time.sleep(2)
cjs = S.get(B + "/_custom/thinkgood/resource/js/user/contest/contest.js", timeout=20).text
i = cjs.find("subList.do")
print("=== contest.js around subList\n", cjs[max(0, i - 3500): i + 1500])
time.sleep(2)
ujs = S.get(B + "/_custom/thinkgood/resource/js/util.js", timeout=20).text
for name in ("function requestToJSON", "function request(", "requestToJSON =", "request ="):
    j = ujs.find(name)
    if j >= 0:
        print(f"=== util.js {name}\n", ujs[j: j + 1800])
# 시도: 흔한 파라미터로 한 번 호출
time.sleep(2)
for body in ({"currentPageNo": 1, "recordCountPerPage": 10, "contest_field": "", "searchStatus": "Y", "sortType": "", "querystr": ""},):
    r = S.post(B + "/thinkgood/user/contest/subList.do", data=json.dumps(body),
               headers={"Content-Type": "application/json; charset=UTF-8", "X-Requested-With": "XMLHttpRequest", "Referer": idx}, timeout=20)
    print("=== TRY", r.status_code, r.headers.get("content-type"), r.text[:1500])
