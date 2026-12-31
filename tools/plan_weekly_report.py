"""「今日やること」週次レポート（A4・2ページ）。

使い方:
    python3 tools/plan_weekly_report.py report.json out.pdf
    （Slack投稿用の要約を out.pdf.slack.txt にも書き出す）

report.json は Supabase の
    select public.cm_plan_weekly_report_v1('<profile_id>')::text j;
の結果（jsonb）をそのまま保存したもの（関数の定義は tools/cm_plan_weekly_report_v1.sql）。
集計は日曜〜土曜（日本時間）。前週はその前の7日間。毎週土曜21:00に作る想定。

考え方：「今日やること」に載った単元を、予定した回数・達成した回数・正答率で一覧にし、
親がこの週の学習計画を見直す（回数・単元・級）ための材料にする。
「学習への向き合い方」は、自分のレポートがない教科（ちり・英語など）だけを載せる（tools/attitude.py）。
つまずきの中身は各教科のレポート（国語：木曜、そろばん：金曜）で見る。
"""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attitude  # noqa: E402

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)
if not FONT_PATH:
    sys.exit("日本語フォント（IPAゴシック）が見つかりません")
pdfmetrics.registerFont(TTFont("JP", FONT_PATH))

GREEN = colors.HexColor("#247968")
LIGHT = colors.HexColor("#eaf4f1")
ACCENT = colors.HexColor("#c2571a")
ACCENT_BG = colors.HexColor("#fdf1e9")
GRAY = colors.HexColor("#6b7a75")
LINE = colors.HexColor("#d5e0dc")
WIDTH = 170 * mm

LOW_RATE = 0.70   # 正答率がこれ未満なら「見てほしい単元」
MIN_ANSWERS = 6   # 解答がこれ未満の単元は正答率で判断しない
MAX_WATCH = 3     # 「見てほしい単元」は最大3つ

APPS = {"soroban": "そろばん", "kotoba": "国語", "geometry": "図形", "geography": "社会（ちり）",
        "english": "英語", "history": "社会（歴史）"}
APPS_SHORT = {**APPS, "geography": "ちり", "history": "歴史"}
BOX_H = 46 * mm  # 1ページ目の「読み取れること」「おうちでできること」の高さ（ページの下まで使う）
COMPACT = [("TOPPADDING", (0, 1), (-1, -1), 1.6), ("BOTTOMPADDING", (0, 1), (-1, -1), 1.6)]
TIGHT = [("TOPPADDING", (0, 1), (-1, -1), 0.6), ("BOTTOMPADDING", (0, 1), (-1, -1), 0.6)]
APP_ORDER = ["soroban", "kotoba", "geometry", "geography", "english", "history"]
WEEKDAYS = "月火水木金土日"
MEDALS = [("gold", "金"), ("silver", "銀"), ("bronze", "銅"), ("white", "白")]

# 正答率が低いときの、教科ごとのおうちでできること
LOW_TIPS = {
    "kotoba": "木曜の国語レポートで止まっている段階を確かめ、読み上げありで解き直す",
    "soroban": "金曜のそろばんレポートで多いミスを確かめ、1つ下の級で金メダルが取れるか見る",
    "geometry": "間違えた問題を、紙や積み木など実物で一緒に確かめる",
    "geography": "その県を地図で一緒に指さし、名前と場所を声に出して確かめる",
    "english": "音声をもう一度聞いて、親子で声に出して言ってみる",
}
SHORT_TIP = "予定の回数が多すぎた可能性があります。回数を減らすか、朝と夕方に分ける"


def pct(n, d):
    return f"{n / d * 100:.0f}%" if d else "－"


def rate(n, d):
    return n / d if d else None


def md(s):
    d = date.fromisoformat(s)
    return f"{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）"


def unit_name(u, with_app=True):
    """単元名：教科名・カテゴリ・級が重ならないように組み立てる。"""
    label, cat = u.get("label") or "", u.get("cat") or ""
    if u["app"] == "geometry":
        return f"図形 {label}" if with_app else label
    if u["app"] == "geography":
        label = label.replace("の都道府県を1つ発見", "の都道府県を発見")
    if u["app"] == "soroban" and cat and cat not in label and cat != "そろばん・計算":
        return f"{cat}・{label}"
    return label


def watch_list(units):
    """見てほしい単元：正答率が低い（解答6問以上）か、予定の回数を達成できなかった単元。"""
    out = []
    for u in units:
        r = rate(u["ok"], u["n"])
        low = u["n"] >= MIN_ANSWERS and r is not None and r < LOW_RATE
        short = u["done"] < u["planned"]
        if low or short:
            out.append((u, low, short, r if r is not None else 1))
    # 正答率が低い単元を先に、その中では誤答の多い順（伸びへの影響が大きい順）。同数なら必須単元を先に。
    out.sort(key=lambda x: (not x[1], -(x[0]["n"] - x[0]["ok"]) if x[1] else x[0]["done"] - x[0]["planned"],
                            not x[0].get("req"), x[3]))
    return out


def day_totals(daily, wk):
    """週全体の合計は日ごとの記録から出す（前週にしか載っていない単元も含めるため）。"""
    ds = [d for d in daily if d["wk"] == wk]
    return {"planned": sum(d["planned"] for d in ds), "done": sum(d["done"] for d in ds),
            "n": sum(d["n"] for d in ds), "ok": sum(d["ok"] for d in ds)}


def totals(units, prefix=""):
    keys = ["days", "planned", "done", "n", "ok"]
    return {k: sum(u[prefix + k] for u in units) for k in keys}


S = {
    "title": ParagraphStyle("title", fontName="JP", fontSize=19, leading=25, textColor=GREEN),
    "sub": ParagraphStyle("sub", fontName="JP", fontSize=9, leading=13, textColor=GRAY),
    "h1": ParagraphStyle("h1", fontName="JP", fontSize=13.5, leading=18, textColor=GREEN, spaceBefore=9, spaceAfter=5,
                         keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="JP", fontSize=10.5, leading=14, spaceAfter=2),
    "body": ParagraphStyle("body", fontName="JP", fontSize=10, leading=15),
    "big": ParagraphStyle("big", fontName="JP", fontSize=11.5, leading=15, textColor=ACCENT),
    "cell": ParagraphStyle("cell", fontName="JP", fontSize=8.6, leading=11.5),
    "cellr": ParagraphStyle("cellr", fontName="JP", fontSize=8.6, leading=11.5, alignment=2),
    "warn": ParagraphStyle("warn", fontName="JP", fontSize=8.6, leading=11.5, textColor=ACCENT),
    "tcell": ParagraphStyle("tcell", fontName="JP", fontSize=7.8, leading=9.6),
    "tcellr": ParagraphStyle("tcellr", fontName="JP", fontSize=7.8, leading=9.6, alignment=2),
    "twarn": ParagraphStyle("twarn", fontName="JP", fontSize=7.8, leading=9.6, textColor=ACCENT),
    "twarnr": ParagraphStyle("twarnr", fontName="JP", fontSize=7.8, leading=9.6, textColor=ACCENT, alignment=2),
    "h2g": ParagraphStyle("h2g", fontName="JP", fontSize=11, leading=15, textColor=GREEN, spaceBefore=8, spaceAfter=3,
                          keepWithNext=1),
    "body2": ParagraphStyle("body2", fontName="JP", fontSize=10.5, leading=17),
    "thead": ParagraphStyle("thead", fontName="JP", fontSize=7.6, leading=9.6),
    "dayh": ParagraphStyle("dayh", fontName="JP", fontSize=8.6, leading=11, alignment=1),
    "dayv": ParagraphStyle("dayv", fontName="JP", fontSize=13, leading=20, alignment=1),
    "dayw": ParagraphStyle("dayw", fontName="JP", fontSize=13, leading=20, alignment=1, textColor=ACCENT),
    "note": ParagraphStyle("note", fontName="JP", fontSize=8, leading=11.5, textColor=GRAY),
}


def boxed(flowables, bg=LIGHT, border=GREEN, pad=9, width=WIDTH, height=None):
    t = Table([[flowables]], colWidths=[width], rowHeights=[height] if height else None)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.9, border),
                           ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                           ("TOPPADDING", (0, 0), (-1, -1), pad - 1), ("BOTTOMPADDING", (0, 0), (-1, -1), pad - 1)]))
    return t


def tiles(items, width=WIDTH, gap=4 * mm, height=None, big=24):
    """数字を大きく見せるタイルを横に並べる。items: (見出し, 大きい数字, 補足, 強調するか)"""
    n = len(items)
    w = (width - gap * (n - 1)) / n
    cells = []
    for title, value, note, warn in items:
        col, bg = (ACCENT, ACCENT_BG) if warn else (GREEN, LIGHT)
        inner = [Paragraph(title, ParagraphStyle("tt", parent=S["cell"], textColor=col, fontSize=9, leading=12)),
                 Paragraph(value, ParagraphStyle("tb", parent=S["cell"], textColor=col, fontSize=big, leading=big * 1.25)),
                 Paragraph(note, ParagraphStyle("tn", parent=S["cell"], fontSize=8.4, leading=11.5))]
        cells.append(boxed(inner, bg=bg, border=col, pad=6, width=w, height=height))
    row = []
    for i, c in enumerate(cells):
        row.append(c)
        if i < n - 1:
            row.append("")
    t = Table([row], colWidths=sum([[w, gap] for _ in range(n)], [])[:-1])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


def side_by_side(left, right, lw, gap=4 * mm, width=WIDTH):
    t = Table([[left, "", right]], colWidths=[lw, gap, width - lw - gap])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


def table(rows, widths, number_cols=(), extra=()):
    data = [[Paragraph(c, S["cell"]) if isinstance(c, str) else c for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("FONTNAME", (0, 0), (-1, -1), "JP"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
             ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN)]
    for c in number_cols:
        style.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(style + list(extra)))
    return t


def medal_text(m):
    m = m or {}
    return "　".join(f"{j}{m[k]}" for k, j in MEDALS if m.get(k)) or "－"


def bsum(beh, kind, wk, field="c"):
    return sum(x.get(field) or 0 for x in beh if x["kind"] == kind and x["wk"] == wk)


def bname(x):
    return f"{APPS_SHORT.get(x['app'], x['app'])} {unit_name(x, with_app=False)}"


def has_attitudes(report):
    return any(a and attitude.read(a)[0] for a in report.get("attitudes") or [])


def behavior_block(report, middle=(), tight=0):
    """取り組み方から見える気持ちの動き（推定）。「今日やること」を最後までやらなかった回は全件のせる。"""
    beh = report.get("behavior")
    if beh is None:
        return []
    this = [x for x in beh if x["wk"] == "this"]
    ex = sorted([x for x in this if x["kind"] == "extra"], key=lambda x: -x["c"])
    qw = sorted([x for x in this if x["kind"] == "quit_wrong"], key=lambda x: -x["c"])
    nd = sorted([x for x in this if x["kind"] == "not_done"], key=lambda x: (-x["c"], x.get("dates") or ""))
    e_n, e_rev, e_p = bsum(beh, "extra", "this"), bsum(beh, "extra", "this", "sub"), bsum(beh, "extra", "prev")
    q_n, q_re, q_p = bsum(beh, "quit_wrong", "this"), bsum(beh, "quit_wrong", "this", "sub"), bsum(beh, "quit_wrong", "prev")
    n_n, n_un, n_p = bsum(beh, "not_done", "this"), bsum(beh, "not_done", "this", "sub"), bsum(beh, "not_done", "prev")

    def top(xs, k=2):
        return "、".join(f"{bname(x)}（{x['c']}）" for x in xs[:k]) or "－"

    out = [Paragraph("取り組み方から見える気持ちの動き（推定）", S["h1"]),
           tiles([("「今日やること」以外でやった", f"{e_n}回",
                   f"前週 {e_p}回" + (f"・うち復習 {e_rev}回" if e_rev else "") + f"<br/>多い：{top(ex)}", False),
                  ("間違えた直後にやめた", f"{q_n}回",
                   f"前週 {q_p}回" + (f"・うちすぐやり直し {q_re}回" if q_re else "") + f"<br/>多い：{top(qw)}", q_n >= 5),
                  ("「今日やること」を最後までやらなかった", f"{n_n}回",
                   f"前週 {n_p}回・うち開かなかった {n_un}回<br/>主なものは下、全件は2ページ目", n_n > 0)],
                 height=(35 if has_attitudes(report) else 44) * mm)]

    out += list(middle)
    # 最後までやらなかった回：主なもの3つ（全件は2ページ目の一覧にある）
    if tight >= 2:
        pass
    elif nd:
        rows2 = [["単元", "回数", "日付"]]
        for x in nd[:3]:
            ds = [d.replace("*", "（途中）") for d in (x.get("dates") or "").split(",") if d]
            rows2.append([Paragraph(bname(x), S["cell"]), Paragraph(f"{x['c']}回", S["cellr"]),
                          Paragraph("・".join(ds), S["cell"])])
        rest = len(nd) - 3
        out += [Paragraph("最後までやらなかった「今日やること」（主なもの）", S["h2g"]),
                table(rows2, [90 * mm, 15 * mm, 65 * mm], extra=COMPACT),
                Paragraph("「途中」＝開いたが最後までやらなかった日。"
                          + (f"ほか{rest}単元は、" if rest > 0 else "")
                          + "全件は2ページ目の一覧（オレンジの「予定→達成」）にあります。", S["note"])]
    else:
        out.append(Paragraph("最後までやらなかった「今日やること」：なし", S["h2g"]))

    # 読み取れること（記録からの推定。短く1行ずつ）
    reads = []
    has_factors = has_attitudes(report)
    if q_n >= 5 and q_n >= q_p:
        reads.append(f"間違えると、すぐやめてやり直すことが{'増えた' if q_p and q_n > q_p else '多い'}"
                     f"（{q_n}回、前週{q_p}回）。間違いを残したくない気持ちかもしれません。")
    if n_un >= 3:
        days = {}
        for x in nd:
            for d in (x.get("dates") or "").split(","):
                if d and not d.endswith("*"):
                    days[d] = days.get(d, 0) + 1
        busiest = max(days.items(), key=lambda kv: kv[1]) if days else None
        if busiest and busiest[1] >= 3:
            reads.append(f"やらなかった単元は{busiest[0]}に集中（{busiest[1]}単元）。その日だけ量が少なかったようです。")
        for x in [x for x in nd if x["c"] >= 3][:1]:
            reads.append(f"{bname(x)}は{x['c']}回やらずに終わった。苦手かどうか本人に聞いてみましょう。")
    if e_n:
        reads.append(f"「今日やること」以外でも{e_n}回、最後までやりました。")
    tips = []
    if q_n >= 5:
        tips += ["間違えても「最後まで行ってみよう」と声をかける", "メダルの色より「最後までやったこと」をほめる"]
    if n_n:
        tips.append("やらなかった単元は、翌日いちばん最初に1回やる")
    lw = 104 * mm
    lf = [Paragraph("読み取れること", S["h2g"])] + [Paragraph("・" + r, S["body2"]) for r in reads]
    rf = [Paragraph("おうちでできること", S["h2g"])] + [Paragraph("・" + t, S["body2"]) for t in tips or ["－"]]
    rw = WIDTH - lw - 4 * mm
    # 2つの枠の高さをそろえる（中身が多い週は中身に合わせて伸ばす）
    nat = max(boxed(lf, pad=8, width=lw).wrap(lw, 1000)[1], boxed(rf, pad=8, width=rw).wrap(rw, 1000)[1])
    h = nat if has_factors else max(nat, BOX_H)
    left = boxed(lf, pad=8, width=lw, height=h)
    right = boxed(rf, pad=8, width=rw, height=h)
    out += [Spacer(1, 3 * mm), side_by_side(left, right, lw)]
    return out


def slack_text(report):
    units = report.get("units") or []
    daily = report.get("daily") or []
    t, p = day_totals(daily, "this"), day_totals(daily, "prev")
    w = watch_list(units)
    beh = report.get("behavior") or []
    lines = [f"「今日やること」週次レポート（{md(report['period_start'])}〜{md(report['period_end'])}）",
             f"達成 {t['done']}/{t['planned']}回（{pct(t['done'], t['planned'])}、前週 {pct(p['done'], p['planned'])}）"
             f"・正答率 {pct(t['ok'], t['n'])}（前週 {pct(p['ok'], p['n'])}）",
             "見てほしい単元：" + ("／".join(unit_name(u) for u, *_ in w[:MAX_WATCH]) if w else "なし"),
             "詳しくは添付のPDFをご覧ください（Dropboxにも保存済み）"]
    if beh:
        lines.insert(2, f"間違えた直後にやめた {bsum(beh, 'quit_wrong', 'this')}回（前週 {bsum(beh, 'quit_wrong', 'prev')}回）"
                        f"・最後までやらなかった {bsum(beh, 'not_done', 'this')}回（前週 {bsum(beh, 'not_done', 'prev')}回）")
    return "\n".join(lines)


def build(report, out):
    """2ページに収まるまで、余白→重複する表の順に詰める（文字の大きさは変えない）。"""
    for tight in range(4):
        pages = build_once(report, out, tight)
        if pages <= 2:
            break
    return pages


def build_once(report, out, tight=0):
    units = sorted(report.get("units") or [], key=lambda u: (APP_ORDER.index(u["app"]) if u["app"] in APP_ORDER else 99,
                                                             -u["planned"]))
    daily = report.get("daily") or []
    t, p = day_totals(daily, "this"), day_totals(daily, "prev")
    this_days = [d for d in daily if d["wk"] == "this"]
    prev_days = [d for d in daily if d["wk"] == "prev"]
    w = watch_list(units)
    through = report.get("data_through")
    partial = through and through < report["period_end"]

    sub = (f"今週：{md(report['period_start'])}〜{md(report['period_end'])}　／　前週：{md(report['prev_start'])}〜"
           f"{md(report['prev_end'])}　／　作成：{datetime.now(timezone(timedelta(hours=9))):%Y/%m/%d %H:%M}")
    story = [Paragraph("「今日やること」週次レポート", S["title"]), Paragraph(sub, S["sub"])]
    if partial:
        story.append(Paragraph(f"※{md(through)}までの記録で作成しています（{md(through)}の翌日以降は「今日やること」の記録がありません）。",
                               S["warn"]))
    story.append(Spacer(1, 3 * mm))

    # 1. 今週のポイント（数字はタイルで大きく）
    all_this = sum(1 for d in this_days if d["items_done"] == d["items"])
    all_prev = sum(1 for d in prev_days if d["items_done"] == d["items"])
    story += [Paragraph("今週のポイント", S["h1"]),
              tiles([("達成率", pct(t["done"], t["planned"]),
                      f"予定 {t['planned']}回のうち {t['done']}回<br/>前週 {pct(p['done'], p['planned'])}", False),
                     ("正答率", pct(t["ok"], t["n"]), f"{t['n']}問<br/>前週 {pct(p['ok'], p['n'])}", False),
                     ("全部達成した日", f"{all_this}日",
                      f"「今日やること」があった{len(this_days)}日のうち<br/>前週 {all_prev}日／{len(prev_days)}日", False)],
                    height=(25 if has_attitudes(report) else 31) * mm),
              Spacer(1, 2 * mm),
              Paragraph("見てほしい単元（2ページ目）：" + ("、".join(f"<b>{unit_name(u)}</b>" for u, *_ in w[:MAX_WATCH])
                                                      if w else "なし"), S["body2"])]
    # 6. 日ごとの達成
    by_day = {d["d"]: d for d in this_days}
    start = date.fromisoformat(report["period_start"])
    days = [(start + timedelta(days=i)).isoformat() for i in range(7)]
    head = [Paragraph(f"{int(d[5:7])}/{int(d[8:])}（{WEEKDAYS[date.fromisoformat(d).weekday()]}）", S["dayh"]) for d in days]
    r2 = []
    extra = []
    for c, d in enumerate(days, 1):
        x = by_day.get(d)
        if not x:
            r2.append(Paragraph("未集計" if partial and d > through else "－", S["dayv"]))
            continue
        r2.append(Paragraph(f"{x['done']}/{x['planned']}", S["dayw"] if x["done"] < x["planned"] else S["dayv"]))
    daily_block = [KeepTogether([Paragraph("日ごとの達成（回数：達成／予定）", S["h2g"]),
                            table([head, r2], [WIDTH / 7] * 7, extra=extra)])]


    if has_attitudes(report):  # 内容を続けて流す（区切って余白を残さない）
        story += daily_block + behavior_block(report, tight=tight)
        story += attitude.multi_block(report["attitudes"], APPS_SHORT, WIDTH, S["h1"])
    else:
        story += behavior_block(report, middle=daily_block)
        story.append(PageBreak())

    # 3. 見てほしい単元（オレンジ・いちばん目立たせる）
    story.append(Paragraph("見てほしい単元", S["h1"]))
    if w:
        inner = []
        for i, (u, low, short, r) in enumerate(w[:(MAX_WATCH if tight < 3 else 2)]):
            if i:
                inner.append(Spacer(1, 1.2 * mm))
            head = f"{APPS.get(u['app'], u['app'])}｜{unit_name(u, with_app=False)}"
            facts = []
            if low:
                prev_r = f"（前週 {pct(u['p_ok'], u['p_n'])}）" if u["p_n"] else "（前週は載っていません）"
                facts.append(f"正答率 <b>{pct(u['ok'], u['n'])}</b>（{u['ok']}/{u['n']}問）{prev_r}")
            if short:
                facts.append(f"予定 {u['planned']}回のうち <b>{u['done']}回</b> 達成")
            note = "（今の力より少し難しい可能性）" if low else ""
            inner += [Paragraph(f"<b>{head}</b>", S["big"]), Paragraph("・".join(facts) + note, S["cell"])]
            tips = []
            if low:
                tips.append(LOW_TIPS.get(u["app"], ""))
            if short:
                tips.append(SHORT_TIP)
            inner += [Paragraph("おうちでできること：" + "／".join(tips), S["cell"])]
        if len(w) > MAX_WATCH:
            inner += [Spacer(1, 1.5 * mm), Paragraph(f"ほか {len(w) - MAX_WATCH}単元は下の一覧（オレンジ）をご覧ください。",
                                                     S["note"])]
        story.append(boxed(inner, bg=ACCENT_BG, border=ACCENT, pad=8))
    else:
        story.append(boxed(Paragraph("今週は、予定どおり達成でき、正答率が70%未満の単元もありませんでした。", S["body"])))


    # 5. 単元ごとの一覧
    low_ids = {u["menu"] for u, low, *_ in w if low}
    rows = [[Paragraph(h, S["thead"]) for h in ["教科", "単元", "日数", "予定→達成", "正答率（前週）", "メダル"]]]
    extra = []
    for i, u in enumerate(units, 1):
        mark = u["menu"] in low_ids
        st = S["twarn"] if mark else S["tcell"]
        prev_r = pct(u["p_ok"], u["p_n"]) if u["p_n"] else "－"
        rows.append([Paragraph(APPS_SHORT.get(u["app"], u["app"]), st),
                     Paragraph(unit_name(u, with_app=False) + ("（必須）" if u.get("req") else ""), st),
                     Paragraph(f"{u['days']}日", S["tcellr"]),
                     Paragraph(f"{u['planned']}→{u['done']}", S["twarnr"] if u["done"] < u["planned"] else S["tcellr"]),
                     Paragraph(f"{pct(u['ok'], u['n'])}（{prev_r}）", S["tcellr"]),
                     Paragraph(medal_text(u.get("medals")), st)])
        if mark:
            extra.append(("BACKGROUND", (0, i), (-1, i), ACCENT_BG))
    story += [Paragraph("単元ごとの予定・達成・正答率", S["h1"]),
              table(rows, [16 * mm, 68 * mm, 11 * mm, 18 * mm, 27 * mm, 30 * mm], extra=extra + (COMPACT if tight < 1 else TIGHT)),
              Paragraph(f"オレンジの行は正答率{LOW_RATE * 100:.0f}%未満（解答{MIN_ANSWERS}問以上）の単元、"
                        "オレンジの「予定→達成」は予定の回数を達成できなかった単元です。", S["note"])]

    def footer(canvas, doc):
        canvas.setFont("JP", 8)
        canvas.setFillColor(GRAY)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"ちょこまな 今日やること　{doc.page}")

    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=(15 if tight < 1 else 11) * mm,
                            bottomMargin=(15 if tight < 1 else 13) * mm,
                            title=f"「今日やること」週次レポート（{md(report['period_start'])}〜{md(report['period_end'])}）")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):  # execute_sql の結果をそのまま保存した場合
        data = data[0]
        data = next(iter(data.values())) if isinstance(data, dict) and len(data) == 1 else data
    if isinstance(data, str):
        data = json.loads(data)
    build(data, sys.argv[2])
    with open(sys.argv[2] + ".slack.txt", "w", encoding="utf-8") as fh:
        fh.write(slack_text(data))
    print(sys.argv[2])
