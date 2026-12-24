"""위비티 (www.wevity.com) — robots.txt: 전체 허용, Crawl-delay 3초(GPTBot).

목록: ?c=find&s=1&gub=1&gp=N  (gub=1 공모전)
상세 링크의 ix 파라미터를 게시물 번호로 쓴다.
목록에는 날짜 없이 D-day만 있고 그 숫자가 하루 늦게 바뀔 때가 있어, 정확한 접수 기간은 상세 페이지에서 읽는다.
"""
import datetime as dt
import re

from ..common import Contest, PoliteSession
from . import extract_by_links, save_probe

BASE = "https://www.wevity.com/"
BADGE = re.compile(r"(?:\s+(?:SPECIAL|IDEA|신규))+$")  # 제목 링크 안에 붙는 배지 글자


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    out: list[Contest] = []
    for p in range(1, pages + 1):
        url = f"{BASE}?c=find&s=1&gub=1&gp={p}"
        html = session.get(url).text
        save_probe(f"wevity_p{p}.html", html)
        items = extract_by_links(html, url, "wevity", id_param="ix")
        if not items:
            break
        for c in items:
            c.title = BADGE.sub("", c.title)
        out.extend(items)
    return out


def keep_exact_dates(items: list[Contest], saved: list[dict]) -> None:
    """상세에서 읽어 둔 접수 기간을 목록의 D-day 계산값이 덮어쓰지 않게 한다.

    이틀 이상 차이 나면 기간이 바뀐 것으로 보고 시작일을 비워 둔다 (상세를 다시 읽는 표시).
    """
    exact = {r["source_id"]: r for r in saved if r["start_date"] and r["end_date"]}
    for c in items:
        r = exact.get(c.source_id)
        if not r:
            continue
        end = dt.date.fromisoformat(r["end_date"])
        if c.end_date is None or abs((c.end_date - end).days) <= 1:
            c.start_date, c.end_date = dt.date.fromisoformat(r["start_date"]), end
