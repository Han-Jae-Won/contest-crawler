"""알림에서 같은 공모전을 한 건으로 묶는다.

contests_open 뷰는 제목과 마감일이 똑같은 글만 합친다. 여기서는 제목이 조금 다르거나 마감일이 하루 어긋난 글도 묶는다.
idea-miner의 src/lib/contests.ts(mergeContests)와 같은 규칙이니, 고칠 때는 둘을 함께 고친다.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

SAME_TITLE = 0.8
# 어느 공모전 제목에나 있어 비교에 도움이 안 되는 말
_GENERIC = re.compile(r"공모전|공모|경진대회|경연대회|콘테스트|참가자|참여자|모집|선발")
# (가칭), (내용수정), [총상금 1,000만원], (~01/03)처럼 안내만 담은 괄호. 주최가 적힌 괄호는 구분에 필요해 남긴다
_NOTICE = re.compile(r"[(\[][^()\[\]]*(?:가칭|수정|총상금|~\s*[0-9])[^()\[\]]*[)\]]")
_OTHER = re.compile(r"[^0-9a-z가-힣]")


def _parts(title: str) -> tuple[str, set[str], set[str]]:
    text = _NOTICE.sub(" ", unicodedata.normalize("NFKC", title).lower())
    key = _OTHER.sub("", _GENERIC.sub(" ", text))
    return _OTHER.sub("", text), {key[i:i + 2] for i in range(len(key) - 1)}, set(re.findall(r"[0-9]+", text))


def _same_title(a: str, b: str) -> bool:
    full_a, grams_a, nums_a = _parts(a)
    full_b, grams_b, nums_b = _parts(b)
    if full_a == full_b:
        return True
    # 7기/8기, 유형1/유형2처럼 숫자가 서로 다르면 다른 공모전이다
    if not (nums_a <= nums_b or nums_b <= nums_a):
        return False
    small = min(len(grams_a), len(grams_b))
    if small < 5:  # 너무 짧은 제목은 우연히 겹치기 쉽다
        return False
    return len(grams_a & grams_b) / small >= SAME_TITLE


def _same_deadline(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return a == b
    return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days) <= 1


def group(rows: list[dict]) -> list[list[dict]]:
    """같은 공모전끼리 묶는다. 각 묶음의 첫 글이 대표 (위비티가 아니고 주최가 적힌 글 우선)."""
    groups: list[list[dict]] = []
    for r in rows:
        for g in groups:
            if any(_same_deadline(m["end_date"], r["end_date"]) and _same_title(m["title"], r["title"]) for m in g):
                g.append(r)
                break
        else:
            groups.append([r])
    for g in groups:
        g.sort(key=lambda r: (r["source"] == "wevity", not r.get("host"), r["id"]))
    return groups
