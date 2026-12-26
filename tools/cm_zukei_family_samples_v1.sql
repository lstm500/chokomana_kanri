-- 算数 週次レポート：土台（前提）の種類ごとに、親と学習しようリストに入れる問題を1問ずつ選ぶ。読み取りのみ。
-- 週次レポートのデータ取得で、cm_zukei_weekly_report_v1 の結果に samples として足して使う。
-- 返り値：{ "<種類（geometry. を除いた名前）>": {"question_id", "prompt", "right", "last_wrong_at"} }
-- 選び方：その子がいちばん最近まちがえた問題。まちがえた問題がなければ、その種類の最初の問題。
create or replace function public.cm_zukei_family_samples_v1(p_profile text)
returns jsonb
language sql
stable
set search_path to ''
as $function$
with q as (
  select distinct on (entry_id) entry_id, payload,
         regexp_replace(coalesce(payload->>'question_family_id', regexp_replace(entry_id, '\.[^.]+$', '')), '^geometry\.', '') fam
  from public.chokomana_learning_catalog
  where source_app = 'geometry' and entry_type = 'question' and entry_id like 'geometry.%'
  order by entry_id, published_at desc
),
w as (
  select r.question_id, max(r.occurred_at) last_wrong
  from public.chokomana_learning_events r
  where r.source_app = 'geometry' and r.profile_id = p_profile and r.event_type = 'response_submitted'
    and (r.payload->>'is_correct')::boolean = false
  group by 1
),
pick as (
  select distinct on (q.fam) q.fam, q.entry_id, q.payload, w.last_wrong
  from q left join w on w.question_id = q.entry_id
  where q.payload->'snapshot'->>'prompt' is not null
  order by q.fam, w.last_wrong desc nulls last, q.entry_id
)
select coalesce(jsonb_object_agg(fam, jsonb_build_object(
    'question_id', entry_id, 'prompt', payload->'snapshot'->>'prompt',
    'right', payload->'snapshot'->'choices'->>(payload->'correct_answer_spec'->>'choice_id'),
    'last_wrong_at', to_char(last_wrong at time zone 'Asia/Tokyo', 'YYYY-MM-DD'))), '{}'::jsonb)
from pick;
$function$;
revoke all on function public.cm_zukei_family_samples_v1(text) from public, anon, authenticated;
grant execute on function public.cm_zukei_family_samples_v1(text) to service_role;
