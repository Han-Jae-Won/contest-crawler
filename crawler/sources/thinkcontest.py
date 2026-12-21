"""씽굿 (www.thinkcontest.com) — robots.txt: 공모전 목록 허용(로그인·파일·업로드 경로만 막음).

목록 표는 페이지가 열린 뒤 스크립트로 불러온다. 우선 목록 페이지 HTML 안의
상세 링크(contest_pk)를 찾고, 없으면 probe 결과로 목록 API를 확인해 채운다.
"""
import re

from ..common import Contest, PoliteSession
from . import extract_by_links, save_probe

INDEX = "https://www.thinkcontest.com/thinkgood/user/contest/index.do"


def collect(session: PoliteSession, pages: int) -> list[Contest]:
    html = session.get(INDEX).text
    save_probe("thinkcontest_index.html", html)
    # probe 때 목록을 부르는 스크립트 경로를 같이 남긴다
    ajax = sorted(set(re.findall(r"['\"](/thinkgood/user/contest/[A-Za-z/]*[Ll]ist[A-Za-z]*\.do)['\"]", html)))
    save_probe("thinkcontest_ajax_paths.txt", "\n".join(ajax))
    for key in ("contest_pk", "contestPk", "contest_seq"):
        items = extract_by_links(html, INDEX, "thinkcontest", id_param=key)
        if items:
            return items
    return []
