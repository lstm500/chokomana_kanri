-- 「今日やること」週次レポート（日曜〜土曜）用の集計。読み取りのみ。
-- p_end は集計の土曜日（省略時は日本時間の直近の土曜日。土曜日に実行するとその日）。
-- 正答率＝各問題の最初の答え（国語は問題ID単位、ほかは出題単位。解き直しの出題は除く）。
-- behavior：extra＝「今日やること」以外で最後までやった回／quit_wrong＝誤答のまま終了・中断した回（sub＝3分以内にやり直し）
--           not_done＝「今日やること」を最後までやらなかった回数（全件。sub＝開かなかった回数、dates の * は開いたが途中まで）
create or replace function public.cm_plan_weekly_report_v1(
  p_profile text,
  p_end date default ((now() at time zone 'Asia/Tokyo')::date
                      - ((extract(dow from (now() at time zone 'Asia/Tokyo')::date)::int + 1) % 7)))
returns jsonb
language plpgsql
stable
set search_path = public
as $fn$
declare
  rep jsonb;
  beh jsonb;
  fac jsonb;
begin
  rep := (with params as (select p_end as e),
rng as (select e - 13 as p0, e - 7 as p1, e - 6 as t0, e as t1 from params),
items as (
  select d.study_date, i, case when d.study_date >= rng.t0 then 'this' else 'prev' end wk
  from chokomana_daily_plans d, jsonb_array_elements(d.payload->'items') i, rng
  where d.profile_id = p_profile::uuid and d.study_date between rng.p0 and rng.t1),
atts as (select i->>'plan_item_id' pid, jsonb_array_elements_text(i->'completed_attempts')::uuid att from items),
retry as (select occurrence_id from chokomana_learning_events
          where event_type = 'item_presented' and attempt_id in (select att from atts) and coalesce((payload->>'retry_index')::int, 0) > 0),
first_ans as (
  select distinct on (attempt_id, k) attempt_id, ok from (
    select attempt_id, occurred_at, (payload->>'is_correct')::boolean ok,
           case when source_app = 'kotoba' then coalesce(question_id, occurrence_id::text) else occurrence_id::text end k
    from chokomana_learning_events
    where event_type = 'response_submitted' and attempt_id in (select att from atts)
      and occurrence_id not in (select occurrence_id from retry)) x
  order by attempt_id, k, occurred_at),
per_item as (select a.pid, count(f.*) n, count(f.*) filter (where f.ok) ok from atts a join first_ans f on f.attempt_id = a.att group by a.pid),
rows as (
  select it.wk, it.study_date d, it.i->>'source_app' app, it.i->>'menu_id' menu, it.i->>'label' label, it.i->>'category_label' cat,
         coalesce((it.i->>'required')::boolean, false) req,
         coalesce((it.i->>'repetitions')::int, 1) planned,
         least(coalesce((it.i->>'completed_count')::int, 0), coalesce((it.i->>'repetitions')::int, 1)) done,
         coalesce(p.n, 0) n, coalesce(p.ok, 0) ok, it.i->'medals' medals
  from items it left join per_item p on p.pid = it.i->>'plan_item_id'),
units as (
  select app, menu, max(label) label, max(cat) cat, bool_or(req) req,
    count(*) filter (where wk='this') days, coalesce(sum(planned) filter (where wk='this'),0) planned, coalesce(sum(done) filter (where wk='this'),0) done,
    coalesce(sum(n) filter (where wk='this'),0) n, coalesce(sum(ok) filter (where wk='this'),0) ok,
    count(*) filter (where wk='prev') p_days, coalesce(sum(planned) filter (where wk='prev'),0) p_planned, coalesce(sum(done) filter (where wk='prev'),0) p_done,
    coalesce(sum(n) filter (where wk='prev'),0) p_n, coalesce(sum(ok) filter (where wk='prev'),0) p_ok,
    (select json_object_agg(g, c) from (select m->>'grade' g, count(*) c from rows r2, jsonb_array_elements(r2.medals) m
       where r2.wk='this' and r2.menu = rows.menu group by 1) z) medals
  from rows group by app, menu)
select json_build_object(
  'rule', 'plan-weekly-v1', 'period_start', (select t0 from rng), 'period_end', (select t1 from rng),
  'prev_start', (select p0 from rng), 'prev_end', (select p1 from rng),
  'data_through', (select max(d) from rows where wk='this'),
  'units', (select json_agg(row_to_json(u) order by u.app, u.menu) from units u where u.days > 0),
  'prev_only', (select json_agg(json_build_object('app', app, 'label', label, 'cat', cat, 'p_days', p_days)) from units where days = 0),
  'daily', (select json_agg(json_build_object('d', d, 'wk', wk, 'items', c, 'items_done', cd, 'planned', pl, 'done', dn, 'n', n, 'ok', ok) order by d)
            from (select d, wk, count(*) c, count(*) filter (where done >= planned) cd, sum(planned) pl, sum(done) dn, sum(n) n, sum(ok) ok from rows group by d, wk) z)
))::jsonb;
  beh := (with params as (select p_end as e),
rng as (select e - 13 as p0, e - 6 as t0, e as t1 from params),
lbl as (select distinct on (entry_id) entry_id menu, payload->>'label' label, payload->>'category_label' cat
        from chokomana_learning_catalog where entry_type = 'menu' order by entry_id, published_at desc),
plbl as (select distinct on (i->>'menu_id') i->>'menu_id' menu, i->>'label' label, i->>'category_label' cat
         from chokomana_daily_plans d, jsonb_array_elements(d.payload->'items') i order by i->>'menu_id', d.study_date desc),
plan as (select d.study_date, i from chokomana_daily_plans d, jsonb_array_elements(d.payload->'items') i, rng
         where d.profile_id = p_profile::uuid and d.study_date between rng.p0 and rng.t1),
credited as (select jsonb_array_elements_text(i->'completed_attempts')::uuid att from plan),
s as (select attempt_id, source_app app, payload->>'menu_id' menu, payload->>'mode' mode, occurred_at st_at,
             (occurred_at at time zone 'Asia/Tokyo')::date d
      from chokomana_learning_events, rng
      where event_type = 'session_started' and profile_id = p_profile
        and (occurred_at at time zone 'Asia/Tokyo')::date between rng.p0 and rng.t1),
en as (select distinct on (attempt_id) attempt_id, payload->>'status' st, occurred_at en_at from chokomana_learning_events
       where event_type = 'session_ended' and attempt_id in (select attempt_id from s) order by attempt_id, occurred_at desc),
lastr as (select distinct on (attempt_id) attempt_id, (payload->>'is_correct')::boolean ok, occurred_at r_at from chokomana_learning_events
          where event_type = 'response_submitted' and attempt_id in (select attempt_id from s) order by attempt_id, occurred_at desc),
x as (select s.*, case when s.d >= rng.t0 then 'this' else 'prev' end wk, en.st, l.ok last_ok,
             s.attempt_id in (select att from credited) cred,
             exists (select 1 from s s2 where s2.menu = s.menu and s2.st_at > s.st_at
                     and s2.st_at < coalesce(en.en_at, l.r_at, s.st_at) + interval '3 minutes') restarted
      from s cross join rng left join en using (attempt_id) left join lastr l using (attempt_id)),
not_done as (
  select case when p.study_date >= rng.t0 then 'this' else 'prev' end wk, p.i->>'source_app' app, p.i->>'menu_id' menu,
         coalesce((p.i->>'repetitions')::int, 1) - least(coalesce((p.i->>'completed_count')::int, 0), coalesce((p.i->>'repetitions')::int, 1)) miss,
         p.study_date, not exists (select 1 from s where s.menu = p.i->>'menu_id' and s.d = p.study_date) untouched
  from plan p cross join rng),
agg as (
  select 'extra' kind, wk, app, menu, count(*) c, count(*) filter (where mode = 'review') sub, null dates from x
   where st = 'completed' and not cred group by wk, app, menu
  union all
  select 'quit_wrong', wk, app, menu, count(*), count(*) filter (where restarted), null from x
   where st is distinct from 'completed' and last_ok = false group by wk, app, menu
  union all
  select 'not_done', wk, app, menu, sum(miss), sum(miss) filter (where untouched),
         string_agg(to_char(study_date, 'FMMM/FMDD') || case when untouched then '' else '*' end, ',' order by study_date)
   from not_done where miss > 0 group by wk, app, menu)
select json_agg(json_build_object('kind', kind, 'wk', wk, 'app', agg.app, 'menu', agg.menu, 'label', coalesce(lbl.label, plbl.label, agg.menu),
                                  'cat', coalesce(lbl.cat, plbl.cat), 'c', c, 'sub', coalesce(sub, 0), 'dates', dates) order by kind, wk, c desc)
from agg left join lbl using (menu) left join plbl using (menu))::jsonb;
  -- 学習への向き合い方（自分のレポートがない教科だけ）。失敗してもレポートのほかの部分は出す。
  begin
    select jsonb_agg(public.cm_learning_attitude_v1(p_profile, a, ((p_end + 1)::timestamp at time zone 'Asia/Tokyo')) order by o) into fac from (values ('geography', 1), ('english', 2), ('history', 3)) v(a, o);
  exception when others then
    fac := null;
  end;
  return rep || jsonb_build_object('behavior', coalesce(beh, '[]'::jsonb), 'attitudes', fac);
end;
$fn$;
