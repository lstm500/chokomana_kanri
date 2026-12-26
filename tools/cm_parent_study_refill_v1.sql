-- 親と学習しようリスト：国語の「候補」から一覧への補充（2026-12-27、keewulninyoeylgflshb に適用済み。再現用の控え）
--
-- しくみ（もとからある部分）
--   国語の週次レポートの問題は、単元×止まっている段階（group_key）ごとに、一覧に1枚だけ出る。
--   同じ単位のほかの言葉は merged_at が入り、一覧には出ない（＝候補。画面では「ほかの例」として名前だけ添えられる）。
--   子どもが自分で解けたとき（solved）は、cm_parent_study_daily_v1 が次の候補を一覧に出す。
-- 足した部分（この関数）
--   保護者が「一緒にやった」を押したあとは、候補が残っていても次が出てこなかった。
--   この関数は、一覧に出ている問題がなくなった単位について、候補から1問（いちばん新しい誤答）を一覧に出す。
--   出すのは「一緒にやった」を押した日の翌日以降（日本時間）。押した直後に次が出て、終わりが見えなくなるのを避けるため。
--   「今は不要」を最後に押した単位と、「時期尚早」の期間中の単元は補充しない。
-- 候補を入れる側：chokomana_kanri/tools/kotoba_weekly_report.py（単元ごとに多い段階を3つまで、段階ごとに5語まで）。
-- 既存の関数（cm_parent_study_daily_v1・トリガー）は変更していない。
create or replace function public.cm_parent_study_refill_v1(p_dry boolean default false)
returns jsonb language plpgsql set search_path = '' as $function$
declare r record; v_added jsonb := '[]'::jsonb;
begin
  for r in
    select g.profile_id, g.group_key, n.id, n.question_label, n.category_label
      from (select s.profile_id, s.group_key,
                   count(*) filter (where s.done_at is null and s.dismissed_at is null and s.solved_at is null
                                      and s.merged_at is null and s.held_at is null) as open_n,
                   max(s.done_at) as last_done, max(s.dismissed_at) as last_dismissed
              from public.cm_parent_study s
             where s.source_app = 'kotoba' and s.group_key like 'kotoba:国語%'
             group by 1, 2) g
      cross join lateral (
        select s.id, s.question_label, s.category_label
          from public.cm_parent_study s
         where s.profile_id = g.profile_id and s.group_key = g.group_key
           and s.merged_at is not null and s.held_at is null
           and s.done_at is null and s.dismissed_at is null and s.solved_at is null
         order by s.last_wrong_at desc nulls last, s.id limit 1) n
     where g.open_n = 0 and g.last_done is not null
       and (g.last_done at time zone 'Asia/Tokyo')::date < (now() at time zone 'Asia/Tokyo')::date
       and (g.last_dismissed is null or g.last_dismissed < g.last_done)
       and not exists (select 1 from public.cm_parent_study_later l
                        where l.profile_id = g.profile_id and l.source_app = 'kotoba' and l.category_label = n.category_label
                          and l.until > (now() at time zone 'Asia/Tokyo')::date)
  loop
    v_added := v_added || jsonb_build_object('group', r.group_key, 'q', left(r.question_label, 40));
    if not p_dry then
      update public.cm_parent_study set merged_at = null, listed_at = now(), updated_at = now() where id = r.id;
    end if;
  end loop;
  return jsonb_build_object('dry', p_dry, 'added', v_added);
end $function$;

revoke all on function public.cm_parent_study_refill_v1(boolean) from public, anon, authenticated;
grant execute on function public.cm_parent_study_refill_v1(boolean) to service_role;
comment on function public.cm_parent_study_refill_v1(boolean) is '親と学習しようリスト：国語の候補から一覧へ補充（一緒にやったの翌日以降に1問）。控えは chokomana_kanri/tools/cm_parent_study_refill_v1.sql';

-- 毎時10分（日本時間 6:10〜20:10）。cm_parent_study_daily（毎時5分）のあとに動かす。
select cron.schedule('cm_parent_study_refill', '10 21-23,0-11 * * *', 'select public.cm_parent_study_refill_v1(false)');
