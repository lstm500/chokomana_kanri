-- 算数 週次レポート：先週のレポートを踏まえるための材料。読み取りのみ。
-- 週次レポートのデータ取得で、cm_zukei_weekly_report_v1 の結果に last_report として足して使う：
--   select (public.cm_zukei_weekly_report_v1('<profile_id>')
--           || jsonb_build_object('last_report', public.cm_zukei_last_report_v1('<profile_id>'),
--                                 'samples', public.cm_zukei_family_samples_v1('<profile_id>')))::text j;
-- items：先週のレポート（report_key = zukei_report_<前週の火曜日>）で「親と学習しようリスト」に入れたつまずき
--   （family・gap＝つまずきの名前・how＝先週の教え方・taught_on＝みまもりで「教えた」を押した日・solved_on＝子どもが解けた日）。
-- home_log：前週の水曜〜今週の火曜に、算数のリストで「教えた」または「解けた」になった項目（週次レポート以外の復習もふくむ）。
create or replace function public.cm_zukei_last_report_v1(p_profile text, p_end date default null)
returns jsonb
language sql
stable
set search_path to ''
as $function$
with prm as (
  select e as period_end, e - 7 as prev_end,
         ((e + 1)::timestamp at time zone 'Asia/Tokyo') as t_end,
         ((e - 13)::timestamp at time zone 'Asia/Tokyo') as t_prev
  from (select coalesce(p_end,
          (now() at time zone 'Asia/Tokyo')::date
          - ((extract(isodow from (now() at time zone 'Asia/Tokyo')::date)::int - 2 + 7) % 7)) as e) x
),
ps0 as (
  select s.id, s.family, s.gap, s.how_to_teach, s.report_key, s.report_date, s.done_at, s.solved_at, s.dismissed_at,
         s.group_key, s.created_at, s.merged_at
  from public.cm_parent_study s
  where s.profile_id::text = p_profile and s.source_app = 'geometry'
),
-- リストでは同じ内容（group_key）の項目が1つにまとめられる。まとめられた項目は、まとめ先で「教えた」が押されていれば実行済みとみなす。
ps as (
  select a.family, a.gap, a.how_to_teach, a.report_key, a.report_date, a.solved_at, a.dismissed_at, a.merged_at,
         coalesce(a.done_at, (select max(o.done_at) from ps0 o
                               where o.group_key is not null and o.group_key = a.group_key and o.id <> a.id
                                 and o.done_at >= a.created_at - interval '7 days')) as done_at
  from ps0 a
)
select jsonb_build_object(
  'report_key', (select 'zukei_report_' || to_char(prev_end, 'YYYYMMDD') from prm),
  'items', coalesce((select jsonb_agg(jsonb_build_object(
      'family', ps.family, 'gap', ps.gap, 'how', ps.how_to_teach,
      'taught_on', to_char(ps.done_at at time zone 'Asia/Tokyo', 'YYYY-MM-DD'),
      'solved_on', to_char(ps.solved_at at time zone 'Asia/Tokyo', 'YYYY-MM-DD'),
      'dismissed', ps.dismissed_at is not null, 'merged', ps.merged_at is not null) order by ps.family)
    from ps cross join prm where ps.report_key = 'zukei_report_' || to_char(prm.prev_end, 'YYYYMMDD')), '[]'::jsonb),
  'home_log', coalesce((select jsonb_agg(jsonb_build_object(
      'family', ps.family, 'gap', ps.gap, 'report_key', ps.report_key,
      'taught_on', to_char(ps.done_at at time zone 'Asia/Tokyo', 'YYYY-MM-DD'),
      'solved_on', to_char(ps.solved_at at time zone 'Asia/Tokyo', 'YYYY-MM-DD')) order by coalesce(ps.done_at, ps.solved_at))
    from ps cross join prm
    where (ps.done_at >= prm.t_prev and ps.done_at < prm.t_end) or (ps.solved_at >= prm.t_prev and ps.solved_at < prm.t_end)), '[]'::jsonb)
);
$function$;
revoke all on function public.cm_zukei_last_report_v1(text, date) from public, anon, authenticated;
grant execute on function public.cm_zukei_last_report_v1(text, date) to service_role;
