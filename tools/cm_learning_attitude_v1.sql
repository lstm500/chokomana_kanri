-- 教科ごとの「学習への向き合い方」の数値（各教科の週次レポートに載せる）。文章は tools/attitude.py が作る。
-- 対象：最初の答えだけ。解き直し・「学ぶ」モード・九九と補数・英語の線つなぎ・20:00〜翌6:00（保護者の確認とみなす）は入れない。
-- this＝p_until までの28日、prev＝その前の28日（persist だけは記録の始まりから p_until まで）。
-- persist すぐできなかった単元（最初の10問までに3問連続正解がない）のうち、その後3問連続で正解し、別の日の最初の1問も正解した単元
-- think   間違えた問題の時間 ÷ 同じ単元で正解した問題の時間（中央値の比）。国語は「聞き終えてから答え始めるまで」（answer_thinking）だけを使う
-- help    苦手な場面（直前10問の正答率が70%未満の単元で、間違えた・ヒントを使った、または「迷っている」）で、自分から助けを使った問題
-- fix     間違えた問題が別の日にまた出たとき、最初の答えで正解した数
-- quit    間違いがあった回のうち、最後の答えが間違いのまま途中でやめた回（redo＝3分以内に同じ単元をやり直した）
-- sure    「絶対これ・多分これ・迷っている」ごとの解答数と正解数（いまは国語だけ）
create or replace function public.cm_learning_attitude_v1(p_profile text, p_app text, p_until timestamptz default now())
 returns jsonb language sql stable set search_path to 'public'
as $function$
with win as (select * from (values ('this', p_until - interval '28 days', p_until),
                                   ('prev', p_until - interval '56 days', p_until - interval '28 days')) v(wk, a, b)),
extra as (
  select v.occurrence_id, max((v.payload->'result'->>'think_ms')::numeric) filter (where v.payload->>'activity_type' = 'answer_thinking') think_ms,
         bool_or(v.payload->'result'->>'confidence' = 'unsure') unsure
  from chokomana_learning_events v
  where v.profile_id = p_profile and v.source_app = p_app and v.event_type = 'learning_activity' and v.occurred_at < p_until
    and v.payload->>'activity_type' in ('answer_thinking', 'answer_confidence', 'none_followup_answer') group by 1),
press as (select distinct occurrence_id from cm_watch_difficulties where profile_id::text = p_profile and source_app = p_app and reported_at < p_until),
ans as (
  select r.attempt_id, r.occurrence_id, r.event_id, r.question_id q, r.menu_id menu, r.is_correct ok, r.occurred_at t,
         (r.occurred_at at time zone 'Asia/Tokyo')::date d, coalesce((r.support_before_response->>'hint_count')::int, 0) > 0 hint,
         case when p_app = 'kotoba' then x.think_ms else r.answer_latency_ms::numeric end ms,
         coalesce(x.unsure, false) unsure, r.occurrence_id in (select occurrence_id from press where occurrence_id is not null) pressed,
         coalesce(r.session_menu_id, '') ~ 'parent_review' review
  from chokomana_learning_response_facts r left join extra x using (occurrence_id)
  where r.profile_id = p_profile and r.source_app = p_app and r.occurred_at < p_until
    and r.response_index = 1 and r.is_correct is not null and r.mode is distinct from 'learning'
    and extract(hour from r.occurred_at at time zone 'Asia/Tokyo') between 6 and 19
    and coalesce(r.session_menu_id, '') !~ 'kuku|hosu|english\.matching'
    and not exists (select 1 from chokomana_learning_events p where p.event_type = 'item_presented' and p.profile_id = p_profile
                    and p.attempt_id = r.attempt_id and p.occurrence_id = r.occurrence_id
                    and coalesce((p.payload->>'retry_index')::int, 0) > 0)),
lbl as (select distinct on (entry_id) entry_id menu, payload->>'label' label, payload->>'category_label' cat
        from chokomana_learning_catalog where entry_type = 'menu' order by entry_id, published_at desc),
seq as (
  select *, row_number() over w rn, lag(ok, 1) over w l1, lag(ok, 2) over w l2,
         avg(ok::int) over (partition by menu order by t, event_id rows between 10 preceding and 1 preceding) acc,
         count(*) over (partition by menu order by t, event_id rows between 10 preceding and 1 preceding) nacc
  from ans where menu is not null window w as (partition by menu order by t, event_id)),
unit as (select menu, count(*) n, count(*) filter (where ok) c, max(t) last_t, min(rn) filter (where ok and l1 and l2) at
         from seq where not review group by menu),
judged as (
  select u.*, case
      when u.at is null and u.n >= 10 then case when u.last_t >= p_until - interval '14 days' then 'spin' else 'stopped' end
      when u.at > 10 then coalesce((select case when s.ok then 'kept' else 'lost' end from seq s
                                    where s.menu = u.menu and not s.review and s.d > (select d from seq z where z.menu = u.menu and z.rn = u.at limit 1)
                                    order by s.t, s.event_id limit 1), 'wait') end st
  from unit u),
persist as (
  select jsonb_build_object('kept', count(*) filter (where st = 'kept'), 'judged', count(*) filter (where st in ('kept', 'lost', 'spin')),
    'stopped', count(*) filter (where st = 'stopped'),
    'open', coalesce(jsonb_agg(jsonb_build_object('label', coalesce(lbl.label, judged.menu), 'cat', lbl.cat, 'n', n, 'ok', c, 'st', st)
                               order by st desc, last_t desc) filter (where st in ('spin', 'lost') and last_t >= p_until - interval '14 days'), '[]'::jsonb)) j
  from judged left join lbl using (menu) where st is not null),
timed as (select win.wk, s.menu, s.ok, s.ms from win join seq s on s.t >= win.a and s.t < win.b where s.ms > 0),
base as (select wk, menu, percentile_cont(0.5) within group (order by ms) m from timed where ok group by wk, menu having count(*) >= 5),
ratio as (select wk, ok, ms / m r, ln(ms / m) lr from timed join base using (wk, menu) where m > 0),
think as (
  select wk, jsonb_build_object('wrong', count(*) filter (where not ok), 'right', count(*) filter (where ok),
    'ratio', round((percentile_cont(0.5) within group (order by r) filter (where not ok)
                    / nullif(percentile_cont(0.5) within group (order by r) filter (where ok), 0))::numeric, 2),
    'z', round(((avg(lr) filter (where not ok) - avg(lr) filter (where ok))
          / nullif(sqrt(var_samp(lr) filter (where not ok) / nullif(count(*) filter (where not ok), 0)
                        + var_samp(lr) filter (where ok) / nullif(count(*) filter (where ok), 0)), 0))::numeric, 2),
    'quick', count(*) filter (where not ok and r < 0.5)) j
  from ratio group by wk),
help as (
  select win.wk, jsonb_build_object('n', count(*), 'used', count(*) filter (where s.hint or (s.pressed and not s.unsure)),
    'invited', count(*) filter (where s.unsure), 'invited_used', count(*) filter (where s.unsure and s.pressed)) j
  from win join seq s on s.t >= win.a and s.t < win.b
  where (s.nacc >= 5 and s.acc < 0.7 and (not s.ok or s.hint)) or s.unsure group by win.wk),
daily as (select distinct on (q, d) q, d, t, ok from ans order by q, d, t, event_id),
fix as (
  select win.wk, jsonb_build_object('n', count(*), 'ok', count(*) filter (where x.ok)) j
  from win join (select *, lag(ok) over (partition by q order by d) p from daily) x on x.p = false and x.t >= win.a and x.t < win.b group by win.wk),
ses as (
  select e.attempt_id, e.payload->>'menu_id' menu, e.occurred_at t from chokomana_learning_events e
  where e.profile_id = p_profile and e.source_app = p_app and e.event_type = 'session_started' and e.occurred_at < p_until
    and e.occurred_at >= p_until - interval '56 days' and e.payload->>'mode' is distinct from 'learning'
    and coalesce(e.payload->>'menu_id', '') !~ 'kuku|hosu|english\.matching'
    and extract(hour from e.occurred_at at time zone 'Asia/Tokyo') between 6 and 19),
fin as (select distinct on (attempt_id) attempt_id, payload->>'status' st, occurred_at t from chokomana_learning_events
        where event_type = 'session_ended' and attempt_id in (select attempt_id from ses) order by attempt_id, occurred_at desc),
resp as (select attempt_id, bool_or(payload->>'is_correct' = 'false') wrong,
                (array_agg(payload->>'is_correct' order by occurred_at desc))[1] = 'false' last_wrong
         from chokomana_learning_events where event_type = 'response_submitted' and attempt_id in (select attempt_id from ses) group by 1),
quit as (
  select win.wk, jsonb_build_object('n', count(*), 'quit', count(*) filter (where fin.st = 'abandoned' and resp.last_wrong),
    'redo', count(*) filter (where fin.st = 'abandoned' and resp.last_wrong
                             and exists (select 1 from ses s2 where s2.menu = ses.menu and s2.t > ses.t and s2.t < fin.t + interval '3 minutes'))) j
  from win join ses on ses.t >= win.a and ses.t < win.b join fin using (attempt_id) join resp using (attempt_id)
  where resp.wrong group by win.wk),
conf as (
  select c, count(*) n, count(*) filter (where ok) k from (
    select v.payload->'result'->>'confidence' c, (v.payload->'result'->>'correct')::boolean ok from chokomana_learning_events v
    where v.profile_id = p_profile and v.source_app = p_app and v.event_type = 'learning_activity'
      and v.payload->>'activity_type' in ('answer_confidence', 'none_followup_answer') and v.occurred_at >= p_until - interval '28 days' and v.occurred_at < p_until
      and v.payload->'result'->>'confidence' in ('sure', 'maybe', 'unsure')
      and extract(hour from v.occurred_at at time zone 'Asia/Tokyo') between 6 and 19) z group by c)
select jsonb_build_object('rule', 'learning-attitude-v1', 'app', p_app, 'answers', (select count(*) from ans where t >= p_until - interval '28 days'),
  'persist', (select j from persist), 'think', (select jsonb_object_agg(wk, j) from think), 'help', (select jsonb_object_agg(wk, j) from help),
  'fix', (select jsonb_object_agg(wk, j) from fix), 'quit', (select jsonb_object_agg(wk, j) from quit),
  'sure', (select jsonb_object_agg(c, jsonb_build_object('n', n, 'ok', k)) from conf))
$function$;
revoke all on function public.cm_learning_attitude_v1(text, text, timestamptz) from public, anon, authenticated;
grant execute on function public.cm_learning_attitude_v1(text, text, timestamptz) to service_role;
