import datetime as dt

from crawler import alert, details
from crawler.common import Contest
from crawler.dedupe import group
from crawler.sources.wevity import keep_exact_dates


def row(id, source, title, end, **kw):
    return {"id": id, "source": source, "title": title, "end_date": end, "host": None if source == "wevity" else "주최",
            "interests": ["video"], "url": f"u{id}", "d_day": 10, "notified_new_at": None, "notified_deadline_at": None, **kw}


def test_groups_same_contest():
    pairs = [
        ("대성 AI영상광고 공모전", "2027-01-17", "대성 AI영상광고 공모전", "2027-01-18"),
        ("프뢰벨 창립 50주년 기념 가족사랑 공모전", "2027-01-03", "프뢰벨 가족사랑 공모전", "2027-01-03"),
        ("[VIVID] AI 영상 창작 공모전 RE:PLAY 2.5 (총상금 800만원)", "2027-01-11", "VIVID RE:PLAY 2.5 AI 영상 창작 공모전", "2027-01-12"),
        ("2027년 하반기 개관 예정 소사도서관 명칭 공모", "2026-12-30", "(가칭)소사도서관 명칭 공모", "2026-12-31"),
    ]
    for t1, e1, t2, e2 in pairs:
        g = group([row(2, "wevity", t2, e2), row(1, "linkareer", t1, e1)])
        assert len(g) == 1 and g[0][0]["id"] == 1, t1


def test_keeps_different_contests():
    pairs = [
        ("비너티 서포터즈 8기 모집", "2026-12-28", "비너티 서포터즈 9기 모집", "2026-12-28"),
        ("[가나시] 마스코트 캐릭터 공모전", "2027-01-15", "[다라군] 마스코트 캐릭터 공모전", "2027-01-15"),
        ("대성 AI영상광고 공모전", "2027-01-17", "대성 AI영상광고 공모전", "2027-01-19"),
        ("소사도서관 명칭 공모", "2027-01-17", "소사도서관 명칭 공모", None),
    ]
    for t1, e1, t2, e2 in pairs:
        assert len(group([row(1, "linkareer", t1, e1), row(2, "wevity", t2, e2)])) == 2, t1


class FakeDb:
    def __init__(self, rows):
        self.rows = rows

    def select(self, table, params):
        return self.rows


def test_alert_sends_same_contest_once_and_marks_both():
    a = row(1, "linkareer", "대성 AI영상광고 공모전", "2027-01-17")
    b = row(2, "wevity", "대성 AI영상광고 공모전", "2027-01-18")
    text, new_ids, _ = alert.build(FakeDb([a, b]))
    assert text.count("대성") == 1 and "2027-01-17" in text and new_ids == [1, 2]
    a["notified_new_at"] = "2026-12-23T00:00:00Z"
    assert "대성" not in alert.build(FakeDb([a, b]))[0]


def test_wevity_detail_period():
    html = """<ul class="cd-info-list"><li><span class="tit">접수기간</span>
      2026-12-01 ~ 2027-01-03 <span class="dday">D-11</span></li></ul>"""
    assert details.parse_wevity(html) == {"start_date": "2026-12-01", "end_date": "2027-01-03"}


def test_wevity_list_does_not_overwrite_exact_dates():
    def item(sid, end):
        return Contest("wevity", sid, "공모전", "u", end_date=end)

    items = [item("1", dt.date(2027, 1, 4)), item("2", dt.date(2027, 1, 20)), item("3", dt.date(2027, 1, 4)), item("4", None)]
    saved = [{"source_id": s, "start_date": "2026-12-01", "end_date": "2027-01-03"} for s in "124"]
    keep_exact_dates(items, saved)
    start, end = dt.date(2026, 12, 1), dt.date(2027, 1, 3)
    assert [(c.start_date, c.end_date) for c in items] == [
        (start, end),
        (None, dt.date(2027, 1, 20)),  # 기간이 바뀜 → 상세를 다시 읽는다
        (None, dt.date(2027, 1, 4)),  # 상세를 아직 안 읽음
        (start, end),
    ]
