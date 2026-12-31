-- 各教科の週次レポートの結果に「学習への向き合い方」（attitude）を足す。数値の定義は tools/cm_learning_attitude_v1.sql。
-- 元の集計は _core（cm_soroban_weekly_report_v3_core・cm_kotoba_weekly_report_v3_core・cm_zukei_weekly_report_v1_core）。
-- 向き合い方の計算に失敗しても、レポートのほかの部分は出す（そのときは null）。
create or replace function public.cm_learning_attitude_safe_v1(p_profile text, p_app text, p_until timestamptz)
 returns jsonb language plpgsql stable set search_path to 'public'
as $function$
begin
  return public.cm_learning_attitude_v1(p_profile, p_app, p_until);
exception when others then
  return null;
end;
$function$;

create or replace function public.cm_soroban_weekly_report_v3(p_profile uuid, p_now timestamptz default now())
 returns jsonb language sql stable set search_path to 'public'
as $function$
  select public.cm_soroban_weekly_report_v3_core(p_profile, p_now)
         || jsonb_build_object('attitude', public.cm_learning_attitude_safe_v1(p_profile::text, 'soroban', p_now))
$function$;

create or replace function public.cm_kotoba_weekly_report_v3(p_profile text, p_now timestamptz default now())
 returns jsonb language sql stable set search_path to 'public'
as $function$
  select public.cm_kotoba_weekly_report_v3_core(p_profile, p_now)
         || jsonb_build_object('attitude', public.cm_learning_attitude_safe_v1(p_profile, 'kotoba', p_now))
$function$;

create or replace function public.cm_zukei_weekly_report_v1(p_profile text, p_end date default null)
 returns jsonb language sql stable set search_path to 'public'
as $function$
  select r || jsonb_build_object('attitude', public.cm_learning_attitude_safe_v1(p_profile, 'geometry',
           (((r->>'period_end')::date + 1)::timestamp at time zone 'Asia/Tokyo')))
  from (select public.cm_zukei_weekly_report_v1_core(p_profile, p_end) r) x
$function$;

revoke all on function public.cm_learning_attitude_safe_v1(text, text, timestamptz) from public, anon, authenticated;
revoke all on function public.cm_soroban_weekly_report_v3(uuid, timestamptz) from public, anon, authenticated;
revoke all on function public.cm_kotoba_weekly_report_v3(text, timestamptz) from public, anon, authenticated;
revoke all on function public.cm_zukei_weekly_report_v1(text, date) from public, anon, authenticated;
grant execute on function public.cm_learning_attitude_safe_v1(text, text, timestamptz) to service_role;
grant execute on function public.cm_soroban_weekly_report_v3(uuid, timestamptz) to service_role;
grant execute on function public.cm_kotoba_weekly_report_v3(text, timestamptz) to service_role;
grant execute on function public.cm_zukei_weekly_report_v1(text, date) to service_role;
