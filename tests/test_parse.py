import datetime as dt

from crawler.common import classify, parse_period
from crawler.sources import extract_by_links, next_data, to_date, walk_json

T = dt.date(2026, 12, 21)


def test_period_formats():
    assert parse_period("접수기간 2026.12.01 ~ 2027.01.15", T) == (dt.date(2026, 12, 1), dt.date(2027, 1, 15))
    assert parse_period("26.12.01~27.01.15", T) == (dt.date(2026, 12, 1), dt.date(2027, 1, 15))
    assert parse_period("D-12", T) == (None, dt.date(2027, 1, 2))
    assert parse_period("2027년 1월 5일 마감", T) == (None, dt.date(2027, 1, 5))
    assert parse_period("조회 123", T) == (None, None)


def test_classify():
    assert classify("2027 AI 해커톤", []) == ["dev_ai_startup"]
    assert "naming_slogan" in classify("도시 브랜드 슬로건 공모", [])
    assert set(classify("숏폼 영상·사진 공모전", [])) == {"video", "image"}
    assert classify("WAIT 캠페인", []) == []


def test_extract_list_rows():
    html = """
    <ul>
      <li><a href="?c=find&s=1&gub=1&cidx=21&ix=95810">2027 청년 AI 아이디어 공모전</a>
          <div>분야 : 웹/모바일/IT, 기획/아이디어</div><div>주최 : 과학기술정보통신부</div><span>D-12</span></li>
      <li><a href="?c=find&s=1&gub=1&cidx=21&ix=95811">도시 슬로건 공모</a><span>2026.12.01 ~ 2027.01.10</span></li>
      <li><a href="?c=find&s=1">공모전</a></li>
    </ul>"""
    items = extract_by_links(html, "https://www.wevity.com/?c=find&s=1", "wevity", id_param="ix", today=T)
    by = {c.source_id: c for c in items}
    assert set(by) == {"95810", "95811"}
    a = by["95810"]
    assert a.end_date == dt.date(2027, 1, 2)
    assert a.host == "과학기술정보통신부"
    assert "웹" in a.categories and a.url.startswith("https://www.wevity.com/")
    assert by["95811"].end_date == dt.date(2027, 1, 10)


def test_next_data_walk():
    html = '<script id="__NEXT_DATA__" type="application/json">{"props":{"x":[{"id":"344044","title":"테스트 공모전","recruitCloseAt":1798642800000}]}}</script>'
    nd = next_data(html)
    found = list(walk_json(nd, lambda d: "title" in d and "recruitCloseAt" in d))
    assert found[0]["id"] == "344044"
    assert to_date(found[0]["recruitCloseAt"]) == dt.date(2026, 12, 31)


def test_to_row_shape():
    from crawler.common import Contest
    row = Contest("wevity", "1", "AI 공모전", "https://x", end_date=T).to_row()
    assert row["interests"] == ["dev_ai_startup"] and row["end_date"] == "2026-12-21"
    assert "first_seen_at" not in row and "notified_new_at" not in row
