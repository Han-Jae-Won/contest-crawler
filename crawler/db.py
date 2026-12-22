"""Supabase REST(PostgREST) 접근. 라이브러리 없이 requests만 쓴다.

환경변수: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (GitHub Actions secret)
"""
from __future__ import annotations

import os

import requests


class DB:
    def __init__(self):
        self.url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1"
        key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        self.h = {"apikey": key, "Content-Type": "application/json"}
        # 새 secret key(sb_secret_...)는 JWT가 아니라서 Bearer로 보내면 거부된다. 기존 service_role(JWT)만 함께 보낸다.
        if not key.startswith("sb_"):
            self.h["Authorization"] = f"Bearer {key}"

    def upsert_contests(self, rows: list[dict]) -> None:
        """(source, source_id)가 같으면 갱신. first_seen_at·notified_*는 보내지 않으므로 그대로 남는다."""
        # 여러 페이지에 겹쳐 나온 항목이 한 요청에 두 번 있으면 Postgres가 upsert 전체를 거부한다
        rows = list({(r["source"], r["source_id"]): r for r in rows}.values())
        # 목록에 응모 대상이 없는 사이트는 칸을 빼고 보내, 상세 페이지에서 읽은 값을 지우지 않는다
        if not any(r.get("target") for r in rows):
            rows = [{k: v for k, v in r.items() if k != "target"} for r in rows]
        for i in range(0, len(rows), 200):
            r = requests.post(
                f"{self.url}/contests?on_conflict=source,source_id",
                headers={**self.h, "Prefer": "resolution=merge-duplicates,return=minimal"},
                json=rows[i : i + 200],
                timeout=30,
            )
            r.raise_for_status()

    def log_run(self, source: str, count: int, error: str | None) -> None:
        requests.post(
            f"{self.url}/contest_crawl_runs",
            headers={**self.h, "Prefer": "return=minimal"},
            json={"source": source, "item_count": count, "error": (error or None) and error[:2000]},
            timeout=30,
        ).raise_for_status()

    def select(self, table: str, params: dict) -> list[dict]:
        r = requests.get(f"{self.url}/{table}", headers=self.h, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def update_contest(self, contest_id: int, values: dict) -> None:
        requests.patch(
            f"{self.url}/contests",
            headers={**self.h, "Prefer": "return=minimal"},
            params={"id": f"eq.{contest_id}"},
            json=values,
            timeout=30,
        ).raise_for_status()

    def mark(self, ids: list[int], column: str, when_iso: str) -> None:
        if not ids:
            return
        r = requests.patch(
            f"{self.url}/contests",
            headers={**self.h, "Prefer": "return=minimal"},
            params={"id": f"in.({','.join(map(str, ids))})"},
            json={column: when_iso},
            timeout=30,
        )
        r.raise_for_status()
