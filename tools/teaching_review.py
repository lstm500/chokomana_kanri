#!/usr/bin/env python3
"""教え方の案を、別のAI（OpenAI）にレビューしてもらうための部品。 2027-01-02

算数の週次レポートの「教え方の自動収集」で作った伝え方（tips.json）を、子どもの現在の進捗度と
一緒に渡して、①今の進捗度に合っているか ②つまずきの原因に合っているか ③算数として正しいか を
判定してもらう。送り先は Supabase の Edge Function chokomana-ai-review（中で OpenAI を呼ぶ）。

使い方：
  python3 tools/teaching_review.py build report.json tips.json review_request.json [settings.json]
      進捗度（report.json から自動で作る）と、レビューする案を review_request.json に書く。
      settings.json は、みまもりの設定（修了・重点・時期尚早など）の一覧（なくてもよい）。
  python3 tools/teaching_review.py apply tips.json review.json
      レビューの結果を tips.json に反映する。
        ok     … basis に「別のAIのレビュー」を1行足して残す。
        revise … 残すが needs_revise に指摘を入れる（伝え方を書き直してから、もう一度レビューに出す）。
        reject … tips.json から外し、tips_rejected.json に移す。
      2回目（--final を付ける）は、ok にならなかったものをすべて外す。

モデルと推論の強さは、cm_watch_config の key='ai_review'（{"model": "...", "effort": "..."}）で決める。
子どもの名前は入れない。"""
import json
import sys

import zukei_weekly_report as zr

# アプリの外で分かっている「まだ習っていない内容」（利用者の指示）。
NOT_YET = "単位は、時間・分・秒、kg・g、m・cm・mm、L・dL まで習っている。mL・トンはまだ習っていない。"
KIND = {"unit": "修了（もうできると保護者が判断）", "focus": "重点（優先して取り組む）", "later": "時期尚早（いまは出さない）",
        "required": "必須", "next": "次の級へ（試しに次の級も出す）"}
MAX_EVIDENCE = 6


def _rate(ok, n):
    return f"{n}問中{ok}問正解" if n else "解いていない"


def progress_of(data, settings=None):
    """現在の進捗度。アプリの記録だけで作る。"""
    zr.GRADE_LABELS.update(data.get("grade_labels") or {})
    skills = data.get("skills") or []
    sm = data.get("summary") or {}
    rows, here = zr.suken_table(skills)
    by_judge = {"good": [], "mid": [], "weak": [], "few": []}
    for s in skills:
        st_ = zr.state_of(s["family"], data)
        if st_["judge"] not in by_judge:
            continue
        line = f"{st_['label']}：{st_['text']}"
        if s.get("this_n"):
            line += f"／今週 {_rate(s.get('this_ok') or 0, s['this_n'])}"
        by_judge[st_["judge"]].append(line)
    levels = []
    for lv in data.get("levels") or []:
        levels.append(f"{zr.level_name(lv.get('diff'))}：今週 {_rate(lv.get('this_ok') or 0, lv.get('this_n') or 0)}"
                      f"／先週 {_rate(lv.get('prev_ok') or 0, lv.get('prev_n') or 0)}")
    calc = [zr.state_of("calc." + c["key"], data) for c in data.get("calc") or []]
    out = {
        "説明": "アプリの記録から作った、この子どもの現在の学習の進捗度。判定は直近15回の正答率（85%以上＝できている、"
                "70%未満＝弱い、その間＝もう少し、5回未満＝記録が少ない）。アプリの外の学習は入っていない。",
        "期間": f"{data.get('period_start')}〜{data.get('period_end')}",
        "今週と先週": {w: f"{(sm.get(k) or {}).get('days', 0)}日・{_rate((sm.get(k) or {}).get('ok', 0), (sm.get(k) or {}).get('answers', 0))}"
                  for w, k in (("今週", "this"), ("先週", "prev"))},
        "級や単元ごとの正答率": levels,
        "算数検定の級での位置（図形）": {"いま取り組む級": here or "判定できない",
                             "級ごと": [{"級": lvl, "できている": g, "もう少し": m, "弱い": w} for lvl, g, m, w in rows]},
        "できている内容": by_judge["good"],
        "もう少しの内容": by_judge["mid"],
        "弱い内容": by_judge["weak"],
        "記録が少ない内容（まだ判断できない）": by_judge["few"],
        "まだ解いていない内容": [u.get("label") or zr.short(u["family"]) for u in data.get("unseen") or []],
        "計算（そろばんアプリの記録）": [f"{c['label']}：{c['text']}" for c in calc],
        "まだ習っていない内容": NOT_YET,
    }
    if settings:
        grouped = {}
        for s in settings:
            name = KIND.get(s.get("kind"))
            if not name or not s.get("label"):
                continue
            grouped.setdefault(name, []).append(s["label"] + (f"（{s['until']}まで）" if s.get("until") else ""))
        if grouped:
            out["保護者がみまもりで決めた設定"] = grouped
    return out


def item_of(i, tip, data):
    fam = str(tip.get("report_family") or "")
    errs = [e for e in data.get("errors") or [] if e.get("family") == fam]
    evidence = [{"日時": e.get("at"), "問題": e.get("prompt"), "子どもの答え": e.get("chosen_text"), "正しい答え": e.get("correct_text"),
                 "解答にかかった秒": round((e.get("latency_ms") or 0) / 1000) or None,
                 "その場の解き直し": {True: "正解", False: "まちがい"}.get(e.get("retry_ok"), "なし")} for e in errs[:MAX_EVIDENCE]]
    item = {"key": f"t{i + 1}", "category_label": tip.get("category_label"), "stumble": tip.get("stumble"),
            "tip": tip.get("tip"), "basis": tip.get("basis") or [], "confidence": tip.get("confidence"),
            "evidence": evidence, "今週の誤答の数": len(errs)}
    if fam:
        own = zr.state_of(fam, data)
        stage, htext, _ = zr.history(fam, data)
        item["この内容の状態"] = f"{own['label']}：{own['text']}"
        item["stage"] = stage
        if htext:
            item["先週とくらべて"] = htext
        chain = zr.prereq_chain(fam, data)
        if chain:
            item["前提（もとになる内容）の状態"] = [f"{'　' * d}{st_['label']}：{st_['text']}（必要な理由：{why}）" for d, st_, why in chain]
    if tip.get("revised_from"):
        item["前回のレビューの指摘（これを受けて書き直した案）"] = tip["revised_from"]
    return item


def build(report_path, tips_path, out_path, settings_path=None):
    with open(report_path, encoding="utf-8") as fh:
        data = json.load(fh)
    with open(tips_path, encoding="utf-8") as fh:
        tips = json.load(fh)
    settings = None
    if settings_path:
        try:
            with open(settings_path, encoding="utf-8") as fh:
                settings = json.load(fh)
        except (OSError, ValueError):
            settings = None
    # これまでの伝え方をそのまま使うもの（tip_id つき）は、すでに保存済みなのでレビューに出さない。
    # ok が出たものも出し直さない。
    targets = [(i, t) for i, t in enumerate(tips) if not t.get("tip_id") and not t.get("review_ok") and (t.get("tip") or "").strip()]
    doc = {"progress": progress_of(data, settings), "items": [item_of(i, t, data) for i, t in targets]}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False)
    print(f"レビューに出す案 {len(doc['items'])}件／本文 {len(json.dumps(doc, ensure_ascii=False))}文字 → {out_path}")
    if not doc["items"]:
        print("NO_ITEMS（レビューに出す新しい伝え方はありません。レビューは行わない）")


def apply(tips_path, review_path, final=False):
    with open(tips_path, encoding="utf-8") as fh:
        tips = json.load(fh)
    with open(review_path, encoding="utf-8") as fh:
        rv = json.load(fh)
    if not rv.get("ok"):
        print(f"REVIEW_FAILED（レビューを受けられませんでした：{rv.get('error')} {rv.get('message') or ''}）。tips.json は変えていません。")
        return
    by = {r.get("key"): r for r in rv.get("reviews") or []}
    who = f"別のAIのレビュー（{rv.get('model')}・推論 {rv.get('effort')}）"
    keep, rejected = [], []
    for i, t in enumerate(tips):
        r = by.get(f"t{i + 1}")
        if t.get("tip_id") or t.get("review_ok") or not r:
            keep.append(t)
            continue
        v = r.get("verdict")
        issues = [x for x in r.get("issues") or [] if x]
        print(f"■ t{i + 1} {t.get('category_label')}：{v}"
              f"［進捗度 {r.get('fit_progress')}・原因 {r.get('fit_cause')}・算数 {r.get('math_correct')}］")
        for k in ("fit_progress_reason", "fit_cause_reason", "math_correct_reason"):
            if r.get(k):
                print(f"   - {r[k]}")
        for x in issues:
            print(f"   ! {x}")
        if r.get("suggestion"):
            print(f"   → {r['suggestion']}")
        if v == "ok":
            t = dict(t, review_ok=True)
            t.pop("needs_revise", None)
            t["basis"] = list(t.get("basis") or []) + [{"source": who, "lang": "ja", "point": "進捗度・原因・算数の3点とも問題なし"
                                                       + ("（指摘を受けて書き直した案）" if t.get("revised_from") else "")}]
            keep.append(t)
        elif v == "revise" and not final:
            keep.append(dict(t, needs_revise={"issues": issues, "suggestion": r.get("suggestion") or ""}))
        else:
            rejected.append(dict(t, rejected_by=who, rejected_issues=issues, verdict=v))
    with open(tips_path, "w", encoding="utf-8") as fh:
        json.dump(keep, fh, ensure_ascii=False, indent=1)
    if rejected:
        with open("tips_rejected.json", "w", encoding="utf-8") as fh:
            json.dump(rejected, fh, ensure_ascii=False, indent=1)
    n_rev = sum(1 for t in keep if t.get("needs_revise"))
    print(f"結果：そのまま使う {sum(1 for t in keep if t.get('review_ok'))}件／書き直す {n_rev}件／使わない {len(rejected)}件"
          f"（{rv.get('model')}・推論 {rv.get('effort')}{'・' + rv['note'] if rv.get('note') else ''}）")
    if rv.get("missing"):
        print("判定が返らなかった案：" + "、".join(rv["missing"]) + "（そのまま残しています）")
    auto = rv.get("auto") or {}
    if auto.get("new_tiers"):  # 2027-01-02：いちばん上のモデルの自動選択（model: auto）で、知らない段の名前が出た
        print("【要確認】OpenAI に、自動選択の対象にない新しい種類のモデルがあります：" + "、".join(auto["new_tiers"])
              + "（cm_watch_config の ai_review.tiers の見直しが必要。実行結果に書く）")


def main():
    a = sys.argv[1:]
    if len(a) in (4, 5) and a[0] == "build":
        build(a[1], a[2], a[3], a[4] if len(a) == 5 else None)
    elif len(a) in (3, 4) and a[0] == "apply":
        apply(a[1], a[2], final="--final" in a)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
