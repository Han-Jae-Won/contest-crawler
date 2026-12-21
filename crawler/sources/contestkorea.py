"""콘테스트코리아 (www.contestkorea.com) — robots.txt: 전체 허용.

목록: /sub/list.php?int_gbn=1&Txt_bcode=<분야코드>&page=N
상세 링크의 str_no 파라미터를 게시물 번호로 쓴다.
분야코드는 사이트 분야 메뉴 기준 (030510001 = IT·소프트웨어·게임). 확인된 코드만 넣는다.
"""
from ..common import Contest, PoliteSession
from . import extract_by_links, save_probe

BASE = "https://www.contestkorea.com/sub/list.php"
# 분야코드: 처음 실행(probe)에서 다른 분야 코드를 확인해 추가한다
BCODES = {
    "030510001": "IT·소프트웨어·게임",
}


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    out: list[Contest] = []
    for code, name in BCODES.items():
        for p in range(1, pages + 1):
            url = f"{BASE}?int_gbn=1&Txt_bcode={code}&page={p}"
            html = session.get(url).text
            save_probe(f"contestkorea_{code}_p{p}.html", html)
            items = extract_by_links(html, url, "contestkorea", id_param="str_no")
            if not items:
                break
            for c in items:
                if name not in c.categories:
                    c.categories.append(name)
            out.extend(items)
    return out
