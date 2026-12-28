-- 親と学習しようリスト：その日のまちがいを、その日のうちに入れる（2026-12-28、keewulninyoeylgflshb に適用。再現用の控え）
--
-- 入る条件
--   国語・算数（図形チャレンジ・学年別チャレンジ）：最初の答えを1問でもまちがえた。
--   そろばん：計算の単元で、同じ日に別々の問題を3問以上まちがえた。
-- 出る数
--   単元ごとに1日3つまで（いま出ている問題＋その日に「一緒にやった」「今は不要」にした問題で数える）。
--   それを超えた分は一覧に入れず、学習記録の中に残す（＝裏のストック）。枠が空いた翌日以降に、新しいまちがいから順に出る。
--   ストックのうち、あとで自分で正解した問題は出さない（算数・そろばんは別の日に1回、国語は別の日に2回）。
--   「時期尚早」の期間中の単元と、修了した単元は出さない。
-- 対象は 2026-12-25 以降（60日以内）のまちがい。週次レポート・2回つづけてのまちがいで入るしくみは、そのまま残す。
-- 前提：cm_parent_study_before_v1 で report_key='same_day' の行を1問ごとの単位（group_key）にする（下の1つ目の do ブロック）。

do $patch$
declare d text; a text := $a$  -- family（算数の問題の種類）。復習は問題IDから、週次レポートは item_key から取り出す。
  if new.source_app = 'geometry' then$a$;
begin
  d := pg_get_functiondef('public.cm_parent_study_before_v1()'::regprocedure);
  if position('same_day' in d) > 0 then return; end if;
  if position(a in d) = 0 then raise exception 'before trigger: patch target not found'; end if;
  d := replace(d, a, $b$  -- その日のまちがい（cm_parent_study_same_day_v1）：単元ごとに3つまで出すので、1問ずつ別の単位にする。
  -- 学年別チャレンジは算数-復習に対応していないので、family を入れない。
  if new.report_key = 'same_day' then
    new.family := case when new.source_app = 'geometry' and coalesce(new.item_key,'') not like 'geometry.grade%'
                       then nullif(split_part(coalesce(new.item_key,''), '.', 2), '') end;
    new.group_key := new.source_app || ':item:' || new.item_key;
  elsif new.source_app = 'geometry' then$b$);
  execute d;
end $patch$;

create or replace function public.cm_parent_study_same_day_v1(p_dry boolean default false, p_per_unit integer default 3)
returns jsonb language plpgsql set search_path = '' as $function$
declare
  r record; v_item jsonb; v_out jsonb := '[]'::jsonb; v_wrong text; v_right text; v_q text; v_how text; v_gap text;
  v_parts text[]; v_vals text[]; i integer; v_n integer;
  today date := (now() at time zone 'Asia/Tokyo')::date;
begin
  for r in
    with f as (
      select x.profile_id::text as profile_id, x.source_app, x.question_id, x.event_id, x.occurred_at,
             (x.occurred_at at time zone 'Asia/Tokyo')::date as d
        from public.chokomana_learning_response_facts x
       where x.source_app in ('kotoba', 'geometry', 'soroban') and x.response_index = 1 and x.is_correct is false
         and x.occurred_at >= greatest(now() - interval '60 days', '2026-12-25 00:00+09'::timestamptz)
         and extract(hour from x.occurred_at at time zone 'Asia/Tokyo') between 6 and 19),
    q as (  -- 問題ごとに、いちばん新しいまちがい
      select distinct on (f.profile_id, f.source_app, f.question_id) f.* from f
       order by f.profile_id, f.source_app, f.question_id, f.occurred_at desc),
    c as (
      select q.*, cat.payload as cat, cat.payload->'menu_ids'->>0 as menu_id
        from q cross join lateral (
          select k.payload from public.chokomana_learning_catalog k
           where k.source_app = q.source_app and k.entry_type = 'question' and k.entry_id = q.question_id
           order by k.published_at desc limit 1) cat),
    u as (
      select c.*,
             case c.source_app
               when 'kotoba' then '国語・' || split_part(ml.label, '・', 1)
               when 'soroban' then 'そろばん・' || ml.label
               else case when c.cat->>'grade_challenge' = 'true' then '算数・' || ml.label else '図形・' || sl.label end
             end as unit,
             c.cat#>>'{snapshot,source_question_id}' as bank_id
        from c
        left join lateral (select k.payload->>'label' as label from public.chokomana_learning_catalog k
                            where k.source_app = c.source_app and k.entry_type = 'menu' and k.entry_id = c.menu_id
                            order by k.published_at desc limit 1) ml on true
        left join lateral (select k.payload->>'label' as label from public.chokomana_learning_catalog k
                            where k.source_app = c.source_app and k.entry_type = 'skill' and k.entry_id = c.cat->'skill_ids'->>0
                            order by k.published_at desc limit 1) sl on true),
    n as (select u.*, (select count(distinct f.question_id) from f join u u2 on u2.profile_id = f.profile_id and u2.source_app = f.source_app and u2.question_id = f.question_id
                        where f.profile_id = u.profile_id and f.source_app = u.source_app and f.d = u.d and u2.unit = u.unit) as day_n
            from u where u.unit is not null),
    e as (  -- すでに一覧の表にある行（算数の図形チャレンジは、端末から届いた復習の行も同じ問題とみなす）
      select n.*, s.id as study_id, s.category_label as s_label, s.group_key as s_group, s.last_wrong_at, s.done_at, s.dismissed_at, s.solved_at, s.merged_at, s.held_at
        from n left join lateral (
          select * from public.cm_parent_study s
           where s.profile_id = n.profile_id and s.source_app = n.source_app
             and (s.item_key = n.question_id
                  or (n.source_app = 'geometry' and coalesce(s.snapshot#>>'{question,id}', '') = n.bank_id))
           order by (s.done_at is null and s.dismissed_at is null and s.solved_at is null) desc, s.last_wrong_at desc nulls last limit 1) s on true),
    k as (
      select e.*, coalesce(e.s_label, e.unit) as label,
             (e.study_id is not null and e.done_at is null and e.dismissed_at is null and e.solved_at is null) as waiting,
             coalesce(e.cat#>>'{difficulty_axes,kind}', e.question_id) as kind
        from e
       where (e.source_app <> 'soroban' or (e.menu_id like 'soroban:calculation:%' and e.day_n >= 3))
         -- あとで自分で解けた問題は、ストックから外す
         and (select count(distinct (g.occurred_at at time zone 'Asia/Tokyo')::date) from public.chokomana_learning_response_facts g
               where g.profile_id::text = e.profile_id and g.source_app = e.source_app and g.question_id = e.question_id
                 and g.response_index = 1 and g.is_correct is true and coalesce(g.answer_exposed_before::text, 'false') <> 'true'
                 and (g.occurred_at at time zone 'Asia/Tokyo')::date > e.d) < case when e.source_app = 'kotoba' then 2 else 1 end
         and not exists (select 1 from public.chokomana_graduation_states gs
                          where gs.profile_id::text = e.profile_id and gs.source_app = e.source_app
                            and jsonb_typeof(gs.items->('unit:' || e.menu_id)->'record') = 'object')),
    ok as (
      select k.*, row_number() over (partition by k.profile_id, k.label, k.kind order by k.occurred_at desc) as kind_rn
        from k
       where case
               when k.study_id is null then true
               when k.waiting and k.held_at is not null then not exists (
                 select 1 from public.cm_parent_study o where o.profile_id = k.profile_id and o.group_key = k.s_group and o.id <> k.study_id
                    and o.merged_at is null and o.held_at is null and o.done_at is null and o.dismissed_at is null and o.solved_at is null)
               when k.waiting and k.merged_at is not null then k.source_app = 'kotoba'
               when k.waiting then false                                              -- もう一覧に出ている
               else k.occurred_at > greatest(coalesce(k.done_at, '-infinity'), coalesce(k.dismissed_at, '-infinity'), coalesce(k.solved_at, '-infinity'))
             end
         and not exists (select 1 from public.cm_parent_study_later l
                          where l.profile_id = k.profile_id and l.source_app = k.source_app and l.category_label = k.label and l.until > today)),
    t as (  -- 同じ解き方（kind）が重ならないように選ぶ
      select ok.*, row_number() over (partition by ok.profile_id, ok.label order by ok.kind_rn, ok.occurred_at desc) as rn,
             (select count(*) from public.cm_parent_study s
               where s.profile_id = ok.profile_id and s.source_app = ok.source_app and s.category_label = ok.label
                 and s.merged_at is null and s.held_at is null
                 and ((s.done_at is null and s.dismissed_at is null and s.solved_at is null)
                      or (s.done_at at time zone 'Asia/Tokyo')::date = today or (s.dismissed_at at time zone 'Asia/Tokyo')::date = today)) as used
        from ok)
    select t.*, ev.payload as ev from t
      left join lateral (select x.payload from public.chokomana_learning_events x where x.event_id = t.event_id limit 1) ev on true
     order by t.profile_id, t.label, t.rn
  loop
    if r.rn > p_per_unit - r.used then
      v_out := v_out || jsonb_build_object('stock', true, 'unit', r.label, 'q', left(r.question_id, 60));
      continue;
    end if;
    -- 国語の「候補」と算数の保留は、もとの行をそのまま一覧に出す。
    if r.waiting then
      v_out := v_out || jsonb_build_object('released', true, 'unit', r.label, 'q', left(r.question_id, 60));
      if not p_dry then
        update public.cm_parent_study set held_at = null, merged_at = null, listed_at = now(), updated_at = now() where id = r.study_id;
      end if;
      continue;
    end if;
    v_gap := to_char(r.d, 'FMMM/FMDD') || case when r.day_n > 1 then 'に、この単元で' || r.day_n || '問まちがえた' else 'にまちがえた' end;
    if r.source_app = 'kotoba' then
      v_q := '「' || coalesce(nullif(r.cat#>>'{content_snapshot,word}', ''), left(r.cat#>>'{content_snapshot,prompt}', 60)) || '」'
             || case when split_part(r.menu_id, '.', 2) in ('reading', 'summary', 'logic') then coalesce(left(r.cat#>>'{content_snapshot,prompt}', 60), '') else '' end;
      v_right := r.cat#>>'{content_snapshot,answer}';
      if r.ev->>'correct_choice_id' = 'choice-none-of-these-v1' then v_right := 'どれでもない（本当の答えは「' || v_right || '」）'; end if;
      v_wrong := case r.ev#>>'{response_value,choice_id}'
                   when 'choice-none-of-these-v1' then 'どれでもない'
                   when 'choice-extra-distractor-v1' then r.ev->>'extra_choice_text' end;
      v_wrong := coalesce(v_wrong, (select x.choice_text from public.chokomana_kotoba_choice_tags x
                                     where x.question_id = r.question_id and x.choice_id = r.ev#>>'{response_value,choice_id}' limit 1),
        -- 選択肢IDは文の SHA-256 の先頭16けた（長文の単元）。一致したものだけ使う。
        (select o from jsonb_array_elements_text(r.cat#>'{content_snapshot,options}') o
          where 'choice-' || left(encode(sha256(convert_to(o, 'UTF8')), 'hex'), 16) = r.ev#>>'{response_value,choice_id}' limit 1), '（記録なし）');
      v_how := 'まず「どうしてそれを選んだの？」と聞き、言葉を知らないのか、選ぶところで迷ったのかを見分ける。' || coalesce(r.cat#>>'{content_snapshot,explanation}', '');
    elsif r.source_app = 'geometry' then
      v_q := r.cat#>>'{snapshot,prompt}';
      if r.cat->>'grade_challenge' = 'true' then
        v_right := r.cat#>>'{snapshot,answer}';
      else
        v_right := r.cat#>>array['snapshot', 'choices', r.cat#>>'{correct_answer_spec,choice_id}'];
      end if;
      if jsonb_typeof(r.ev#>'{response_value,values}') = 'array' then
        select array_agg(x) into v_vals from jsonb_array_elements_text(r.ev#>'{response_value,values}') x;
        v_parts := regexp_split_to_array(coalesce(v_right, ''), '[0-9]+(?:\.[0-9]+)?');
        if array_length(v_parts, 1) = array_length(v_vals, 1) + 1 then
          v_wrong := v_parts[1];
          for i in 1..array_length(v_vals, 1) loop v_wrong := v_wrong || v_vals[i] || v_parts[i + 1]; end loop;
        else v_wrong := array_to_string(v_vals, '・'); end if;
      else
        v_wrong := r.cat#>>array['snapshot', 'choices', r.ev#>>'{response_value,choice_id}'];
      end if;
      v_wrong := coalesce(v_wrong, '（記録なし）');
      v_how := '問題を一緒に解き、どう考えたかを子どもに話させてから確かめる。' || coalesce(r.cat#>>'{snapshot,explanation}', '');
    else
      v_n := jsonb_array_length(coalesce(r.cat#>'{instance_parameters,terms}', '[]'::jsonb));
      if v_n >= 2 then
        v_q := r.cat#>>'{instance_parameters,terms,0}';
        for i in 1..v_n - 1 loop
          v_q := v_q || coalesce(r.cat#>>array['instance_parameters', 'operators', (i - 1)::text], '') || (r.cat#>>array['instance_parameters', 'terms', i::text]);
        end loop;
      else
        v_q := (r.cat#>>'{instance_parameters,a}') || (r.cat#>>'{instance_parameters,op}') || (r.cat#>>'{instance_parameters,b}');
      end if;
      if v_q is null then continue; end if;
      v_q := v_q || '＝？';
      v_right := r.cat#>>'{correct_answer_spec,answer}';
      v_wrong := coalesce(r.ev->>'response_value', '（記録なし）');
      v_how := '答えを言わずに、もう一度そろばんで入れさせ、どこでちがったかを一緒に見つける。1つ入れたら指で次の数をおさえ、位ごとに声に出してから入れる。';
    end if;
    v_item := jsonb_build_object('item_key', r.question_id, 'question_id', r.question_id, 'menu_id', r.menu_id, 'unit', r.label, 'gap', v_gap,
      'prompt', regexp_replace(v_q, '\[\[([^|\]]+)\|[^\]]+\]\]', '\1', 'g'),
      'wrong', regexp_replace(v_wrong, '\[\[([^|\]]+)\|[^\]]+\]\]', '\1', 'g'),
      'right', regexp_replace(coalesce(v_right, ''), '\[\[([^|\]]+)\|[^\]]+\]\]', '\1', 'g'),
      'how', regexp_replace(v_how, '\[\[([^|\]]+)\|[^\]]+\]\]', '\1', 'g'),
      'at', to_char(r.occurred_at at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'));
    if r.source_app = 'soroban' then
      v_item := v_item || jsonb_build_object('snapshot', jsonb_build_object('question', r.cat->'instance_parameters'));
    end if;
    v_out := v_out || jsonb_build_object('added', true, 'unit', r.label, 'item', v_item);
    if not p_dry then
      perform public.cm_parent_study_ingest_v1(r.profile_id, jsonb_build_object('source_app', r.source_app, 'report_key', 'same_day',
        'report_date', to_char(r.d, 'YYYY-MM-DD'), 'items', jsonb_build_array(v_item)));
    end if;
  end loop;
  return jsonb_build_object('dry', p_dry, 'items', v_out);
end $function$;

revoke all on function public.cm_parent_study_same_day_v1(boolean, integer) from public, anon, authenticated;
grant execute on function public.cm_parent_study_same_day_v1(boolean, integer) to service_role;
comment on function public.cm_parent_study_same_day_v1(boolean, integer) is '親と学習しようリスト：その日のまちがいを入れる（単元ごとに1日3つまで、残りはストック）。控えは chokomana_kanri/tools/cm_parent_study_same_day_v1.sql';

-- 毎時7分（日本時間 6:07〜20:07）。cm_parent_study_daily（5分）のあと、cm_parent_study_refill（10分）の前。
select cron.schedule('cm_parent_study_same_day', '7 21-23,0-11 * * *', 'select public.cm_parent_study_same_day_v1(false)');

-- 2026-12-28 追記：学年別チャレンジを「復習-算数」に対応させた。family は grade.<単元>（例：grade.g3_omosa）。
-- cm_parent_study_before_v1 と cm_parent_review_day_v1 の変更は、Supabase のマイグレーション cm_parent_review_grade_challenge に全文がある。
