-- 注：レポートが呼ぶ cm_zukei_weekly_report_v1 は、この _core の結果に「学習への向き合い方」を足す関数（tools/cm_weekly_reports_attitude.sql）。
-- 図形のアトリエ 週次レポート（水曜〜火曜）用の集計。読み取りのみ。
-- p_end は集計の火曜日（省略時は日本時間の直近の火曜日。火曜日に実行するとその日）。前週はその前の7日間。
-- 正答率は各出題の最初の答え（解き直しの出題 retry_index>0 は除く）。
-- お休みモードの時間帯（20:00〜翌6:00）に始まったチャレンジは保護者の確認とみなして除外し、excluded_night に件数を出す。
-- skills：問題の種類（question_family）ごとの全期間・直近15回・今週・前週の解答数と正解数。
-- errors：今週の誤答（問題文・選択肢・正解・選んだ答え・図のパラメータ）。
--   retry_ok・retry_latency_ms：その場の解き直し（正解を見た直後）の結果。lesson_steps_seen／lesson_steps：説明を何枚目まで見たか。
-- answers：今週1回でも間違えた種類（family）の、今週の最初の答えすべて（正解もふくむ）。原因を確かめるために使う
--   （正解した問題と比べる・同じ問題の別の日の結果を見る）。
-- retries：今週の解き直しの回数と正解数（正解を見た直後なので、理解の証拠にはしない）。
-- 前提（もとになる内容）の学習の状態を遡って確かめるための材料（2026-12-25）：
--   skills に recent5_n・recent5_ok（直近5回）・last_at（最後に解いた日）・definition（その種類でできるようになること）を追加。
--   unseen：まだ1回も解いていない種類（family・label・definition）。
--   calc：そろばんアプリの計算の記録（kuku＝九九名人、mul＝かけ算、div＝わり算）。面積・何倍などの前提になる計算の状態。
create or replace function public.cm_zukei_weekly_report_v1_core(p_profile text, p_end date default null)
returns jsonb
language sql
stable
set search_path to ''
as $function$
with prm as (
  select e as period_end, e - 6 as period_start, e - 7 as prev_end, e - 13 as prev_start,
         ((e + 1)::timestamp at time zone 'Asia/Tokyo') as t_end,
         ((e - 6)::timestamp at time zone 'Asia/Tokyo') as t_this,
         ((e - 13)::timestamp at time zone 'Asia/Tokyo') as t_prev
  from (select coalesce(p_end,
          (now() at time zone 'Asia/Tokyo')::date
          - ((extract(isodow from (now() at time zone 'Asia/Tokyo')::date)::int - 2 + 7) % 7)) as e) x
),
ss as (
  select s.attempt_id, s.payload->>'difficulty_id' diff, s.payload->>'mode' mode,
         extract(hour from s.occurred_at at time zone 'Asia/Tokyo')::int h
  from public.chokomana_learning_events s
  where s.source_app = 'geometry' and s.profile_id = p_profile and s.event_type = 'session_started'
),
ip as (
  select i.occurrence_id, i.question_id, i.payload->>'question_family_id' fam
  from public.chokomana_learning_events i
  where i.source_app = 'geometry' and i.profile_id = p_profile and i.event_type = 'item_presented'
    and coalesce((i.payload->>'retry_index')::int, 0) = 0
),
r0 as (
  select r.attempt_id, r.occurrence_id, r.occurred_at, (r.payload->>'is_correct')::boolean ok,
         r.payload->'response_value'->>'choice_id' ch, r.payload->'response_value'->'values' typed, (r.payload->>'answer_latency_ms')::int lat,
         coalesce(ip.question_id, r.question_id) qid, ip.fam, ss.diff, ss.mode,
         coalesce(ss.h >= 20 or ss.h < 6, false) night
  from public.chokomana_learning_events r
  join ip using (occurrence_id)
  left join ss using (attempt_id)
  cross join prm
  where r.source_app = 'geometry' and r.profile_id = p_profile and r.event_type = 'response_submitted'
    and coalesce((r.payload->>'response_index')::int, 1) = 1
    and r.occurred_at < prm.t_end
),
rt as (
  select distinct on (i.payload->>'parent_occurrence_id') i.payload->>'parent_occurrence_id' parent,
         (x.payload->>'is_correct')::boolean rok, (x.payload->>'answer_latency_ms')::int rlat
  from public.chokomana_learning_events i
  join public.chokomana_learning_events x on x.occurrence_id = i.occurrence_id and x.source_app = 'geometry'
       and x.profile_id = p_profile and x.event_type = 'response_submitted'
       and coalesce((x.payload->>'response_index')::int, 1) = 1
  where i.source_app = 'geometry' and i.profile_id = p_profile and i.event_type = 'item_presented'
    and coalesce((i.payload->>'retry_index')::int, 0) > 0 and i.payload->>'parent_occurrence_id' is not null
  order by i.payload->>'parent_occurrence_id', i.occurred_at
),
ls as (
  select a.occurrence_id, max((a.payload->'result'->>'lesson_steps_seen')::int) seen, max((a.payload->'result'->>'lesson_steps')::int) steps
  from public.chokomana_learning_events a
  where a.source_app = 'geometry' and a.profile_id = p_profile and a.event_type = 'learning_activity'
    and a.payload->'result' ? 'lesson_steps'
  group by 1
),
r as (
  select r0.*, case when occurred_at >= prm.t_this then 'this' when occurred_at >= prm.t_prev then 'prev' end wk,
         (occurred_at at time zone 'Asia/Tokyo')::date d
  from r0 cross join prm where not night and fam is not null
),
lab as (
  select distinct on (entry_id) entry_id, payload->>'label' label, payload->>'definition' def
  from public.chokomana_learning_catalog where source_app = 'geometry' and entry_type = 'skill'
  order by entry_id, published_at desc
),
q as (
  select distinct on (entry_id) entry_id, payload->'snapshot' sn, payload->'correct_answer_spec'->>'choice_id' cid
  from public.chokomana_learning_catalog where source_app = 'geometry' and entry_type = 'question'
  order by entry_id, published_at desc
),
summ as (
  select wk, count(distinct d) days, count(*) n, count(*) filter (where ok) ok, count(distinct attempt_id) sessions
  from r where wk is not null group by wk
),
lv as (
  select coalesce(diff, 'unknown') diff,
         count(*) filter (where wk = 'this') this_n, count(*) filter (where wk = 'this' and ok) this_ok,
         count(*) filter (where wk = 'prev') prev_n, count(*) filter (where wk = 'prev' and ok) prev_ok
  from r where wk is not null group by 1
),
rk as (select r.*, row_number() over (partition by fam order by occurred_at desc) rn from r),
sk as (
  select fam, count(*) n_all, count(*) filter (where ok) ok_all,
         count(*) filter (where rn <= 15) r15_n, count(*) filter (where rn <= 15 and ok) r15_ok,
         count(*) filter (where rn <= 5) r5_n, count(*) filter (where rn <= 5 and ok) r5_ok, max(d) last_d,
         count(*) filter (where wk = 'this') this_n, count(*) filter (where wk = 'this' and ok) this_ok,
         count(*) filter (where wk = 'prev') prev_n, count(*) filter (where wk = 'prev' and ok) prev_ok,
         array_agg(distinct coalesce(diff, 'unknown')) diffs
  from rk group by fam
),
er as (
  select r.occurred_at, r.fam, r.qid, r.diff, r.lat, r.ch, r.typed, q.sn, q.cid, rt.rok, rt.rlat, ls.seen, ls.steps
  from r left join q on q.entry_id = r.qid
  left join rt on rt.parent = r.occurrence_id::text
  left join ls on ls.occurrence_id = r.occurrence_id
  where r.wk = 'this' and not r.ok
),
an as (
  select r.occurred_at, r.fam, r.qid, r.ok, r.lat, r.ch, r.typed, q.sn, q.cid, ls.seen, ls.steps
  from r left join q on q.entry_id = r.qid
  left join ls on ls.occurrence_id = r.occurrence_id
  where r.wk = 'this' and r.fam in (select fam from r where wk = 'this' and not ok)
),
rs as (
  select count(*) n, count(*) filter (where rt.rok) ok
  from r join rt on rt.parent = r.occurrence_id::text where r.wk = 'this'
),
ml as (
  select distinct on (entry_id) payload->>'difficulty_id' diff, payload->>'label' label
  from public.chokomana_learning_catalog
  where source_app = 'geometry' and entry_type = 'menu' and payload->>'category_id' in ('geometry_test', 'geometry_test_mix')
  order by entry_id, published_at desc
),
cr as (
  select case when f.f like 'soroban:kuku:%' and f.f not like 'soroban:kuku:read%' then 'kuku'
              when f.f like 'soroban:calculation:mm%' then 'mul'
              when f.f like 'soroban:calculation:md%' then 'div' end k,
         x.occurred_at, (x.payload->>'is_correct')::boolean ok
  from public.chokomana_learning_events i
  cross join lateral (select coalesce(i.payload->>'question_family_id', i.question_id) f) f
  join public.chokomana_learning_events x on x.occurrence_id = i.occurrence_id and x.source_app = 'soroban'
       and x.profile_id = p_profile and x.event_type = 'response_submitted'
       and coalesce((x.payload->>'response_index')::int, 1) = 1
  cross join prm
  where i.source_app = 'soroban' and i.profile_id = p_profile and i.event_type = 'item_presented'
    and coalesce((i.payload->>'retry_index')::int, 0) = 0 and x.occurred_at < prm.t_end
),
ck as (select cr.*, row_number() over (partition by k order by occurred_at desc) rn from cr where k is not null),
cc as (
  select k, count(*) n_all, count(*) filter (where ok) ok_all,
         count(*) filter (where rn <= 15) r15_n, count(*) filter (where rn <= 15 and ok) r15_ok,
         max((occurred_at at time zone 'Asia/Tokyo')::date) last_d
  from ck group by k
),
ex as (
  select count(distinct r0.attempt_id) sessions, count(*) answers
  from r0 cross join prm where r0.night and r0.occurred_at >= prm.t_this
)
select jsonb_build_object(
  'profile', p_profile,
  'period_start', (select period_start from prm), 'period_end', (select period_end from prm),
  'prev_start', (select prev_start from prm), 'prev_end', (select prev_end from prm),
  'excluded_night', (select jsonb_build_object('sessions', sessions, 'answers', answers) from ex),
  'summary', coalesce((select jsonb_object_agg(wk, jsonb_build_object('days', days, 'answers', n, 'ok', ok, 'sessions', sessions)) from summ), '{}'::jsonb),
  'levels', coalesce((select jsonb_agg(to_jsonb(lv) order by diff) from lv), '[]'::jsonb),
  -- 2026-12-21：学年別チャレンジ（単元・まとめテスト）の表示名（levels の diff → 「小3-かけ算のきまり」など）。
  'grade_labels', coalesce((select jsonb_object_agg(diff, label) from ml where diff is not null), '{}'::jsonb),
  'skills', coalesce((select jsonb_agg(jsonb_build_object('family', sk.fam, 'label', lab.label, 'difficulties', sk.diffs,
      'n_all', n_all, 'ok_all', ok_all, 'recent15_n', r15_n, 'recent15_ok', r15_ok,
      'recent5_n', r5_n, 'recent5_ok', r5_ok, 'last_at', to_char(last_d, 'YYYY-MM-DD'), 'definition', lab.def,
      'this_n', this_n, 'this_ok', this_ok, 'prev_n', prev_n, 'prev_ok', prev_ok) order by sk.fam)
    from sk left join lab on lab.entry_id = sk.fam), '[]'::jsonb),
  'errors', coalesce((select jsonb_agg(jsonb_build_object(
      'at', to_char(er.occurred_at at time zone 'Asia/Tokyo', 'MM/DD HH24:MI'), 'family', er.fam, 'label', lab.label,
      'question_id', er.qid, 'difficulty', er.diff, 'latency_ms', er.lat,
      'prompt', er.sn->>'prompt', 'visual', er.sn->>'visual', 'params', er.sn->'params',
      'explanation', er.sn->>'explanation',
      'choices', (select jsonb_agg(jsonb_build_object('id', k, 'text', v)) from jsonb_each_text(er.sn->'choices') c(k, v)),
      'correct_text', er.sn->'choices'->>er.cid,
      'chosen_text', case when er.ch = 'answer' and er.typed is not null then (select string_agg(x, '・') from jsonb_array_elements_text(er.typed) x) else er.sn->'choices'->>er.ch end,
      'retry_ok', er.rok, 'retry_latency_ms', er.rlat, 'lesson_steps_seen', er.seen, 'lesson_steps', er.steps) order by er.occurred_at)
    from er left join lab on lab.entry_id = er.fam), '[]'::jsonb),
  -- 2026-12-25：前提の学習の状態を遡るための材料（まだ解いていない種類・そろばんアプリの計算の記録）。
  'unseen', coalesce((select jsonb_agg(jsonb_build_object('family', lab.entry_id, 'label', lab.label, 'definition', lab.def) order by lab.entry_id)
    from lab where lab.entry_id not in (select fam from sk)), '[]'::jsonb),
  'calc', coalesce((select jsonb_agg(jsonb_build_object('key', k, 'n_all', n_all, 'ok_all', ok_all,
      'recent15_n', r15_n, 'recent15_ok', r15_ok, 'last_at', to_char(last_d, 'YYYY-MM-DD')) order by k) from cc), '[]'::jsonb),
  -- 2026-12-24：原因を確かめるための材料（解き直しの結果・間違えた種類の今週の最初の答えすべて）。
  'retries', (select jsonb_build_object('n', n, 'ok', ok) from rs),
  'answers', coalesce((select jsonb_agg(jsonb_build_object(
      'at', to_char(an.occurred_at at time zone 'Asia/Tokyo', 'MM/DD HH24:MI'), 'family', an.fam, 'label', lab.label,
      'question_id', an.qid, 'ok', an.ok, 'latency_ms', an.lat, 'prompt', an.sn->>'prompt',
      'choices', (select jsonb_agg(v) from jsonb_each_text(an.sn->'choices') c(k, v)),
      'correct_text', an.sn->'choices'->>an.cid,
      'chosen_text', case when an.ch = 'answer' and an.typed is not null then (select string_agg(x, '・') from jsonb_array_elements_text(an.typed) x) else an.sn->'choices'->>an.ch end,
      'lesson_steps_seen', an.seen, 'lesson_steps', an.steps) order by an.fam, an.occurred_at)
    from an left join lab on lab.entry_id = an.fam), '[]'::jsonb)
);
$function$;
revoke all on function public.cm_zukei_weekly_report_v1_core(text, date) from public, anon, authenticated;
grant execute on function public.cm_zukei_weekly_report_v1_core(text, date) to service_role;
