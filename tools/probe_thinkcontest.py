"""씽굿 목록 API 찾기용 1회성 진단 스크립트 (DB 안 씀)."""
import re, time
import requests
from urllib.parse import urljoin
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (compatible; contest-digest/1.0)", "Accept-Language": "ko-KR"})
idx = "https://www.thinkcontest.com/thinkgood/user/contest/index.do"
r = S.get(idx, timeout=20); html = r.text
print("INDEX", r.status_code, len(html))
srcs = re.findall(r'<script[^>]+src="([^"]+)"', html)
print("SCRIPTS", srcs)
def show(name, text):
    for m in re.finditer(r'.{0,200}(\.do["\'?]).{0,260}', text):
        print(f"[{name}]", m.group(0).replace("\n", " "))
show("inline", html)
for m in re.finditer(r'<form[^>]*>', html): print("FORM", m.group(0))
for m in re.finditer(r'<input[^>]+type="hidden"[^>]*>', html): print("HIDDEN", m.group(0)[:200])
for s in srcs:
    if any(k in s.lower() for k in ("jquery", "swiper", "cdn", "gtag", "kakao", "naver")): continue
    u = urljoin(idx, s); time.sleep(2)
    try:
        t = S.get(u, timeout=20).text
        print("JS", u, len(t)); show(s.split("/")[-1], t)
    except Exception as e: print("JSERR", u, e)
