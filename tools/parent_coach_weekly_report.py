"""「親と学習」ふり返り 週次レポート（A4・2ページ）。保護者の教え方（頻度・ねらい・定着）を見える化する。

使い方:
    python3 tools/parent_coach_weekly_report.py report.json out.pdf
    （Slack投稿用の要約を out.pdf.slack.txt にも書き出す）

report.json は Supabase の
    select public.cm_parent_coach_weekly_report_v1('<profile_id>')::text j;
の結果をそのまま保存したもの（関数の定義は tools/cm_parent_coach_weekly_report_v1.sql）。
期間は、作った日までの7日間（今週）と、その前の7日間（前週）。効果は直近4週間に教えた問題で見る。

ことばの決まり：
  教えた　＝みまもりの「親と学習しようリスト」で「一緒にやった」を押した記録
  確かめ　＝教えたあと、子どもが自分で同じ種類の問題に出した答え（最初の答えだけ。その場の解き直しは数えない）
            国語：同じ問題／算数：同じ種類の問題／そろばん：同じ形（桁数と＋−の並び）の問題
  判定　　＝国語：確かめの1回目が○なら「定着」／算数・そろばん：教える前30日と教えた後の正答率をくらべる
"""
import io
import json
import os
import sys
from datetime import date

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
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402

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

GREEN_HEX, ACCENT_HEX, GRAY_HEX, PALE_HEX = "#247968", "#c2571a", "#6b7a75", "#b9cfc8"
GREEN, ACCENT, GRAY = colors.HexColor(GREEN_HEX), colors.HexColor(ACCENT_HEX), colors.HexColor(GRAY_HEX)
LIGHT, ACCENT_BG, LINE = colors.HexColor("#eaf4f1"), colors.HexColor("#fdf1e9"), colors.HexColor("#d5e0dc")
WIDTH = 170 * mm
APPS = {"kotoba": "国語", "geometry": "算数", "soroban": "そろばん", "english": "英語"}
WEEKDAYS = "月火水木金土日"

UP_PT = 5           # 算数・そろばん：正答率がこれ以上（ポイント）上がったら「上がった」
MIN_POST = 3        # 算数・そろばん：確かめがこれ未満なら、1回目の○×で見る
FRESH_DAYS = 2      # 教えてからこの日数以内は、まだ確かめる機会がなくても課題に数えない
MAX_ROWS = 16       # 問題ごとの表に出す行数


def st(name, size, **kw):
    return ParagraphStyle(name, fontName="JP", fontSize=size, leading=kw.pop("leading", size * 1.5), **kw)


H1 = st("h1", 17, textColor=GREEN, leading=22)
SUB = st("sub", 9.5, textColor=GRAY)
H2 = st("h2", 12, textColor=GREEN, spaceBefore=6, spaceAfter=2)
BODY = st("body", 9.8)
SMALL = st("small", 8.4, textColor=GRAY)
CELL = st("cell", 8.8, leading=12)
CELL_S = st("cells", 8, leading=11, textColor=GRAY)
HEAD = st("head", 8.8, textColor=colors.white, leading=12)
BIG = st("big", 13.5, textColor=ACCENT, leading=19)


def md(iso):
    d = date.fromisoformat(iso)
    return f"{d.month}/{d.day}"


def mdw(iso):
    d = date.fromisoformat(iso)
    return f"{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）"


def pct(n, d):
    return f"{n / d * 100:.0f}%" if d else "－"


def esc(text):
    return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def short(text, n):
    text = str(text or "")
    return text if len(text) <= n else text[: n - 1] + "…"


def box(rows, bg, border, pad=7):
    t = Table([[r] for r in rows], colWidths=[WIDTH])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 1, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, 0), pad), ("BOTTOMPADDING", (0, -1), (-1, -1), pad),
    ]))
    return t


def table(data, widths, extra=()):
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GREEN), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2), *extra,
    ]))
    return t


# ── 判定 ──
def judge(e):
    """教えた1問の結果。返り値：(種類, 教える前, 教えた後)。種類は ok / ng / flat / none。"""
    post_n, post_ok, pre_n, pre_ok = e.get("post_n") or 0, e.get("post_ok") or 0, e.get("pre_n") or 0, e.get("pre_ok") or 0
    if e["app"] == "kotoba":
        before = "－" if e.get("pre_last_ok") is None else ("直前は○" if e["pre_last_ok"] else "直前は×")
        if not post_n:
            return "none", before, "まだ出ていない"
        return ("ok" if e.get("first_ok") else "ng"), before, e.get("marks") or ""
    before = f"{pct(pre_ok, pre_n)}（{pre_ok}/{pre_n}）" if pre_n else "－"
    if not post_n:
        return "none", before, "まだ出ていない"
    after = f"{pct(post_ok, post_n)}（{post_ok}/{post_n}）"
    if post_n < MIN_POST or not pre_n:
        return ("ok" if e.get("first_ok") else "ng"), before, after
    diff = post_ok / post_n * 100 - pre_ok / pre_n * 100
    return ("ok" if diff >= UP_PT else "ng" if diff <= -UP_PT else "flat"), before, after


LABEL = {"ok": "効果が見えた", "ng": "まだ", "flat": "変わらない", "none": "未確認"}


def already_ok(e):
    """教える前に、子どもがもう自分で正解していた（国語：同じ問題の直前の答えが○）。"""
    return e["app"] == "kotoba" and e.get("pre_last_ok") is True


def analyse(r):
    ev = r.get("events") or []
    for e in ev:
        e["kind"], e["before"], e["after"] = judge(e)
    end = date.fromisoformat(r["period_end"])
    days = r.get("days") or []
    this_days = [d for d in days if d["wk"] == "this"]
    prev_days = [d for d in days if d["wk"] == "prev"]

    def week(evs, ds):
        taught = len(evs)
        return {
            "taught": taught, "days": sum(1 for d in ds if d["taught"]),
            "waited": (sum(e["waited"] for e in evs) / taught) if taught else None,
            "batch": sum(1 for e in evs if e.get("batch")),
            "max_day": max((d["taught"] for d in ds), default=0),
            "planned": sum(1 for d in ds if d.get("planned")), "day_done": sum(1 for d in ds if d.get("day_done")),
        }

    a = {"ev": ev, "end": end, "this_days": this_days, "prev_days": prev_days,
         "this": week([e for e in ev if e["wk"] == "this"], this_days),
         "prev": week([e for e in ev if e["wk"] == "prev"], prev_days)}
    a["count"] = {k: sum(1 for e in ev if e["kind"] == k) for k in LABEL}
    a["checked"] = len(ev) - a["count"]["none"]
    # 確かめる機会がまだなかった（教えたばかり）ものは、未確認の課題から外す
    a["stale_none"] = sum(1 for e in ev if e["kind"] == "none" and (end - date.fromisoformat(e["d"])).days > FRESH_DAYS)
    a["settled"] = sum(1 for e in ev if (end - date.fromisoformat(e["d"])).days > FRESH_DAYS)  # 確かめる機会があったはずの問題
    a["already"] = sum(1 for e in ev if already_ok(e))
    a["ctrl_n"] = sum(c["n"] for c in r.get("control") or [])
    a["ctrl_ok"] = sum(c["ok"] for c in r.get("control") or [])
    a["open"] = r.get("open") or {"n": 0}
    return a


def bottleneck(a):
    """いちばんの課題を1つ選ぶ。返り値：[(見出し, 説明, [おうちでできること2つ]), …]（1つ目が主）。"""
    n, c, t = len(a["ev"]), a["count"], a["this"]
    found = []
    if not t["taught"] and a["open"].get("n"):
        found.append(("今週は、教えた記録がありません",
                      f"一覧には{a['open']['n']}件残っています（いちばん長いもので{a['open'].get('days_max') or 0}日）。",
                      ["1日1問だけと決めて、夕方の学習の最後に「この問題を開く」を押す",
                       "いまの内容でなければ「時期尚早」、やらなくてよければ「今は不要」で一覧を軽くする"]))
    if a["settled"] and a["stale_none"] / a["settled"] >= 0.5:
        found.append(("教えたあと、身についたかを確かめられていません",
                      f"教えた{n}問のうち{a['stale_none']}問は、そのあと子どもが自分で解く機会がまだなく、効果が分かりません。",
                      ["教えた次の日以降に、その単元を「今日やること」で1回やる（みまもりで重点にすると出やすくなります）",
                       "教えた直後に、同じ問題を子どもだけでもう1回解いてもらい、解き方を自分の言葉で言ってもらう"]))
    if a["checked"] >= 3 and (c["ng"] + c["flat"]) / a["checked"] >= 0.4:
        found.append(("教えたのに、次に出たときも間違えています",
                      f"確かめられた{a['checked']}問のうち{c['ng'] + c['flat']}問は、まだ変化が見えません。",
                      ["答えを伝えるのではなく、子どもに解き方を説明してもらい、止まったところだけを助ける",
                       "一覧の「教え方」の手順を1つずつたどり、どの段階で止まるかを見つける"]))
    if n and a["already"] / n >= 0.3:
        found.append(("もう解ける問題に、時間を使っています",
                      f"教えた{n}問のうち{a['already']}問は、教える前に子どもがもう自分で正解していました。",
                      ["教える前に、まず1回子どもだけで解いてもらう。解けたら「今は不要」を押す",
                       "一覧は新しい日付のものから取りかかる"]))
    if t["taught"] and ((t["waited"] or 0) >= 4 or (a["open"].get("days_max") or 0) >= 7):
        found.append(("一覧に出てから、教えるまでに日数がかかっています",
                      f"今週は平均{t['waited']:.1f}日。間違えた記憶が新しいうちのほうが、子どもは説明を受け取りやすくなります。",
                      ["間違えた次の日までに1問だけ取りかかる", "すぐにできない内容は「時期尚早」にして、残りを先に進める"]))
    if t["taught"] >= 6 and t["max_day"] / t["taught"] >= 0.5:
        found.append(("1日にまとめて教えています",
                      f"今週の{t['taught']}問のうち{t['max_day']}問が同じ日です。1日に多いと、1問ごとの理解が浅くなりやすくなります。",
                      ["1日3問まで（15分）にして、日を分ける", "「一緒にやった」は、その問題が終わったときに1問ずつ押す"]))
    if not found:
        found.append(("今週は、大きな課題は見当たりません", "この進め方を続けてください。",
                      ["教えた単元を、次の日以降に「今日やること」で1回やる", "1日3問まで（15分）を続ける"]))
    return found


# ── グラフ ──
def fig_image(fig, width_mm, height_mm):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width_mm * mm, height=height_mm * mm)


def chart_days(r):
    days = r["days"]
    fig, ax = plt.subplots(figsize=(8.2, 1.94))
    xs = range(len(days))
    ax.bar([x - 0.2 for x in xs], [d["listed"] for d in days], 0.4, color=PALE_HEX, label="一覧に出た問題")
    ax.bar([x + 0.2 for x in xs], [d["taught"] for d in days], 0.4,
           color=[GREEN_HEX if d["wk"] == "this" else "#7fb0a5" for d in days], label="教えた問題")
    for x, d in zip(xs, days):
        if d["taught"]:
            ax.text(x + 0.2, d["taught"] + 0.25, str(d["taught"]), ha="center", fontsize=8, color=GREEN_HEX)
        if d.get("day_done"):
            ax.text(x, -0.14, "●", ha="center", va="top", fontsize=8, color=ACCENT_HEX, transform=ax.get_xaxis_transform())
    ax.set_xticks(list(xs))
    ax.set_xticklabels([f"{date.fromisoformat(d['d']).day}\n{WEEKDAYS[date.fromisoformat(d['d']).weekday()]}" for d in days], fontsize=8)
    first = next((i for i, d in enumerate(days) if d["wk"] == "this"), 0)
    ax.axvline(first - 0.5, color=GRAY_HEX, lw=0.8, ls="--")
    top = max([d["listed"] for d in days] + [d["taught"] for d in days] + [3])
    ax.set_ylim(0, top * 1.22)
    ax.text(first - 0.6, top * 1.12, "前週", ha="right", fontsize=8, color=GRAY_HEX)
    ax.text(first - 0.4, top * 1.12, "今週", ha="left", fontsize=8, color=GRAY_HEX)
    ax.tick_params(axis="y", labelsize=8)
    ax.yaxis.get_major_locator().set_params(integer=True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=8, frameon=False, loc="upper left", ncol=2)
    return fig_image(fig, 165, 39)


def chart_effect(a):
    apps = [k for k in APPS if any(e["app"] == k for e in a["ev"])]
    fig, ax = plt.subplots(figsize=(8.2, 0.36 + 0.25 * max(len(apps), 1)))
    parts = [("ok", GREEN_HEX), ("flat", "#e0b45c"), ("ng", ACCENT_HEX), ("none", "#d7dedb")]
    for i, app in enumerate(reversed(apps)):
        left = 0
        for kind, color in parts:
            v = sum(1 for e in a["ev"] if e["app"] == app and e["kind"] == kind)
            if v:
                ax.barh(i, v, left=left, color=color, height=0.62)
                ax.text(left + v / 2, i, str(v), ha="center", va="center", fontsize=8.5,
                        color="white" if kind in ("ok", "ng") else "#333333")
                left += v
    ax.set_yticks(range(len(apps)))
    ax.set_yticklabels([APPS[k] for k in reversed(apps)], fontsize=9)
    ax.tick_params(axis="x", labelsize=8)
    ax.xaxis.get_major_locator().set_params(integer=True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, c in parts]
    ax.legend(handles, [LABEL[k] for k, _ in parts], fontsize=8, frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    return fig_image(fig, 165, 7 + 5 * max(len(apps), 1))


# ── 本文 ──
def grouped_rows(a):
    """問題ごとの表。算数・そろばんで、同じ種類を同じ日に教えたものは1行にまとめる。新しい順。"""
    rows, seen = [], {}
    for e in sorted(a["ev"], key=lambda x: x["at"], reverse=True):
        key = (e["app"], e["cat"], e["d"]) if e["app"] != "kotoba" else (e["study_id"], e["at"])
        if key in seen:
            seen[key]["more"] += 1
            continue
        row = {**e, "more": 0}
        seen[key] = row
        rows.append(row)
    return rows


def points(a):
    t, c, n = a["this"], a["count"], len(a["ev"])
    p1 = f"教えたのは7日のうち{t['days']}日・{t['taught']}問" + (f"（前週は{a['prev']['days']}日・{a['prev']['taught']}問）" if a["prev"]["taught"] else "")
    if a["checked"]:
        p2 = f"教えた{n}問のうち、確かめられたのは{a['checked']}問。うち{c['ok']}問で効果が見えました"
    elif n:
        p2 = f"教えた{n}問は、まだどれも確かめられていません"
    else:
        p2 = "直近4週間に、教えた記録がありません"
    return p1, p2


def build(r, out):
    a = analyse(r)
    found = bottleneck(a)
    main = found[0]
    t, p, c, n = a["this"], a["prev"], a["count"], len(a["ev"])
    p1, p2 = points(a)
    story = [Paragraph("親と学習 ふり返りレポート", H1),
             Paragraph(f"{mdw(r['period_start'])}〜{mdw(r['period_end'])}　｜　保護者の教え方を、頻度・ねらい・定着で見ます", SUB),
             Spacer(1, 5)]
    story.append(box([Paragraph("今週のポイント", st("pt", 11, textColor=GREEN)),
                      Paragraph("・頻度：" + esc(p1), BODY), Paragraph("・効果：" + esc(p2), BODY),
                      Paragraph("・課題：" + esc(main[0]), BODY)], LIGHT, GREEN))

    # 1. 頻度
    story.append(Paragraph("1　どれくらい教えたか（頻度）", H2))
    has_prev = date.fromisoformat(r["first_listed"]) < date.fromisoformat(r["prev_end"]) if r.get("first_listed") else False

    def col(w, show=True):
        if not show:
            return ["－"] * 5
        return [f"{w['days']}日 / 7日", f"{w['taught']}問",
                f"{w['waited']:.1f}日" if w["waited"] is not None else "－",
                f"{w['max_day']}問" if w["taught"] else "－",
                (f"{w['day_done']}日 / {w['planned']}日" if w["planned"] else "－")]
    names = ["教えた日数", "教えた問題数", "一覧に出てから教えるまで（平均）", "1日でいちばん多かった数", "きょうの「親と学習」15分を達成"]
    tc, pc = col(t), col(p, has_prev)
    data = [[Paragraph(x, HEAD) for x in ("", "今週", "前週")]] + [
        [Paragraph(nm, CELL), Paragraph(tc[i], CELL), Paragraph(pc[i], CELL)] for i, nm in enumerate(names)]
    story.append(table(data, [86 * mm, 42 * mm, 42 * mm]))
    story.append(Spacer(1, 4))
    story.append(chart_days(r))
    notes = []
    if r.get("first_listed") and date.fromisoformat(r["first_listed"]) > date.fromisoformat(r["prev_start"]):
        notes.append(f"「親と学習しようリスト」は{md(r['first_listed'])}に始まったため、それより前の記録はありません。")
    if r.get("day_tracking_start"):
        notes.append(f"「親と学習」15分の達成は{md(r['day_tracking_start'])}から記録しています（グラフの●が達成した日）。")
    if t["batch"]:
        notes.append(f"今週の{t['taught']}問のうち{t['batch']}問は、ほかの問題と2分以内に続けて「一緒にやった」が押されています。")
    if notes:
        story.append(Paragraph("".join(notes), SMALL))

    # 2. ボトルネック
    story.append(Paragraph("2　いまの課題と、おうちでできること", H2))
    rows = [Paragraph(esc(main[0]), BIG), Paragraph(esc(main[1]), BODY),
            Paragraph("おうちでできること", st("do", 10, textColor=ACCENT, spaceBefore=3))]
    rows += [Paragraph(f"{i}. {esc(x)}", BODY) for i, x in enumerate(main[2], 1)]
    if len(found) > 1:
        rows.append(Paragraph("次に見るところ：" + esc(found[1][0]) + "。" + esc(found[1][1]), SMALL))
    story.append(box(rows, ACCENT_BG, ACCENT))

    # 3. 効果
    story.append(Paragraph("3　教えた効果（直近4週間に教えた問題）", H2))
    if n:
        measured = c["ok"] + c["ng"] + c["flat"]
        line = (f"教えた{n}問 → 確かめられた{measured}問（{pct(measured, n)}） → 効果が見えた{c['ok']}問"
                + (f"（確かめられたうちの{pct(c['ok'], measured)}）" if measured else "") + "。")
        if a["already"]:
            line += f"教える前に子どもがもう自分で正解していた問題が{a['already']}問ありました。"
        story.append(Paragraph(esc(line), BODY))
        if a["ctrl_n"]:
            story.append(Paragraph(esc(f"くらべる相手：一覧に出たがまだ教えていない問題は、次に出たとき{a['ctrl_n']}問のうち{a['ctrl_ok']}問"
                                       f"（{pct(a['ctrl_ok'], a['ctrl_n'])}）が正解でした。教えなくても直る分の目安です。"), BODY))
        story.append(Spacer(1, 3))
        story.append(chart_effect(a))
        story.append(Paragraph("4　教えた問題ごとの結果（新しい順）", H2))
        head = [Paragraph(x, HEAD) for x in ("教えた日", "問題（止まっているところ）", "教える前", "教えた後", "判定")]
        data, extra = [head], []
        rows_ = grouped_rows(a)
        for i, e in enumerate(rows_[:MAX_ROWS], 1):
            name = f"{APPS.get(e['app'], e['app'])}　{esc(short(e['label'], 18))}" + (f"　ほか{e['more']}問" if e["more"] else "")
            sub = short((e.get("cat") or "").split("｜")[-1] if e["app"] != "kotoba" else (e.get("gap") or ""), 34)
            mark = "　※" if already_ok(e) else ""
            data.append([Paragraph(md(e["d"]), CELL), Paragraph(name + f"<br/><font size=7.6 color='{GRAY_HEX}'>{esc(sub)}</font>", CELL),
                         Paragraph(esc(e["before"]) + mark, CELL), Paragraph(esc(short(e["after"], 16)), CELL),
                         Paragraph(LABEL[e["kind"]], CELL)])
            color = {"ok": GREEN, "ng": ACCENT, "flat": colors.HexColor("#9a6b00"), "none": GRAY}[e["kind"]]
            extra.append(("TEXTCOLOR", (4, i), (4, i), color))
        t4 = table(data, [16 * mm, 73 * mm, 28 * mm, 28 * mm, 25 * mm])
        for i, e in enumerate(rows_[:MAX_ROWS], 1):
            color = {"ok": GREEN_HEX, "ng": ACCENT_HEX, "flat": "#9a6b00", "none": GRAY_HEX}[e["kind"]]
            data[i][4] = Paragraph(f"<font color='{color}'>{LABEL[e['kind']]}</font>", CELL)
        story.append(t4)
        tail = []
        if len(rows_) > MAX_ROWS:
            tail.append(f"ほか{len(rows_) - MAX_ROWS}行は省いています。")
        if a["already"]:
            tail.append("※＝教える前に、子どもがもう自分で正解していた問題。")
        if tail:
            story.append(Paragraph("".join(tail), SMALL))
    else:
        story.append(Paragraph("直近4週間に「一緒にやった」を押した記録がないため、効果はまだ測れません。", BODY))

    # 5. 残り
    op = a["open"]
    story.append(Paragraph(f"5　いま一覧に残っている問題（{op.get('n', 0)}件）", H2))
    if op.get("n"):
        by = "・".join(f"{APPS.get(k, k)}{v}件" for k, v in (op.get("by_app") or {}).items())
        story.append(Paragraph(esc(f"{by}。一覧に出てから平均{op.get('days_avg')}日、いちばん長いもので{op.get('days_max')}日です。"), BODY))
        data = [[Paragraph(x, HEAD) for x in ("日数", "問題", "止まっているところ")]]
        for o in (op.get("oldest") or [])[:4]:
            gap = (o.get("cat") or "").split("｜")[-1] if o["app"] != "kotoba" else (o.get("gap") or "")
            data.append([Paragraph(f"{o['days']}日", CELL), Paragraph(f"{APPS.get(o['app'], o['app'])}　{esc(short(o['label'], 25))}", CELL),
                         Paragraph(esc(short(gap, 26)), CELL)])
        story.append(table(data, [16 * mm, 92 * mm, 62 * mm]))
    else:
        story.append(Paragraph("いま、一緒に学習する問題は残っていません。", BODY))

    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "このレポートの数え方：「教えた」は「一緒にやった」を押した記録で、実際に教えた時間や中身は記録していません。"
        "「確かめ」は、教えたあとに子どもが自分で出した最初の答えです（国語は同じ問題、算数は同じ種類、そろばんは同じ形の問題。"
        "その場の解き直しと「この問題を開く」の確認モードは数えません）。算数・そろばんは、教える前30日と教えた後の正答率をくらべ、"
        f"{UP_PT}ポイント以上の差を変化としています。ふだんの練習で伸びた分も混ざるので、効果は「教えたから」と決めつけず、目安として見てください。"
        "問題数が少ない週は、1問で割合が大きく動きます。（集計ルール：parent-coach-weekly-v1）", SMALL))

    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=13 * mm, bottomMargin=12 * mm,
                            title="親と学習 ふり返りレポート", author="ちょこまな みまもり")
    doc.build(story)

    measured = c["ok"] + c["ng"] + c["flat"]
    slack = "\n".join([
        f"親と学習 ふり返りレポート（{md(r['period_start'])}〜{md(r['period_end'])}）",
        f"頻度：{t['days']}日 / 7日・{t['taught']}問" + (f"（前週 {p['days']}日・{p['taught']}問）" if has_prev else ""),
        f"効果：教えた{n}問のうち確かめられた{measured}問、効果が見えた{c['ok']}問",
        f"いまの課題：{main[0]}",
        "詳しくは添付のPDFをご覧ください（Dropboxにも保存済み）",
    ])
    with open(out + ".slack.txt", "w", encoding="utf-8") as fh:
        fh.write(slack + "\n")
    return a, found


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        report = json.load(fh)
    if isinstance(report, list):
        report = report[0]
        report = next(iter(report.values())) if isinstance(report, dict) and len(report) == 1 else report
    if isinstance(report, str):
        report = json.loads(report)
    build(report, sys.argv[2])
    print(sys.argv[2])
