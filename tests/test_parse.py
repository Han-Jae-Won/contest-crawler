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
    assert classify("기후 웹소설 이벤트", []) == []
    assert classify("과학 논문 그림 공모", ["미술•디자인•웹툰"]) == ["image"]
    assert classify("AI 웹툰 공모전", []) == ["dev_ai_startup", "image"]
    assert classify("웹 서비스 공모전", []) == ["dev_ai_startup"]
    assert classify("공익·인권 모의재판 경연대회", ["학문•과학•IT"]) == []
    assert classify("AI 경진대회", ["학문•과학•IT"]) == ["dev_ai_startup"]
    for t in ("Google Gemini Tasks 활용사례 공모전", "비 마이 에이전트 공모전", "자율드론 챌린지"):
        assert classify(t, ["학문•과학•IT"]) == ["dev_ai_startup"]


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


def test_contestkorea_reads_main_list_only():
    from crawler.sources.contestkorea import parse
    html = """
    <div class="side"><ul><li><a href="view.php?str_no=999">옆 메뉴 인기글</a></li></ul></div>
    <div class="list_style_2"><ul><li>
      <div class="title"><a href="view.php?int_gbn=1&str_no=202612140029"><span class="category">학문•과학•IT</span>
        <span class="txt">인공지능 대회 2027</span></a><span class="icon_like">1</span></div>
      <ul class="host"><li class="icon_1"><strong>주최</strong>. 진흥원</li>
        <li class="icon_2"><strong>대상</strong>. 중학생 , 고등학생</li></ul>
      <div class="date"><div class="date-detail"><span class="step-1"><em>접수</em>12.14~01.24</span>
        <span class="step-2"><em>심사</em>01.09~02.25</span></div></div>
      <div class="d-day orange"><span class="day">D-33</span><span class="condition">접수중</span></div>
    </li></ul></div>"""
    items = parse(html, "https://www.contestkorea.com/sub/list.php", dt.date(2026, 12, 22))
    assert len(items) == 1
    c = items[0]
    assert (c.source_id, c.title, c.host, c.target) == ("202612140029", "인공지능 대회 2027", "진흥원", "중학생, 고등학생")
    assert (c.start_date, c.end_date) == (dt.date(2026, 12, 14), dt.date(2027, 1, 24))


def test_wevity_badge_removed():
    from crawler.sources.wevity import BADGE
    assert BADGE.sub("", "창업천재를 찾습니다 SPECIAL IDEA") == "창업천재를 찾습니다"
    assert BADGE.sub("", "서포터즈 4기 모집 신규") == "서포터즈 4기 모집"
    assert BADGE.sub("", "SPECIAL 공모전") == "SPECIAL 공모전"


def test_contestkorea_closed_item_deadline():
    from crawler.sources.contestkorea import _end, _start
    assert _end("접수 11.30~12.14", dt.date(2026, 12, 22)) == dt.date(2026, 12, 14)
    assert _end("접수 12.01~12.28", dt.date(2027, 1, 3)) == dt.date(2026, 12, 28)
    assert _start("접수 12.14~01.24", dt.date(2027, 1, 24)) == dt.date(2026, 12, 14)


def test_thinkcontest_item():
    from crawler.sources.thinkcontest import to_contest
    el = {"contest_pk": 113778, "program_nm": "제20회 토요타 드림 카 아트 콘테스트", "host_company": "한국토요타자동차",
          "accept_dt": "2026-12-07 00:00:00.0", "finish_dt": "2027-01-13 00:00:00.0",
          "contest_field_nm": "기획/아이디어, 만화/캐릭터, 미술", "enter_qualified_nm": "어린이, 초등학생, 중학생",
          "process": "ING"}
    c = to_contest(el)
    assert c.source_id == "113778" and c.end_date == dt.date(2027, 1, 13) and c.start_date == dt.date(2026, 12, 7)
    assert c.categories == ["기획/아이디어", "만화/캐릭터", "미술"] and c.host == "한국토요타자동차"
    assert c.url.endswith("view.do?contest_pk=113778")
    assert "image" in c.to_row()["interests"]
    assert to_contest({**el, "process": "END"}) is None
    assert to_contest({**el, "program_nm": "\ufeff2027 오디션"}).title == "2027 오디션"
