"""매일 실행: 사이트별로 목록을 모아 Supabase에 저장.

python -m crawler.main                 # 수집 + 저장
python -m crawler.main --probe probe/  # 원문만 저장 (DB 안 씀), 구조 확인용
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import traceback

from . import details, sources
from .common import PoliteSession


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=3, help="사이트당 목록 페이지 수")
    ap.add_argument("--only", nargs="*", help="특정 사이트만 (wevity contestkorea thinkcontest linkareer)")
    ap.add_argument("--probe", help="원문을 이 폴더에 저장하고 DB에는 쓰지 않음")
    args = ap.parse_args(argv)

    if args.probe:
        sources.PROBE_DIR = pathlib.Path(args.probe)
    db = None
    if not args.probe:
        from .db import DB
        db = DB()

    session = PoliteSession()
    failed = 0
    for name, collect in sources.ALL.items():
        if args.only and name not in args.only:
            continue
        err = None
        items = []
        try:
            items = collect(session, args.pages)
            if db and items:
                if name == "wevity":
                    sources.wevity.keep_exact_dates(items, db.select("contests", {
                        "select": "source_id,start_date,end_date", "source": "eq.wevity",
                        "start_date": "not.is.null", "source_id": f"in.({','.join(c.source_id for c in items)})"}))
                db.upsert_contests([c.to_row() for c in items])
        except Exception as e:  # 한 사이트가 실패해도 나머지는 계속
            err = f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}"
            failed += 1
        print(f"[{name}] {len(items)}건" + (f" 오류: {err.splitlines()[0]}" if err else ""))
        for c in items[:3]:
            print(f"   - {c.title} | 마감 {c.end_date} | {c.url}")
        if db:
            db.log_run(name, len(items), err)
    if db and not args.only:
        try:
            details.fill(db, session)
        except Exception as e:  # 상세를 못 읽어도 목록 수집은 성공으로 본다
            print(f"[상세] 오류: {type(e).__name__}: {e}")
    return 1 if failed == len(sources.ALL) else 0


if __name__ == "__main__":
    sys.exit(main())
