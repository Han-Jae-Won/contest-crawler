"""공통 유틸: HTTP 세션, 날짜 파싱, 분야 분류."""
from __future__ import annotations

import datetime as dt
import re
import time
from dataclasses import dataclass, field

import requests

KST = dt.timezone(dt.timedelta(hours=9))
USER_AGENT = (
    "Mozilla/5.0 (compatible; contest-digest/1.0; personal daily digest; "
    "+https://github.com/)"
)
REQUEST_DELAY_SEC = 3.0  # 사이트마다 요청 사이 3초 쉼 (wevity robots.txt Crawl-delay 기준)


def today_kst() -> dt.date:
    return dt.datetime.now(KST).date()


@dataclass
class Contest:
    source: str
    source_id: str
    title: str
    url: str
    host: str | None = None
    categories: list[str] = field(default_factory=list)
    target: str | None = None
    start_date: dt.date | None = None
    end_date: dt.date | None = None

    def to_row(self) -> dict:
        return {
            "source": self.source,
            "source_id": self.source_id,
            "title": self.title.strip()[:500],
            "url": self.url,
            "host": (self.host or "").strip()[:200] or None,
            "categories": self.categories,
            "interests": classify(self.title, self.categories),
            "target": self.target,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "last_seen_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }


class PoliteSession:
    """요청 간격을 지키고, 잠깐 실패(5xx, 연결 초과)는 두 번까지 다시 시도한다."""

    def __init__(self, delay: float = REQUEST_DELAY_SEC):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "ko-KR,ko;q=0.9"})
        self.delay = delay
        self._last = 0.0

    def _wait(self):
        gap = time.monotonic() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.monotonic()

    def request(self, method: str, url: str, **kw) -> requests.Response:
        kw.setdefault("timeout", 20)
        last_exc: Exception | None = None
        for attempt in range(3):
            self._wait()
            try:
                r = self.s.request(method, url, **kw)
                # wevity는 DB가 붐비면 200으로 "Too many connections"를 돌려준다
                busy = "Too many connections" in r.text[:500]
                if r.status_code < 500 and not busy:
                    r.raise_for_status()
                    return r
                last_exc = RuntimeError(f"{r.status_code} busy={busy} {url}")
            except requests.RequestException as e:
                last_exc = e
            time.sleep(10 * (attempt + 1))
        raise RuntimeError(f"request failed: {url}: {last_exc}")

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)


# ---------- 날짜 ----------
_FULL = re.compile(r"(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")
_SHORT = re.compile(r"(?<!\d)(\d{2})\.(\d{1,2})\.(\d{1,2})(?!\d)")
_DDAY = re.compile(r"D\s*-\s*(\d{1,3})", re.I)


def _mk(y: int, m: int, d: int) -> dt.date | None:
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def find_dates(text: str) -> list[dt.date]:
    dates = [_mk(int(y), int(m), int(d)) for y, m, d in _FULL.findall(text)]
    if not dates:
        dates = [_mk(2000 + int(y), int(m), int(d)) for y, m, d in _SHORT.findall(text)]
    return [d for d in dates if d]


def parse_period(text: str, today: dt.date | None = None) -> tuple[dt.date | None, dt.date | None]:
    """'2026.12.01 ~ 2027.01.15', '26.12.01~27.01.15', 'D-12' 같은 문구에서 (시작, 마감)을 뽑는다."""
    today = today or today_kst()
    dates = find_dates(text)
    if len(dates) >= 2:
        return dates[0], dates[1]
    if len(dates) == 1:
        return (None, dates[0]) if "~" in text or "마감" in text else (None, dates[0])
    m = _DDAY.search(text)
    if m:
        return None, today + dt.timedelta(days=int(m.group(1)))
    if re.search(r"D\s*-\s*day|오늘\s*마감", text, re.I):
        return None, today
    return None, None


# ---------- 응모 대상 ----------
def clean_target(text: str | None) -> str | None:
    text = re.sub(r"\s+", " ", (text or "").replace("▶", " ")).strip(" .,")
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        return None
    if any(re.sub(r"\s", "", p) in ("누구나", "제한없음", "대상제한없음") for p in parts):
        return "제한 없음"
    return ", ".join(parts)[:200]


# ---------- 분야 분류 ----------
INTEREST_KEYWORDS: dict[str, list[str]] = {
    "dev_ai_startup": [
        "앱", "어플", "웹", "IT", "소프트웨어", "SW", "AI", "인공지능", "해커톤", "데이터",
        "개발", "프로그래밍", "코딩", "알고리즘", "게임", "메타버스", "블록체인", "창업",
        "스타트업", "비즈니스모델", "사업계획", "디지털", "로봇", "보안",
        "에이전트", "Agent", "Gemini", "GPT", "Hackathon", "드론",
    ],
    "naming_slogan": ["슬로건", "네이밍", "이름 공모", "명칭", "캐치프레이즈", "표어", "카피"],
    "video": ["영상", "UCC", "숏폼", "쇼츠", "릴스", "영화", "뮤직비디오", "광고영상", "유튜브"],
    "image": [
        "사진", "이미지", "포스터", "디자인", "일러스트", "웹툰", "캐릭터", "그림", "미술",
        "만화", "카드뉴스", "로고",
    ],
}


# 여러 분야를 한데 묶은 사이트 분야명. 'IT'가 들어 있어도 개발 공모전이라는 근거가 못 된다
BROAD_CATEGORIES = {"학문•과학•IT"}
# '웹' 키워드에 걸리지만 개발이 아닌 창작물
_WEB_CONTENT = re.compile(r"웹(?:툰|소설)")


def classify(title: str, categories: list[str]) -> list[str]:
    hay = " ".join([title, *(c for c in categories if c not in BROAD_CATEGORIES)])
    hay_l = hay.lower()
    out = []
    full, full_l = hay, hay_l
    dev = _WEB_CONTENT.sub(" ", hay)
    for key, words in INTEREST_KEYWORDS.items():
        hay, hay_l = (dev, dev.lower()) if key == "dev_ai_startup" else (full, full_l)
        for w in words:
            # 'AI', 'IT', 'SW' 같은 영문 약어는 단어 경계로만 맞춘다 (예: 'WAIT' 오탐 방지)
            if w.isascii() and w.isalpha():
                if re.search(rf"(?<![A-Za-z]){re.escape(w)}(?![A-Za-z])", hay):
                    out.append(key)
                    break
            elif w.lower() in hay_l:
                out.append(key)
                break
    return out
