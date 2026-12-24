"""알림 메시지 만들기: 새 공모전 + 마감 3일 이내, 관심 분야 두 묶음, 묶음마다 최대 4건.

python -m crawler.alert            # 메시지 출력 + (SLACK_WEBHOOK_URL 있으면) 전송 + 알림 표시
python -m crawler.alert --dry-run  # 출력만, DB 표시 안 함
"""
from __future__ import annotations

import argparse
import datetime as dt
import os

import requests

from .common import today_kst
from .db import DB
from .dedupe import group

GROUPS = {
    "개발·AI·창업": {"dev_ai_startup"},
    "슬로건·네이밍·영상·이미지": {"naming_slogan", "video", "image"},
}
PER_GROUP = 4
DEADLINE_DAYS = 3


def _merge(g: list[dict]) -> dict:
    """대표 글로 알리되, 묶인 글 중 하나라도 이미 알렸으면 다시 알리지 않는다."""
    return {
        **g[0],
        "ids": [r["id"] for r in g],
        "interests": sorted({i for r in g for i in r.get("interests") or []}),
        "notified_new_at": next((r["notified_new_at"] for r in g if r["notified_new_at"]), None),
        "notified_deadline_at": next((r["notified_deadline_at"] for r in g if r["notified_deadline_at"]), None),
    }


def build(db: DB) -> tuple[str, list[int], list[int]]:
    today = today_kst()
    rows = db.select(
        "contests_open",
        {"select": "id,source,title,host,interests,end_date,url,d_day,notified_new_at,notified_deadline_at",
         "order": "end_date.asc.nullslast"},
    )
    rows = [_merge(g) for g in group(rows)]
    lines = [f"공모전 알림 ({today:%m/%d})"]
    new_ids, dl_ids = [], []
    for gname, keys in GROUPS.items():
        mine = [r for r in rows if keys & set(r.get("interests") or [])]
        closing = [r for r in mine if r["d_day"] is not None and 0 <= r["d_day"] <= DEADLINE_DAYS
                   and not r["notified_deadline_at"]]
        fresh = [r for r in mine if not r["notified_new_at"] and r not in closing]
        picked = (closing + fresh)[:PER_GROUP]
        if not picked:
            continue
        lines.append(f"\n[{gname}]")
        for r in picked:
            tag = f"마감 D-{r['d_day']}" if r in closing else "새로 올라옴"
            end = f", {r['end_date']} 마감" if r["end_date"] else ""
            host = f" ({r['host']})" if r.get("host") else ""
            lines.append(f"• {r['title']}{host} — {tag}{end}\n  {r['url']}")
            (dl_ids if r in closing else new_ids).extend(r["ids"])
    if len(lines) == 1:
        lines.append("오늘은 새 공모전이나 마감 임박 공모전이 없어요.")
    return "\n".join(lines), new_ids, dl_ids


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    db = DB()
    text, new_ids, dl_ids = build(db)
    print(text)
    if args.dry_run:
        return
    hook = os.environ.get("SLACK_WEBHOOK_URL")
    if hook:
        requests.post(hook, json={"text": text}, timeout=20).raise_for_status()
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    db.mark(new_ids, "notified_new_at", now)
    db.mark(dl_ids, "notified_deadline_at", now)


if __name__ == "__main__":
    main()
