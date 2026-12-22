"""콘테스트코리아 (www.contestkorea.com) — robots.txt: 전체 허용.

목록: /sub/list.php?int_gbn=1&Txt_bcode=<분야코드>&page=N
본 목록(.list_style_2)만 읽는다. 옆 메뉴의 인기글에도 str_no 링크가 있어 페이지 전체를 훑으면 섞인다.
분야코드는 사이트 분야 메뉴 기준 (030310001 = 학문•과학•IT).
"""
import datetime as dt
import re
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

from ..common import Contest, PoliteSession, clean_target, parse_period, today_kst
from . import save_probe

BASE = "https://www.contestkorea.com/sub/list.php"
BCODES = {
    "030310001": "학문•과학•IT",
}
_MD = re.compile(r"(\d{1,2})\.(\d{1,2})\s*~\s*(\d{1,2})\.(\d{1,2})")


def _text(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip() if node else ""


def _start(period: str, end: dt.date | None) -> dt.date | None:
    """'12.14~01.24'처럼 연도 없는 접수 기간의 시작일. 연도는 마감일에서 거꾸로 맞춘다."""
    m = _MD.search(period)
    if not m or not end:
        return None
    month, day = int(m.group(1)), int(m.group(2))
    try:
        start = dt.date(end.year, month, day)
        return start if start <= end else dt.date(end.year - 1, month, day)
    except ValueError:
        return None


def _end(period: str, today: dt.date) -> dt.date | None:
    """접수가 끝난 항목은 D-day가 없다. 접수 기간의 마감 월일을 오늘과 가장 가까운 연도로 읽는다."""
    m = _MD.search(period)
    if not m:
        return None
    found = []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            found.append(dt.date(year, int(m.group(3)), int(m.group(4))))
        except ValueError:
            pass
    return min(found, key=lambda d: abs(d - today), default=None)


def parse(html: str, base_url: str, today: dt.date | None = None) -> list[Contest]:
    today = today or today_kst()
    out: dict[str, Contest] = {}
    for li in BeautifulSoup(html, "html.parser").select(".list_style_2 li"):
        a = li.select_one(".title a[href*='str_no=']")
        if not a:
            continue
        url = urljoin(base_url, a["href"])
        sid = parse_qs(urlparse(url).query).get("str_no", [""])[0]
        title = _text(a.select_one(".txt")) or _text(a)
        if not sid.isdigit() or not title:
            continue
        info = {}
        for row in li.select(".host li"):
            label = _text(row.strong)
            info[label] = _text(row)[len(label):].strip(" .")
        period = _text(li.select_one(".step-1"))
        _, end = parse_period(_text(li.select_one(".d-day")), today)
        end = end or _end(period, today)
        cat = _text(a.select_one(".category"))
        out[sid] = Contest(
            source="contestkorea",
            source_id=sid,
            title=title,
            url=url,
            host=info.get("주최") or None,
            target=clean_target(info.get("대상")),
            categories=[cat] if cat else [],
            start_date=_start(period, end),
            end_date=end,
        )
    return list(out.values())


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    out: list[Contest] = []
    for code in BCODES:
        for p in range(1, pages + 1):
            url = f"{BASE}?int_gbn=1&Txt_bcode={code}&page={p}"
            html = session.get(url).text
            save_probe(f"contestkorea_{code}_p{p}.html", html)
            items = parse(html, url)
            if not items:
                break
            out.extend(items)
    return out
