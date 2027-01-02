// ちょこまな：教え方の案を、別のAI（OpenAI）にレビューしてもらう。 2027-01-02
//   週次レポートの「教え方の自動収集」で作った伝え方を、子どもの現在の進捗度と一緒に渡し、
//   ①今の進捗度に合っているか ②つまずきの原因に合っているか ③算数として正しいか を判定して返す。
//   POST /chokomana-ai-review/review   ヘッダー X-Archive-Key（cm_watch_config の archive.key と一致）
//        本文 JSON {"progress": {...}, "items": [{"key": "...", "category_label": "...", "stumble": "...",
//                   "evidence": [...], "tip": "...", "basis": [...], "stage": "first|next|alt"}],
//                   "model": 省略可, "effort": 省略可, "mode": 省略可}
//        → {"ok": true, "model": "...", "effort": "...", "reviews": [{"key", "verdict", ...}], "usage": {...}}
//   GET  /chokomana-ai-review/models   使えるモデルの一覧（選ぶときの確認用）
//   GET  /chokomana-ai-review/config   いまの設定（モデル・推論の強さ）
// 設定は cm_watch_config の key='ai_review'：{"model": "auto", "effort": "max", "mode": "standard"}
//   本文の model / effort / mode が優先。なければ設定、それもなければ下の既定値。
// 2027-01-02 利用者の指示：モデルを指定せず、その都度いちばん上の推論モデルを使う（model: "auto"）。
//   auto は OpenAI のモデル一覧から、いちばん上の段（tiers の順。既定は astra → sol → terra → luna）の
//   いちばん新しい版を選ぶ（日付つきの版・healthcare など用途別の版は除く）。選べなかった・呼べなかったときは
//   fallback_model（既定 gpt-6.3-astra）を使う。推論の強さは max から、受け付けられる強さまで1段ずつ下げる。
//   結果の new_tiers に、tiers にない新しい段の名前が出たら、tiers の見直しが必要。
// 入力は OpenAI に保存させない（store: false）。子どもの名前は受け取らない・送らない。
// 必要な Secrets：OPENAI_API_KEY
import { createClient } from 'npm:@supabase/supabase-js@2.84.0';

const db = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!,
  { auth: { persistSession: false, autoRefreshToken: false } });
const DEFAULTS = { model: 'auto', effort: 'max', mode: 'standard', tiers: ['astra', 'sol', 'terra', 'luna'], fallback_model: 'gpt-6.3-astra' };
// 段の名前ではない語（用途別・旧い呼び名）。これらがついたモデルは auto で選ばない。
const NOT_TIER = /^(mini|nano|codex|chat|pro|healthcare|preview|latest|audio|realtime|search|turbo)$/;
const EFFORTS = ['none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'];
const MAX_ITEMS = 8, MAX_BODY = 200_000, TIMEOUT_MS = 140_000;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
const same = (a: string, b: string) => {
  let n = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) n |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return n === 0;
};
async function getConfig(key: string) {
  const { data, error } = await db.from('cm_watch_config').select('value').eq('key', key).maybeSingle();
  if (error) throw new Error('config');
  return data?.value ?? null;
}

const INSTRUCTIONS = `あなたは小学生の算数の指導にくわしいレビュー担当です。
別のAIが、ある子どものつまずきに対して「親が子どもにどう伝えるか」の案を作りました。あなたはその案を、きびしく客観的にレビューします。迎合しません。問題がなければ「問題なし」と判定し、無理に指摘を作りません。

渡されるもの：
- progress：その子どもの現在の学習の進捗度（アプリの記録）。単元ごとの直近の正解数と判定（できている／もう少し／弱い／記録が少ない／まだ解いていない）、級ごとの正答率、算数検定の級での位置、計算（九九など）の状態、まだ習っていない内容。
- items：レビューする案。つまずきの内容（stumble）、実際の誤答（evidence）、伝え方の案（tip）、根拠の要約（basis）、対策の段階（stage：first＝はじめて、next＝先週より減ったので次の段階、alt＝減らないのでやり方を変える）。

判定の観点（それぞれ ok / ng と理由）：
1. fit_progress（現在の進捗度に合っているか）：progress で「弱い」「まだ解いていない」「記録が少ない」内容や、まだ習っていない内容を、説明の前提に使っていないか。逆に、すでに「できている」内容だけをくり返す、やさしすぎる案になっていないか。年齢や学年では判断せず、progress の記録で判断する。
2. fit_cause（つまずきの原因に合っているか）：evidence の実際のまちがい方から考えて、この伝え方はその原因に効くか。別の原因のほうが有力なら、それを書く。
3. math_correct（算数として正しいか）：内容・数・言葉づかいに誤りや、あとで誤解のもとになる言い方がないか。

総合の判定 verdict：
- ok：3つとも ok。そのまま使ってよい。
- revise：直せば使える。issues に直す点を、suggestion に直し方を具体的に書く。
- reject：方向が合っていない。使わないほうがよい。理由を issues に書く。

書き方：日本語。issues は1つ40〜120字で最大3つ。suggestion は200字まで。progress や evidence にない事実を作らない。分からないことは「記録からは判断できない」と書く。根拠の要約（basis）は、もとの資料を確認できないので、内容の真偽は判定せず、伝え方の妥当性だけを判定する。`;

const SCHEMA = {
  type: 'object', additionalProperties: false, required: ['reviews'],
  properties: {
    reviews: {
      type: 'array',
      items: {
        type: 'object', additionalProperties: false,
        required: ['key', 'verdict', 'fit_progress', 'fit_progress_reason', 'fit_cause', 'fit_cause_reason', 'math_correct', 'math_correct_reason', 'issues', 'suggestion'],
        properties: {
          key: { type: 'string' },
          verdict: { type: 'string', enum: ['ok', 'revise', 'reject'] },
          fit_progress: { type: 'string', enum: ['ok', 'ng'] }, fit_progress_reason: { type: 'string' },
          fit_cause: { type: 'string', enum: ['ok', 'ng'] }, fit_cause_reason: { type: 'string' },
          math_correct: { type: 'string', enum: ['ok', 'ng'] }, math_correct_reason: { type: 'string' },
          issues: { type: 'array', items: { type: 'string' } },
          suggestion: { type: 'string' },
        },
      },
    },
  },
};

function outputText(out: any): string {
  if (typeof out?.output_text === 'string' && out.output_text) return out.output_text;
  const parts: string[] = [];
  for (const o of out?.output ?? []) {
    if (o?.type !== 'message') continue;
    for (const c of o.content ?? []) if (c?.type === 'output_text' && typeof c.text === 'string') parts.push(c.text);
  }
  return parts.join('');
}

async function listModels(secret: string): Promise<string[]> {
  const r = await fetch('https://api.openai.com/v1/models', { headers: { Authorization: 'Bearer ' + secret }, signal: AbortSignal.timeout(20000) });
  const out = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error('models_failed');
  return (out.data ?? []).map((m: any) => String(m.id));
}

// いちばん上の推論モデルを選ぶ：tiers の順で、その段があればその段のいちばん新しい版。
function pickBest(ids: string[], tiers: string[]) {
  const rows: { id: string; ver: number[]; tier: string }[] = [];
  const newTiers = new Set<string>();
  for (const id of ids) {
    const m = /^gpt-(\d+)(?:\.(\d+))?-([a-z]+)$/.exec(id);
    if (!m) continue;
    const tier = m[3];
    if (NOT_TIER.test(tier)) continue;
    if (!tiers.includes(tier)) { newTiers.add(tier); continue; }
    rows.push({ id, ver: [Number(m[1]), Number(m[2] ?? 0)], tier });
  }
  let best: (typeof rows)[number] | null = null;
  for (const t of tiers) {
    const cand = rows.filter(r => r.tier === t).sort((a, b) => b.ver[0] - a.ver[0] || b.ver[1] - a.ver[1]);
    if (cand.length) { best = cand[0]; break; }
  }
  const newer = best ? rows.filter(r => r.ver[0] > best!.ver[0] || (r.ver[0] === best!.ver[0] && r.ver[1] > best!.ver[1])).map(r => r.id) : [];
  return { model: best?.id ?? '', new_tiers: [...newTiers].sort(), newer_other_tiers: newer.sort() };
}

async function resolveModel(secret: string, cfg: any, asked: string) {
  if (asked && asked !== 'auto') return { model: asked, auto: null };
  try {
    const tiers = Array.isArray(cfg.tiers) && cfg.tiers.length ? cfg.tiers.map(String) : DEFAULTS.tiers;
    const pick = pickBest(await listModels(secret), tiers);
    if (pick.model) return { model: pick.model, auto: pick };
    return { model: String(cfg.fallback_model || DEFAULTS.fallback_model), auto: { ...pick, note: 'auto で選べなかったため fallback_model を使用' } };
  } catch {
    return { model: String(cfg.fallback_model || DEFAULTS.fallback_model), auto: { note: 'モデル一覧を取れなかったため fallback_model を使用' } };
  }
}

async function callOpenAI(secret: string, model: string, effort: string, mode: string, input: string) {
  const reasoning: Record<string, string> = {};
  if (effort) reasoning.effort = effort;
  if (mode && mode !== 'standard') reasoning.mode = mode;
  const payload: Record<string, unknown> = {
    model, store: false, instructions: INSTRUCTIONS, input,
    max_output_tokens: 40000,
    text: { format: { type: 'json_schema', name: 'teaching_review', strict: true, schema: SCHEMA } },
  };
  if (Object.keys(reasoning).length) payload.reasoning = reasoning;
  const r = await fetch('https://api.openai.com/v1/responses', {
    method: 'POST', headers: { Authorization: 'Bearer ' + secret, 'Content-Type': 'application/json' },
    body: JSON.stringify(payload), signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  const out = await r.json().catch(() => ({}));
  return { status: r.status, out };
}

Deno.serve(async (req: Request) => {
  const url = new URL(req.url);
  const action = url.pathname.replace(/\/+$/, '').split('/').pop();
  try {
    const archive = await getConfig('archive');
    const key = req.headers.get('X-Archive-Key') ?? '';
    if (!archive?.key || !same(key, archive.key)) return json({ error: 'unauthorized' }, 401);
    const secret = (Deno.env.get('OPENAI_API_KEY') ?? '').trim();
    if (!secret) return json({ error: 'OPENAI_API_KEY が未設定です' }, 500);
    const cfg = { ...DEFAULTS, ...((await getConfig('ai_review')) ?? {}) };

    if (req.method === 'GET' && action === 'config') {
      const r = await resolveModel(secret, cfg, String(cfg.model || 'auto'));
      return json({ ok: true, config: cfg, efforts: EFFORTS, model_now: r.model, auto: r.auto });
    }

    if (req.method === 'GET' && action === 'models') {
      const r = await fetch('https://api.openai.com/v1/models', { headers: { Authorization: 'Bearer ' + secret }, signal: AbortSignal.timeout(20000) });
      const out = await r.json().catch(() => ({}));
      if (!r.ok) return json({ error: 'openai_failed', status: r.status, message: out?.error?.message ?? '' }, 502);
      const ids = (out.data ?? []).map((m: any) => String(m.id)).filter((id: string) => /^(gpt-|o\d)/.test(id)
        && !/(audio|realtime|transcribe|tts|image|search|embedding|moderation)/.test(id)).sort();
      return json({ ok: true, current: cfg, models: ids, auto: pickBest(ids, Array.isArray(cfg.tiers) && cfg.tiers.length ? cfg.tiers.map(String) : DEFAULTS.tiers) });
    }

    if (req.method === 'POST' && action === 'review') {
      const raw = await req.text();
      if (raw.length > MAX_BODY) return json({ error: '本文が長すぎます' }, 400);
      const body = JSON.parse(raw || '{}');
      const items = Array.isArray(body?.items) ? body.items : [];
      if (!items.length) return json({ error: 'items が空です' }, 400);
      if (items.length > MAX_ITEMS) return json({ error: `items は${MAX_ITEMS}件までです` }, 400);
      for (const it of items) {
        if (typeof it?.key !== 'string' || !it.key || typeof it?.tip !== 'string' || !it.tip.trim()) return json({ error: 'items の key と tip は必須です' }, 400);
      }
      if (body?.progress == null) return json({ error: 'progress（現在の進捗度）は必須です' }, 400);
      const resolved = await resolveModel(secret, cfg, String(body.model || cfg.model || 'auto').trim());
      let model = resolved.model;
      let effort = String(body.effort || cfg.effort).trim();
      const mode = String(body.mode || cfg.mode || 'standard').trim();
      if (!EFFORTS.includes(effort)) return json({ error: `effort は ${EFFORTS.join(' / ')} のどれかです` }, 400);
      const input = JSON.stringify({ progress: body.progress, items });

      let { status, out } = await callOpenAI(secret, model, effort, mode, input);
      const notes: string[] = [];
      if (resolved.auto?.note) notes.push(resolved.auto.note);
      // auto で選んだモデルが呼べない（404・モデルの誤り）ときは、fallback_model で1回だけやり直す。
      const fb = String(cfg.fallback_model || DEFAULTS.fallback_model);
      if (resolved.auto && model !== fb && (status === 404 || (status === 400 && /model/i.test(String(out?.error?.message ?? '')) && !/effort/i.test(String(out?.error?.message ?? ''))))) {
        notes.push(`${model} は使えなかったため ${fb} で実行しました`);
        model = fb;
        ({ status, out } = await callOpenAI(secret, model, effort, mode, input));
      }
      // その強さを受け付けないモデルのときは、受け付けられる強さまで1段ずつ下げる（例：max → xhigh → high）。
      const from = effort;
      while (status === 400 && /effort/i.test(String(out?.error?.message ?? '')) && EFFORTS.indexOf(effort) > 2) {
        effort = EFFORTS[EFFORTS.indexOf(effort) - 1];
        ({ status, out } = await callOpenAI(secret, model, effort, mode, input));
      }
      if (effort !== from) notes.push(`effort ${from} は使えなかったため ${effort} で実行しました`);
      const note = notes.join('／');
      if (status < 200 || status >= 300) return json({ error: 'openai_failed', status, model, effort, message: String(out?.error?.message ?? '').slice(0, 500) }, 502);
      const text = outputText(out);
      let parsed: any = null;
      try { parsed = JSON.parse(text); } catch { /* 下で扱う */ }
      if (!parsed || !Array.isArray(parsed.reviews)) {
        return json({ error: 'bad_output', model, effort, status_text: out?.status ?? '', reason: out?.incomplete_details?.reason ?? '', sample: text.slice(0, 300) }, 502);
      }
      const keys = new Set(items.map((it: any) => it.key));
      const reviews = parsed.reviews.filter((v: any) => keys.has(v?.key));
      const missing = [...keys].filter(k => !reviews.some((v: any) => v.key === k));
      return json({ ok: true, model: out?.model ?? model, effort, mode, note, auto: resolved.auto, reviews, missing, usage: out?.usage ?? null });
    }

    return json({ error: 'not_found' }, 404);
  } catch (e) {
    const msg = e instanceof Error ? e.message : 'error';
    return json({ error: /timed out|timeout|abort/i.test(msg) ? 'timeout' : msg }, 502);
  }
});
