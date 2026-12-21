-- 공모전 크롤링 테이블 (idea-miner 프로젝트에 추가)
-- 크롤러는 service_role 키로만 쓰고 읽으므로 RLS를 켜고 정책은 두지 않는다.

create table if not exists public.contests (
  id                    bigint generated always as identity primary key,
  source                text not null
                        check (source in ('wevity', 'thinkcontest', 'linkareer', 'contestkorea')),
  source_id             text not null,           -- 사이트별 게시물 번호
  title                 text not null,
  title_key             text generated always as (
                          lower(regexp_replace(title, '[^0-9A-Za-z가-힣]', '', 'g'))
                        ) stored,                -- 사이트 간 같은 공모전 묶기용
  host                  text,                    -- 주최
  categories            text[] not null default '{}',  -- 사이트 원래 분야명
  interests             text[] not null default '{}',  -- 정규화 분야: dev_ai_startup / naming_slogan / video / image
  target                text,                    -- 응모 대상
  start_date            date,
  end_date              date,                    -- 마감일 (KST)
  url                   text not null,
  first_seen_at         timestamptz not null default now(),
  last_seen_at          timestamptz not null default now(),
  notified_new_at       timestamptz,             -- "새 공모전" 알림 보낸 시각
  notified_deadline_at  timestamptz,             -- "마감 임박" 알림 보낸 시각
  constraint contests_source_uk unique (source, source_id)
);

create index if not exists contests_end_date_idx   on public.contests (end_date);
create index if not exists contests_first_seen_idx on public.contests (first_seen_at desc);
create index if not exists contests_title_key_idx  on public.contests (title_key, end_date);
create index if not exists contests_interests_idx  on public.contests using gin (interests);

alter table public.contests enable row level security;

-- 크롤 실행 기록: 사이트 구조가 바뀌어 0건이 나오는 걸 알아채기 위함
create table if not exists public.contest_crawl_runs (
  id          bigint generated always as identity primary key,
  source      text not null,
  started_at  timestamptz not null default now(),
  item_count  integer not null default 0,
  error       text
);
alter table public.contest_crawl_runs enable row level security;

-- 접수 중인 공모전 (여러 사이트에 올라온 같은 공모전은 하나로)
create or replace view public.contests_open
with (security_invoker = true) as
select distinct on (title_key, end_date)
       id, source, title, host, interests, categories, target,
       start_date, end_date, url, first_seen_at,
       notified_new_at, notified_deadline_at,
       (end_date - (now() at time zone 'Asia/Seoul')::date) as d_day
from public.contests
where end_date is null
   or end_date >= (now() at time zone 'Asia/Seoul')::date
order by title_key, end_date, first_seen_at;
