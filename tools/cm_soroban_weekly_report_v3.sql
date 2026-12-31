-- 注：レポートが呼ぶ cm_soroban_weekly_report_v3 は、この _core の結果に「学習への向き合い方」を足す関数（tools/cm_weekly_reports_attitude.sql）。
-- そろばん週次レポート v3：原因の推定は tools/soroban_cause.py（ルール soroban-cause-v3）で行うため、
-- DB は「直近28日間の、足し算・引き算の1回目の解答（正解もふくむ）」をそのまま返す。読み取りのみ。
--   rows: [日時(MM/DD HH24:MI・日本時間), 週(this=直近7日 / prev=その前の7日 / base=さらに前の14日), 単元名,
--          数の並び, 演算子の並び, 正しい答え, 子どもの答え(数でなければ null), 正誤, 考えた時間ms, 状態]
--   other_units: 掛け算・割り算など（原因の推定の対象外）の単元ごとの解答数・誤答数
create or replace function public.cm_soroban_weekly_report_v3_core(p_profile uuid, p_now timestamptz default now())
returns jsonb language sql stable set search_path to '' as $function$
  with resp as (
    select r.attempt_id, r.occurrence_id, r.occurred_at, r.payload rp
    from public.chokomana_learning_events r
    where r.profile_id = p_profile::text and r.source_app = 'soroban' and r.event_type = 'response_submitted'
      and coalesce(r.payload->>'response_index','1') = '1'
      and r.occurred_at >= p_now - interval '28 days' and r.occurred_at < p_now
  ), items as (
    select distinct on (p.occurrence_id) p.occurrence_id, p.payload->'question_snapshot' q, p.payload->>'question_family_id' fam
    from public.chokomana_learning_events p
    where p.profile_id = p_profile::text and p.source_app = 'soroban' and p.event_type = 'item_presented'
      and p.occurred_at >= p_now - interval '29 days'
      and p.occurrence_id in (select occurrence_id from resp)
    order by p.occurrence_id, p.occurred_at
  ), starts as (
    select distinct on (s.attempt_id) s.attempt_id, s.payload->>'menu_id' menu_id
    from public.chokomana_learning_events s
    where s.profile_id = p_profile::text and s.source_app = 'soroban' and s.event_type = 'session_started'
      and s.attempt_id in (select attempt_id from resp)
    order by s.attempt_id, s.occurred_at
  ), shaped as (
    select r.occurred_at, r.rp,
      case when r.occurred_at >= p_now - interval '7 days' then 'this'
           when r.occurred_at >= p_now - interval '14 days' then 'prev' else 'base' end wk,
      coalesce((select c.payload->>'label' from public.chokomana_learning_catalog c
        where c.source_app = 'soroban' and c.entry_type = 'menu' and c.entry_id = st.menu_id
        order by c.published_at desc nulls last, c.content_version desc limit 1), '(単元不明)') unit,
      case
        when jsonb_typeof(i.q->'terms') = 'array' and jsonb_typeof(i.q->'terms'->0) = 'object' then
          array(select (e->>'value') from jsonb_array_elements(i.q->'terms') e)
        when jsonb_typeof(i.q->'terms') = 'array' then
          array(select e #>> '{}' from jsonb_array_elements(i.q->'terms') e)
        when i.q ? 'a' and i.q ? 'b' then array[i.q->>'a', i.q->>'b']
      end raw_terms,
      case
        when jsonb_typeof(i.q->'terms') = 'array' and jsonb_typeof(i.q->'terms'->0) = 'object' then
          array(select (e->>'op') from jsonb_array_elements(i.q->'terms') e offset 1)
        when jsonb_typeof(i.q->'operators') = 'array' then
          array(select e #>> '{}' from jsonb_array_elements(i.q->'operators') e)
        when jsonb_typeof(i.q->'terms') = 'array' and i.q ? 'op' then
          array(select i.q->>'op' from generate_series(2, jsonb_array_length(i.q->'terms')))
        when i.q ? 'a' and i.q ? 'b' then array[i.q->>'op']
      end raw_ops,
      i.q->>'answer' raw_answer
    from resp r
    join items i using (occurrence_id)
    left join starts st using (attempt_id)
    where split_part(i.fam, ':', 2) in ('calculation','anzan','exam')
  ), marked as (
    select s.*,
      (s.raw_terms is not null and cardinality(s.raw_terms) >= 2
        and not exists (select 1 from unnest(s.raw_terms) x where x is null or x !~ '^[0-9]{1,15}$')
        and cardinality(s.raw_ops) = cardinality(s.raw_terms) - 1
        and s.raw_ops <@ array['＋','－','+','-','−']::text[]
        and coalesce(s.raw_answer, '') ~ '^-?[0-9]{1,15}$') addsub
    from shaped s
  )
  select jsonb_build_object(
    'rule_version', 'soroban-cause-v3',
    'period_start', to_char((p_now - interval '7 days') at time zone 'Asia/Tokyo', 'YYYY-MM-DD'),
    'period_end', to_char(p_now at time zone 'Asia/Tokyo', 'YYYY-MM-DD'),
    'rows', coalesce((select jsonb_agg(jsonb_build_array(
        to_char(m.occurred_at at time zone 'Asia/Tokyo', 'MM/DD HH24:MI'), m.wk, m.unit,
        to_jsonb(m.raw_terms::bigint[]), to_jsonb(m.raw_ops), m.raw_answer::bigint,
        case when m.rp->>'response_value' ~ '^-?[0-9]{1,15}$' then (m.rp->>'response_value')::bigint end,
        coalesce(m.rp->>'is_correct', 'false') = 'true',
        case when m.rp->>'answer_latency_ms' ~ '^[0-9]{1,9}$' then (m.rp->>'answer_latency_ms')::int end,
        coalesce(m.rp->>'response_status', 'answered')) order by m.occurred_at)
      from marked m where m.addsub), '[]'),
    'other_units', coalesce((select jsonb_agg(jsonb_build_object('unit', unit, 'n_this', n_this, 'e_this', e_this,
        'n_prev', n_prev, 'e_prev', e_prev) order by n_this desc, n_prev desc)
      from (select m.unit,
              count(*) filter (where m.wk = 'this') n_this,
              count(*) filter (where m.wk = 'this' and coalesce(m.rp->>'is_correct','false') <> 'true') e_this,
              count(*) filter (where m.wk = 'prev') n_prev,
              count(*) filter (where m.wk = 'prev' and coalesce(m.rp->>'is_correct','false') <> 'true') e_prev
            from marked m where not m.addsub and m.wk in ('this','prev') group by m.unit) o), '[]')
  )
$function$;
revoke all on function public.cm_soroban_weekly_report_v3_core(uuid, timestamptz) from public, anon, authenticated;
grant execute on function public.cm_soroban_weekly_report_v3_core(uuid, timestamptz) to service_role;
