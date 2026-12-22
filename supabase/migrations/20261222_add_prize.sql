-- 상세 페이지에서 읽은 상금. 응모 대상은 기존 target 칸을 쓴다.
alter table public.contests
  add column if not exists prize_first       text,         -- 1등 상금 (사이트 표기 그대로, 예: 500만원)
  add column if not exists prize_total       text,         -- 총상금 (예: 3,000만원, 1천만원이하)
  add column if not exists detail_fetched_at timestamptz;  -- 상세 페이지를 읽은 시각 (공모전마다 한 번만 읽는다)

-- 같은 공모전이 여러 사이트에 있으면 상금·대상은 값이 있는 쪽으로 채운다
create or replace view public.contests_open
with (security_invoker = true) as
select distinct on (title_key, end_date)
       id, source, title, host, interests, categories,
       coalesce(target, max(target) over same) as target,
       start_date, end_date, url, first_seen_at,
       notified_new_at, notified_deadline_at,
       (end_date - (now() at time zone 'Asia/Seoul')::date) as d_day,
       coalesce(prize_first, max(prize_first) over same) as prize_first,
       coalesce(prize_total, max(prize_total) over same) as prize_total
from public.contests
where end_date is null
   or end_date >= (now() at time zone 'Asia/Seoul')::date
window same as (partition by title_key, end_date)
order by title_key, end_date, first_seen_at;
