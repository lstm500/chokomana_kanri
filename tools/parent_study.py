"""親と学習しようリスト：週次レポートから「一緒に学ぶ1問」を取り出し、DBに取り込める形（JSON）にする。

各レポートのスクリプトが、PDFと同じ場所に <PDF>.parent_study.json を書き出す。
定期実行（スケジュール済みタスク）がそれを Supabase の
    select public.cm_parent_study_ingest_v1('<profile_id>', $ps$<JSONの中身>$ps$::jsonb);
で取り込む。みまもりの「親と学習しようリスト」に1問ずつ出る。

選び方はレポートと同じ：
  国語　：ボトルネックを判定できた単元ごとに、その段階の実例（最大3問）
  そろばん：いまのボトルネックの細かい原因にあたる誤答例（最大3問）。教え方は問題ごと（どこを見るか）
  図形　：「今週のつまずき」（analysis.json の tsumazuki）の問題の種類ごとに、いちばん新しい誤答1問
"""
import json
import re
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))


def plain(text):
    """[[漢字|かな]] を 漢字 にする。"""
    return re.sub(r"\[\[([^|\]]+)\|[^\]]+\]\]", r"\1", str(text or "")).strip()


def load_report(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):  # execute_sql の結果をそのまま保存した場合
        data = data[0]
        data = next(iter(data.values())) if isinstance(data, dict) and len(data) == 1 else data
    if isinstance(data, str):
        data = json.loads(data)
    return data


def jst_iso(md_hm, period_end):
    """「12/17 07:31」（日本時間・年なし）を ISO 時刻にする。年はレポートの最終日から決める。"""
    try:
        end = datetime.strptime(period_end, "%Y-%m-%d")
        t = datetime.strptime(f"{end.year}/{md_hm}", "%Y/%m/%d %H:%M")
        if t > end + timedelta(days=1):
            t = t.replace(year=end.year - 1)
        return t.replace(tzinfo=JST).isoformat()
    except (TypeError, ValueError):
        return None


def doc(source_app, report_key, report_date, items):
    return {"source_app": source_app, "report_key": report_key, "report_date": report_date, "items": items}


def write(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)


# ── 国語 ──
def from_kotoba(report, report_key, unit_names, sub_names, bottleneck, factor_info):
    items = []
    for u in report.get("units", []):
        top = bottleneck(u)
        if not top:
            continue
        info = factor_info(u["unit"], top["factor"])
        for e in ((u.get("examples") or {}).get(top["factor"]) or [])[:3]:
            qid = e.get("question_id")
            if not qid or not plain(e.get("correct")):  # 正しい答えが分からない問題は、教えにくいので載せない
                continue
            word = plain(e.get("word"))
            sub = sub_names.get(e.get("sub"), "")
            tips = "。".join(t.rstrip("。") for t in info.get("tips") or [])
            items.append({
                "item_key": qid, "question_id": qid,
                "unit": "国語・" + unit_names.get(u["unit"], u["unit"]),
                "gap": info.get("name"),
                "prompt": f"「{word}」" + (f"（{sub}）" if sub else ""),
                "wrong": plain(e.get("chosen")) or "（答えなし）",
                "right": plain(e.get("correct")),
                "how": (f"「{word}」で：" + tips + "。") if tips else "",
                "at": e.get("at"),
            })
    return doc("kotoba", report_key, report.get("period_end"), items)


# ── そろばん ──
def from_soroban(period_end, report_key, examples, goal=None):
    """examples：soroban_weekly_report.py の study_examples()（ボトルネックの誤答例。教え方は問題ごと）。
    goal：復習-そろばん に入れる単元（{unit, total, per_day, gap}）。取り込み（cm_parent_study_ingest_v1）が
    public.cm_soroban_goals に登録し、次の日から「復習-そろばん」に1日 per_day 問ずつ、合計 total 問まで出る。"""
    items = []
    for e in examples:
        terms, ops = e.get("terms") or [], e.get("ops") or []
        if len(terms) < 2 or len(ops) != len(terms) - 1:
            continue
        key = json.dumps({"terms": terms, "operators": ops}, ensure_ascii=False, separators=(",", ":"))
        qid = "soroban:problem:v1:" + key
        items.append({
            "item_key": qid, "question_id": qid, "menu_id": "soroban:report",
            "snapshot": {"question": {"a": terms[0], "b": terms[1], "op": ops[0], "terms": terms,
                                      "operators": ops, "answer": e.get("answer")}},
            "unit": "そろばん・" + str(e.get("unit") or ""),
            "gap": e.get("gap"),
            "prompt": e.get("prompt"),
            "wrong": str(e.get("given")),
            "right": str(e.get("answer")),
            "how": e.get("how") or "",
            "at": jst_iso(e.get("at"), period_end),
        })
    out = doc("soroban", report_key, period_end, items)
    if goal and items:
        out["goal"] = goal
    return out


def from_soroban_v2(report, report_key, groups_info, formula):
    """旧形式（cm_soroban_weekly_report_v2 の結果）用。soroban_weekly_report_v2.py から使う。"""
    groups = {g["group"]: g for g in report.get("groups") or [] if isinstance(g, dict) and g.get("group")}
    known = [k for k in ("input", "carry", "bead", "focus") if groups.get(k, {}).get("this")]
    items = []
    if known:
        top = max(known, key=lambda k: (groups[k]["this"], -groups[k]["prev"]))
        info = groups_info[top]
        for e in (report.get("examples") or {}).get(top, [])[:3]:
            terms, ops = e.get("terms") or [], e.get("ops") or []
            if len(terms) < 2 or len(ops) != len(terms) - 1:
                continue
            key = json.dumps({"terms": terms, "operators": ops}, ensure_ascii=False, separators=(",", ":"))
            qid = "soroban:problem:v1:" + key
            items.append({
                "item_key": qid, "question_id": qid, "menu_id": "soroban:report",
                "snapshot": {"question": {"a": terms[0], "b": terms[1], "op": ops[0], "terms": terms,
                                          "operators": ops, "answer": e.get("answer")}},
                "unit": "そろばん・" + str(e.get("unit") or ""),
                "gap": info["name"],
                "prompt": formula(e).rsplit("＝", 1)[0] + "＝？",
                "wrong": str(e.get("given")),
                "right": str(e.get("answer")),
                "how": "。".join(t.rstrip("。") for t in info.get("tips") or []) + "。",
                "at": jst_iso(e.get("at"), report.get("period_end")),
            })
    return doc("soroban", report_key, report.get("period_end"), items)


# ── 図形 ──
def from_zukei(report, analysis, report_key):
    errors = report.get("errors") or []
    items = []
    picks = list((analysis or {}).get("tsumazuki") or [])
    if not picks:
        # 文章（analysis.json）がないときは、今週2回以上間違えた問題の種類を多い順に2つ。教え方は問題の解説から。
        count = {}
        for e in errors:
            count[e.get("family")] = count.get(e.get("family"), 0) + 1
        for fam, n in sorted(count.items(), key=lambda kv: -kv[1])[:2]:
            if n >= 2 and fam:
                last = max((e for e in errors if e.get("family") == fam), key=lambda r: r.get("at") or "")
                picks.append({"family": fam, "title": last.get("label"),
                              "home": "問題の図を一緒に見ながら解説を読み、子どもに自分の言葉で説明させる："
                                      + plain(last.get("explanation"))})
    for t in picks:
        fam = t.get("family")
        rows = [e for e in errors if e.get("family") == fam and e.get("question_id")]
        if not rows:
            continue
        e = max(rows, key=lambda r: r.get("at") or "")
        items.append({
            "item_key": e["question_id"], "question_id": e["question_id"],
            "unit": "図形・" + str(e.get("label") or ""),
            "gap": t.get("title") or e.get("label"),
            "prompt": plain(e.get("prompt")),
            "wrong": plain(e.get("chosen_text")) or "（答えなし）",
            "right": plain(e.get("correct_text")),
            "how": t.get("home") or "",
            "at": jst_iso(e.get("at"), report.get("period_end")),
        })
    return doc("geometry", report_key, report.get("period_end"), items)
