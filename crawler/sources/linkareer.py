"""링커리어 (linkareer.com) — robots.txt: /stem/learn/ 아래만 막음, 목록 허용.

목록: /list/contest?page=N (Next.js). 페이지에 실린 __NEXT_DATA__ JSON에서
id·title·마감일이 있는 활동 객체를 찾고, 없으면 /activity/<id> 링크로 찾는다.
"""
import re

from ..common import Contest, PoliteSession
from . import extract_by_links, next_data, save_probe, to_date, walk_json

LIST = "https://linkareer.com/list/contest"
ACT = re.compile(r"^/activity/(\d+)")

CLOSE_KEYS = ("recruitCloseAt", "recruitEndAt", "closeAt", "endAt")
START_KEYS = ("recruitStartAt", "startAt")


def _is_activity(d: dict) -> bool:
    return "title" in d and "id" in d and any(k in d for k in CLOSE_KEYS)


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    out: dict[str, Contest] = {}
    for p in range(1, pages + 1):
        url = f"{LIST}?page={p}"
        html = session.get(url).text
        save_probe(f"linkareer_p{p}.html", html)
        nd = next_data(html)
        got = 0
        if nd:
            for d in walk_json(nd, _is_activity):
                sid = str(d["id"])
                if not sid.isdigit():
                    continue
                org = d.get("organizationName")
                if not org and isinstance(d.get("organization"), dict):
                    org = d["organization"].get("name")
                cats = [c.get("name") for c in d.get("categories") or [] if isinstance(c, dict) and c.get("name")]
                out[sid] = Contest(
                    source="linkareer",
                    source_id=sid,
                    title=str(d["title"]),
                    url=f"https://linkareer.com/activity/{sid}",
                    host=org,
                    categories=cats,
                    start_date=next((to_date(d[k]) for k in START_KEYS if d.get(k)), None),
                    end_date=next((to_date(d[k]) for k in CLOSE_KEYS if d.get(k)), None),
                )
                got += 1
        if not got:
            for c in extract_by_links(html, url, "linkareer", id_path=ACT):
                out.setdefault(c.source_id, c)
                got += 1
        if not got:
            break
    return list(out.values())
