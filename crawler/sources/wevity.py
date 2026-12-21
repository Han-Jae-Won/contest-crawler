"""위비티 (www.wevity.com) — robots.txt: 전체 허용, Crawl-delay 3초(GPTBot).

목록: ?c=find&s=1&gub=1&gp=N  (gub=1 공모전)
상세 링크의 ix 파라미터를 게시물 번호로 쓴다.
"""
from ..common import Contest, PoliteSession
from . import extract_by_links, save_probe

BASE = "https://www.wevity.com/"


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    out: list[Contest] = []
    for p in range(1, pages + 1):
        url = f"{BASE}?c=find&s=1&gub=1&gp={p}"
        html = session.get(url).text
        save_probe(f"wevity_p{p}.html", html)
        items = extract_by_links(html, url, "wevity", id_param="ix")
        if not items:
            break
        out.extend(items)
    return out
