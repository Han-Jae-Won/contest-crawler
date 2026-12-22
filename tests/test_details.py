import json

from crawler import details
from crawler.common import clean_target
from crawler.db import DB


def test_contestkorea_detail():
    html = """<table><tr><th>주최 . 주관</th><td>교육부</td></tr><tr><th>참가대상</th><td>대학생 , 일반인</td></tr>
    <tr><th>시상내역</th><td>상금+상품(총상금 : 3,000만원 / 1위 : 500만원 / 상장 )</td></tr></table>"""
    assert details.parse_contestkorea(html) == {"target": "대학생, 일반인", "prize_total": "3,000만원", "prize_first": "500만원"}
    none = "<table><tr><th>시상내역</th><td>상장</td></tr></table>"
    assert details.parse_contestkorea(none) == {"prize_total": None, "prize_first": None}


def test_wevity_detail():
    html = """<ul class="cd-info-list"><li><span>분야</span>영상</li><li><span>응모대상</span>제한없음</li>
    <li><span>총 상금</span>1천만원이하</li><li><span>1등 상금</span>100만원</li></ul>"""
    assert details.parse_wevity(html) == {"target": "제한 없음", "prize_total": "1천만원이하", "prize_first": "100만원"}


def test_linkareer_detail():
    state = {"Activity:7": {"targets": [{"__ref": "ActivityTarget:1"}], "tenThousandUnitOfReward": 1500},
             "ActivityTarget:1": {"name": "대학생"}}
    html = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps({"props": {"apollo": state}})}</script>'
    assert details.parse_linkareer(html, "7") == {"target": "대학생", "prize_total": "1,500만원"}
    assert details.parse_linkareer("<html></html>", "7") == {}


def test_clean_target():
    assert clean_target("누구나 , 유치원 , 초등학생") == "제한 없음"
    assert clean_target("해당자 ▶") == "해당자"
    assert clean_target(" ") is None


def test_fill_reads_once_and_stops_after_failures():
    rows = [{"id": i, "source": "wevity", "source_id": str(i), "url": f"u{i}"} for i in range(6)]
    saved, opened = {}, []

    class Db:
        def select(self, table, params):
            return rows

        def update_contest(self, cid, values):
            saved[cid] = values

    class Session:
        def get(self, url):
            opened.append(url)
            if url != "u0":
                raise RuntimeError("busy")
            return type("R", (), {"text": '<ul class="cd-info-list"><li>1등 상금 100만원</li></ul>'})()

    details.fill(Db(), Session())
    assert list(saved) == [0] and saved[0]["prize_first"] == "100만원" and saved[0]["detail_fetched_at"]
    assert opened == ["u0", "u1", "u2", "u3"]


def test_upsert_keeps_target_from_detail(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb_secret_dummy")
    sent = []
    ok = type("Ok", (), {"raise_for_status": lambda self: None})()
    monkeypatch.setattr("crawler.db.requests.post", lambda url, **kw: sent.append(kw["json"]) or ok)
    DB().upsert_contests([{"source": "wevity", "source_id": "1", "target": None}])
    DB().upsert_contests([{"source": "contestkorea", "source_id": "1", "target": "대학생"}])
    assert "target" not in sent[0][0] and sent[1][0]["target"] == "대학생"
