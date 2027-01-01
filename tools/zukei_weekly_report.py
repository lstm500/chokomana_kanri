"""算数 週次レポート（水曜〜火曜、A4・5ページ前後）。

使い方:
    python3 tools/zukei_weekly_report.py report.json analysis.json out.pdf
    （Slack投稿用の要約を out.pdf.slack.txt にも書き出す）

report.json は Supabase の
    select public.cm_zukei_weekly_report_v1('<profile_id>')::text j;
の結果（jsonb）をそのまま保存したもの（関数の定義は tools/cm_zukei_weekly_report_v1.sql）。
analysis.json は、report.json を読んだ人（または Claude）が書く文章（下の ANALYSIS_KEYS）。
なくても、または一部が欠けていても PDF は作れる（欠けた部分は数字だけで自動の文にする）。

構成：
  1. 今週のまとめ（今週の数字・ひとことで〔今週の取り組みの判定〕・判定の表）
  2. つまずきごとのカード（問題と答え・先週から・原因・土台の状態・真の原因・おうちで）、先週のつまずきのその後、弱点
  3. 算数の全体像：数検（算数検定）でいうと、いまどこ？（図形アプリの記録を数検の級の内容に当てはめた目安）
  4. 次に教えること

analysis.json の形：
{
  "hitokoto": ["1行目", "2行目"],
  "tsumazuki": [
    {"family": "geometry.solid_print", "title": "箱の面の形", "summary": "1ページ目に出す短い説明",
     "kind": "原因の種類（理解不足・手順のぬけ・読みちがい など）",
     "what": "何が起きているか",
     "prereq": [{"family": "geometry.box_parts", "why": "なぜこの内容が前提になるか"}],
     "bottleneck": "前提を遡って分かった、いちばん手前のつまずき（真の原因）",
     "home": "おうちでできること", "home_why": "なぜこの課題を出すのか"}
  ],
  "weak": [{"title": "見た目で答える", "text": "…"}],
  "next": [{"title": "1. 箱の形（10級）", "why": "なぜこの課題を出すのか", "know": "教えること", "how": "教え方", "sign": "できたかの目安"}],
  "sonotsugi": ["その次1", "その次2"],
  （tsumazuki には "home_units": ["geometry.bridge_grid"] も書ける。アプリで先に解く「土台の問題」の種類で、
   親と学習しようリストに入り、「教えた」を押した翌日の「きょうやること」の算数-復習に出る。書かなければ自動で選ぶ。）
  "follow": [{"family": "geometry.grid_turn", "text": "先週のつまずきのうち、今週のつまずきに入らなかったもののその後"}]
}
"verdict": {"label": "効果はまだ見えない", "text": "今週の取り組みに意味があったかの、きびしめの判定（1〜2文）"} も書ける
（label を書かなければ、下の week_review() の観点ごとの判定から自動で決める）。
"shift": {"text": "学習内容の変化が、先週のレポートに沿った合理的なものだったかの振り返り（1〜2文）"} も書ける
（先週いちばん解いた単元を今週ほとんど解いていないときだけ出す。書かなければ focus_review() が数字から自動の文を作る）。

先週いちばん解いた単元の今週（2027-01-01）：skills の prev_n が多い上位3単元の、先週と今週の正答率と評価（focus_review）。
上位3単元を今週ほとんど解いていない（今週の解答数が先週の30%未満）ときは、正答率の評価はせず
「先週とはかなり学習内容が変化しました」とだけ評価し、その変化が先週のレポートに沿ったものだったかを振り返る。
tsumazuki には "last_week"（先週とくらべてどうか・先週の対策を踏まえた見直し）と
"stage"（"first"＝はじめて / "next"＝減ったので次の段階 / "alt"＝増えた・変わらないのでやり方を変える）も書ける。
書かないときは、先週と今週の誤答の数（report.json の skills）と先週のレポート（last_report）から自動で文を作る。
prereq を書かないときは、下の PREREQ（前提の対応表）から自動で表を作る。
前提の状態だけを先に見たいとき：
    python3 tools/zukei_weekly_report.py --prereq report.json
"""
import json
import os
import re
import sys
from collections import Counter, OrderedDict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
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
font_manager.fontManager.addfont(FONT_PATH)
plt.rcParams["font.family"] = font_manager.FontProperties(fname=FONT_PATH).get_name()

GREEN = colors.HexColor("#247968")
LIGHT = colors.HexColor("#eaf4f1")
ACCENT = colors.HexColor("#c2571a")
ACCENT_BG = colors.HexColor("#fdf1e9")
GRAY = colors.HexColor("#6b7a75")
LINE = colors.HexColor("#d5e0dc")
HERE = colors.HexColor("#fff4cc")
QBG = colors.HexColor("#f4f7f6")
WIDTH = 176 * mm
G, O, BL = "#247968", "#c2571a", "#4a7fc1"
FS = 20  # 図の中の文字（PDFで約13pt相当）

LEVEL_NAMES = OrderedDict([("beginner", "初級"), ("foundation", "基礎級"), ("pre_intermediate", "準中級"),
                           ("preintermediate", "準中級"),  # アプリの記録ではこのつづり
                           ("intermediate", "中級"), ("advanced", "上級"), ("expert", "特級"), ("master", "名人")])

# 数検（算数検定）の各級の「検定の内容」のうち図形の項目に、図形アプリの問題の種類を当てはめたもの。
# 下の級から順に並べる。ここにない種類（試行錯誤・中級以上など）は表に出さない。
SUKEN = [
    ("11級（小1）以下", ["compose", "triangle_tiles", "tile_compare", "fold_match", "closed_shape",
                     "path_piece", "blocks", "grid_corner"]),
    ("10級（小2）", ["sides", "right_corner", "rectangle_test", "box_parts", "solid_print", "shared_sticks",
                  "perimeter", "equal_parts"]),
    ("9級（小3）", ["diameter", "equal_radii", "circle_chain", "sphere_slice", "equal_sides"]),
    ("8級（小4）の土台", ["grid_turn", "grid_reflect", "block_view", "rolling_circle"]),
]
GOOD, WEAK, MIN_N = 0.85, 0.70, 5  # 直近15回の正答率：85%以上＝できている、70%未満＝弱い、その間＝もう少し

ANALYSIS_KEYS = ("hitokoto", "tsumazuki", "weak", "next", "sonotsugi", "follow", "verdict", "shift")
STAGE_HEAD = {"first": "おうちでできること", "next": "おうちでできること（次の段階）", "alt": "おうちでできること（やり方を変えます）"}
TREND_NOTE = {"up": "先週より増加", "down": "先週より減少", "flat": "先週とほぼ同じ"}

# 前提（もとになる内容）の対応表。左の種類を解くのに必要な種類と、なぜ必要かを、近いものから順に並べる。
# つまずきの原因が理解不足のとき、ここを遡って「どこまではできていて、どこからできていないか」を確かめる。
# "calc.kuku"（九九）・"calc.mul"（かけ算）・"calc.div"（わり算）は、そろばんアプリの記録（report.json の calc）。
_TRI = [("bridge_intro_base", "三角形は、平行四辺形（底辺×高さ）の半分として求めるため"),
        ("bridge_intro_height", "どの長さが底辺と高さかを、図で決めるため"),
        ("bridge_intro_diagonal", "長方形を対角線で切ると同じ三角形が2つできる、と分かるため"),
        ("equal_parts", "「半分」は同じ広さの2つに分けること、と分かるため"),
        ("story_half", "かけた数を半分にする計算をするため")]
_PARA = [("bridge_rect", "切って移すと長方形になり、長方形の面積で求めるため"),
         ("bridge_intro_height", "ななめの辺ではなく、高さを使うと分かるため"),
         ("tile_compare", "形を変えても広さは変わらない、と分かるため")]
_TIMES = [("bridge_intro_ratio", "「何倍」は「いくつ分」のこと、という入門の内容"),
          ("story_groups", "同じ数ずつのまとまりが「いくつ分」あるかを数えるため"),
          ("story_share", "同じ数ずつに分ける（わり算のもと）ため"),
          ("story_relation", "「いくつ多い（ちがい）」と区別するため"),
          ("calc.kuku", "小さい数の何こ分で大きい数になるかを、九九でさがすため")]
_ANGLE = [("bridge_straight", "3つの角を並べると一直線（180°）になる、を使うため"),
          ("bridge_intro_angle", "角の大きさを「度」で表すため"),
          ("equal_sides", "二等辺三角形は2つの辺（と2つの角）が同じ、と分かるため"),
          ("bridge_intro_equal", "残りの角を同じ大きさに分けるため"),
          ("calc.div", "180°からひいた残りを2つに分ける計算をするため")]
_POLY = [("bridge_tri_sum", "三角形の角の和（180°）のいくつ分かで考えるため"),
         ("bridge_intro_diagonal", "多角形を対角線で三角形に分けるため"),
         ("calc.mul", "180×（三角形の数）の計算をするため")]
PREREQ = {
    "bridge_intro_half": _TRI, "bridge_tri_half": _TRI,
    "triangle_area": [("bridge_tri_half", "三角形の面積（底辺×高さの半分）を使うため")],
    "diagonal_half": [("bridge_rect", "もとの長方形の面積を求めるため"),
                      ("bridge_intro_diagonal", "対角線で同じ三角形2つに分かれる、と分かるため"),
                      ("story_half", "半分にする計算をするため")],
    "bridge_intro_base": _PARA,
    "bridge_para": [("bridge_intro_base", "平行四辺形は底辺×高さ、という入門の内容")] + _PARA,
    "parallelogram": [("bridge_para", "平行四辺形の面積（底辺×高さ）を使うため")],
    "bridge_rect": [("bridge_intro_centi", "面積は1cm²のマスがいくつ分か、と分かるため"),
                    ("bridge_grid", "マスを数えて面積を出すため"),
                    ("perimeter", "周りの長さ（長さ）と面積（広さ）を区別するため"),
                    ("calc.kuku", "たて×よこの計算（九九）をするため")],
    "bridge_intro_centi": [("tile_compare", "広さを、同じ大きさのタイルの数で比べるため")],
    "bridge_grid": [("tile_compare", "広さを、同じ大きさのタイルの数で比べるため"),
                    ("triangle_tiles", "半分のマス（三角形2つで1マス）を数えるため")],
    "lshape_area": [("bridge_grid", "マスを数えて面積を出すため"), ("bridge_rect", "長方形に分けて面積を求めるため")],
    "bridge_intro_height": [("right_corner", "高さは底辺と直角に交わる線、と分かるため"),
                            ("grid_corner", "方眼の上で、たて・よこの長さを読むため")],
    "bridge_intro_diagonal": [("compose", "形を線で切り分けるとどんな形ができるか、が分かるため")],
    "bridge_times": _TIMES, "bridge_intro_ratio": _TIMES[1:], "grade.g3_bai": _TIMES,
    "bridge_tri_sum": _ANGLE, "isosceles_angle": _ANGLE,
    "bridge_poly_sum": _POLY, "pentagon": _POLY,
    "bridge_straight": [("bridge_intro_angle", "角の大きさを「度」で表すため"),
                        ("right_corner", "直角（90°）2つで一直線、と分かるため")],
    "bridge_turn": [("bridge_intro_angle", "角の大きさを「度」で表すため"),
                    ("right_corner", "1周の4分の1が直角（90°）、と分かるため")],
    "bridge_intro_equal": [("bridge_straight", "一直線は180°、を使うため"), ("story_share", "同じ数ずつに分けるため")],
    "bridge_congruent": [("bridge_intro_same", "合同な形は、対応する辺の長さが同じ、と分かるため"),
                         ("fold_match", "「ぴったり重なる」を手で確かめた経験"),
                         ("grid_turn", "回した形を頭の中で重ねるため"),
                         ("grid_reflect", "裏返した形を頭の中で重ねるため")],
    "bridge_cubes": [("blocks", "積み木を1こずつ数えるため"), ("block_view", "見えない積み木も数えるため"),
                     ("calc.kuku", "たて×よこ×高さの計算をするため")],
    "volume": [("bridge_cubes", "体積は1cm³の積み木がいくつ分か、と分かるため")],
    "grid_turn": [("right_corner", "4分の1回転は直角だけ回すこと、と分かるため"),
                  ("path_piece", "形の向きを頭の中で変えるため")],
    "grid_reflect": [("fold_match", "折るとぴったり重なる、の経験")],
    "block_view": [("blocks", "積み木を数えるため"), ("solid_print", "立体を1つの向きから見た形が分かるため")],
    "solid_print": [("box_parts", "箱の面の数と形が分かるため"), ("sides", "辺とかどを数えて形を見分けるため")],
    "box_parts": [("sides", "辺とかどを数えるため")],
    "rectangle_test": [("right_corner", "かどが直角かどうかを確かめるため"),
                       ("equal_sides", "辺の長さが同じかどうかを確かめるため"), ("sides", "辺とかどを数えるため")],
    "equal_sides": [("sides", "辺を1本ずつ見分けるため")],
    "perimeter": [("sides", "辺を1本ずつ数えるため")],
    "shared_sticks": [("sides", "辺を1本ずつ数えるため")],
    "circle_chain": [("diameter", "直径は半径2つ分、を使うため")],
    "diameter": [("equal_radii", "半径はどこも同じ長さ、と分かるため")],
    "sphere_slice": [("diameter", "切り口の円の大きさを直径で比べるため")],
    "rolling_circle": [("diameter", "円の大きさを半径・直径で比べるため")],
    "compose": [("closed_shape", "形の名前を見分けるため"), ("triangle_tiles", "形を組み合わせた経験")],
    "tile_compare": [("triangle_tiles", "三角形2つで四角1つ分、と分かるため")],
}
CALC_LABELS = {"calc.kuku": "九九（そろばんアプリ・九九名人）", "calc.mul": "かけ算（そろばんアプリ）",
               "calc.div": "わり算（そろばんアプリ）"}
JUDGE = {"good": "できている", "mid": "もう少し", "weak": "弱い", "few": "記録が少ない", "unseen": "まだ解いていない"}


SC = 1.0  # 文字と余白の倍率。ページの埋まり具合を見て build_fit() が決める。
IMK = 1.0  # 図の大きさの倍率。同じく build_fit() が決める。


def st(name, size, lead=None, color=colors.black, **kw):
    for k in ("spaceBefore", "spaceAfter"):
        if k in kw:
            kw[k] = kw[k] * SC
    return ParagraphStyle(name, fontName="JP", fontSize=size * SC, leading=(lead or size * 1.6) * SC,
                          textColor=color, wordWrap="CJK", **kw)


def set_scale(sc):
    global SC, H1, SUB, H2, BODY, SMALL, CELL, BIG, TILE_N, TILE_L, LBL
    SC = sc
    H1 = st("h1", 20, 26, GREEN)
    SUB = st("sub", 11, 16, GRAY)
    H2 = st("h2", 14, 20, GREEN, spaceBefore=4, spaceAfter=8)
    BODY = st("b", 12.5, 21)
    SMALL = st("s", 10, 15, GRAY)
    CELL = st("c", 11.5, 18)
    BIG = st("big", 15, 22, ACCENT)
    TILE_N = st("tn", 26, 30, GREEN, alignment=1)
    TILE_L = st("tl", 11.5, 16, GRAY, alignment=1)
    LBL = st("lbl", 12, 20, GREEN)


set_scale(1.0)


def IMG(path, ratio):
    """図。幅は本文の幅（倍率が1未満のときは少し小さく）、高さは ratio（高さ÷幅）で決める。"""
    w = WIDTH * IMK
    return Image(path, width=w, height=w * ratio)


RED = "#c62828"


def em(text):
    """**…** で囲んだ箇所（結論と決め手の数字）を赤い太字にする。"""
    return re.sub(r"\*\*(.+?)\*\*", lambda m: f'<font color="{RED}"><b>{m.group(1)}</b></font>', esc(text))


# 読む負荷を下げるための、文の長さの目安（字）。超えたら main() が知らせる。
LIMITS = {"verdict.text": 130, "hitokoto": 90, "summary": 60, "last_week": 80, "kind": 40, "what": 130, "bottleneck": 130,
          "home": 150, "home_why": 80, "weak.text": 90, "next.why": 80, "next.know": 50, "next.how": 90, "next.sign": 50,
          "sonotsugi": 60, "follow.text": 70, "shift.text": 130}


def too_long(analysis):
    out = []

    def chk(key, where, text):
        n = len(str(text or "").replace("**", ""))
        if n > LIMITS[key]:
            out.append(f"{where}：{n}字（目安 {LIMITS[key]}字まで）")
    chk("verdict.text", "verdict.text", (analysis.get("verdict") or {}).get("text"))
    chk("shift.text", "shift.text", (analysis.get("shift") or {}).get("text"))
    for i, h in enumerate(analysis.get("hitokoto") or []):
        chk("hitokoto", f"hitokoto[{i}]", h)
    for i, t in enumerate(analysis.get("tsumazuki") or []):
        for k in ("summary", "last_week", "kind", "what", "bottleneck", "home", "home_why"):
            chk(k, f"tsumazuki[{i}].{k}", t.get(k))
    for i, w in enumerate(analysis.get("weak") or []):
        chk("weak.text", f"weak[{i}].text", w.get("text"))
    for i, n_ in enumerate(analysis.get("next") or []):
        for k in ("why", "know", "how", "sign"):
            chk("next." + k, f"next[{i}].{k}", n_.get(k))
    for i, x in enumerate(analysis.get("sonotsugi") or []):
        chk("sonotsugi", f"sonotsugi[{i}]", x)
    for i, f in enumerate(analysis.get("follow") or []):
        chk("follow.text", f"follow[{i}].text", f.get("text"))
    return out


def esc(s):
    return (str(s or "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def GAP(h=12):
    return Spacer(1, h * SC)


def NOTE():
    return Paragraph("※記録（問題文・選択肢・選んだ答え）から描いたイメージ図。アプリの画面そのものではない。"
                     "緑＝正解、オレンジ＝選んだ答え。", SMALL)


def SECTION():
    """大きな区切り。ページの残りが少なければ次のページから始め、そうでなければ空きを入れて続ける。"""
    return [CondPageBreak(70 * mm), GAP(22)]


def box(flow, bg, border):
    t = Table([[flow]], colWidths=[WIDTH])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 1.2, border),
                           ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                           ("TOPPADDING", (0, 0), (-1, -1), 10 * SC), ("BOTTOMPADDING", (0, 0), (-1, -1), 10 * SC)]))
    return t


def grid(rows, widths, extra=()):
    data = [[Paragraph(str(c).replace("\n", "<br/>"), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                           ("TOPPADDING", (0, 0), (-1, -1), 7 * SC), ("BOTTOMPADDING", (0, 0), (-1, -1), 7 * SC),
                           ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7)] + list(extra)))
    return t


def two_col(rows, left=48):
    """rows の右側は、呼ぶ側でエスケープ済みの文（<br/> などのタグを使える）。"""
    rows = [(a, b) for a, b in rows if b]
    if not rows:
        return GAP(1)
    data = [[Paragraph(f"<b>{esc(a)}</b>", st("tl2", 12, 20, GREEN)), Paragraph(b, BODY)] for a, b in rows]
    pad = (9 if left >= 48 else 6) * SC
    t = Table(data, colWidths=[left * mm, WIDTH - left * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad)]))
    return t


def tiles(items):
    cells = [[Paragraph(v, TILE_N), Spacer(1, 4), Paragraph(lab, TILE_L)] for v, lab in items]
    t = Table([cells], colWidths=[WIDTH / len(items)] * len(items))
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.8, LINE),
                           ("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 14 * SC), ("BOTTOMPADDING", (0, 0), (-1, -1), 14 * SC)]))
    return t


def pct(ok, n):
    return f"{round(100 * ok / n)}%" if n else "―"


def md(iso, dow=False):
    from datetime import date
    y, m, d = (int(x) for x in iso.split("-"))
    w = "（" + "月火水木金土日"[date(y, m, d).weekday()] + "）" if dow else ""
    return f"{m}/{d}{w}"


def short(fam):
    return fam.split(".", 1)[-1] if fam else ""


# ------------------------------------------------------------------ 図
def _save(fig, path):
    fig.tight_layout(pad=0.2)
    fig.savefig(path)
    plt.close(fig)


def _cube(ax, x, y, w, h, d):
    dx, dy = d * 0.6, d * 0.45
    ax.add_patch(Polygon([(x, y + h), (x + w, y + h), (x + w + dx, y + h + dy), (x + dx, y + h + dy)],
                         fc="#e9efed", ec="#333", lw=1.5))
    ax.add_patch(Polygon([(x + w, y), (x + w + dx, y + dy), (x + w + dx, y + h + dy), (x + w, y + h)],
                         fc="#d7e0dc", ec="#333", lw=1.5))
    ax.add_patch(Polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fc="#f3c9a8", ec="#333", lw=2))


def _cylinder(ax, x, y, w, h):
    from matplotlib.patches import Ellipse
    ax.add_patch(Rectangle((x, y), w, h, fc="#e9efed", ec="none"))
    ax.plot([x, x], [y, y + h], color="#333", lw=1.5)
    ax.plot([x + w, x + w], [y, y + h], color="#333", lw=1.5)
    ax.add_patch(Ellipse((x + w / 2, y + h), w, w * 0.35, fc="#e9efed", ec="#333", lw=1.5))
    ax.add_patch(Ellipse((x + w / 2, y), w, w * 0.35, fc="#f3c9a8", ec="#333", lw=2))


def _shape(ax, name, cx, cy, col, lw):
    if "円" == name:
        ax.add_patch(Circle((cx, cy), 0.9, fc="white", ec=col, lw=lw))
    elif name.startswith("正方形"):
        ax.add_patch(Rectangle((cx - 0.9, cy - 0.9), 1.8, 1.8, fc="white", ec=col, lw=lw))
    elif name.startswith("長方形"):
        ax.add_patch(Rectangle((cx - 1.3, cy - 0.65), 2.6, 1.3, fc="white", ec=col, lw=lw))
    elif name.startswith("三角形"):
        ax.add_patch(Polygon([(cx - 1.0, cy - 0.8), (cx + 1.0, cy - 0.8), (cx, cy + 0.95)], fc="white", ec=col, lw=lw))
    else:
        return False
    return True


def draw_left(ax, family, params):
    """問題の図（左側、x=0〜4.6）を描く。描けた種類なら True。"""
    f, p = short(family), params or {}
    import math
    if f == "rectangle_test" and p.get("b") and p.get("h"):
        b, h, sk = float(p["b"]), float(p["h"]), float(p.get("skew") or 0)
        sc = 3.4 / max(b + abs(sk), h)
        x0, y0 = 0.5, 1.2
        pts = [(x0, y0), (x0 + b * sc, y0), (x0 + (b + sk) * sc, y0 + h * sc), (x0 + sk * sc, y0 + h * sc)]
        ax.add_patch(Polygon(pts, fc="#f3c9a8", ec="#333", lw=2))
        ax.text((pts[0][0] + pts[1][0]) / 2, y0 - 0.45, f"{p['b']:g}", ha="center", fontsize=FS)
        ax.text(pts[1][0] + 0.35, y0 + h * sc / 2, f"{p['h']:g}", va="center", fontsize=FS)
        return True
    if f == "equal_sides" and len(p.get("lengths") or []) == 3:
        a, b, c = (float(v) for v in p["lengths"])  # 底辺 c、左の辺 a、右の辺 b
        cosA = (a * a + c * c - b * b) / (2 * a * c) if a * c else 0
        cosA = max(-1, min(1, cosA))
        px, py = a * cosA, a * math.sqrt(1 - cosA * cosA)
        sc = 3.6 / max(c, px, py, 1)
        P = [(0.5, 1.0), (0.5 + c * sc, 1.0), (0.5 + px * sc, 1.0 + py * sc)]
        ax.add_patch(Polygon(P, fc="#f3c9a8", ec="#333", lw=2))
        mid = lambda u, v: ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)
        for (u, v), t, d in [((P[0], P[1]), c, (0, -0.45)), ((P[0], P[2]), a, (-0.45, 0)), ((P[1], P[2]), b, (0.45, 0))]:
            m = mid(u, v)
            ax.text(m[0] + d[0], m[1] + d[1], f"{t:g}", ha="center", va="center", fontsize=FS)
        return True
    if f == "block_view" and p.get("heights"):
        H = p["heights"]
        n = len(H)
        s = 3.6 / max(n, 1)
        for r, row in enumerate(H):
            for c, v in enumerate(row):
                x, y = 0.5 + c * s, 1.4 + (n - 1 - r) * s
                ax.add_patch(Rectangle((x, y), s, s, fc="#dbe7f6" if v else "white", ec=BL, lw=1.2))
                if v:
                    ax.text(x + s / 2, y + s / 2, str(v), ha="center", va="center", fontsize=FS)
        ax.text(2.3, 1.4 + n * s + 0.35, "上から見た図（数字は高さ）", ha="center", fontsize=FS - 6)
        side = {"front": (2.3, 0.55, "↑ " + (p.get("label") or "手前") + "から見る"),
                "right": (4.75, 1.4 + n * s / 2, "← " + (p.get("label") or "右"))}
        if p.get("view") in side:
            x, y, t = side[p["view"]]
            ax.text(x, y, t, ha="center", fontsize=FS - 4, color=O)
        return True
    if f == "tile_compare" and p.get("cellsA") and p.get("cellsB"):
        for k, (lab, cells, ox) in enumerate([("A", p["cellsA"], 0.3), ("B", p["cellsB"], 2.7)]):
            s = 0.5
            for cx, cy in cells:
                ax.add_patch(Rectangle((ox + cx * s, 4.4 - cy * s), s, s, fc="#f3c9a8", ec="#333", lw=1))
            ax.text(ox + 0.5, 5.4, lab, fontsize=FS, ha="center")
        return True
    return False


_DRAWN = set()


def cached(fn):
    def wrap(path, *a):
        if path in _DRAWN and os.path.exists(path):
            return True
        r = fn(path, *a)
        _DRAWN.add(path)
        return r
    return wrap


def card_choices(path, group, solid=None):
    """選択肢を並べ、正解に◯、選んだ答えに×（回数）を付ける。左に問題の図（描ける種類だけ）。"""
    q = group[0]
    choices = [c["text"] for c in (q.get("choices") or [])]
    order = ["円", "正方形", "長方形（正方形をのぞく）", "三角形"]
    if solid:
        choices = [c for c in order if c in choices] + [c for c in choices if c not in order]
    chosen = Counter(e["chosen_text"] for e in group)
    correct = q.get("correct_text")
    n = max(len(choices), 1)
    shapes = solid is not None and all(c in order for c in choices)
    left = bool(solid) or short(q.get("family")) in ("rectangle_test", "equal_sides", "block_view", "tile_compare")
    tall = shapes or left
    fig, ax = plt.subplots(figsize=(10, 3.6 if tall else 2.8), dpi=200)
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 7.2 if tall else 5.6)
    ax.set_aspect("equal")
    ax.axis("off")
    x0, span = 0.6, 19.0
    if not solid and draw_left(ax, q.get("family"), q.get("params")):
        x0, span = 6.0, 14.0
    if solid:
        if solid == "cylinder":
            _cylinder(ax, 0.8, 2.6, 2.6, 2.4)
        elif solid == "cuboid":
            _cube(ax, 0.4, 2.6, 3.4, 1.6, 1.4)
        else:
            _cube(ax, 0.6, 2.4, 2.6, 2.6, 2.0)
        ax.add_patch(FancyArrowPatch((1.9, 2.3), (1.9, 1.5), arrowstyle="-|>", mutation_scale=18, color="#555", lw=1.5))
        ax.add_patch(Rectangle((0.2, 0.3), 4.2, 1.1, fc="white", ec="#888", lw=1.5))
        ax.text(2.3, 0.85, "紙", ha="center", va="center", fontsize=FS, color="#666")
        x0, span = 6.0, 14.0
    step = span / n
    for i, name in enumerate(choices):
        cx = x0 + step * (i + 0.5)
        mark = "ok" if name == correct else "ng" if name in chosen else None
        col = G if mark == "ok" else O if mark == "ng" else "#777"
        lw = 3.5 if mark else 1.8
        label = name.replace("（正方形をのぞく）", "")
        if shapes and _shape(ax, label, cx, 4.6, col, lw):
            ty = 2.85
        else:
            fs = FS if len(label) <= 6 else FS - 6
            label = label.replace("（", "\n（") if len(label) > 7 else label
            ax.text(cx, 3.6, label, ha="center", va="center", fontsize=fs, color=col,
                    bbox=dict(boxstyle="round,pad=0.5", fc="white", ec=col, lw=lw))
            ty = 3.6
        if shapes:
            ax.text(cx, ty, label, ha="center", va="center", fontsize=FS, color=col)
        elif "\n" in label:
            ty -= 0.35
        sub = "◯ 正解" if mark == "ok" else (f"× 選んだ（{chosen[name]}回）" if mark == "ng" else "")
        if sub:
            ax.text(cx, ty - 1.15, sub, ha="center", va="center", fontsize=FS - 3, color=col)
    _save(fig, path)


def _board(ax, ox, oy, cands, n, s):
    ax.add_patch(Rectangle((ox - (n + .5) * s, oy - (n + .5) * s), (2 * n + 1) * s, (2 * n + 1) * s,
                           fc="#dbe7f6", ec=BL, lw=1.5))
    for k in range(-n, n + 2):
        ax.plot([ox + (k - .5) * s] * 2, [oy - (n + .5) * s, oy + (n + .5) * s], color="#b9cde8", lw=.8)
        ax.plot([ox - (n + .5) * s, ox + (n + .5) * s], [oy + (k - .5) * s] * 2, color="#b9cde8", lw=.8)
    ax.add_patch(Circle((ox, oy), .12, color="black"))
    return {lab: (ox + c[0] * s, oy - c[1] * s) for lab, c in zip("ABCD", cands)}


def _labels(ax, pos, star, ans=None, picks=()):
    for lab, (x, y) in pos.items():
        col = G if lab == ans else O if lab in picks else "#555"
        hl = lab == ans or lab in picks
        ax.add_patch(Circle((x, y), .36, fc="white", ec=col, lw=3 if hl else 1.4, zorder=3))
        ax.text(x, y, lab, ha="center", va="center", fontsize=FS, color=col, zorder=4)
    if star in pos:
        x, y = pos[star]
        ax.text(x + .38, y + .38, "★", fontsize=FS + 6, color="#e0a800", ha="center", va="center", zorder=5)


def _arrow(ax, a, b, col, dashed=False, rad=-0.45):
    ax.add_patch(FancyArrowPatch(a, b, connectionstyle=f"arc3,rad={rad}", arrowstyle="-|>", mutation_scale=22,
                                 color=col, lw=3, linestyle="--" if dashed else "-", zorder=2, shrinkA=16, shrinkB=16))


TURN_NAMES = {0: "回していない", 1: "時計回りに4分の1", 2: "半回転", 3: "反対向きに4分の1"}


def turn_info(q):
    """grid_turn の問題について、★の位置（A〜D）、各選択肢が何回分の4分の1回転か、正しい回転数を返す。"""
    p = q.get("params") or {}
    mark, cands = p.get("mark"), p.get("candidates")
    if not mark or not cands or len(cands) != 4:
        return None
    pts = [tuple(mark)]
    for _ in range(3):  # 画面の座標（下が＋）で時計回り：(x, y) → (−y, x)
        x, y = pts[-1]
        pts.append((-y, x))
    k_of = {}
    for lab, c in zip("ABCD", cands):
        if tuple(c) in pts:
            k_of[lab] = pts.index(tuple(c))
    prompt = q.get("prompt") or ""
    k = 3 if "4分の3" in prompt else 2 if "半回転" in prompt else 1 if "4分の1" in prompt else None
    star = next((lab for lab, kk in k_of.items() if kk == 0), None)
    if k is None or star is None or len(k_of) != 4:
        return None
    return {"star": star, "k_of": k_of, "k": k, "cands": cands}


def card_turn(path, group):
    q = group[0]
    info = turn_info(q)
    if not info:
        return False
    k_of, k, star = info["k_of"], info["k"], info["star"]
    by_k = {v: lab for lab, v in k_of.items()}
    ans = by_k[k]
    chosen = Counter(e["chosen_text"] for e in group)
    n = max(max(abs(v) for v in c) for c in info["cands"])
    s = 1.45 if n == 1 else 0.9 if n == 2 else 0.7
    fig, ax = plt.subplots(figsize=(10, 3.7), dpi=200)
    ax.set_xlim(0, 21)
    ax.set_ylim(0, 7.8)
    ax.set_aspect("equal")
    ax.axis("off")
    path_txt = "→".join(by_k[i] for i in range(k + 1))
    heads = [("子どもが見た図", "#222", f"★はいま{star}"), ("正しい動き", G, f"{path_txt}（正解{ans}）"),
             ("選んだ答え", O, "・".join(chosen) + " を選んだ")]
    for j, (h, c, cap) in enumerate(heads):
        cx = 3.5 + j * 7.0
        ax.text(cx, 7.3, h, ha="center", va="center", fontsize=FS + 2, color=c)
        pos = _board(ax, cx, 4.0, info["cands"], n, s)
        if j == 0:
            _labels(ax, pos, star)
        elif j == 1:
            _labels(ax, pos, star, ans=ans)
            for i in range(k):
                _arrow(ax, pos[by_k[i]], pos[by_k[i + 1]], G)
        else:
            _labels(ax, pos, star, picks=list(chosen))
            for lab in chosen:
                kk = k_of.get(lab, 0)
                if kk == 3:
                    _arrow(ax, pos[star], pos[lab], O, dashed=True, rad=0.45)
                elif kk == 1:
                    _arrow(ax, pos[star], pos[lab], O, dashed=True)
                elif kk == 2:
                    _arrow(ax, pos[star], pos[by_k[1]], O, dashed=True)
                    _arrow(ax, pos[by_k[1]], pos[lab], O, dashed=True)
        ax.text(cx, 0.55, cap, ha="center", va="center", fontsize=FS, color=c)
    _save(fig, path)
    return True


card_choices = cached(card_choices)
card_turn = cached(card_turn)


def chosen_line(group, family):
    """選んだ答えの内訳（回数の多い順）を1行の文にする。"""
    q = group[0]
    cnt = Counter(e["chosen_text"] for e in group).most_common()
    if short(family) == "grid_turn":
        info = turn_info(q)
        if info:
            return "　／　".join(f"{lab}（{c}回）＝{TURN_NAMES.get(info['k_of'].get(lab), '')}" for lab, c in cnt)
    return "　／　".join(f"「{esc(t)}」（{c}回）" for t, c in cnt) + f"　→ 正解は「{esc(q.get('correct_text'))}」"


# ------------------------------------------------------------------ 集計
# 2026-12-21：学年別チャレンジ（小3〜小6の単元・まとめテスト）。report.json の grade_labels で表示名にする。
GRADE_LABELS = {}


def is_grade(d):
    return d in GRADE_LABELS


def level_name(d):
    return LEVEL_NAMES.get(d) or GRADE_LABELS.get(d) or d


def suken_table(skills):
    by = {short(s["family"]): s for s in skills}
    rows, here = [], None
    for lvl, fams in SUKEN:
        good, mid, weak = [], [], []
        for f in fams:
            s = by.get(f)
            if not s or (s.get("recent15_n") or 0) < MIN_N:
                continue
            r = s["recent15_ok"] / s["recent15_n"]
            (good if r >= GOOD else weak if r < WEAK else mid).append(s.get("label") or f)
        rows.append((lvl, good, mid, weak))
        if here is None and weak and not lvl.endswith("土台"):
            here = lvl
    return rows, here


def state_of(fam, data):
    """前提1つの学習の状態。fam は "bridge_rect"・"geometry.bridge_rect"・"calc.kuku" のどれでもよい。"""
    key = short(fam) if not str(fam).startswith("calc.") else fam
    if key.startswith("calc."):
        s = next((c for c in data.get("calc") or [] if c.get("key") == key[5:]), None)
        label = CALC_LABELS.get(key, key)
    else:
        s = next((x for x in data.get("skills") or [] if short(x["family"]) == key), None)
        u = next((x for x in data.get("unseen") or [] if short(x["family"]) == key), None)
        label = (s or u or {}).get("label") or key
    n15 = (s or {}).get("recent15_n") or 0
    if not s or not n15:
        return {"key": key, "label": label, "judge": "unseen", "text": JUDGE["unseen"]}
    ok15 = s.get("recent15_ok") or 0
    r = ok15 / n15
    judge = "few" if n15 < MIN_N else "good" if r >= GOOD else "weak" if r < WEAK else "mid"
    text = f"{JUDGE[judge]}（直近{n15}回中{ok15}回正解"
    if s.get("recent5_n") and n15 > 5:
        text += f"・直近5回は{s['recent5_ok']}回"
    if s.get("last_at"):
        text += f"・最後は{md(s['last_at'])}"
    return {"key": key, "label": label, "judge": judge, "text": text + "）", "n15": n15, "ok15": ok15,
            "last_at": s.get("last_at")}


def prereq_chain(fam, data, given=None, depth=0, seen=None):
    """前提を遡った一覧 [(深さ, 状態, なぜ必要か)]。できていない前提だけ、さらにその前提へ遡る（3段まで）。
    given（analysis.json の prereq）があれば1段目はそれを使い、なければ PREREQ を使う。"""
    seen = seen if seen is not None else {short(fam)}
    if given:
        pairs = [(str(g.get("family") or ""), g.get("why") or "") for g in given if g.get("family")]
    else:
        pairs = PREREQ.get(short(fam)) or []
    out = []
    for pf, why in pairs:
        st_ = state_of(pf, data)
        if st_["key"] in seen:
            continue
        seen.add(st_["key"])
        out.append((depth, st_, why))
        # 1段目はできていなければ遡る。2段目からは「弱い」ものだけ遡る（表が長くなりすぎないように）。
        if depth < 2 and (st_["judge"] == "weak" or (depth == 0 and st_["judge"] != "good")):
            out += prereq_chain(st_["key"], data, None, depth + 1, seen)
    return out


def bottlenecks(chain):
    """遡った中で、いちばん手前のつまずき：できていない前提のうち、その先（さらに前提）にできていないものがないもの。"""
    out = []
    for i, (d, st_, _) in enumerate(chain):
        if st_["judge"] == "good":
            continue
        deeper = []
        for d2, s2, _ in chain[i + 1:]:
            if d2 <= d:
                break
            deeper.append(s2)
        if not any(s2["judge"] != "good" for s2 in deeper):
            out.append(st_)
    return out


def short_state(st_):
    if st_["judge"] in ("unseen",):
        return JUDGE["unseen"]
    return f"{JUDGE[st_['judge']]}（{st_['n15']}回中{st_['ok15']}回）"


def prereq_table(chain):
    """コンパクトな表：できていない前提だけを行にし、できている前提は下の1行にまとめる。"""
    rows = [["もとになる内容（なぜ必要か）", "アプリでの状態"]]
    style = []
    good = []
    for d, st_, why in chain:
        if st_["judge"] == "good":
            good.append(f"{st_['label']}（{st_['n15']}回中{st_['ok15']}回）")
            continue
        rows.append([("　" * d + ("└ " if d else "")) + f"<b>{esc(st_['label'])}</b>"
                     + (f"<font size='{9.5 * SC:.1f}' color='#6b7a75'>　{esc(why)}</font>" if why and d == 0 else ""),
                     esc(short_state(st_))])
        col = {"mid": colors.HexColor("#8a6d1a"), "weak": ACCENT}.get(st_["judge"], GRAY)
        style.append(("TEXTCOLOR", (1, len(rows) - 1), (1, len(rows) - 1), col))
    out = []
    if len(rows) > 1:
        out.append(grid(rows, [WIDTH - 52 * mm, 52 * mm], extra=style))
    if good:
        out += [GAP(3), Paragraph(f"<font color='#247968'><b>できている：</b></font>" + esc("、".join(good)), CELL)]
    return out


def trend_of(fam, data):
    """先週→今週の誤答（最初の答え）。返り値：tr＝up / down / flat / new（先週は出題なし）/ none（今週は出題なし）/ few（数が少なく比べられない）。
    増減は、解いた数にたいする誤答の割合で見る（解いた数が週でちがうため）。"""
    s = next((x for x in data.get("skills") or [] if short(x["family"]) == short(fam)), None) or {}
    pn, tn = s.get("prev_n") or 0, s.get("this_n") or 0
    pe, te = pn - (s.get("prev_ok") or 0), tn - (s.get("this_ok") or 0)
    num = f"先週 {pn}問中{pe}回 → 今週 {tn}問中{te}回"
    if not pn and not tn:
        tr, num = "none", "先週も今週も出題なし"
    elif not pn:
        tr, num = "new", f"先週は出題なし → 今週 {tn}問中{te}回"
    elif not tn:
        tr, num = "none", f"先週 {pn}問中{pe}回 → 今週は出題なし"
    elif min(pn, tn) < 3:
        tr = "few"
    elif max(pe, te) < 2:
        tr = "flat"
    else:
        p, t = pe / pn, te / tn
        # 割合が25%以上、かつ15ポイント以上動いたときだけ「増えた・減った」とする（数が少ない週のゆれを除く）。
        tr = "flat" if abs(t - p) < 0.15 else "down" if t <= p * 0.75 else "up" if (t >= p * 1.25 or p == 0) else "flat"
    return {"tr": tr, "num": num, "prev_n": pn, "prev_err": pe, "this_n": tn, "this_err": te}


def last_item(fam, data):
    """先週のレポートで同じ種類をつまずきに取り上げていれば、その項目（gap・how・taught_on）。"""
    for x in (data.get("last_report") or {}).get("items") or []:
        if short(str(x.get("family") or "")) == short(fam):
            return x
    return None


def history(fam, data):
    """先週とくらべた文と、対策の段階（first / next / alt）。増えているときは、そのことを最初に書く。"""
    tr = trend_of(fam, data)
    last = last_item(fam, data)
    num = tr["num"]
    taught = f"みまもりに{md(last['taught_on'])}「教えた」の記録があります" if last and last.get("taught_on") else ""
    if last:
        if tr["tr"] == "down":
            return "next", (f"先週のレポートでも取り上げたつまずきです。まちがいは「{num}」に減っており、"
                            "おうちでの取り組みの効果が出ている可能性があります" + (f"（{taught}）" if taught else "")
                            + "。今週は次の段階に進みます。"), tr
        if tr["tr"] == "up":
            tail = (f"{taught}が、先週のやり方だけでは足りない可能性があるので、やり方を変えます。" if taught else
                    "みまもりに「教えた」の記録がまだありません。先週の内容に取り組めたかを確かめたうえで、やり方を見直します。")
            return "alt", f"先週より増えています（{num}）。先週のレポートでも取り上げたつまずきです。{tail}", tr
        if tr["tr"] == "flat":
            return "alt", (f"先週のレポートでも取り上げ、ほぼ変わっていません（{num}）。" + (f"{taught}。" if taught else "")
                           + "やり方を変えてみます。"), tr
        return "first", f"先週のレポートでも取り上げました（{num}）。数が少なく、増減はまだ比べられません。", tr
    text = {"up": f"先週より増えています（{num}）。", "down": f"先週より減っています（{num}）。",
            "flat": f"先週とほぼ同じです（{num}）。", "new": f"今週はじめて出た内容です（{num}）。",
            "few": f"{num}。数が少なく、増減はまだ比べられません。", "none": ""}[tr["tr"]]
    return "first", text, tr


def home_done(data):
    """先週のレポートの課題（親と学習しようリストに入れた項目）が、今週の期間内に実行されたか。
    返り値：(出した件数, 教えた件数, 教えた記録のない項目の名前)。実行＝みまもりの「教えた」の記録。"""
    items = (data.get("last_report") or {}).get("items") or []
    end = data.get("period_end") or "9999"
    done = [x for x in items if x.get("taught_on") and x["taught_on"] <= end]
    rest = [re.sub(r"^土台：", "", str(x.get("gap") or "")) for x in items if x not in done and not x.get("dismissed")]
    return len(items), len(done), rest


def foundation_items(data, analysis, items):
    """親と学習しようリストに入れる「土台の問題」。つまずきごとに、analysis の home_units（アプリで先に解く種類）、
    なければ遡っていちばん手前のつまずき（2つまで）。全体で3つまで。問題は report.json の samples から1問ずつ。"""
    samples = data.get("samples") or {}
    skip = {short(i["family"]) for i in items}
    out = []
    for it in items:
        chain = prereq_chain(it["family"], data, it.get("prereq"))
        states = {s_["key"]: (s_, why) for _, s_, why in chain}
        fams = [short(str(f)) for f in it.get("home_units") or []] or [b["key"] for b in bottlenecks(chain)][:2]
        for f in fams:
            smp = samples.get(f)
            if not smp or f in skip or f.startswith("calc.") or len(out) >= 3:
                continue
            skip.add(f)
            s_, why = states.get(f) or (state_of(f, data), "")
            how = (f"「{it['title']}」のもとになる内容です" + (f"（{why}）" if why else "") + f"。アプリの記録：{short_state(s_)}。"
                   "問題を一緒に解き、どう考えたかを子どもに説明させてから「教えた」を押します。"
                   "翌日の「きょうやること」の算数-復習に、同じ種類の問題が出ます。")
            out.append({"item_key": smp["question_id"], "question_id": smp["question_id"],
                        "unit": "図形・" + str(s_["label"]), "gap": f"土台：{s_['label']}（{it['title']}のもと）",
                        "prompt": smp.get("prompt") or "", "wrong": "（土台の確認）", "right": smp.get("right") or "",
                        "how": how, "at": f"{data.get('period_end')}T21:00:00+09:00"})
    return out


def follow_rows(data, analysis, items):
    """先週のレポートのつまずきのうち、今週のつまずきに入らなかったもののその後。"""
    shown = {short(i["family"]) for i in items}
    given = {short(str(f.get("family") or "")): f.get("text") for f in analysis.get("follow") or []}
    rows = []
    for x in (data.get("last_report") or {}).get("items") or []:
        fam = short(str(x.get("family") or ""))
        if not fam or fam in shown:
            continue
        tr = trend_of(fam, data)
        taught = f"（みまもりに{md(x['taught_on'])}「教えた」の記録あり）" if x.get("taught_on") else "（教えた記録なし＝未実施）"
        auto = {"down": f"まちがいは「{tr['num']}」に減りました。おうちでの取り組みの効果が出ている可能性があります{taught}。",
                "up": f"増えています（{tr['num']}）。先週の取り組みを続けてください{taught}。",
                "flat": f"ほぼ変わっていません（{tr['num']}）。先週の取り組みを続けてください{taught}。",
                "none": f"{tr['num']}。変化はまだ確かめられていません{taught}。",
                "few": f"{tr['num']}。数が少なく、増減はまだ比べられません{taught}。",
                "new": f"{tr['num']}{taught}。"}[tr["tr"]]
        rows.append((x.get("gap") or state_of(fam, data)["label"], given.get(fam) or auto))
    return rows


def print_prereq(data):
    """--prereq：今週2回以上間違えた種類ごとに、前提を遡った状態を表示する（analysis.json を書く前の確認用）。"""
    by = Counter(e["family"] for e in data.get("errors") or [])
    last = data.get("last_report")
    if last is None:
        print("【先週のレポート】last_report がありません（データ取得のSQLを確認）\n")
    else:
        print(f"【先週のレポート（{last.get('report_key')}）で取り上げたつまずき】" + ("" if last.get("items") else "なし"))
        for x in last.get("items") or []:
            tr = trend_of(str(x.get("family")), data)
            print(f"  - {x.get('gap')}（{x.get('family')}）：{tr['num']}［{TREND_NOTE.get(tr['tr'], tr['tr'])}］"
                  f"／教えた記録：{x.get('taught_on') or 'なし'}／先週の教え方：{x.get('how')}")
        if last.get("home_log"):
            print("  家庭での取り組みの記録（前週水曜〜今週火曜）：" + "、".join(
                f"{h.get('gap')}（{'教えた ' + h['taught_on'] if h.get('taught_on') else '解けた ' + str(h.get('solved_on'))}）"
                for h in last["home_log"]))
        print()
    labels = {e["family"]: e.get("label") for e in data.get("errors") or []}
    for fam, n in by.most_common():
        if n < 2:
            continue
        own = state_of(fam, data)
        stage, htext, _ = history(fam, data)
        print(f"   先週とくらべて：{htext or '（比べる記録なし）'}［対策の段階：{stage}］")
        print(f"■ {labels.get(fam) or short(fam)}（{fam}）今週の誤答{n}回／{own['text']}")
        chain = prereq_chain(fam, data)
        if not chain:
            print("   （PREREQ に前提の登録なし。skills・unseen の definition を見て、analysis.json の prereq に書く）")
        for d, st_, why in chain:
            print("   " + "    " * d + f"- {st_['label']}（{st_['key']}）：{st_['text']}／必要な理由：{why}")
        bn = bottlenecks(chain)
        if bn:
            print("   → いちばん手前のつまずき：" + "、".join(f"{b['label']}（{JUDGE[b['judge']]}）" for b in bn))
        print()


MARK = {2: "○", 1: "△", 0: "×"}
# 観点の平均点（○＝2・△＝1・×＝0）から全体の判定を決める。きびしめ：ほとんどが○でないと「効果が出ている」にしない。
VERDICTS = [(1.6, "効果が出ている"), (1.2, "一部は効果が出ている"), (0.6, "効果はまだ見えない"), (0.0, "見直しが必要")]


def week_review(data):
    """今週の取り組みに意味があったかを、数字だけで観点ごとに判定する（きびしめ）。
    返り値：([(観点, 今週の事実, 2/1/0)], 全体の判定)。2＝○、1＝△、0＝×。"""
    summ = data.get("summary") or {}
    this, prev = summ.get("this") or {}, summ.get("prev") or {}
    grades = data.get("grade_labels") or {}
    lv = [L for L in data.get("levels") or [] if L["diff"] in LEVEL_NAMES]
    rows = []
    # 1) 量
    tn, pn, td, pd_ = this.get("answers") or 0, prev.get("answers") or 0, this.get("days") or 0, prev.get("days") or 0
    if pn:
        m = 2 if (td >= pd_ - 1 and tn >= pn * 0.8) else 0 if (tn < pn * 0.5 or td <= pd_ - 3) else 1
        rows.append(("量", f"{td}日・{tn}問（先週 {pd_}日・{pn}問）", m))
    # 2) レベル（解いた問題の級が上がったか）
    names = list(OrderedDict.fromkeys(LEVEL_NAMES.values()))
    rank = {d: names.index(n) for d, n in LEVEL_NAMES.items()}

    def spread(key):
        c = Counter()
        for L in lv:
            c[LEVEL_NAMES[L["diff"]]] += L.get(key) or 0
        tot = sum(c.values())
        avg = sum(names.index(n) * v for n, v in c.items()) / tot if tot else None
        return avg, "・".join(f"{n}{c[n]}問" for n in names if c[n])
    at, tt = spread("this_n")
    ap, tp = spread("prev_n")
    if at is not None and ap is not None:
        m = 2 if at - ap >= 0.3 else 0 if at - ap <= -0.3 else 1
        word = {2: "級が上がった", 1: "級は同じ", 0: "級が下がった"}[m]
        rows.append(("レベル", f"{word}：{tt}（先週 {tp}）", m))
    # 3) 正確さ（同じ級どうしで比べる。新しい級は、できている目安85%・弱い目安70%で見る）
    same = [L for L in lv if (L.get("this_n") or 0) >= 10 and (L.get("prev_n") or 0) >= 10]
    new = [L for L in lv if (L.get("this_n") or 0) >= 10 and (L.get("prev_n") or 0) < 10]
    parts, marks = [], []
    if same:
        t = sum(L["this_ok"] for L in same) / sum(L["this_n"] for L in same)
        p_ = sum(L["prev_ok"] for L in same) / sum(L["prev_n"] for L in same)
        marks.append(2 if t - p_ >= 0.05 else 0 if t - p_ <= -0.05 else 1)
        nm = "・".join(dict.fromkeys(LEVEL_NAMES[L["diff"]] for L in same))
        parts.append(f"先週と同じ級（{nm}）は{round(t * 100)}%（先週{round(p_ * 100)}%）で"
                     + {2: "上がった", 1: "横ばい", 0: "下がった"}[marks[-1]])
    for L in sorted(new, key=lambda L: rank[L["diff"]]):
        r = L["this_ok"] / L["this_n"]
        marks.append(2 if r >= GOOD else 1 if r >= WEAK else 0)
        parts.append(f"新しく解いた{LEVEL_NAMES[L['diff']]}は{round(r * 100)}%で、"
                     + ("できている目安（85%）に届いた" if r >= GOOD else "できている目安（85%）に届いていない"))
    if parts:
        rows.append(("正確さ", "。".join(parts), min(marks)))
    # 4) 定着（一度まちがえた問題を、別の日に解いた最初の答え。その場の解き直しは数えない）
    by_q = OrderedDict()
    for a in sorted(data.get("answers") or [], key=lambda a: a.get("at") or ""):
        by_q.setdefault(a.get("question_id"), []).append(a)
    n_re = ok_re = 0
    for seq in by_q.values():
        for i, a in enumerate(seq):
            if not a.get("ok"):
                later = [b for b in seq[i + 1:] if (b.get("at") or "")[:5] != (a.get("at") or "")[:5]]
                if later:
                    n_re += 1
                    ok_re += 1 if later[0].get("ok") else 0
                break
    if n_re >= 3:
        r = ok_re / n_re
        rows.append(("定着", f"一度まちがえた問題を別の日にもう一度解いた{n_re}問のうち、最初の答えで正解は{ok_re}問", 2 if r >= 0.7 else 1 if r >= 0.5 else 0))
    # 5) 弱点への取り組み（先週のレポートのつまずきと、数検の表で「弱い」項目を、今週解いたか）
    skills = {short(x["family"]): x for x in data.get("skills") or []}
    targets = OrderedDict()
    for x in (data.get("last_report") or {}).get("items") or []:
        targets[short(str(x.get("family") or ""))] = x.get("gap")
    for _, fams in SUKEN:
        for f in fams:
            x = skills.get(f)
            if x and (x.get("recent15_n") or 0) >= MIN_N and not x.get("this_n") and x["recent15_ok"] / x["recent15_n"] < WEAK:
                targets.setdefault(f, x.get("label") or f)
            elif x and (x.get("this_n") or 0) and (x.get("prev_n") or 0) >= MIN_N and x["prev_ok"] / x["prev_n"] < WEAK:
                targets.setdefault(f, x.get("label") or f)
    targets.pop("", None)
    if targets:
        done = [f for f in targets if (skills.get(f) or {}).get("this_n")]
        q = sum(skills[f]["this_n"] for f in done)
        m = 2 if len(done) == len(targets) else 1 if len(done) * 2 >= len(targets) else 0
        rest = [targets[f] for f in targets if f not in done]
        rows.append(("弱点への取り組み", f"先週のつまずき・弱い項目{len(targets)}個のうち、今週解いたのは{len(done)}個（{q}問）"
                     + (f"。解いていない：{'、'.join(str(r) for r in rest[:4])}" if rest else ""), m))
    # 6) 家庭での実行（先週のレポートの課題を、みまもりで「教えた」にしたか）
    n_all, n_done, rest = home_done(data)
    if n_all:
        m = 2 if n_done == n_all else 1 if n_done * 2 >= n_all else 0
        rows.append(("家庭での実行", f"先週の課題{n_all}件のうち、教えた記録は{n_done}件"
                     + (f"。未実施：{'、'.join(rest[:4])}" if rest else ""), m))
    score = sum(m for _, _, m in rows) / len(rows) if rows else None
    label = next((lab for th, lab in VERDICTS if score is not None and score >= th), None)
    return rows, label


FOCUS_TOP, FOCUS_CHANGED = 3, 0.3  # 先週いちばん解いた上位3単元。今週の解答数が先週の30%未満なら「学習内容が変化」


def focus_review(data, analysis=None):
    """先週いちばん解いた単元（skills の prev_n の上位3つ）の、今週の正答率とその評価（2027-01-01）。
    上位3単元の今週の解答数が先週の30%未満なら、正答率の評価はせず「先週とはかなり学習内容が変化しました」とだけ評価し、
    その変化が先週のレポート（last_report の課題）に沿ったものだったかの振り返り（analysis の shift.text、なければ自動の文）を付ける。
    それ以外は単元ごとに、両週とも5問以上解いたときだけ正答率を比べ、偶然の範囲をこえた差だけを「上がった／下がった」とする。
    戻り値：{"rows": [(単元, 先週, 今週, 評価)], "changed", "verdict", "shift", "short"}。先週の解答がないときは None。"""
    sk = [x for x in data.get("skills") or [] if (x.get("prev_n") or 0) > 0]
    if not sk:
        return None
    top = sorted(sk, key=lambda x: (-(x.get("prev_n") or 0), str(x.get("label"))))[:FOCUS_TOP]
    pn = sum(x["prev_n"] for x in top)
    tn = sum(x.get("this_n") or 0 for x in top)
    changed = tn < pn * FOCUS_CHANGED

    def cell(n, ok):
        return f"{n}問・正答率 {pct(ok, n)}" if n else "0問"

    rows = []
    for x in top:
        a, an = x.get("this_ok") or 0, x.get("this_n") or 0
        b, bn = x.get("prev_ok") or 0, x["prev_n"]
        if changed:
            ev = ""
        elif an < 5 or bn < 5:
            ev = "問題数が少なく比べられない"
        else:
            te, qe = an - a, bn - b
            m, n = te + qe, an + bn
            ex = an * m / n
            var = an * bn * m * (n - m) / (n * n * (n - 1)) if n > 1 else 0
            chi = (max(0.0, abs(te - ex) - 0.5) ** 2 / var) if var else 0.0
            diff = (a / an - b / bn) * 100
            if chi >= 2.71 and abs(diff) >= 5:
                ev = ("上がった" if diff > 0 else "下がった") + "（偶然では説明しにくい差）"
            elif abs(diff) >= 10:
                ev = ("上がった傾向" if diff > 0 else "下がった傾向") + "（問題数が少なく偶然の範囲）"
            else:
                ev = "変わらない（差は偶然の範囲）"
        rows.append((x.get("label") or short(x["family"]), cell(bn, b), cell(an, a), ev))
    first = top[0]
    short_ = f"{first.get('label')} 先週{first['prev_n']}問・{pct(first.get('prev_ok') or 0, first['prev_n'])}→今週{first.get('this_n') or 0}問"
    if changed:
        verdict = "先週とはかなり学習内容が変化しました"
        short_ += "（学習内容が変化）"
    else:
        verdict = f"上位{len(top)}単元を今週も解いています（先週{pn}問 → 今週{tn}問）"
        if first.get("this_n"):
            short_ += f"・{pct(first.get('this_ok') or 0, first['this_n'])}　評価：{rows[0][3]}"
    shift = None
    if changed:
        shift = ((analysis or {}).get("shift") or {}).get("text")
        if not shift:
            fams = {short(str(i.get("family") or "")) for i in (data.get("last_report") or {}).get("items") or []} - {""}
            all_n = sum(x.get("this_n") or 0 for x in data.get("skills") or [])
            in_n = sum(x.get("this_n") or 0 for x in data.get("skills") or [] if short(x["family"]) in fams)
            most = max(data.get("skills") or [], key=lambda x: x.get("this_n") or 0, default=None)
            if not fams:
                shift = "先週のレポートの課題の記録がないため、先週のレポートに沿った変化だったかは、まだ確かめられていません。"
            else:
                share = in_n / all_n if all_n else 0
                shift = (f"今週の{all_n}問のうち、先週のレポートの課題（{len(fams)}種類）の問題は{in_n}問（{round(share * 100)}%）です。"
                         + (f"今週いちばん多く解いたのは「{most.get('label')}」（{most.get('this_n')}問）で、" if most and most.get("this_n") else "")
                         + ("先週のレポートに沿った変化です。" if share >= 0.5 else "先週のレポートに沿った変化ではありません。"))
    return {"rows": rows, "changed": changed, "verdict": verdict, "shift": shift, "short": short_, "pn": pn, "tn": tn}


def pick_tsumazuki(data, analysis):
    errs = data.get("errors") or []
    by_fam = OrderedDict()
    for e in errs:
        by_fam.setdefault(e["family"], []).append(e)
    items = []
    for t in (analysis.get("tsumazuki") or [])[:3]:
        fam = t.get("family")
        if fam in by_fam:
            items.append(dict(t, errors=by_fam[fam]))
    if not items:  # 文章がないときは、今週の誤答が多い種類を上から2つ（2回以上）
        for fam, es in sorted(by_fam.items(), key=lambda kv: -len(kv[1]))[:2]:
            if len(es) >= 2:
                items.append({"family": fam, "title": es[0].get("label") or short(fam), "errors": es})
    return items


def group_by_question(errs):
    g = OrderedDict()
    for e in errs:
        g.setdefault(e.get("question_id"), []).append(e)
    return sorted(g.values(), key=lambda v: -len(v))


def tsumazuki_card(title, it, data, workdir, img_stem):
    """つまずき1つを、1枚の枠（問題と答え・先週から・原因・土台の状態・真の原因・おうちで）にまとめる。"""
    fam = it["family"]
    groups = group_by_question(it["errors"])
    g = groups[0]
    q = g[0]
    stage, htext, tr = history(fam, data)
    stage = it.get("stage") if it.get("stage") in STAGE_HEAD else stage
    # 問題と答え（形を選ぶ問題・回した図だけ、小さい図をつける）
    qa = [Paragraph(esc(q.get("prompt")) + f"<br/><font color='#c2571a'>{chosen_line(g, fam)}</font>", CELL)]
    w = (WIDTH - 30 * mm) * 0.72
    if short(fam) == "grid_turn" and turn_info(q):
        img = os.path.join(workdir, f"{img_stem}_0.png")
        card_turn(img, g)
        qa.append(Image(img, width=w, height=w * 0.37))
    elif short(fam) in ("solid_print", "rectangle_test", "equal_sides", "block_view", "tile_compare"):
        solid = (q.get("params") or {}).get("object") if short(fam) == "solid_print" else None
        img = os.path.join(workdir, f"{img_stem}_0.png")
        card_choices(img, g, solid)
        qa.append(Image(img, width=w, height=w * 0.36))
    rows = [("問題と答え", qa), ("先週から", Paragraph(esc(it.get("last_week") or htext), CELL))]
    cause = "　".join(x for x in (f"<b>{esc(it['kind'])}</b>" if it.get("kind") else "", esc(it.get("what"))) if x)
    if cause:
        rows.append(("原因", Paragraph(cause, CELL)))
    chain = prereq_chain(fam, data, it.get("prereq"))
    if chain:
        col = {"mid": "#8a6d1a", "weak": "#c2571a"}
        bad = [f"<font color='{col.get(s_['judge'], '#6b7a75')}'>{esc(s_['label'])}＝{esc(short_state(s_))}</font>"
               for _, s_, _ in chain if s_["judge"] != "good"]
        good = [f"{esc(s_['label'])}（{s_['n15']}回中{s_['ok15']}回）" for _, s_, _ in chain if s_["judge"] == "good"]
        txt = ("<b>できていない・未確認：</b>" + "、".join(bad) if bad else "") + ("<br/>" if bad and good else "") \
            + (f"<font color='#247968'><b>できている：</b>{'、'.join(good)}</font>" if good else "")
        rows.append(("土台の状態", Paragraph(txt, CELL)))
        bn = it.get("bottleneck")
        if not bn:
            b = bottlenecks(chain)
            bn = ("、".join(f"{x['label']}（{JUDGE[x['judge']]}）" for x in b) if b
                  else "土台はどれもできています。この内容そのものの練習が必要です。")
        rows.append(("真の原因", Paragraph(em(bn), CELL)))
    if it.get("home"):
        home = esc(it.get("home")) + (f"<br/><font color='#6b7a75'>理由：{esc(it['home_why'])}</font>" if it.get("home_why") else "")
        rows.append((STAGE_HEAD[stage].replace("おうちでできること", "おうちで").replace("（", "<br/>（"), Paragraph(home, CELL)))
    note = "・".join(x for x in (f"今週{len(it['errors'])}回", TREND_NOTE.get(tr["tr"])) if x)
    data_ = [[Paragraph(f"<b>{esc(title)}</b>　<font size='{10 * SC:.1f}'>{note}</font>", st("ch", 12.5, 18, colors.white)), ""]]
    data_ += [[Paragraph(f"<b>{a}</b>", st("cl", 11, 16, GREEN)), b] for a, b in rows]
    t = Table(data_, colWidths=[26 * mm, WIDTH - 26 * mm])
    t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), GREEN),
                           ("BOX", (0, 0), (-1, -1), 1, GREEN), ("LINEBELOW", (0, 1), (-1, -2), 0.4, LINE),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 5 * SC), ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * SC)]))
    return KeepTogether([t])


# ------------------------------------------------------------------ PDF
def build(data, analysis, out):
    workdir = os.path.dirname(os.path.abspath(out))
    stem = os.path.splitext(os.path.basename(out))[0]
    summ = data.get("summary") or {}
    this, prev = summ.get("this") or {}, summ.get("prev") or {}
    levels = {l["diff"]: l for l in data.get("levels") or []}
    GRADE_LABELS.clear()
    GRADE_LABELS.update(data.get("grade_labels") or {})
    grade_rows = sorted((levels[d] for d in levels if is_grade(d) and (levels[d].get("this_n") or levels[d].get("prev_n"))),
                        key=lambda L: level_name(L["diff"]))
    ps, pe = data["period_start"], data["period_end"]
    items = pick_tsumazuki(data, analysis)
    nums = "①②③④"

    # 正答率の「いちばん上の級」：今週30問以上解いたうち最も上の級（なければ最も多く解いた級）
    order = list(LEVEL_NAMES)
    cand = [d for d in order if (levels.get(d) or {}).get("this_n", 0) >= 30]
    if not cand:
        cand = sorted((d for d in levels if levels[d]["this_n"]), key=lambda d: -levels[d]["this_n"])[:1]
    top = cand[-1] if cand else None

    story = [Paragraph("算数 週次レポート", H1), GAP(2),
             Paragraph(f"今週：{md(ps, True)}〜{md(pe, True)}　／　前週：{md(data['prev_start'])}〜{md(data['prev_end'])}", SUB),
             GAP(16)]
    # 今週の数字（いちばん上に置く）
    story += [Paragraph("今週の数字", H2)]
    tl = [(f"{this.get('days', 0)}日", f"学習した日<br/>（前週 {prev.get('days', 0)}日）")]
    if top:
        L = levels[top]
        tl.append((pct(L["this_ok"], L["this_n"]),
                   f"{level_name(top)}の正答率<br/>（前週 {pct(L.get('prev_ok', 0), L.get('prev_n', 0))}）"))
    br = "・".join(f"{level_name(d)}{levels[d]['this_n']}" for d in order if (levels.get(d) or {}).get("this_n"))
    g_n = sum(L.get("this_n") or 0 for L in grade_rows)
    if g_n:
        br = (br + "・" if br else "") + f"学年別チャレンジ{g_n}"
    tl.append((f"{this.get('answers', 0)}問", f"解いた問題<br/>（{br}）" if br else "解いた問題"))
    story.append(tiles(tl))
    ex = data.get("excluded_night") or {}
    if ex.get("sessions"):
        story += [GAP(6), Paragraph(f"※お休みモードの時間帯（20時〜翌6時）に始めた{ex['sessions']}回（{ex.get('answers', 0)}問）は、"
                                    "保護者の確認とみなして除外しています。", SMALL)]
    hit = analysis.get("hitokoto") or []
    if not hit:
        hit = [f"今週は{this.get('days', 0)}日・{this.get('answers', 0)}問に取り組みました。"]
        if items:
            hit.append("つまずきは " + "・".join(f"「{esc(i['title'])}」" for i in items) + "。")
    review, v_label = week_review(data)
    vd = analysis.get("verdict") or {}
    v_label = vd.get("label") or v_label
    head = []
    if v_label:
        head = [Paragraph(f'<b>今週の取り組みの判定：<font color="{RED}">{esc(v_label)}</font></b>', BIG)]
        if vd.get("text"):
            head.append(Paragraph(em(vd["text"]), BODY))
        n_all, n_done, rest = home_done(data)
        if n_all and rest:
            head.append(Paragraph(f'<font color="{RED}"><b>先週の課題{n_all}件のうち{len(rest)}件は、教えた記録がありません（未実施）：'
                                  f'{esc("、".join(rest[:4]))}</b></font>', BODY))
        head.append(GAP(6))
    story.append(GAP(16))
    story.append(box([Paragraph("<b>ひとことで</b>", st("p", 12, 18, GREEN)), GAP(4)] + head +
                     [Paragraph(em(h).replace("「", "<b>「").replace("」", "」</b>"), BODY) for h in hit],
                     LIGHT, GREEN))
    if review:
        cmap = {2: GREEN, 1: colors.HexColor("#8a6d1a"), 0: ACCENT}
        story += [GAP(8), grid([["観点", "今週の事実", "判定"]] + [[a, esc(b), MARK[m]] for a, b, m in review],
                               [34 * mm, WIDTH - 50 * mm, 16 * mm],
                               extra=[("TEXTCOLOR", (2, i), (2, i), cmap[m]) for i, (_, _, m) in enumerate(review, start=1)]
                               + [("ALIGN", (2, 0), (2, -1), "CENTER")]),
                  GAP(4), Paragraph("判定は数字だけで機械的に出しています（○＝よい、△＝どちらとも言えない、×＝よくない）。"
                                    "正確さは同じ級どうしで比べ、定着はその場の解き直しを数えず別の日の最初の答えで見ます。", SMALL)]
    # 先週いちばん解いた単元の今週（上位3単元）
    fo = focus_review(data, analysis)
    if fo:
        col = ACCENT if fo["changed"] else GREEN
        if fo["changed"]:
            tbl = [["単元（先週の多い順）", "先週", "今週"]] + [[esc(a), b, c] for a, b, c, _ in fo["rows"]]
            t = grid(tbl, [70 * mm, 53 * mm, WIDTH - 123 * mm])
        else:
            tbl = [["単元（先週の多い順）", "先週", "今週", "評価"]] + [[esc(a), b, c, esc(d)] for a, b, c, d in fo["rows"]]
            t = grid(tbl, [50 * mm, 36 * mm, 36 * mm, WIDTH - 122 * mm])
        blk = [Paragraph("先週いちばん解いた単元の今週", H2), GAP(4),
               box([Paragraph(f'<b>評価：<font color="{RED if fo["changed"] else GREEN}">{esc(fo["verdict"])}</font></b>', BIG)]
                   + ([Paragraph(f"上位{len(fo['rows'])}単元の解答：先週 {fo['pn']}問 → 今週 {fo['tn']}問", BODY)] if fo["changed"] else [])
                   + ([GAP(4), Paragraph("<b>先週のレポートに沿った変化だったか：</b>" + esc(fo["shift"]), BODY)] if fo.get("shift") else []),
                   LIGHT, col), GAP(6), t, GAP(4),
               Paragraph("上位3単元の今週の解答数が先週の30%未満のときは、正答率の評価はせず「学習内容が変化した」とだけ評価します。"
                         "そうでないときは、両週とも5問以上解いた単元だけを比べ、偶然の範囲をこえた差だけを「上がった／下がった」とします。", SMALL)]
        story += [GAP(14), KeepTogether(blk)]
    att = attitude.block(data.get("attitude"), WIDTH, H2, SC, size=11.5)
    if att:
        story += [GAP(14)] + att
    # 学年別チャレンジ（図形チャレンジと同じく、単元ごとの今週・前週の正答率）
    if grade_rows:
        tbl = [["単元", "今週", "正答率", "前週の正答率"]]
        for L in grade_rows:
            tbl.append([level_name(L["diff"]), f"{L.get('this_n') or 0}問", pct(L.get("this_ok") or 0, L.get("this_n") or 0),
                        pct(L.get("prev_ok") or 0, L.get("prev_n") or 0)])
        story += [GAP(18), KeepTogether([Paragraph("学年別チャレンジ", H2), GAP(4),
                                         grid(tbl, [80 * mm, 28 * mm, 34 * mm, 34 * mm])])]
    # つまずきごとのカード（1つを1枚の枠にまとめ、ページをまたがない）。そのあとに、先週のつまずきのその後・弱点。
    if items:
        story += [PageBreak(), Paragraph("つまずきごとの原因と対策", H2), GAP(2)]
        for i, it in enumerate(items):
            story += [tsumazuki_card(f"{nums[i]} {it['title']}", it, data, workdir, f"{stem}_card{i}"), GAP(10)]
    fr = follow_rows(data, analysis, items)
    if fr:
        story += [GAP(6), KeepTogether([Paragraph("先週のつまずきのその後", H2), two_col([(a, esc(b)) for a, b in fr], 44)])]
    weak_txt = analysis.get("weak") or []
    if weak_txt:
        story += [GAP(10), KeepTogether([Paragraph("いまの弱点を一言でいうと", H2),
                                         two_col([(w.get("title"), esc(w.get("text"))) for w in weak_txt], 44)])]

    # 次に教えること
    nexts = analysis.get("next") or []
    if nexts:
        story.append(GAP(10))
        head = [Paragraph("次に教えること（上から順に）", H2), GAP(4)]
        for n_ in nexts[:3]:
            rws = [[Paragraph(f"<b>{esc(n_.get('title'))}</b>", st("n", 12, 18, colors.white)), ""]]
            todo = "　".join(x for x in (n_.get("know"), n_.get("how")) if x)
            for k, v in [("なぜ", n_.get("why")), ("やること", todo), ("目安", n_.get("sign"))]:
                if v:
                    rws.append([Paragraph(f"<b>{k}</b>", LBL), Paragraph(esc(v), BODY)])
            t = Table(rws, colWidths=[24 * mm, WIDTH - 24 * mm])
            t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), GREEN),
                                   ("BOX", (0, 0), (-1, -1), 1, GREEN), ("LINEBELOW", (0, 1), (-1, -2), 0.4, LINE),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5 * SC), ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * SC)]))
            story += [KeepTogether(head + [t]), GAP(6)]
            head = []
        if analysis.get("sonotsugi"):
            story.append(Paragraph("<font color='#247968'><b>その次：</b></font>"
                                   + "　".join(esc(s) for s in analysis["sonotsugi"][:2]), CELL))
    # 数検での位置
    rows, here = suken_table(data.get("skills") or [])
    story.append(GAP(14))
    blk = [Paragraph("算数の全体像：数検（算数検定）でいうと、いまどこ？", H2), GAP(4)]
    if here:
        weak_here = next(r[3] for r in rows if r[0] == here)
        lvl_name = here.split("（")[0]
        grade = re.search(r"（(.+?)）", here).group(1).replace("小", "小学") + "年程度"
        blk.append(box([Paragraph(f"<b>図形は「{lvl_name}（{grade}）」の途中です。</b>", BIG), GAP(4),
                        Paragraph(f"{lvl_name}を終えるには、" + "・".join(f"<b>{esc(w)}</b>" for w in weak_here)
                                  + " が残っています。", BODY)], ACCENT_BG, ACCENT))
    else:
        blk.append(box([Paragraph("<b>図形は、9級（小学3年程度）までの項目がおおむねできています。</b>", BIG)],
                       ACCENT_BG, ACCENT))
    blk.append(GAP(14))
    tbl = [["級（目安の学年）", "できている", "もう少し", "弱い"]]
    style = []
    for idx, (lvl, good, mid, weak) in enumerate(reversed(rows), start=1):
        name = lvl + ("\n★いまここ" if lvl == here else "")
        tbl.append([name, "、".join(good) or "―", "、".join(mid) or "―", "、".join(weak) or "―"])
        if lvl == here:
            style += [("BACKGROUND", (0, idx), (-1, idx), HERE), ("BOX", (0, idx), (-1, idx), 1.6, ACCENT)]
    style += [("TEXTCOLOR", (1, 1), (1, -1), GREEN), ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#8a6d1a")),
              ("TEXTCOLOR", (3, 1), (3, -1), ACCENT)]
    blk += [grid(tbl, [32 * mm, 66 * mm, 38 * mm, 40 * mm], extra=style), GAP(6), Paragraph(
        f"数検の各級の図形の項目に、アプリの記録を当てはめた目安（直近15回の正答率{int(GOOD * 100)}%以上＝できている、{int(WEAK * 100)}%未満＝弱い）。",
        SMALL)]
    story.append(KeepTogether(blk))
    story += [GAP(8), Paragraph(
        "注記：正答率は各問題の最初の答えで計算。つまずきの理由は、問題と選んだ答えからの推定で断定ではありません。"
        "数検の位置は図形アプリの記録からの目安で、検定の合否を予想するものではありません。", SMALL)]

    doc = FillDoc(out, pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm, topMargin=18 * mm,
                  bottomMargin=15 * mm, title="算数 週次レポート")
    doc.build(story)
    return items, here, top, doc.fills()


class FillDoc(SimpleDocTemplate):
    """各ページがどこまで埋まったか（0〜1）を記録する。"""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._low = {}

    def afterFlowable(self, flowable):
        f = getattr(self, "frame", None)
        if f is None:
            return
        p = self.page
        self._low[p] = min(self._low.get(p, f._y1 + f._height), f._y)

    def fills(self):
        f_h = self.height
        top = self.bottomMargin + f_h
        return [max(0.0, min(1.0, (top - self._low[p]) / f_h)) for p in sorted(self._low)]


def build_fit(data, analysis, out):
    """文字と余白の倍率を変えて何回か作り、ページ数がいちばん少なくなる倍率を選ぶ（同じなら文字が大きいほう）。
    ページは「1：今週のまとめ」「2〜：つまずきごとのカード」「最後：全体像と次に教えること」で区切ってあるので、
    まとめや最後のページがはみ出して1ページ増える倍率は選ばれない。"""
    global IMK
    IMK = 1.0
    best = None
    for sc in (1.05, 1.0, 0.95, 0.9, 0.85):
        set_scale(sc)
        fills = build(data, analysis, out)[3]
        key = (len(fills), 1 if fills and fills[-1] < 0.12 else 0, -sc)
        if best is None or key < best[0]:
            best = (key, sc)
    set_scale(best[1])
    res = build(data, analysis, out)
    return res, (best[1], 1.0), res[3]


def slack_text(data, items, here, top, label=None):
    summ = data.get("summary") or {}
    this, prev = summ.get("this") or {}, summ.get("prev") or {}
    levels = {l["diff"]: l for l in data.get("levels") or []}
    lines = [f"算数 週次レポート（{md(data['period_start'])}〜{md(data['period_end'])}）",
             f"学習 {this.get('days', 0)}日・{this.get('answers', 0)}問（前週 {prev.get('days', 0)}日・{prev.get('answers', 0)}問）"]
    if top:
        L = levels[top]
        lines.append(f"{level_name(top)}の正答率 {pct(L['this_ok'], L['this_n'])}（前週 {pct(L.get('prev_ok', 0), L.get('prev_n', 0))}）")
    v_label = label or week_review(data)[1]
    if v_label:
        lines.append(f"今週の取り組みの判定：{v_label}")
    n_all, n_done, rest = home_done(data)
    if n_all:
        lines.append(f"先週の課題の実行：{n_all}件中{n_done}件" + (f"（未実施：{'、'.join(rest[:3])}）" if rest else ""))
    g_rows = [L for d, L in levels.items() if d in (data.get("grade_labels") or {}) and L.get("this_n")]
    if g_rows:
        n_, ok_ = sum(L["this_n"] for L in g_rows), sum(L.get("this_ok") or 0 for L in g_rows)
        lines.append(f"学年別チャレンジ {n_}問・正答率 {pct(ok_, n_)}")
    if items:
        lines.append("つまずき：" + "、".join(
            f"{i['title']}（" + "・".join(x for x in (f"{len(i['errors'])}回", TREND_NOTE.get(history(i["family"], data)[2]["tr"])) if x) + "）"
            for i in items))
    fo = focus_review(data)
    if fo:
        lines.append(f"先週いちばん解いた単元：{fo['short']}")
    if here:
        lines.append(f"数検でいうと：図形は{here.split('（')[0]}の途中")
    if attitude.slack_line(data.get("attitude")):
        lines.append(attitude.slack_line(data["attitude"]))
    lines.append("詳しくは添付のPDFをご覧ください（Dropboxにも保存済み）")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--prereq":
        with open(sys.argv[2], encoding="utf-8") as fh:
            print_prereq(json.load(fh))
        return
    if len(sys.argv) != 4:
        sys.exit("使い方: python3 zukei_weekly_report.py report.json analysis.json out.pdf")
    with open(sys.argv[1], encoding="utf-8") as fh:
        data = json.load(fh)
    analysis = {}
    if os.path.exists(sys.argv[2]):
        with open(sys.argv[2], encoding="utf-8") as fh:
            analysis = json.load(fh)
    analysis = {k: analysis.get(k) for k in ANALYSIS_KEYS}
    for w in too_long(analysis):
        print("長すぎます（短く書き直す）", w)
    (items, here, top, _), sc, fills = build_fit(data, analysis, sys.argv[3])
    print("文字・図の倍率", sc, "ページの埋まり", [round(f, 2) for f in fills])
    with open(sys.argv[3] + ".slack.txt", "w", encoding="utf-8") as fh:
        fh.write(slack_text(data, items, here, top, (analysis.get("verdict") or {}).get("label")))
    print(sys.argv[3])
    # 親と学習しようリスト用（みまもりに取り込む）
    # 教え方の後ろに「なぜこの課題か」を添える（みまもりでも理由が読めるように）。
    import parent_study
    ps = dict(analysis)
    ps["tsumazuki"] = [dict(t, home=(t.get("home") or "") + (f"（理由：{t['home_why']}）" if t.get("home_why") else ""))
                       for t in analysis.get("tsumazuki") or []]
    doc_ = parent_study.from_zukei(data, ps, os.path.basename(sys.argv[3]).removesuffix(".pdf"))
    # 土台の問題もリストに入れる（「教えた」を押すと、翌日の「きょうやること」の算数-復習に同じ種類の問題が出る）。
    doc_["items"] += foundation_items(data, analysis, items)
    parent_study.write(sys.argv[3] + ".parent_study.json", doc_)


if __name__ == "__main__":
    main()
