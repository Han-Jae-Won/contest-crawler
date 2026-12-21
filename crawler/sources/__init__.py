"""사이트별 수집기.

각 수집기는 목록 페이지만 읽는다 (상세 페이지는 열지 않는다).
수집 항목은 제목·주최·기간·분야·원문 링크 같은 메타데이터뿐이고, 본문·포스터는 저장하지 않는다.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
from typing import Callable, Iterable
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from ..common import Contest, PoliteSession, parse_period

PROBE_DIR: pathlib.Path | None = None  # 설정되면 받은 원문을 저장 (구조 확인용)


def save_probe(name: str, body: str):
    if PROBE_DIR is None:
        return
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    (PROBE_DIR / name).write_text(body, encoding="utf-8")


def _container(a: Tag) -> Tag:
    node: Tag = a
    for _ in range(6):
        parent = node.parent
        if parent is None or not isinstance(parent, Tag):
            break
        node = parent
        if node.name in ("li", "tr", "article"):
            return node
    return node


_HOST = re.compile(r"주최(?:사|기관)?\s*[:：]?\s*([^\n|·]+?)(?:\s{2,}|\n|$|D-|접수|기간|조회)")
_CATS = re.compile(r"분야\s*[:：]\s*([^\n]+?)(?:\s{2,}|\n|$|주최)")


def extract_by_links(
    html: str,
    base_url: str,
    source: str,
    id_param: str | None = None,
    id_path: re.Pattern | None = None,
    today: dt.date | None = None,
) -> list[Contest]:
    """상세 링크 모양(쿼리 파라미터 또는 경로)으로 목록 항목을 찾는 범용 파서."""
    soup = BeautifulSoup(html, "html.parser")
    found: dict[str, Contest] = {}
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"])
        sid = None
        if id_param:
            sid = (parse_qs(urlparse(href).query).get(id_param) or [None])[0]
        elif id_path:
            m = id_path.search(urlparse(href).path)
            sid = m.group(1) if m else None
        if not sid or not sid.isdigit():
            continue
        title = a.get("title") or a.get_text(" ", strip=True)
        if not title:
            img = a.find("img", alt=True)
            title = img["alt"] if img else ""
        title = re.sub(r"\s+", " ", title).strip()
        if len(title) < 4:
            continue
        box = _container(a)
        text = box.get_text("\n", strip=True)
        start, end = parse_period(text, today)
        host_m = _HOST.search(text)
        cats_m = _CATS.search(text)
        c = Contest(
            source=source,
            source_id=sid,
            title=title,
            url=href,
            host=host_m.group(1).strip() if host_m else None,
            categories=[x.strip() for x in re.split(r"[,/]", cats_m.group(1))] if cats_m else [],
            start_date=start,
            end_date=end,
        )
        prev = found.get(sid)
        # 같은 항목에 링크가 여러 개면 정보가 더 많은 쪽을 남긴다
        if prev is None or (prev.end_date is None and c.end_date) or len(c.title) > len(prev.title):
            found[sid] = c
    return list(found.values())


def walk_json(obj, pred: Callable[[dict], bool]) -> Iterable[dict]:
    if isinstance(obj, dict):
        if pred(obj):
            yield obj
        for v in obj.values():
            yield from walk_json(v, pred)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_json(v, pred)


def next_data(html: str) -> dict | None:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def to_date(v) -> dt.date | None:
    """epoch(ms/s) 또는 ISO 문자열을 KST 날짜로."""
    if v is None or v == "":
        return None
    try:
        if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
            n = float(v)
            if n > 1e11:
                n /= 1000
            return dt.datetime.fromtimestamp(n, dt.timezone(dt.timedelta(hours=9))).date()
        s = str(v).replace("Z", "+00:00")
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo:
            d = d.astimezone(dt.timezone(dt.timedelta(hours=9)))
        return d.date()
    except (ValueError, OSError, OverflowError):
        return None


from . import contestkorea, linkareer, thinkcontest, wevity  # noqa: E402

ALL: dict[str, Callable[[PoliteSession, int], list[Contest]]] = {
    "wevity": wevity.collect,
    "contestkorea": contestkorea.collect,
    "thinkcontest": thinkcontest.collect,
    "linkareer": linkareer.collect,
}
