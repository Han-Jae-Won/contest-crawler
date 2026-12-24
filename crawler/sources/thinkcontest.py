"""씽굿 (www.thinkcontest.com) — robots.txt: 공모전 목록 허용(로그인·파일·업로드 경로만 막음).

목록 표는 페이지의 contest.js가 아래 JSON API로 불러온다 (2026-12-22 확인).
  POST /thinkgood/user/contest/subList.do  (Content-Type: application/json)
  응답: {"status": "1", "totalcnt": N, "listJsonData": [...]}
기본 정렬은 게시일(putup_sdt) 최신순. 접수가 끝난 항목(process=END)은 건너뛴다.
"""
from __future__ import annotations

import datetime as dt
import json

from ..common import Contest, PoliteSession, clean_target
from . import save_probe

BASE = "https://www.thinkcontest.com"
INDEX = f"{BASE}/thinkgood/user/contest/index.do"
API = f"{BASE}/thinkgood/user/contest/subList.do"
PER_PAGE = 20


def _date(v) -> dt.date | None:
    # "2027-01-13 00:00:00.0"
    try:
        return dt.date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def to_contest(el: dict) -> Contest | None:
    pk = str(el.get("contest_pk") or "")
    title = (el.get("program_nm") or "").replace("\ufeff", "").strip()  # 제목 앞에 BOM이 섞여 오기도 한다
    if not pk.isdigit() or not title or el.get("process") == "END":
        return None
    cats = [c.strip() for c in (el.get("contest_field_nm") or "").split(",") if c.strip()]
    return Contest(
        source="thinkcontest",
        source_id=pk,
        title=title,
        url=f"{BASE}/thinkgood/user/contest/view.do?contest_pk={pk}",
        host=el.get("host_company") or el.get("comapny_nm"),
        categories=cats,
        target=clean_target(el.get("enter_qualified_nm")),
        start_date=_date(el.get("accept_dt")),
        end_date=_date(el.get("finish_dt")),
    )


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    session.get(INDEX)  # 세션 쿠키
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": INDEX,
    }
    out: dict[str, Contest] = {}
    for p in range(1, pages + 1):
        body = {
            "recordsPerPage": PER_PAGE, "currentPageNo": p,
            "contest_field": "", "host_organ": "", "enter_qualified": "", "award_size": "",
            "searchStatus": "Y", "sidx": "", "sord": "",
        }
        r = session.post(API, data=json.dumps(body), headers=headers)
        save_probe(f"thinkcontest_p{p}.json", r.text)
        res = r.json()
        if str(res.get("status")) != "1":
            raise RuntimeError(f"thinkcontest subList status={res.get('status')} msg={res.get('msg')}")
        data = res.get("listJsonData") or []
        for el in data:
            c = to_contest(el)
            if c:
                out[c.source_id] = c
        if not data:  # 서버가 페이지당 건수를 10건으로 줄여 보낼 수 있어 빈 페이지에서만 멈춘다
            break
    return list(out.values())
