"""상세 페이지에서 1등 상금·총상금·응모 대상(위비티는 접수 기간도)만 읽는다 (본문·포스터는 저장하지 않는다).

공모전마다 한 번만 열고, 요청 간격은 목록과 같은 PoliteSession(3초)을 따른다.
링커리어는 총상금(만원 단위)만 제공하고 1등 상금 칸이 없다.
"""
from __future__ import annotations

import datetime as dt
import re

from bs4 import BeautifulSoup

from .common import PoliteSession, clean_target, find_dates, today_kst
from .sources import next_data, walk_json

MAX_PER_RUN = 200
MAX_FAILS = 3  # 한 사이트에서 연속으로 실패하면 그 사이트는 다음 실행으로 미룬다


def _money(text: str | None) -> str | None:
    text = re.sub(r"\s+", " ", text or "").strip(" .·-")
    return text[:60] if re.search(r"[1-9]", text) else None


def parse_contestkorea(html: str) -> dict:
    out: dict = {}
    for tr in BeautifulSoup(html, "html.parser").select("table tr"):
        cells = tr.find_all(["th", "td"])
        if len(cells) < 2:
            continue
        label = re.sub(r"\s", "", cells[0].get_text())
        value = cells[1].get_text(" ", strip=True)
        if label == "참가대상":
            out["target"] = clean_target(value)
        elif label == "시상내역":
            total = re.search(r"총상금\s*:\s*([^/)]+)", value)
            first = re.search(r"1위\s*:\s*([^/)]+)", value)
            out["prize_total"] = _money(total.group(1)) if total else None
            out["prize_first"] = _money(first.group(1)) if first else None
    return out


def parse_wevity(html: str) -> dict:
    labels = {"응모대상": "target", "총상금": "prize_total", "1등상금": "prize_first"}
    out: dict = {}
    for li in BeautifulSoup(html, "html.parser").select(".cd-info-list li"):
        text = re.sub(r"\s+", " ", li.get_text(" ", strip=True))
        if re.match(r"(?:접수|응모)\s*기간", text):
            dates = find_dates(text)
            if len(dates) >= 2 and dates[0] <= dates[1]:
                out["start_date"], out["end_date"] = dates[0].isoformat(), dates[1].isoformat()
        for label, key in labels.items():
            m = re.match(r"\s*".join(label) + r"\s*(.*)", text)
            if m:
                out[key] = clean_target(m.group(1)) if key == "target" else _money(m.group(1))
    return out


def parse_linkareer(html: str, source_id: str) -> dict:
    nd = next_data(html) or {}
    key = f"Activity:{source_id}"
    state = next(walk_json(nd, lambda d: isinstance(d.get(key), dict)), None)
    if not state:
        return {}
    act = state[key]
    names = []
    for t in act.get("targets") or []:
        t = state.get(t.get("__ref"), t) if isinstance(t, dict) else {}
        if t.get("name"):
            names.append(t["name"])
    reward = act.get("tenThousandUnitOfReward") or 0
    return {"target": clean_target(",".join(names)), "prize_total": f"{int(reward):,}만원" if reward else None}


def parse(source: str, source_id: str, html: str) -> dict:
    if source == "contestkorea":
        return parse_contestkorea(html)
    if source == "wevity":
        return parse_wevity(html)
    if source == "linkareer":
        return parse_linkareer(html, source_id)
    return {}


def fill(db, session: PoliteSession, limit: int = MAX_PER_RUN) -> None:
    rows = db.select("contests", {
        "select": "id,source,source_id,url",
        "source": "in.(contestkorea,wevity,linkareer)",
        # 위비티는 접수 시작일이 비어 있으면 마감일이 아직 D-day로 계산한 값이므로 상세를 (다시) 읽는다
        "and": f"(or(end_date.is.null,end_date.gte.{today_kst().isoformat()}),"
               "or(detail_fetched_at.is.null,and(source.eq.wevity,start_date.is.null)))",
        "order": "end_date.asc.nullslast,id.asc",
        "limit": str(limit),
    })
    fails: dict[str, int] = {}
    done = empty = 0
    for r in rows:
        src = r["source"]
        if fails.get(src, 0) >= MAX_FAILS:
            continue
        try:
            info = parse(src, r["source_id"], session.get(r["url"]).text)
        except Exception as e:  # 다음 실행에서 다시 시도
            fails[src] = fails.get(src, 0) + 1
            print(f"[상세] {src} {r['source_id']} 오류: {type(e).__name__}: {e}")
            continue
        fails[src] = 0
        info = {k: v for k, v in info.items() if v}
        empty += not info
        db.update_contest(r["id"], {**info, "detail_fetched_at": dt.datetime.now(dt.timezone.utc).isoformat()})
        done += 1
    print(f"[상세] {done}/{len(rows)}건 읽음, 상금·대상 정보 없음 {empty}건")
