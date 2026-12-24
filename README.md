# contest-crawler

국내 공모전 사이트(위비티·콘테스트코리아·씽굿·링커리어) 목록을 매일 모아 Supabase에 저장하고,
새 공모전과 마감 3일 이내 공모전을 관심 분야별로 알려 준다.

## 구성
- `supabase/migrations/20261221_create_contests.sql` — `contests`, `contest_crawl_runs` 테이블, `contests_open` 뷰
- `crawler/main.py` — 수집 → Supabase upsert (`source`+`source_id` 중복 방지)
- `crawler/alert.py` — 알림 메시지 (분야 두 묶음, 묶음당 4건, 한 번 알린 건 다시 안 알림, 같은 공모전은 한 건으로)
- `.github/workflows/crawl.yml` — 매일 07:00 KST 실행, 수동 실행 시 `probe` 선택 가능

## 수집 원칙
- 목록은 사이트당 최대 3페이지, 상세 페이지는 접수 중인 공모전마다 한 번만 (위비티는 접수 기간을 읽을 때까지), 요청 사이 3초 간격
- 제목·주최·기간·분야·상금·응모 대상·원문 링크만 저장 (본문·포스터 저장 안 함)
- 각 사이트 robots.txt에서 목록 경로 허용 확인 (2026-12-21)

## GitHub Secrets
| 이름 | 값 |
|---|---|
| `SUPABASE_URL` | `https://<project-ref>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase 대시보드 → Project Settings → API Keys → service_role (secret) |
| `SLACK_WEBHOOK_URL` | (선택) 알림 받을 Slack Incoming Webhook. 없으면 Actions 로그에만 출력 |

## 처음 실행 순서
1. 마이그레이션 적용
2. Actions → "공모전 크롤링" → Run workflow → `probe` 체크 → 받은 원문(artifact)으로 사이트별 파서 확인
3. probe 없이 한 번 실행해 `contest_crawl_runs`에서 사이트별 건수 확인

## 테스트
```
pip install -r requirements.txt pytest
python -m pytest -q tests
```
