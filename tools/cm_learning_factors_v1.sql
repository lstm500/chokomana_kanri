-- 学習への向き合い方の4つの指標（「今日やること」週次レポート用）。cm_plan_weekly_report_v1 から呼ばれる。
-- 対象：最初の答えだけ。解き直し・「学ぶ」モード・九九と補数・英語の線つなぎ（残りが減るほど当たりやすい）・20:00〜翌6:00（保護者の確認とみなす）は入れない。
-- ① persist  直近28日に10問以上解いた単元のうち、3問連続で正解できた単元の数（空回りの目安）
-- ② help     「迷っている」から質問へ誘った問題（1回の学習で最初の1問）のうち、質問した数（直近28日）
-- ③ after_error 間違えた次の問題（別の問題）の正解数と、同じ単元の前28日の正答率から見込まれる正解数（今週・前週）
-- by_app     ①（今週までの28日）と③（今週）の教科別の内訳
-- ④ insight  自信（sure・maybe・unsure）ごとの解答数と正解数（直近28日）
create or replace function public.cm_learning_factors_v1(p_profile text, p_end date)
 returns jsonb language sql stable set search_path to 'public'
as $function$
with ends as (select * from (values ('this', p_end), ('prev', p_end - 7)) v(wk, e)),
lo as (select ((p_end - 41)::timestamp at time zone 'Asia/Tokyo') a, ((p_end + 1)::timestamp at time zone 'Asia/Tokyo') b),
base as (
  select r.source_app app, r.attempt_id, r.question_id q, r.menu_id menu, r.is_correct ok, r.occurred_at t, r.event_id,
         (r.occurred_at at time zone 'Asia/Tokyo')::date d
  from chokomana_learning_response_facts r, lo
  where r.profile_id = p_profile and r.occurred_at >= lo.a and r.occurred_at < lo.b
    and r.response_index = 1 and r.is_correct is not null and r.mode is distinct from 'learning'
    and extract(hour from r.occurred_at at time zone 'Asia/Tokyo') between 6 and 19
    and coalesce(r.session_menu_id, '') !~ 'kuku|hosu|english\.matching'
    and not exists (select 1 from chokomana_learning_events p where p.event_type = 'item_presented' and p.profile_id = p_profile
                    and p.attempt_id = r.attempt_id and p.occurrence_id = r.occurrence_id
                    and coalesce((p.payload->>'retry_index')::int, 0) > 0)),
lbl as (select distinct on (entry_id) entry_id menu, payload->>'label' label, payload->>'category_label' cat
        from chokomana_learning_catalog where entry_type = 'menu' order by entry_id, published_at desc),
-- ①
seq as (
  select ends.wk, ends.e, b.*, lag(b.ok, 1) over w l1, lag(b.ok, 2) over w l2
  from ends join base b on b.d between ends.e - 27 and ends.e
  where b.menu is not null and b.menu !~ 'parent_review'
  window w as (partition by ends.wk, b.app, b.menu order by b.t, b.event_id)),
unit as (
  select wk, app, menu, count(*) n, count(*) filter (where ok) c, count(*) filter (where d > e - 7) n_week,
         bool_or(ok and l1 and l2) reached
  from seq group by wk, app, menu having count(*) >= 10),
persist as (
  select wk, jsonb_build_object('units', count(*), 'reached', count(*) filter (where reached),
    'stuck', coalesce(jsonb_agg(jsonb_build_object('app', app, 'menu', menu, 'label', coalesce(lbl.label, menu), 'cat', lbl.cat,
                                                   'n', n, 'ok', c, 'n_week', n_week) order by n_week desc, n desc)
                      filter (where not coalesce(reached, false)), '[]'::jsonb)) j
  from unit left join lbl using (menu) group by wk),
-- ③
pairs as (
  select *, lag(ok) over w p_ok, lag(q) over w p_q from base window w as (partition by attempt_id order by t, event_id)),
usual as (
  select ends.wk, b.menu, avg(b.ok::int) p from ends join base b on b.d between ends.e - 34 and ends.e - 7
  group by ends.wk, b.menu having count(*) >= 10),
after_error as (
  select ends.wk, jsonb_build_object('all', count(*), 'all_ok', count(*) filter (where p.ok),
    'n', count(u.p), 'ok', count(*) filter (where p.ok and u.p is not null),
    'usual', round(coalesce(sum(u.p), 0), 2), 'var', round(coalesce(sum(u.p * (1 - u.p)), 0), 2)) j
  from ends join pairs p on p.d between ends.e - 6 and ends.e and p.p_ok = false and p.p_q is distinct from p.q
  left join usual u on u.wk = ends.wk and u.menu = p.menu group by ends.wk),
by_app as (
  select app, coalesce(units, 0) units, coalesce(reached, 0) reached,
         coalesce(n, 0) n, coalesce(ok, 0) ok, coalesce(usual, 0) usual
  from (select app, count(*) units, count(*) filter (where reached) reached from unit where wk = 'this' group by app) a
  full join (select p.app, count(*) n, count(*) filter (where p.ok) ok, round(sum(u.p), 2) usual
             from pairs p join usual u on u.wk = 'this' and u.menu = p.menu
             where p.d between p_end - 6 and p_end and p.p_ok = false and p.p_q is distinct from p.q group by p.app) b using (app)),
-- ②④
conf as (
  select v.attempt_id, v.occurrence_id, v.occurred_at t, v.payload->'result'->>'confidence' c,
         (v.payload->'result'->>'correct')::boolean ok, (v.occurred_at at time zone 'Asia/Tokyo')::date d
  from chokomana_learning_events v, lo
  where v.profile_id = p_profile and v.event_type = 'learning_activity' and v.occurred_at >= lo.a and v.occurred_at < lo.b
    and v.payload->>'activity_type' in ('answer_confidence', 'none_followup_answer')
    and v.payload->'result'->>'confidence' in ('sure', 'maybe', 'unsure')
    and extract(hour from v.occurred_at at time zone 'Asia/Tokyo') between 6 and 19),
insight as (
  select wk, jsonb_object_agg(c, jsonb_build_object('n', n, 'ok', k)) j
  from (select ends.wk, c, count(*) n, count(*) filter (where ok) k from ends join conf on d between ends.e - 27 and ends.e group by 1, 2) z
  group by wk),
ask as (
  select w.attempt_id, w.occurrence_id, (w.reported_at at time zone 'Asia/Tokyo')::date d from cm_watch_difficulties w, lo
  where w.profile_id::text = p_profile and w.reported_at >= lo.a and w.reported_at < lo.b
    and extract(hour from w.reported_at at time zone 'Asia/Tokyo') between 6 and 19),
invite as (select distinct on (attempt_id) attempt_id, occurrence_id, d from conf where c = 'unsure' order by attempt_id, t),
help as (
  select ends.wk, jsonb_build_object(
    'invited', (select count(*) from invite i where i.d between ends.e - 27 and ends.e),
    'asked', (select count(*) from invite i where i.d between ends.e - 27 and ends.e
              and exists (select 1 from ask where ask.attempt_id = i.attempt_id and ask.occurrence_id = i.occurrence_id)),
    'pressed', (select count(*) from ask where ask.d between ends.e - 6 and ends.e),
    'wrong', (select count(*) from base b where not b.ok and b.d between ends.e - 6 and ends.e)) j
  from ends)
select jsonb_build_object('rule', 'learning-factors-v1',
  'persist', (select jsonb_object_agg(wk, j) from persist), 'help', (select jsonb_object_agg(wk, j) from help),
  'after_error', (select jsonb_object_agg(wk, j) from after_error), 'insight', (select jsonb_object_agg(wk, j) from insight),
  'by_app', (select coalesce(jsonb_agg(to_jsonb(by_app) order by app), '[]'::jsonb) from by_app))
$function$;
revoke all on function public.cm_learning_factors_v1(text, date) from public, anon, authenticated;
grant execute on function public.cm_learning_factors_v1(text, date) to service_role;
