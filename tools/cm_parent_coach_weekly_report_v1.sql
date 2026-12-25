-- 親と学習 週次レポート（保護者の教え方のふり返り）の集計。読み取りのみ。
--   select public.cm_parent_coach_weekly_report_v1('<profile_id>')::text;
-- 「教えた」＝みまもりの「一緒にやった」。「確かめ」＝教えたあと、子どもが同じ種類の問題に最初に出した答え
-- （国語：同じ問題／算数：同じ種類（family）／そろばん：同じ形（桁数と＋−の並び））。
-- その場の解き直し（同じ問題を10分以内）と、答えを見たあとの回答は数えない。
create or replace function public.cm_soroban_shape_v1(p_qid text) returns text
language plpgsql immutable set search_path to '' as $$
declare j jsonb;
begin
  if p_qid is null or p_qid not like 'soroban:problem:v1:%' then return null; end if;
  j := substr(p_qid, 20)::jsonb;
  if jsonb_typeof(j->'terms') is distinct from 'array' then return null; end if;
  return (select string_agg(length(t)::text, '' order by o) from jsonb_array_elements_text(j->'terms') with ordinality x(t, o))
      || ':' || coalesce((select string_agg(t, '' order by o) from jsonb_array_elements_text(j->'operators') with ordinality x(t, o)), '');
exception when others then return null;
end $$;

create or replace function public.cm_parent_coach_weekly_report_v1(p_profile text, p_end date default ((now() at time zone 'Asia/Tokyo')::date))
returns jsonb language sql stable set search_path to '' as $$
with rng as (select p_end as t1, p_end - 6 as t0, p_end - 13 as p0, p_end - 27 as w0,
                    ((p_end + 1)::timestamp at time zone 'Asia/Tokyo') as t_end),
s as (select st.*, case when st.source_app = 'soroban' then public.cm_soroban_shape_v1(st.question_id) end as shape
        from public.cm_parent_study st where st.profile_id = p_profile),
a0 as (select f.source_app, f.question_id, f.question_family_id, f.occurred_at, f.is_correct,
              lag(f.occurred_at) over (partition by f.source_app, f.question_id order by f.occurred_at) as prev_at
         from public.chokomana_learning_response_facts f, rng
        where f.profile_id = p_profile and f.source_app in ('kotoba', 'geometry', 'soroban')
          and f.response_index = 1 and f.is_correct is not null
          and coalesce(f.answer_exposed_before::text, 'false') <> 'true'
          and f.occurred_at < rng.t_end and f.occurred_at > rng.t_end - interval '120 days'),
ans as (select a0.*, case when a0.source_app = 'soroban' then public.cm_soroban_shape_v1(a0.question_id) end as shape
          from a0 where a0.prev_at is null or a0.occurred_at > a0.prev_at + interval '10 minutes'),
ev0 as (select s.id as study_id, s.done_at as at from s where s.done_at is not null
        union all
        select x.study_id, x.at from (
          select a.study_id, a.at, a.action, lead(a.action) over (partition by a.study_id order by a.at) as nx
            from public.cm_parent_study_actions a where a.profile_id = p_profile and a.action in ('done', 'undo_done')) x
         where x.action = 'done' and x.nx is distinct from 'undo_done'),
ev1 as (select ev0.*, lag(ev0.at) over (partition by ev0.study_id order by ev0.at) as prev_at from ev0, rng where ev0.at < rng.t_end),
ev as (select study_id, at, (at at time zone 'Asia/Tokyo')::date as d from ev1 where prev_at is null or at > prev_at + interval '5 minutes'),
e as (
  select ev.study_id, ev.at, ev.d, s.source_app as app, s.category_label as cat, s.question_label as label, s.gap, s.how_to_teach as how,
         greatest(0, ev.d - (s.listed_at at time zone 'Asia/Tokyo')::date) as waited,
         case when ev.d >= rng.t0 then 'this' when ev.d >= rng.p0 then 'prev' else 'older' end as wk,
         exists (select 1 from ev o where (o.study_id <> ev.study_id) and abs(extract(epoch from o.at - ev.at)) <= 120) as batch,
         (s.last_wrong_at > ev.at) as wrong_again,
         pre.n as pre_n, pre.ok as pre_ok, pre.last_ok as pre_last_ok,
         post.n as post_n, post.ok as post_ok, post.first_ok, post.first_days, post.marks, post.same_n
    from ev join s on s.id = ev.study_id cross join rng
    left join lateral (
      select count(*) as n, count(*) filter (where f.is_correct) as ok, (array_agg(f.is_correct order by f.occurred_at desc))[1] as last_ok
        from ans f
       where f.source_app = s.source_app and f.occurred_at < ev.at and f.occurred_at > ev.at - interval '30 days'
         and (f.question_id = s.question_id
              or (s.source_app = 'geometry' and f.question_family_id = 'geometry.' || s.family)
              or (s.source_app = 'soroban' and s.shape is not null and f.shape = s.shape))) pre on true
    left join lateral (
      select count(*) as n, count(*) filter (where f.is_correct) as ok, (array_agg(f.is_correct order by f.occurred_at))[1] as first_ok,
             ((min(f.occurred_at) at time zone 'Asia/Tokyo')::date - ev.d) as first_days,
             string_agg(case when f.is_correct then '○' else '×' end, '' order by f.occurred_at) as marks,
             count(*) filter (where f.question_id = s.question_id) as same_n
        from ans f
       where f.source_app = s.source_app and f.occurred_at > ev.at
         and (f.question_id = s.question_id
              or (s.source_app = 'geometry' and f.question_family_id = 'geometry.' || s.family)
              or (s.source_app = 'soroban' and s.shape is not null and f.shape = s.shape))) post on true
   where ev.d >= rng.w0),
-- くらべる相手：一覧に出たが、まだ教えていないあいだに、子どもが同じ種類に最初に出した答え。
ctrl as (
  select s.id, s.source_app as app, c.first_ok
    from s cross join rng
    cross join lateral (select min(ev.at) as first_teach from ev where ev.study_id = s.id) t
    cross join lateral (
      select (array_agg(f.is_correct order by f.occurred_at))[1] as first_ok
        from ans f
       where f.source_app = s.source_app and f.occurred_at > greatest(s.listed_at, s.last_wrong_at)
         and f.occurred_at < coalesce(t.first_teach, 'infinity') and f.occurred_at < coalesce(s.dismissed_at, 'infinity')
         and (f.question_id = s.question_id
              or (s.source_app = 'geometry' and f.question_family_id = 'geometry.' || s.family)
              or (s.source_app = 'soroban' and s.shape is not null and f.shape = s.shape))) c
   where s.listed_at >= (rng.w0::timestamp at time zone 'Asia/Tokyo') and s.listed_at < rng.t_end and c.first_ok is not null),
open_now as (
  select s.source_app as app, s.category_label as cat, s.question_label as label, s.gap,
         greatest(0, rng.t1 - (s.listed_at at time zone 'Asia/Tokyo')::date) as days
    from s cross join rng
   where s.done_at is null and s.dismissed_at is null and s.solved_at is null and s.merged_at is null and s.held_at is null
     and s.listed_at < rng.t_end
     and not exists (select 1 from public.cm_parent_study_later l
                      where l.profile_id = s.profile_id and l.source_app = s.source_app and l.category_label = s.category_label and l.until > rng.t1)),
days as (
  select g::date as d, case when g::date >= rng.t0 then 'this' else 'prev' end as wk,
         (select count(*) from ev where ev.d = g::date) as taught,
         (select to_char(min(ev.at) at time zone 'Asia/Tokyo', 'HH24:MI') from ev where ev.d = g::date) as first_time,
         (select count(*) from s where (s.listed_at at time zone 'Asia/Tokyo')::date = g::date and s.held_at is null) as listed,
         pd.study_date is not null as planned, pd.done_at is not null as day_done, pd.done_source
    from rng cross join generate_series(rng.p0, rng.t1, interval '1 day') g
    left join public.cm_parent_study_days pd on pd.profile_id = p_profile and pd.study_date = g::date),
acts as (select case when (a.at at time zone 'Asia/Tokyo')::date >= rng.t0 then 'this' else 'prev' end as wk, a.action, count(*) as n
           from public.cm_parent_study_actions a, rng
          where a.profile_id = p_profile and (a.at at time zone 'Asia/Tokyo')::date between rng.p0 and rng.t1 group by 1, 2),
weeks as (
  select w as i, rng.t1 - 7 * w - 6 as d0, rng.t1 - 7 * w as d1,
         (select count(*) from e where e.d between rng.t1 - 7 * w - 6 and rng.t1 - 7 * w) as taught,
         (select count(distinct e.d) from e where e.d between rng.t1 - 7 * w - 6 and rng.t1 - 7 * w) as days,
         (select count(*) from e where e.d between rng.t1 - 7 * w - 6 and rng.t1 - 7 * w and e.post_n > 0) as checked,
         (select count(*) from e where e.d between rng.t1 - 7 * w - 6 and rng.t1 - 7 * w and e.first_ok) as first_ok,
         (select round(avg(e.waited), 1) from e where e.d between rng.t1 - 7 * w - 6 and rng.t1 - 7 * w) as waited_avg
    from rng cross join generate_series(0, 3) w)
select jsonb_build_object(
  'rule', 'parent-coach-weekly-v1',
  'period_start', (select t0 from rng), 'period_end', (select t1 from rng),
  'prev_start', (select p0 from rng), 'prev_end', (select t0 - 1 from rng), 'effect_start', (select w0 from rng),
  'first_listed', (select (min(listed_at) at time zone 'Asia/Tokyo')::date from s),
  'day_tracking_start', (select min(study_date) from public.cm_parent_study_days where profile_id = p_profile),
  'days', (select jsonb_agg(to_jsonb(days) order by d) from days),
  'events', (select coalesce(jsonb_agg(to_jsonb(x) order by x.at), '[]'::jsonb)
               from (select e.*, to_char(e.at at time zone 'Asia/Tokyo', 'FMMM/FMDD HH24:MI') as at_jst from e) x),
  'control', (select coalesce(jsonb_agg(jsonb_build_object('app', app, 'n', n, 'ok', ok)), '[]'::jsonb)
                from (select app, count(*) n, count(*) filter (where first_ok) ok from ctrl group by app) z),
  'open', (select jsonb_build_object('n', count(*), 'days_avg', round(avg(days), 1), 'days_max', max(days),
                    'by_app', (select jsonb_object_agg(app, n) from (select app, count(*) n from open_now group by app) z),
                    'oldest', (select jsonb_agg(to_jsonb(o)) from (select * from open_now order by days desc, cat limit 5) o)) from open_now),
  'actions', (select coalesce(jsonb_agg(to_jsonb(acts)), '[]'::jsonb) from acts),
  'weeks', (select jsonb_agg(to_jsonb(weeks) order by i desc) from weeks))
$$;
revoke all on function public.cm_parent_coach_weekly_report_v1(text, date) from public, anon, authenticated;
revoke all on function public.cm_soroban_shape_v1(text) from public, anon, authenticated;
