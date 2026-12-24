"""国語（ことば）つまずきレポート 週次PDF（A4・最大4ページ程度）。

使い方:
    python3 tools/kotoba_weekly_report.py report.json out.pdf
    （Slack投稿用の要約を out.pdf.slack.txt にも書き出す）

report.json は Supabase の
    select public.cm_kotoba_weekly_report_v2('<profile_id>');
の結果（jsonb）をそのまま保存したもの（v1 の結果でも動く）。

考え方：単元ごとに「問題を解くときに頭の中で通る段階」が違うので、
単元ごとに、誤答が「どの段階で止まったか」を数える（判定はDB側 cm_kotoba_unit_facts_v2。
SQLの控えは chokomana_kokugo_kotoba/db/kotoba_unit_diagnosis_v2.sql）。
誤答が5問以上ある単元（練習量の多い順に最大6単元）について、いちばん多く止まっている段階をボトルネックとして示す。
「初めて出た言葉」での誤答と、根拠が足りない誤答（判断保留）は、ボトルネックの候補から外す。
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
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

MIN_ERRORS = 5   # 単元の誤答がこれ未満なら判断保留
MIN_FACTOR = 3   # いちばん多い段階がこれ未満なら判断保留
MIN_SHARE = 0.3  # いちばん多い段階が、段階を判定できた誤答のこの割合未満なら判断保留
NOT_STAGE = ("pending", "new_word")  # つまずきの段階として数えないもの

UNIT_NAMES = {
    "opposite": "反対語", "synonym": "類義語", "usage": "使い方", "idiom": "慣用句", "proverb": "ことわざ",
    "fourchar": "四字熟語", "threechar": "三字熟語", "wago": "和語", "meaning": "言葉の意味", "group": "分類",
    "reading": "読解", "logic": "論理", "explain": "説明", "kanji": "漢字の意味",
}
SUB_NAMES = {"meaning": "意味", "scene": "場面", "cloze": "穴埋め", "main": ""}

TEXT = {
    "name": "文字で読むところで止まる",
    "short": "文字で読む",
    "what": "同じ問題を読み上げありでは正解したのに、文字だけで読むと間違えています。言葉の力ではなく、文字を読み取る段階がつまずきです。",
    "tips": ["同じ問題を読み上げありで解き直し、正解できるか確かめる",
             "ふりがなを指でなぞりながら、声に出して読んでから答える"],
}
NEW_WORD = {"name": "初めて出た言葉", "short": "初めての言葉",
            "what": "初めて出た言葉での誤答です。まだ出会っていなかっただけなので、つまずきの段階には数えていません。", "tips": []}
CANT_REJECT = {"name": "正解を見れば選べるが、自分では思い出せない", "short": "自分で思い出せない",
               "what": "正解が選択肢にあるときは選べた言葉なのに、正解を抜いた問題では、ちがう選択肢を選んでいます。"
                       "見れば分かる段階で、自分から答えを思い出せるところまでは届いていません。",
               "tips": ["選択肢を見る前に、答えを自分の言葉で言わせる", "「これかな」と思った選択肢を文に入れて、合うか確かめてから選ぶ"]}
HOLD = {"name": "（判断保留：根拠になる記録が足りない）", "short": "判断保留", "what": "", "tips": []}
SET_PHRASE = {
    "flow": "読む → 意味を知っている → 場面と結びつく → 言い方を正確に言える",
    "order": ["text_barrier", "new_word", "not_known", "fading", "scene_link", "form_vague", "cant_reject", "pending"],
    "factors": {
        "text_barrier": TEXT, "new_word": NEW_WORD, "cant_reject": CANT_REJECT, "pending": HOLD,
        "not_known": {"name": "意味がまだ入っていない", "short": "意味が入っていない",
                      "what": "2回以上出ても、意味を選ぶ問題で正解できていない言葉です。言葉そのものがまだ頭に入っていません。",
                      "tips": ["言葉の由来や、体の動き・絵と一緒に意味を教える", "その日のうちに1回、使った例文を親子で言ってみる"]},
        "fading": {"name": "一度できた問題が抜けかけている", "short": "抜けかけ",
                   "what": "前は正解できた問題を、今回は間違えています。覚えた直後は分かっていても、まだ定着していません。",
                   "tips": ["数日あけて、同じ言葉をもう一度出す（すぐの反復より効果的）", "日常の会話でその言葉を親が使ってみせる"]},
        "scene_link": {"name": "意味は知っているが、場面と結びついていない", "short": "場面と結びつかない",
                       "what": "意味の問題は正解できるのに、場面の問題で間違えています。意味を「知識」として覚えていても、"
                               "実際の出来事に当てはめる段階でつまずいています。",
                       "tips": ["「どんなときに言う？」と聞き、子ども自身に場面を作らせる",
                                "絵本や出来事の中で、その言葉が使える場面を一緒に探す"]},
        "form_vague": {"name": "意味は分かるが、言い方を正確に覚えていない", "short": "言い方があいまい",
                       "what": "意味は分かっているのに、穴埋めで言葉の一部を間違えています。「なんとなくこういう意味」はつかめていても、"
                               "決まった言い方として覚えきれていません。",
                       "tips": ["言い方をそのまま声に出して3回言う", "体の部分（目・口・顔など）と動きの言葉をセットで覚える"]},
    },
}
WORD_PAIR = {
    "order": ["text_barrier", "new_word", "not_known", "fading", "axis_swap", "shape", "cant_reject"],
    "factors": {
        "text_barrier": TEXT, "new_word": NEW_WORD, "cant_reject": CANT_REJECT,
        "not_known": {"name": "元の言葉の意味を知らない", "short": "元の言葉を知らない",
                      "what": "2回以上出ても、その言葉で正解できていません。反対・似た意味を考える前の、元の言葉の意味の段階で止まっています。",
                      "tips": ["まず元の言葉を例文で教えてから、反対・似た言葉を考える", "知らない言葉は親子でリストにして、使ってみる"]},
        "fading": {"name": "一度できた言葉が抜けかけている", "short": "抜けかけ",
                   "what": "前は正解できた言葉を今回は間違えています。まだ定着していません。",
                   "tips": ["数日あけて、同じ言葉をもう一度出す", "2つの言葉を対にして声に出して覚える"]},
        "shape": {"name": "同じ漢字・似た形に引っぱられた", "short": "形に引っぱられた",
                  "what": "元の言葉と同じ漢字を含む言葉を選んでいます。意味ではなく、見た目で選んでいる可能性があります。",
                  "tips": ["選ぶ前に「意味はどう違う？」と一言説明させる", "同じ漢字でも意味が違う組（例：到着と到達）を並べて比べる"]},
    },
}
OPPOSITE = {"flow": "読む → 元の言葉の意味を知る → 何と何が反対かの「軸」を見つける → 選ぶ", **WORD_PAIR,
            "factors": {**WORD_PAIR["factors"], "axis_swap": {
                "name": "「反対」の問いで「似た意味」を選んだ", "short": "反対と似たを取りちがえ",
                "what": "元の言葉と似た意味の言葉や、元の言葉の説明そのものを選んでいます。言葉の意味はつかめていますが、"
                        "「反対」を探すという問いの段階で取りちがえています。",
                "tips": ["答える前に「反対だよ、似ているのじゃないよ」と問いを言い直させる",
                         "「大きい↔小さい」のように、まず軸（大きさ・向き・気持ち）を言ってから選ぶ"]}}}
SYNONYM = {"flow": "読む → 元の言葉の意味を知る → 意味の「軸」を見つける → 同じ意味を選ぶ", **WORD_PAIR,
           "factors": {**WORD_PAIR["factors"], "axis_swap": {
               "name": "「似た意味」の問いで「反対」を選んだ", "short": "似たと反対を取りちがえ",
               "what": "反対の意味の言葉を選んでいます。意味の軸はつかめていますが、「同じ」と「反対」の向きを取りちがえています。",
               "tips": ["答える前に問いを言い直させる（「似ている言葉だね」）", "選んだ言葉を元の文に入れて、意味が同じになるか確かめる"]}}}
USAGE = {
    "flow": "文を読む → 空欄に必要な意味を推し量る → 合う言葉を選ぶ",
    "order": ["text_barrier", "context", "reverse"],
    "factors": {
        "text_barrier": TEXT,
        "context": {"name": "文の意味をつかめていない", "short": "文の意味をつかめない",
                    "what": "前後とつながらない言葉を選んでいます。空欄にどんな意味が必要かを、文から推し量る段階でつまずいています。",
                    "tips": ["空欄の前後を読んで「ここには何をする言葉が入る？」と先に言わせる", "選んだ言葉を入れて文を読み、おかしくないか確かめる"]},
        "reverse": {"name": "意味の向きが逆の言葉を入れた", "short": "意味の向きが逆",
                    "what": "必要な意味の反対の言葉を選んでいます（例：「作り出す」に「破壊」）。文の大まかな話題はつかめています。",
                    "tips": ["文の最後まで読んでから選ぶ", "「よいこと？よくないこと？」と向きを先に確かめる"]},
    },
}
WORD_ONLY = {
    "flow": "読む → 意味を知っている → 定着している",
    "order": ["text_barrier", "new_word", "not_known", "fading", "cant_reject"],
    "factors": {"text_barrier": TEXT, "new_word": NEW_WORD, "cant_reject": CANT_REJECT,
                "not_known": SET_PHRASE["factors"]["not_known"], "fading": SET_PHRASE["factors"]["fading"]},
}
READING = {
    "flow": "文章を読む → 書いてあることを探す → つなげる（理由・順番） → まとめる（要点）",
    "order": ["reading_explicit_information", "reading_reference", "reading_sequence", "reading_cause_purpose",
              "reading_evidence", "reading_main_idea"],
    "factors": {
        "reading_explicit_information": {"name": "書いてあることを探せない", "short": "書いてあることを探す",
                                         "what": "文章に書いてある情報を見つける段階でつまずいています。",
                                         "tips": ["問いの言葉（だれ・いつ・どこ）に印をつけてから文章を探す"]},
        "reading_reference": {"name": "「それ」などが指すものをつかめない", "short": "指すもの",
                              "what": "指す言葉が何を受けているかでつまずいています。", "tips": ["「それ」を元の言葉に置きかえて読む"]},
        "reading_sequence": {"name": "順番を追えない", "short": "順番",
                             "what": "出来事の順番を追う段階でつまずいています。", "tips": ["「はじめに・つぎに・さいごに」で言い直させる"]},
        "reading_cause_purpose": {"name": "理由・目的をつなげない", "short": "理由・目的",
                                  "what": "「なぜ」「何のために」を文章の中でつなげる段階でつまずいています。",
                                  "tips": ["「〜だから」「〜ために」に線を引く", "答えを「〜だから」の形で言わせる"]},
        "reading_evidence": {"name": "根拠を示せない", "short": "根拠",
                             "what": "答えの根拠を文章から示す段階でつまずいています。", "tips": ["「どこに書いてある？」と指で示させる"]},
        "reading_main_idea": {"name": "要点をまとめられない", "short": "要点",
                              "what": "文章全体で一番言いたいことをつかむ段階でつまずいています。",
                              "tips": ["読んだあと「ひとことで言うと？」と聞く"]},
    },
}
LOGIC = {
    "flow": "考え方の6系統（指すもの・順番・決まり・すべてと一部・絞りこみ・理由と原因）",
    "order": ["logic_refer", "logic_order", "logic_rule", "logic_all_some", "logic_narrow", "logic_cause"],
    "factors": {
        "logic_refer": {"name": "指すものをつかめない", "short": "指すもの", "what": "「それ」「そこ」が指すものをつかむ系統でつまずいています。",
                        "tips": ["指す言葉を元の言葉に置きかえて読み直す"]},
        "logic_order": {"name": "順番・比べることでつまずく", "short": "順番・比べる",
                        "what": "「〜より前」「〜より長い」を組み合わせる系統でつまずいています。",
                        "tips": ["人形や積み木を実際に並べて確かめる"]},
        "logic_rule": {"name": "決まり（もし〜なら）から考えられない", "short": "決まり",
                       "what": "決まりから言えること・言えないことを分ける系統でつまずいています。",
                       "tips": ["「決まりに書いてあるのはどっち向き？」と確かめる"]},
        "logic_all_some": {"name": "「すべて」と「一部」を区別できない", "short": "すべてと一部",
                           "what": "「全員」「一人以上」を区別する系統でつまずいています。", "tips": ["おはじきを使って全部・一部を見せる"]},
        "logic_narrow": {"name": "手がかりを組み合わせて絞りこめない", "short": "絞りこみ",
                         "what": "分かること・分からないことを分けて絞りこむ系統でつまずいています。",
                         "tips": ["「この話で分かることは？」を先に言わせる"]},
        "logic_cause": {"name": "理由・原因をつなげない", "short": "理由と原因",
                        "what": "理由と結果、文のつながりを考える系統でつまずいています。", "tips": ["「なぜ？」「だから？」で言い直させる"]},
    },
}
PENDING = {"flow": "", "order": ["pending"], "factors": {"pending": HOLD}}
KANJI = {"flow": "2つの言葉を読む → それぞれの言葉の意味を知る → 共通する漢字の意味を取り出す",
         "order": ["text_barrier", "new_word", "not_known", "fading", "cant_reject", "pending"],
         "factors": {"text_barrier": TEXT, "new_word": {**NEW_WORD, "name": "初めて出た漢字", "short": "初めての漢字"},
                     "cant_reject": CANT_REJECT, "pending": HOLD,
                     "not_known": {"name": "漢字の意味を取り出せない", "short": "意味を取り出せない",
                                   "what": "2回以上出ても、その漢字で正解できていません。2つの言葉に共通する意味を取り出す段階で止まっています。",
                                   "tips": ["2つの言葉をそれぞれ短い文にして、同じところを子どもに言わせる",
                                            "その漢字が入った言葉をもう1つ一緒に探す"]},
                     "fading": {"name": "一度できた漢字が抜けかけている", "short": "抜けかけ",
                                "what": "前は正解できた漢字を、今回は間違えています。まだ定着していません（4択のため、前の正解が当て推量だった場合もあります）。",
                                "tips": ["数日あけて、同じ漢字をもう一度出す", "その漢字が入った言葉を、ふだんの会話で使ってみせる"]}}}
GROUP = {"flow": "3つの言葉の意味を知る → 共通点を見つける → 仲間の名前を知っている",
         "order": ["new_word", "not_known", "fading", "grammar_term", "cant_reject", "pending"],
         "factors": {"new_word": {**NEW_WORD, "name": "初めて出た仲間", "short": "初めての仲間"}, "cant_reject": CANT_REJECT, "pending": HOLD,
                     "not_known": {"name": "共通点を見つけられない", "short": "共通点が見つからない",
                                   "what": "2回以上出ても、その仲間の問題で正解できていません。言葉の共通点を見つける段階で止まっています。",
                                   "tips": ["3つの言葉を1つずつ「どんなもの？」と説明させてから、同じところを探す"]},
                     "fading": {"name": "一度できた仲間分けが抜けかけている", "short": "抜けかけ",
                                "what": "前は正解できた仲間分けを、今回は間違えています。まだ定着していません。",
                                "tips": ["数日あけて、同じ仲間の言葉を別の例で出す"]},
                     "grammar_term": {"name": "仲間の名前（動詞・形容詞など）をまだ知らない", "short": "品詞の名前",
                                      "what": "答えが「動詞・形容詞・名詞・副詞・接続詞」の問題での誤答です。言葉の共通点ではなく、"
                                              "仲間の名前そのもの（文法の用語）がまだ入っていない可能性があります。",
                                      "tips": ["「動詞＝うごきの言葉」「形容詞＝ようすの言葉（〜い）」「名詞＝ものの名前」と、やさしい言い方とセットで教える",
                                               "身の回りの言葉を「うごき？ ようす？ 名前？」と仲間分けする遊びをする"]}}}
FLOWS = {
    "idiom": SET_PHRASE, "proverb": SET_PHRASE, "fourchar": SET_PHRASE,
    "opposite": OPPOSITE, "synonym": SYNONYM, "usage": USAGE,
    "wago": WORD_ONLY, "threechar": WORD_ONLY, "meaning": WORD_ONLY,
    "reading": READING, "logic": LOGIC, "group": GROUP, "kanji": KANJI,
}


def flow_of(unit):
    return FLOWS.get(unit, PENDING)


def factor_info(unit, key):
    return flow_of(unit)["factors"].get(key, {"name": key, "short": key, "what": "", "tips": []})


def pct(n, d):
    return f"{n / d * 100:.0f}%" if d else "－"


def md(s):
    m, d = s[5:].split("-")
    return f"{int(m)}/{int(d)}"


def stage_counts(u):
    """（つまずきの段階として数える誤答の一覧, 初めて出た言葉での誤答数, 判断保留の誤答数）。"""
    facs = u.get("factors", [])
    new = sum(f["n"] for f in facs if f["factor"] == "new_word")
    hold = sum(f["n"] for f in facs if f["factor"] == "pending")
    return [f for f in facs if f["factor"] not in NOT_STAGE], new, hold


def bottleneck(u):
    """誤答が十分あり、いちばん多い段階が一定数・一定割合あればその段階。同数なら上流（流れの前の段階）を優先。
    初めて出た言葉での誤答と判断保留は、段階として数えない。"""
    wrong = u["answers"] - u["correct"]
    facs, _, _ = stage_counts(u)
    if wrong < MIN_ERRORS or not facs:
        return None
    order = flow_of(u["unit"])["order"]
    top = max(facs, key=lambda f: (f["n"], -order.index(f["factor"]) if f["factor"] in order else -99))
    return top if top["n"] >= MIN_FACTOR and top["n"] >= MIN_SHARE * sum(f["n"] for f in facs) else None


S = {
    "title": ParagraphStyle("title", fontName="JP", fontSize=19, leading=25, textColor=GREEN),
    "sub": ParagraphStyle("sub", fontName="JP", fontSize=9, leading=13, textColor=GRAY),
    "h1": ParagraphStyle("h1", fontName="JP", fontSize=13, leading=18, textColor=GREEN, spaceBefore=7, spaceAfter=4,
                         keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="JP", fontSize=10.5, leading=14, spaceAfter=2),
    "body": ParagraphStyle("body", fontName="JP", fontSize=10, leading=15),
    "big": ParagraphStyle("big", fontName="JP", fontSize=14, leading=19, textColor=ACCENT),
    "cell": ParagraphStyle("cell", fontName="JP", fontSize=8.6, leading=11.5),
    "note": ParagraphStyle("note", fontName="JP", fontSize=8, leading=11.5, textColor=GRAY),
    "flow": ParagraphStyle("flow", fontName="JP", fontSize=8.8, leading=12, textColor=GRAY),
}


def boxed(flowables, bg=LIGHT, border=GREEN, pad=9, width=WIDTH):
    t = Table([[flowables]], colWidths=[width])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.9, border),
                           ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                           ("TOPPADDING", (0, 0), (-1, -1), pad - 1), ("BOTTOMPADDING", (0, 0), (-1, -1), pad - 1)]))
    return t


def table(rows, widths, number_cols=()):
    data = [[Paragraph(c, S["cell"]) if isinstance(c, str) else c for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("FONTNAME", (0, 0), (-1, -1), "JP"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
             ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN)]
    for c in number_cols:
        style.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def stage_chart(u, path, width_in, highlight=None):
    """単元の段階を流れの順に、直近4週・今週の誤答数で描く。"""
    flow = flow_of(u["unit"])
    counts = {f["factor"]: f for f in u.get("factors", [])}
    items = [(flow["factors"][k]["short"], counts.get(k, {}).get("n", 0), counts.get(k, {}).get("n7", 0), k)
             for k in flow["order"] if k in counts]
    if not items:
        return None
    items = items[::-1]
    h = max(0.23 * len(items) + 0.6, 1.3)
    fig, ax = plt.subplots(figsize=(width_in, h), dpi=200)
    y = range(len(items))
    cols = ["#c2571a" if highlight and k == highlight else "#9dbdb4" if k in NOT_STAGE else "#247968" for _, _, _, k in items]
    ax.barh([i + 0.2 for i in y], [n for _, n, _, _ in items], height=0.38, color=cols, label="直近4週")
    ax.barh([i - 0.2 for i in y], [n7 for _, _, n7, _ in items], height=0.38, color="#d3ddd9", label="今週")
    for i, (_, n, n7, _) in enumerate(items):
        ax.text(n + 0.2, i + 0.2, str(n), va="center", fontsize=7.5, color="#333333")
        ax.text(n7 + 0.2, i - 0.2, str(n7), va="center", fontsize=6.5, color="#6b7a75")
    fig.legend(handles=[Patch(color="#247968", label="直近4週の誤答"), Patch(color="#d3ddd9", label="今週の誤答")],
               loc="upper center", ncol=2, fontsize=6.5, frameon=False, handlelength=1.2, borderaxespad=0.2)
    ax.set_xlim(0, max(max(n, n7) for _, n, n7, _ in items) * 1.12 + 1)
    ax.set_yticks(list(y))
    ax.set_yticklabels([lab for lab, _, _, _ in items], fontsize=6.5)
    ax.tick_params(axis="x", labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="x", labelsize=6)
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.2 / h))
    fig.savefig(path)
    plt.close(fig)
    return Image(path, width=width_in * 25.4 * mm, height=h * 25.4 * mm)


def second_note(u, top):
    """2番目に多い段階が僅差（いちばん多い段階の7割以上）なら、あわせて示す。"""
    rest = sorted((f for f in stage_counts(u)[0] if f["factor"] != top["factor"]), key=lambda f: -f["n"])
    if rest and rest[0]["n"] >= 0.7 * top["n"]:
        return f"次に多い段階は「{factor_info(u['unit'], rest[0]['factor'])['short']}」（{rest[0]['n']}問）で、差はわずかです。"
    return ""


def unit_block(u, out, temp, idx, big=False):
    """左：ボトルネックと対策、右：段階ごとの誤答数。"""
    wrong = u["answers"] - u["correct"]
    flow = flow_of(u["unit"])
    top = bottleneck(u)
    head = (f"直近4週 {u['answers']}問・正答率 <b>{pct(u['correct'], u['answers'])}</b>"
            f"・誤答 {wrong}問（今週の解答 {u.get('answers_7d', 0)}問）")
    staged, new, hold = stage_counts(u)
    parts = [f"段階を判定できた誤答 {sum(f['n'] for f in staged)}問"]
    if new:
        parts.append(f"初めて出た言葉 {new}問")
    if hold:
        parts.append(f"判断保留 {hold}問")
    flows = [Paragraph(head, S["h2"])]
    if flow["flow"]:
        flows.append(Paragraph("頭の中の流れ：" + flow["flow"], S["flow"]))
    if new or hold:
        flows.append(Paragraph("誤答の内訳：" + "・".join(parts), S["flow"]))
    flows.append(Spacer(1, 1.5 * mm))
    left_w, right_w = 104 * mm, WIDTH - 104 * mm - 3 * mm
    if top:
        info = factor_info(u["unit"], top["factor"])
        inner = [Paragraph(f"<b>{info['name']}</b>", S["big"]),
                 Paragraph(f"判定できた誤答 {sum(f['n'] for f in staged)}問のうち <b>{top['n']}問</b>"
                           f"（{pct(top['n'], sum(f['n'] for f in staged))}）がこの段階です。" + second_note(u, top), S["cell"]),
                 Spacer(1, 1 * mm), Paragraph(info["what"], S["cell"])]
        if info["tips"]:
            inner += [Spacer(1, 1 * mm), Paragraph("<b>おうちでできること</b>", S["cell"])]
            inner += [Paragraph("・" + t, S["cell"]) for t in info["tips"]]
        left = boxed(inner, bg=ACCENT_BG, border=ACCENT, pad=7, width=left_w)
    else:
        reason = (f"誤答が{wrong}問と少ないため" if wrong < MIN_ERRORS
                  else f"誤答の多くが初めて出た言葉（{new}問）で、同じ言葉をくり返し間違えた記録が少ないため"
                  if new > sum(f["n"] for f in staged)
                  else "止まっている段階がまだ1つに絞れないため")
        left = boxed(Paragraph(f"判断保留：{reason}、ボトルネックは出していません。", S["cell"]), pad=7, width=left_w)
    p = f"{out}.unit{idx}.png"
    chart = stage_chart(u, p, right_w / mm / 25.4, highlight=top["factor"] if top else None)
    if chart:
        temp.append(p)
        row = Table([[left, chart]], colWidths=[left_w + 3 * mm, right_w])
        row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        flows.append(row)
    else:
        flows.append(left)
    return flows, top


def examples_table(u, top, heading=True):
    if not top:
        return []
    exs = (u.get("examples") or {}).get(top["factor"], [])[:3]
    if not exs:
        return []
    name = UNIT_NAMES.get(u["unit"], u["unit"])
    rows = [["言葉（問題）", "選んだ答え", "正しい答え", "根拠"]]
    for e in exs:
        sub = SUB_NAMES.get(e.get("sub"), "")
        rows.append([f"{e.get('word') or ''}" + (f"（{sub}）" if sub else ""), e.get("chosen") or "－",
                     e.get("correct") or "－", e.get("evidence") or "－"])
    title = f"{name}「{factor_info(u['unit'], top['factor'])['short']}」の実例"
    return [Paragraph(title, S["h1"]) if heading else Paragraph("実例（" + factor_info(u["unit"], top["factor"])["short"] + "）", S["note"]),
            table(rows, [36 * mm, 40 * mm, 44 * mm, 50 * mm])]


def slack_text(report):
    """Slack投稿の本文（短い要約）。"""
    summ = report.get("summary") or {}
    this, prev = summ.get("this", {}), summ.get("prev", {})
    lines = [f"国語（ことば）つまずきレポート（{md(report['week_start'])}〜{md(report['period_end'])}）",
             f"今週 {this.get('answers', 0)}問・正答率 {pct(this.get('correct', 0), this.get('answers', 0))}"
             f"（前週 {pct(prev.get('correct', 0), prev.get('answers', 0))}）"]
    tops = [(u, bottleneck(u)) for u in report.get("units", [])]
    tops = [(u, t) for u, t in tops if t][:3]
    if tops:
        lines.append("いまのボトルネック：" + "／".join(
            f"{UNIT_NAMES.get(u['unit'], u['unit'])}＝{factor_info(u['unit'], t['factor'])['name']}" for u, t in tops))
    else:
        lines.append("いまのボトルネック：誤答が少なく、まだ判定できる単元がありません")
    return "\n".join(lines)


def build(report, out):
    summ = report.get("summary") or {}
    this, prev = summ.get("this", {}), summ.get("prev", {})
    ra = report.get("read_aloud") or {}
    units = report.get("units", [])
    start, end = md(report["period_start"]), md(report["period_end"])
    wstart = md(report["week_start"])
    temp = []
    story = [
        Paragraph("国語（ことば）つまずきレポート", S["title"]),
        Paragraph(f"今週：{wstart}〜{end}　／　つまずきの判定：直近4週（{start}〜{end}）　／　作成："
                  f"{datetime.now(timezone(timedelta(hours=9))):%Y/%m/%d %H:%M}", S["sub"]),
        Spacer(1, 4 * mm),
    ]

    tops = [(u, bottleneck(u)) for u in units]
    points = []
    if this.get("answers"):
        points.append(f"今週は {this['answers']}問（{this.get('units', 0)}単元）、正答率 <b>{pct(this['correct'], this['answers'])}</b>"
                      + (f"（前週 {pct(prev['correct'], prev['answers'])}）" if prev.get("answers") else ""))
    for u, t in [x for x in tops if x[1]][:3]:
        if t:
            points.append(f"{UNIT_NAMES.get(u['unit'], u['unit'])}：<b>{factor_info(u['unit'], t['factor'])['name']}</b>")
    v, tx = ra.get("voice", {}), ra.get("text", {})
    pair = report.get("read_aloud_paired") or {}
    if pair.get("questions"):
        points.append(f"同じ問題を両方の形で解いた {pair['questions']}問で比べると、正答率は読み上げあり <b>{pair['voice']:.0f}%</b>・"
                      f"文字だけ <b>{pair['text']:.0f}%</b>（これまでの全記録）")
    elif v.get("answers") and tx.get("answers"):
        points.append(f"正答率は読み上げあり {pct(v['correct'], v['answers'])}・文字だけ {pct(tx['correct'], tx['answers'])}"
                      f"（直近4週、{v['answers'] + tx['answers']}問）")
    story += [Paragraph("今週のポイント", S["h1"]),
              boxed(Paragraph("<br/>".join("・" + p for p in points) or "今週は解答がありませんでした", S["body"]))]

    story += [Paragraph("今週と前週", S["h1"]),
              table([["項目", "今週", "前週"],
                     ["解答数", f"{this.get('answers', 0)}問", f"{prev.get('answers', 0)}問"],
                     ["正答率", pct(this.get("correct", 0), this.get("answers", 0)),
                      pct(prev.get("correct", 0), prev.get("answers", 0))],
                     ["取り組んだ単元", f"{this.get('units', 0)}", f"{prev.get('units', 0)}"]],
                    [70 * mm, 50 * mm, 50 * mm], number_cols=(1, 2))]

    # 単元の一覧（判定できた単元すべて）
    if units:
        rows = [["単元", "直近4週", "正答率", "いま止まっている段階"]]
        for u, t in tops:
            rows.append([UNIT_NAMES.get(u["unit"], u["unit"]), f"{u['answers']}問", pct(u["correct"], u["answers"]),
                         f"<b>{factor_info(u['unit'], t['factor'])['name']}</b>" if t
                         else "判断保留（誤答の多くが初めて出た言葉）" if stage_counts(u)[1] > sum(f["n"] for f in stage_counts(u)[0])
                         else "判断保留（一つに絞れない）"])
        story += [Paragraph("単元ごとのボトルネック（誤答5問以上の単元）", S["h1"]),
                  table(rows, [28 * mm, 22 * mm, 18 * mm, 102 * mm], number_cols=(1, 2)),
                  Paragraph("各単元のグラフは、止まった段階ごとの誤答数です（濃い色＝直近4週、灰色＝今週）。"
                            "うすい緑は、つまずきの段階に数えない誤答（初めて出た言葉・判断保留）です。", S["note"])]
    else:
        story += [Paragraph("単元ごとのボトルネック", S["h1"]), Paragraph("判定できる誤答がまだありません。", S["body"])]

    # 判定のしかた（1ページ目の下に置く）
    story += [Spacer(1, 2 * mm), Paragraph(
        "※単元ごとに、問題を解くときに頭の中で通る段階を決め、誤答が「どの段階で止まったか」を記録から判定しています。"
        "根拠に使うのは、その誤答より前の記録だけです（同じ言葉を別の形で解いた結果、以前の正解、同じ問題を読み上げありで解いた結果）。"
        "初めて出た言葉での誤答と、根拠が足りない誤答は、つまずきの段階に数えません。"
        "「本人：」は、間違えたあとに子ども自身が選んだ理由です。「（入れかえの選択肢）」は、ほかの問題から借りた選択肢で、文字の記録がないものです。"
        "3〜4択のため、以前の正解が当て推量だった場合もあります。数えるのは各問題の最初の答えだけです。"
        f"誤答が{MIN_ERRORS}問未満の単元、いちばん多い段階が{MIN_FACTOR}問未満、または判定できた誤答の{MIN_SHARE * 100:.0f}%未満の単元は判断保留にしています。"
        f"判定ルール：{report.get('rule', '')}", S["note"])]

    # 単元ごとの詳細（1ページ目の残りから順に並べる。1単元は途中で分けない）
    for i, (u, t) in enumerate(tops, 1):
        flows, top = unit_block(u, out, temp, i, big=False)
        block = [Paragraph(f"{i}. {UNIT_NAMES.get(u['unit'], u['unit'])}", S["h1"])] + flows + examples_table(u, top, heading=False)
        story += [KeepTogether(block), Spacer(1, 3 * mm)]

    others = report.get("other_units") or []
    if others:
        cells = [f"{UNIT_NAMES.get(o['unit'], o['unit'])}　{o['answers']}問・正答率 {pct(o['correct'], o['answers'])}" for o in others[:9]]
        cells += [""] * (-len(cells) % 3)
        rows = [cells[i:i + 3] for i in range(0, len(cells), 3)]
        t = Table([[Paragraph(c, S["cell"]) for c in r] for r in rows], colWidths=[WIDTH / 3] * 3)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story += [Paragraph("そのほかの単元（誤答が少なく判定していない・直近4週）", S["h1"]), t]

    def footer(canvas, doc):
        canvas.setFont("JP", 8)
        canvas.setFillColor(GRAY)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"ちょこまな 国語（ことば）　{doc.page}")

    SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=15 * mm,
                      bottomMargin=15 * mm, title=f"国語（ことば）つまずきレポート（{wstart}〜{end}）").build(
        story, onFirstPage=footer, onLaterPages=footer)
    for p in temp:
        if os.path.exists(p):
            os.remove(p)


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
    # 親と学習しようリスト用（みまもりに取り込む）
    import parent_study
    parent_study.write(sys.argv[2] + ".parent_study.json", parent_study.from_kotoba(
        data, os.path.basename(sys.argv[2]).removesuffix(".pdf"), UNIT_NAMES, SUB_NAMES, bottleneck, factor_info))
