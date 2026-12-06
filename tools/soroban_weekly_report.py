"""そろばん ミスの傾向 週次PDFレポート。

使い方:
    python3 tools/soroban_weekly_report.py report.json out.pdf

report.json は Supabase の
    select public.cm_soroban_weekly_report_v1('<profile_id>');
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
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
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
GRAY = colors.HexColor("#6b7a75")
LINE = colors.HexColor("#d5e0dc")

PLACE = ["一の位", "十の位", "百の位", "千の位", "万の位"]
NAMES = {
    "term_skipped": "数を1つまるごと飛ばした",
    "term_doubled": "同じ数を2回入れた",
    "sign_reversed": "足すと引くを逆にした",
    "one_bead": "1の珠を1つ多く・少なく入れた（答えが1ずれた）",
    "digits_swapped": "答えの数字の順番が入れかわった",
    "digit_extra": "答えを書くとき数字が1つ多く入った",
    "partial_sum": "途中までの答えを書いた",
    "answer_is_term": "問題の数をそのまま答えた",
    "input_noise": "答えの入力ミス（数字が多すぎる）",
    "far_off": "答えが大きく外れた（途中でやめた・入力ミスなど）",
    "other": "ミスが重なったなど（分類できない）",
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
        return f"くり上がり・くり下がりのミス（答えが{10 ** int(p):,}ずれた）"
    if t == "five_bead":
        return f"5の珠のミス（答えが{5 * 10 ** int(p):,}ずれた）"
    return NAMES.get(t, t)


def reason(r):
    t = r.get("type")
    if t == "combo":
        parts = [reason(x).removesuffix("可能性").removesuffix("の") for x in r.get("parts", [])]
        return "2つのミスが重なった可能性：" + "＋".join(parts)
    if t == "place_missed":
        return f"{r['term']}の{int(r['value']):,}（{place(r['place'])}）が抜けた可能性"
    if t == "place_doubled":
        return f"{r['term']}の{int(r['value']):,}（{place(r['place'])}）を2回入れた可能性"
    if t == "term_skipped":
        return f"{r['index']}つ目の{r['term']}をまるごと飛ばした可能性"
    if t == "term_doubled":
        return f"{r['index']}つ目の{r['term']}を2回入れた可能性"
    if t == "sign_reversed":
        return f"{r['term']}を足すと引くを逆にした可能性"
    if t == "carry":
        return f"{place(r['place'])}へのくり上がり・くり下がりを忘れた（または入れすぎた）可能性"
    if t == "five_bead":
        return f"{place(r['place'])}の5の珠を入れ忘れた（または入れすぎた）可能性"
    if t == "one_bead":
        return "一の位の1の珠を1つ多く・少なく入れた可能性"
    if t == "digits_swapped":
        return "答えを書くときに数字の順番が入れかわった可能性"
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
        return "数字を入れすぎた（入力ミス）可能性"
    if t == "far_off":
        return "答えが大きく外れている（途中でやめた・入力ミスなど）"
    return "ミスが重なったなどで、分類できない"


def formula(e):
    out = []
    for i, t in enumerate(e["terms"]):
        if i:
            out.append("－" if e["ops"][i - 1] in ("－", "-", "−") else "＋")
        out.append(str(int(t)))
    return "".join(out) + "＝" + str(int(e["answer"]))


def pct(errors, responses):
    return f"{errors / responses * 100:.1f}%" if responses else "－"


def md(s):
    return s[5:].replace("-", "/").lstrip("0").replace("/0", "/")


S = {
    "title": ParagraphStyle("title", fontName="JP", fontSize=19, leading=25, textColor=GREEN),
    "sub": ParagraphStyle("sub", fontName="JP", fontSize=9.5, leading=13, textColor=GRAY),
    "h1": ParagraphStyle("h1", fontName="JP", fontSize=13.5, leading=19, textColor=GREEN, spaceBefore=8, spaceAfter=4, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="JP", fontSize=11, leading=15, spaceBefore=6, spaceAfter=3, keepWithNext=1),
    "body": ParagraphStyle("body", fontName="JP", fontSize=10, leading=15, alignment=TA_LEFT),
    "cell": ParagraphStyle("cell", fontName="JP", fontSize=9, leading=12.5),
    "note": ParagraphStyle("note", fontName="JP", fontSize=8.5, leading=12.5, textColor=GRAY),
}


def table(rows, widths, head=True, number_cols=()):
    data = [[c if not isinstance(c, str) else Paragraph(c, S["cell"]) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "JP"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]
    if head:
        style += [("BACKGROUND", (0, 0), (-1, 0), LIGHT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN)]
    for c in number_cols:
        style.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def chart(types, path):
    top = [t for t in types if t["this"] or t["prev"]][:8][::-1]
    if not top:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(top) + 0.9), dpi=200)
    y = range(len(top))
    ax.barh([i + 0.2 for i in y], [t["prev"] for t in top], height=0.38, color="#c9d6d1", label="前週")
    ax.barh([i - 0.2 for i in y], [t["this"] for t in top], height=0.38, color="#247968", label="今週")
    for i, t in enumerate(top):
        ax.text(t["this"] + 0.3, i - 0.2, str(t["this"]), va="center", fontsize=8, color="#247968")
    ax.set_yticks(list(y))
    ax.set_yticklabels([label(t["key"]).split("（")[0] for t in top], fontsize=8.5)
    ax.tick_params(axis="x", labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    ax.set_xlabel("件数", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def build(report, out):
    rt, rp = report["responses_this"], report["responses_prev"]
    et, ep = report["errors_this"], report["errors_prev"]
    start, end = md(report["period_start"]), md(report["period_end"])
    types = report["types"]
    units = [u for u in report["units"] if u["this"]] or report["units"]
    story = [
        Paragraph("そろばん ミスの傾向レポート", S["title"]),
        Paragraph(f"対象：{start}〜{end}（直近7日間）　前週と比較　／　作成：{datetime.now(timezone(timedelta(hours=9))):%Y/%m/%d %H:%M}", S["sub"]),
        Spacer(1, 6 * mm),
    ]

    # 今週のポイント
    points = []
    if rt and rp:
        diff = et / rt * 100 - ep / rp * 100
        word = "下がりました" if diff < 0 else "上がりました"
        points.append(f"誤答率は {pct(ep, rp)} → <b>{pct(et, rt)}</b>（{abs(diff):.1f}ポイント{word}）")
    if types and types[0]["this"]:
        points.append(f"一番多いミス：<b>{label(types[0]['key'])}</b>（{types[0]['this']}件）")
    if units and units[0]["this"]:
        points.append(f"誤答が一番多い単元：<b>{units[0]['unit']}</b>（{units[0]['this']}問）")
    box = Table([[Paragraph("<br/>".join("・" + p for p in points) or "今週は集計対象の誤答はありませんでした", S["body"])]],
                colWidths=[170 * mm])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.8, GREEN),
                             ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 8),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story += [Paragraph("今週のポイント", S["h1"]), box]

    story += [Paragraph("今週と前週", S["h1"]),
              table([["項目", "今週", "前週"], ["解答数", f"{rt}問", f"{rp}問"], ["誤答数", f"{et}問", f"{ep}問"],
                     ["誤答率", pct(et, rt), pct(ep, rp)]], [70 * mm, 50 * mm, 50 * mm], number_cols=(1, 2))]

    story.append(Paragraph("ミスの種類（全単元の合計）", S["h1"]))
    img = chart(types, out + ".chart.png")
    if img:
        story.append(Image(img, width=170 * mm, height=170 * mm * (0.42 * min(8, len(types)) + 0.9) / 7.2))
    rows = [["ミスの種類", "今週", "前週"]] + [[label(t["key"]), str(t["this"]), str(t["prev"])]
                                             for t in types if t["this"]][:10]
    story.append(table(rows, [120 * mm, 25 * mm, 25 * mm], number_cols=(1, 2)))

    story.append(Paragraph("単元別", S["h1"]))
    for u in units[:5]:
        rows = [["ミスの種類", "今週", "前週"]] + [[label(t["key"]), str(t["this"]), str(t["prev"])]
                                                 for t in u["types"] if t["this"]][:5]
        story.append(KeepTogether([Paragraph(f"{u['unit']}　今週 {u['this']}問／前週 {u['prev']}問", S["h2"]),
                                   table(rows, [120 * mm, 25 * mm, 25 * mm], number_cols=(1, 2))]))

    story.append(Paragraph("今週の誤答例", S["h1"]))
    rows = [["日時", "式", "答え（ずれ）", "推定理由"]]
    for e in report["examples"]:
        d = int(e["given"]) - int(e["answer"])
        rows.append([e["at"], formula(e), f"{int(e['given'])}（{'+' if d > 0 else ''}{d}）",
                     " ／ ".join(reason(r) for r in e["reasons"])])
    story.append(table(rows, [25 * mm, 40 * mm, 27 * mm, 78 * mm]) if len(rows) > 1
                 else Paragraph("今週の誤答はありません。", S["body"]))

    story += [Paragraph("見方", S["h1"])] + [Paragraph("・" + n, S["note"]) for n in [
        "答えのずれ方から推定しています。珠の動きは記録していないので、確実な原因ではありません。",
        "1問が複数の種類に当てはまるときは、それぞれ数えます。そのため件数の合計は誤答数より多くなります。",
        "2つのミスが重なった誤答は、中のミスをそれぞれ1回ずつ数えています（説明が3通り以内のときだけ）。",
        f"判定ルール：{report.get('rule_version', '')}",
    ]]

    def footer(canvas, doc):
        canvas.setFont("JP", 8)
        canvas.setFillColor(GRAY)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"ちょこまな そろばん　{doc.page}")

    SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                      bottomMargin=16 * mm, title=f"そろばん ミスの傾向レポート（{start}〜{end}）").build(
        story, onFirstPage=footer, onLaterPages=footer)
    if img and os.path.exists(img):
        os.remove(img)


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
    print(sys.argv[2])
