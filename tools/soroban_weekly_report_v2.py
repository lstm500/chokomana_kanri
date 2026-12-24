"""【旧形式】そろばん ミスの傾向 週次PDFレポート（cm_soroban_weekly_report_v2 の結果用）。

定期実行の指示が v3（cm_soroban_weekly_report_v3）に切りかわるまでの間だけ使う。
soroban_weekly_report.py が、report.json に rows が無いときにこのファイルを呼び出す。

使い方:
    python3 tools/soroban_weekly_report.py report.json out.pdf

report.json は Supabase の
    select public.cm_soroban_weekly_report_v2('<profile_id>');
の結果（jsonb）をそのまま保存したもの。
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    CondPageBreak, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)
if not FONT_PATH:
    sys.exit("日本語フォント（IPAゴシック）が見つかりません")
pdfmetrics.registerFont(TTFont("JP", FONT_PATH))
font_manager.fontManager.addfont(FONT_PATH)
plt.rcParams["font.family"] = font_manager.FontProperties(fname=FONT_PATH).get_name()

GREEN = colors.HexColor("#247968")
LIGHT = colors.HexColor("#eaf4f1")
ACCENT = colors.HexColor("#c2571a")
ACCENT_BG = colors.HexColor("#fdf1e9")
GRAY = colors.HexColor("#6b7a75")
LINE = colors.HexColor("#d5e0dc")
WIDTH = 170 * mm

# ミスを「どの力のつまずきか」でまとめた分類（DB側の group と対応）
GROUPS = {
    "input": {
        "name": "数の入れ方（数の飛ばし・入れ忘れ・2回入れ）",
        "short": "数の入れ方",
        "what": "計算そのものより、「いまどの数を入れているか」を保つところでつまずいています。"
                "問題の数を読み取ってそろばんに置く途中で、数や位が抜けたり重なったりしています。",
        "tips": ["1つ入れたら、指やえんぴつで次の数をおさえてから入れる",
                 "数を声に出して読んでから入れる（例：「はちじゅうよん」）"],
    },
    "carry": {
        "name": "くり上がり・くり下がり",
        "short": "くり上がり・下がり",
        "what": "答えがちょうど10（100）ずれています。となりの位に1を入れる・取るのを忘れている（または入れすぎている）可能性があります。",
        "tips": ["＋9・＋8・＋7など、くり上がる足し算だけを短く練習する",
                 "くり上がったら「ひとつ上がる」と小さく声に出す"],
    },
    "bead": {
        "name": "珠の動かし方（5の珠・1の珠）",
        "short": "珠の動かし方",
        "what": "答えが1や5ずれています。5の珠の入れ方・はらい方や、1の珠の数を取り違えている可能性があります。",
        "tips": ["1けたで5のあわせ・わけ（＋4＝＋5−1 など）を練習する",
                 "入れたあとに珠の形を目で確かめてから次へ進む"],
    },
    "focus": {
        "name": "答えの書き方・集中",
        "short": "答えの書き方・集中",
        "what": "計算以外のところ（答えの書き間違い、途中の答えを書いた、極端な答え）でミスしています。",
        "tips": ["答えを入れる前に、声に出して読んで確かめる",
                 "疲れていないか見て、1回の問題数を減らす"],
    },
    "unknown": {
        "name": "特定しにくいずれ（位の数字が違う など）",
        "short": "特定しにくい",
        "what": "答えのずれ方だけでは原因を絞りきれないミスです。",
        "tips": [],
    },
}

PLACE = ["一の位", "十の位", "百の位", "千の位", "万の位"]
NAMES = {
    "term_skipped": "数を1つまるごと飛ばした",
    "term_doubled": "同じ数を2回入れた",
    "sign_reversed": "足すと引くを逆にした",
    "one_bead": "1の珠を1つ多く・少なく入れた",
    "digits_swapped": "答えの数字の順番が入れかわった",
    "digit_extra": "答えを書くとき数字が1つ多く入った",
    "partial_sum": "途中までの答えを書いた",
    "answer_is_term": "問題の数をそのまま答えた",
    "input_noise": "答えの入力ミス（数字が多すぎる）",
    "far_off": "答えが大きく外れた",
    "other": "分類できない",
}


def place(p):
    p = int(p)
    return PLACE[p] if 0 <= p < len(PLACE) else f"{10 ** p:,}の位"


def label(key):
    t, _, p = key.partition(":")
    if t == "place_missed":
        return f"{place(p)}を入れ忘れた"
    if t == "place_doubled":
        return f"{place(p)}を2回入れた"
    if t == "place_only":
        return f"{place(p)}の数字だけ違う"
    if t == "digit_dropped":
        return "答えを書くとき数字が1つ抜けた"
    if t == "carry":
        return f"くり上がり・くり下がり（{10 ** int(p):,}ずれ）"
    if t == "five_bead":
        return f"5の珠のミス（{5 * 10 ** int(p):,}ずれ）"
    return NAMES.get(t, t)


def reason(r):
    t = r.get("type")
    if t == "combo":
        parts = [reason(x).removesuffix("可能性").removesuffix("の") for x in r.get("parts", [])]
        return "2つ重なった可能性：" + "＋".join(parts)
    if t == "place_missed":
        return f"{r['term']}の{int(r['value']):,}（{place(r['place'])}）が抜けた可能性"
    if t == "place_doubled":
        return f"{r['term']}の{int(r['value']):,}（{place(r['place'])}）を2回入れた可能性"
    if t == "term_skipped":
        return f"{r['index']}つ目の{r['term']}を飛ばした可能性"
    if t == "term_doubled":
        return f"{r['index']}つ目の{r['term']}を2回入れた可能性"
    if t == "sign_reversed":
        return f"{r['term']}を足すと引くを逆にした可能性"
    if t == "carry":
        return f"{place(r['place'])}へのくり上がり・くり下がりの可能性"
    if t == "five_bead":
        return f"{place(r['place'])}の5の珠の可能性"
    if t == "one_bead":
        return "一の位の1の珠の数ちがいの可能性"
    if t == "digits_swapped":
        return "答えの数字の順番が入れかわった可能性"
    if t == "place_only":
        return f"{place(r['place'])}の数字だけが違う"
    if t == "digit_dropped":
        return f"答えの{place(r['place'])}の数字が抜けた可能性"
    if t == "digit_extra":
        return "答えに余分な数字が1つ入った可能性"
    if t == "partial_sum":
        return f"{r['index']}つ目までの途中の答えを書いた可能性"
    if t == "answer_is_term":
        return f"{r['index']}つ目の数（{r['term']}）をそのまま答えた可能性"
    if t == "input_noise":
        return "数字を入れすぎた可能性"
    if t == "far_off":
        return "答えが大きく外れている"
    return "分類できない"


def formula(e):
    out = []
    for i, t in enumerate(e["terms"]):
        if i:
            out.append("－" if e["ops"][i - 1] in ("－", "-", "−") else "＋")
        out.append(str(int(t)))
    return "".join(out) + "＝" + str(int(e["answer"]))


def pct(n, d):
    return f"{n / d * 100:.1f}%" if d else "－"


def share(n, d):
    return round(n / d * 100) if d else 0


def md(s):
    m, d = s[5:].split("-")
    return f"{int(m)}/{int(d)}"



SC = 1.0  # 文字と余白の倍率。ページの埋まり具合を見て build() が決める。
S = {}


def set_scale(sc):
    """文字と余白の倍率を決めて、段落の書式を作り直す。"""
    global SC
    SC = sc

    def ps(name, size, lead, **kw):
        for k in ("spaceBefore", "spaceAfter"):
            if k in kw:
                kw[k] *= sc
        return ParagraphStyle(name, fontName="JP", fontSize=size * sc, leading=lead * sc, **kw)

    S.update({
        "title": ps("title", 19, 25, textColor=GREEN),
        "sub": ps("sub", 9, 13, textColor=GRAY),
        "h1": ps("h1", 13, 18, textColor=GREEN, spaceBefore=7, spaceAfter=4, keepWithNext=1),
        "h2": ps("h2", 10.5, 14, spaceAfter=2),
        "body": ps("body", 10, 15),
        "big": ps("big", 14.5, 20, textColor=ACCENT),
        "cell": ps("cell", 8.8, 12),
        "note": ps("note", 8, 11.5, textColor=GRAY),
    })


set_scale(1.0)


def GAP(h_mm):
    return Spacer(1, h_mm * mm * SC)


def boxed(flowables, bg=LIGHT, border=GREEN, pad=9):
    t = Table([[flowables]], colWidths=[WIDTH])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.9, border),
                           ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                           ("TOPPADDING", (0, 0), (-1, -1), (pad - 1) * SC), ("BOTTOMPADDING", (0, 0), (-1, -1), (pad - 1) * SC)]))
    return t


def table(rows, widths, number_cols=()):
    data = [[Paragraph(c, S["cell"]) if isinstance(c, str) else c for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("FONTNAME", (0, 0), (-1, -1), "JP"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3 * SC),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * SC), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
             ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN)]
    for c in number_cols:
        style.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def hbar(items, path, width_in, highlight=None):
    """items: [(ラベル, 今週, 前週)]。上から順に描く。"""
    items = items[::-1]
    h = 0.36 * len(items) + 0.75
    fig, ax = plt.subplots(figsize=(width_in, h), dpi=200)
    y = range(len(items))
    ax.barh([i + 0.2 for i in y], [p for _, _, p in items], height=0.38, color="#d3ddd9", label="前週")
    cols = ["#c2571a" if highlight and lab == highlight else "#247968" for lab, _, _ in items]
    ax.barh([i - 0.2 for i in y], [t for _, t, _ in items], height=0.38, color=cols, label="今週")
    for i, (_, t, _) in enumerate(items):
        ax.text(t + 0.3, i - 0.2, str(t), va="center", fontsize=7.5, color="#333333")
    ax.set_yticks(list(y))
    ax.set_yticklabels([lab for lab, _, _ in items], fontsize=8)
    ax.tick_params(axis="x", labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    k = min(1.0, SC)
    return Image(path, width=width_in * 25.4 * mm * k, height=h * 25.4 * mm * k)


def build_once(report, out):
    rt, rp = report["responses_this"], report["responses_prev"]
    et, ep = report["errors_this"], report["errors_prev"]
    start, end = md(report["period_start"]), md(report["period_end"])
    types = report["types"]
    groups = {g["group"]: g for g in report.get("groups", [])}
    temp = []
    story = [
        Paragraph("そろばん ミスの傾向レポート", S["title"]),
        Paragraph(f"対象：{start}〜{end}（直近7日間）　前週と比較　／　作成："
                  f"{datetime.now(timezone(timedelta(hours=9))):%Y/%m/%d %H:%M}", S["sub"]),
        GAP(5),
    ]

    # 今週のポイント
    by_err = sorted(report["units"], key=lambda u: -u["errors_this"])
    points = []
    if rt and rp:
        diff = et / rt * 100 - ep / rp * 100
        points.append(f"誤答率は {pct(ep, rp)} → <b>{pct(et, rt)}</b>（{abs(diff):.1f}ポイント"
                      f"{'下がりました' if diff < 0 else '上がりました'}）")
    if types and types[0]["this"]:
        points.append(f"一番多いミス：<b>{label(types[0]['key'])}</b>（{types[0]['this']}件）")
    if by_err and by_err[0]["errors_this"]:
        points.append(f"誤答が一番多い単元：<b>{by_err[0]['unit']}</b>（{by_err[0]['errors_this']}問）")
    story += [KeepTogether([Paragraph("今週のポイント", S["h1"]),
              boxed(Paragraph("<br/>".join("・" + p for p in points) or "今週は集計対象の誤答はありませんでした",
                              S["body"]))])]

    story += [KeepTogether([Paragraph("今週と前週", S["h1"]),
              table([["項目", "今週", "前週"], ["解答数（足し算・引き算）", f"{rt}問", f"{rp}問"],
                     ["誤答数", f"{et}問", f"{ep}問"], ["誤答率", pct(et, rt), pct(ep, rp)]],
                    [70 * mm, 50 * mm, 50 * mm], number_cols=(1, 2))])]

    # いまのボトルネック
    known = [k for k in ("input", "carry", "bead", "focus") if groups.get(k, {}).get("this")]
    top = None
    story.append(Paragraph("いまのボトルネック", S["h1"]))
    if known:
        top = max(known, key=lambda k: (groups[k]["this"], -groups[k]["prev"]))
        g, info = groups[top], GROUPS[top]
        inner = [Paragraph(f"<b>{info['name']}</b>", S["big"]),
                 Paragraph(f"今週の誤答の <b>{share(g['this'], et)}%</b>（{g['this']}問）に当てはまります"
                           f"（前週 {share(g['prev'], ep)}%）。", S["body"]),
                 GAP(2), Paragraph(info["what"], S["body"])]
        if info["tips"]:
            inner += [GAP(2), Paragraph("<b>おうちでできること</b>", S["body"])]
            inner += [Paragraph("・" + t, S["body"]) for t in info["tips"]]
        story += [boxed(inner, bg=ACCENT_BG, border=ACCENT, pad=11), GAP(3)]
        order = ["input", "carry", "bead", "focus", "unknown"]
        items = [(GROUPS[k]["short"], groups.get(k, {}).get("this", 0), groups.get(k, {}).get("prev", 0))
                 for k in order if groups.get(k, {}).get("this") or groups.get(k, {}).get("prev")]
        p = out + ".groups.png"
        temp.append(p)
        story.append(KeepTogether([Paragraph("つまずきの分類別の誤答数（1問が2つに当てはまることがあります）", S["note"]),
                                   hbar(items, p, 6.6, highlight=GROUPS[top]["short"])]))
    else:
        story.append(Paragraph("今週は集計対象の誤答がないか、原因を特定できる誤答がありませんでした。", S["body"]))

    # ここからはページで区切らず続けて流す（ページの埋まりは文字と余白の倍率で調整する）
    story.append(GAP(4))
    top_types = [t for t in types if t["this"] or t["prev"]][:8]
    if top_types:
        p = out + ".types.png"
        temp.append(p)
        story.append(KeepTogether([Paragraph("ミスの種類（全体）", S["h1"]),
                                   hbar([(label(t["key"]), t["this"], t["prev"]) for t in top_types], p, 6.6)]))

    unit_head = [Paragraph("練習量の多い単元（上位2つ）", S["h1"])]
    for u in report["units"][:2]:
        ug = {g["group"]: g for g in u.get("groups", [])}
        uk = [k for k in ("input", "carry", "bead", "focus") if ug.get(k, {}).get("this")]
        head = (f"<b>{u['unit']}</b>　解答 {u['responses_this']}問・誤答率 "
                f"<b>{pct(u['errors_this'], u['responses_this'])}</b>"
                f"（前週 {pct(u['errors_prev'], u['responses_prev'])}）")
        flow = [Paragraph(head, S["h2"])]
        if uk:
            k = max(uk, key=lambda k: ug[k]["this"])
            flow.append(Paragraph(f"この単元のボトルネック：<b>{GROUPS[k]['short']}</b>"
                                  f"（誤答の{share(ug[k]['this'], u['errors_this'])}%）", S["body"]))
        rows = [["ミスの種類（多い順）", "今週", "前週"]] + [
            [label(t["key"]), str(t["this"]), str(t["prev"])] for t in u["types"] if t["this"]][:3]
        if len(rows) > 1:
            flow += [GAP(1.5), table(rows, [120 * mm, 25 * mm, 25 * mm], number_cols=(1, 2))]
        else:
            flow.append(Paragraph("今週の誤答はありません。", S["body"]))
        story += [KeepTogether(unit_head + flow), GAP(3)]
        unit_head = []

    exs = report.get("examples", {}).get(top, [])[:3] if top else []
    if exs:
        rows = [["日時", "式", "答え（ずれ）", "推定"]]
        for e in exs:
            d = int(e["given"]) - int(e["answer"])
            rows.append([e["at"], formula(e), f"{int(e['given'])}（{'+' if d > 0 else ''}{d}）",
                         " ／ ".join(reason(r) for r in e["reasons"])])
        story.append(KeepTogether([Paragraph(f"「{GROUPS[top]['short']}」の誤答例", S["h1"]),
                                   table(rows, [25 * mm, 40 * mm, 27 * mm, 78 * mm])]))

    story += [GAP(3), Paragraph(
        "※答えのずれ方からの推定です（珠の動きは記録していません）。1問が複数の種類に当てはまるときはそれぞれ数えます。"
        "解答数・誤答率は、ミスを分類できる足し算・引き算の問題だけで数えています。"
        f"判定ルール：{report.get('rule_version', '')}", S["note"])]

    def footer(canvas, doc):
        canvas.setFont("JP", 8)
        canvas.setFillColor(GRAY)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"ちょこまな そろばん　{doc.page}")

    doc = FillDoc(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=15 * mm,
                  bottomMargin=15 * mm, title=f"そろばん ミスの傾向レポート（{start}〜{end}）")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    for p in temp:
        if os.path.exists(p):
            os.remove(p)
    return doc.fills()


class FillDoc(SimpleDocTemplate):
    """各ページがどこまで埋まったか（0〜1）を記録する。"""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._low = {}

    def afterFlowable(self, flowable):
        f = getattr(self, "frame", None)
        if f is None:
            return
        self._low[self.page] = min(self._low.get(self.page, f._y1 + f._height), f._y)

    def fills(self):
        top = self.bottomMargin + self.height
        return [max(0.0, min(1.0, (top - self._low[p]) / self.height)) for p in sorted(self._low)]


def build(report, out):
    """ページで区切らずに流し、文字と余白の倍率を変えて何回か作る。
    2ページ以内に収まり、1ページ目が75%以上・最後のページが30%以上埋まるもののうち、文字がいちばん大きいものを選ぶ。
    満たすものがなければ、2ページ以内で空きが最も少ないもの（それもなければ最も小さい倍率）。"""
    best = None
    for sc in (1.3, 1.25, 1.2, 1.15, 1.1, 1.05, 1.0, 0.95, 0.9):
        set_scale(sc)
        fills = build_once(report, out)
        bad = sum(1 for f in fills[:-1] if f < 0.75) + (1 if fills[-1] < 0.30 else 0)
        if len(fills) <= 2 and bad == 0:
            return sc, fills
        key = (len(fills) > 2, bad, -sc)
        if best is None or key < best[0]:
            best = (key, sc)
    set_scale(best[1])
    return best[1], build_once(report, out)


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
    sc, fills = build(data, sys.argv[2])
    print(sys.argv[2], "文字の倍率", sc, "ページの埋まり", [round(f, 2) for f in fills])
    # 親と学習しようリスト用（みまもりに取り込む）
    import parent_study
    parent_study.write(sys.argv[2] + ".parent_study.json", parent_study.from_soroban_v2(
        data, os.path.basename(sys.argv[2]).removesuffix(".pdf"), GROUPS, formula))
