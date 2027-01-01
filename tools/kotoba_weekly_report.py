"""国語（ことば）つまずきレポート 週次PDF（A4・最大4ページ程度）。

使い方:
    python3 tools/kotoba_weekly_report.py report.json out.pdf [report_prev.json]
    （Slack投稿用の要約を out.pdf.slack.txt にも書き出す）

report.json は Supabase の
    select public.cm_kotoba_weekly_report_v3('<profile_id>');
の結果（jsonb）をそのまま保存したもの（v1・v2 の結果でも動く。そのときは「真の原因」の欄は出ない）。

このレポートの方針（2026-12-27）
  目的：子どもの力を伸ばすために、家庭での親子の学習を PDCA（先週の課題 → 実行 → 結果 → 今週の課題）で回せるようにする。
  書き方：記録から分かる客観的な事実を書く。読む人に合わせて良く見せない（迎合しない）。悪化・未実施は、そのまま書く。
        記録から分からないこと（家庭で教えたかどうか、誤答が減った理由など）は、推測で書かない。
  単元の名前：アプリの画面と同じ名前を使う（report.json の unit_labels）。

考え方：単元ごとに「問題を解くときに頭の中で通る段階」が違うので、
単元ごとに、誤答が「どの段階で止まったか」を数える（判定はDB側 cm_kotoba_unit_facts_v3。
SQLの控えは chokomana_kokugo_kotoba/db/kotoba_unit_diagnosis_v3.sql）。
誤答が5問以上ある単元（練習量の多い順に最大6単元）について、いちばん多く止まっている段階をボトルネックとして示す。
「初めて出た言葉」での誤答と、根拠が足りない誤答（判断保留）は、ボトルネックの候補から外す。

真の原因（2026-12-25）：誤答を原因の種類に分け、「単純な知識不足」（その言葉を知らないだけ）と
「前提知識不足」（手前の内容が固まっていない）を区別する。誤答がいちばん多い「単元・問題の形・級」について、
前提（PREREQ_RULES。教材の中身から人が決めた仮の対応）を遡り、アプリの記録（skills）で状態を確かめる。
判定の線（直近5回の正答率 80%以上＝身についている、60%未満＝つまずき、5問未満＝記録が少ない）は、
算数・そろばんの prereq_trace.py と同じ。

先週からの変化（2026-12-26）：report_prev.json（同じ関数を7日前の時点で呼んだ結果。
    select public.cm_kotoba_weekly_report_v3('<profile_id>', now() - interval '7 days');）を渡すと、
先週の真の原因の誤答が今週どう変わったか（その単元で解いた数に対する割合）を比べ、増えていればまずそれを書き、
先週の課題・今週の実行（アプリで解いた数）・結果を事実として書き、課題を先週の結果に合わせて言いかえる（KIND_NEXT）。

今週の取り組みの評価（2026-12-26）：report.json の effort・effort_cells から、量・内容のレベル・同じ条件での正答率・
正解までの時間・解き直しを前週と比べる（effort_review。そろばんの週次レポートの「今週の取り組みの判定」と同じ考え方・同じ言い方）。
全体の正答率は、解いた単元や級が変わると上下するので、それだけでは成果と判定しない。

先週いちばん解いた単元の今週（2027-01-01）：effort_cells で先週の解答がいちばん多い単元の、今週の正答率と評価（focus_review）。
評価は両週とも5問以上解いた級どうしで比べ、effort_review と同じ検定で偶然の範囲をこえた差だけを「上がった／下がった」とする。
"""
import json
import os
import re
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
WIDTH = 170 * mm

MIN_ERRORS = 5   # 単元の誤答がこれ未満なら判断保留
MIN_FACTOR = 3   # いちばん多い段階がこれ未満なら判断保留
MIN_SHARE = 0.3  # いちばん多い段階が、段階を判定できた誤答のこの割合未満なら判断保留
NOT_STAGE = ("pending", "new_word")  # つまずきの段階として数えないもの

# 単元の名前は、国語アプリの画面に出る名前を使う。report.json の unit_labels（アプリの教材の台帳の名前）で上書きするので、
# ここは unit_labels がないとき（古い判定の結果）のための控え。レポート側で独自の名前を付けない。
UNIT_NAMES = {
    "opposite": "反対語", "synonym": "類義語", "usage": "言葉の使い方", "idiom": "慣用句", "proverb": "ことわざ",
    "fourchar": "四字熟語", "threechar": "三字熟語", "wago": "和語", "meaning": "言葉の意味", "group": "仲間分け",
    "reading": "短文読解", "logic": "論理", "explain": "短い説明", "kanji": "漢字の意味", "summary": "内容の要約",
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
    "order": ["text_barrier", "new_word", "not_known", "meaning_missing", "fading", "scene_link", "form_vague", "cant_reject", "pending"],
    "factors": {
        "text_barrier": TEXT, "new_word": NEW_WORD, "cant_reject": CANT_REJECT, "pending": HOLD,
        "meaning_missing": {"name": "意味を知らないまま、場面・穴埋めを解いている", "short": "意味が先に要る",
                            "what": "場面や穴埋めの問題で間違えた言葉のうち、意味の問題でも正解できていないものです。"
                                    "場面に当てはめる前の、言葉の意味の段階で止まっています。",
                            "tips": ["場面や穴埋めの前に、その言葉の意味を絵や例文で教える", "意味の問題で正解できてから、場面の問題に進む"]},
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


# ── 真の原因：原因の種類と、前提を遡った確認 ──
OK_RATE, WEAK_RATE, SKILL_MIN_N = 80, 60, 5  # prereq_trace.py と同じ線
KINDS = {"knowledge": "単純な知識不足", "prereq": "前提知識不足", "question": "問いの取りちがえ", "usage": "使い方（意味は知っている）",
         "retain": "定着不足", "text": "文字を読む段階", "skill": "読み取り・考え方", "hold": "判断保留"}
KIND_OF = {"new_word": "knowledge", "not_known": "knowledge", "meaning_missing": "prereq", "grammar_term": "prereq",
           "axis_swap": "question", "shape": "question", "reverse": "question", "scene_link": "usage", "form_vague": "usage",
           "context": "usage", "fading": "retain", "cant_reject": "retain", "text_barrier": "text", "pending": "hold"}
LEVELS = ["beginner", "intermediate", "advanced"]
LEVEL_NAMES = {"beginner": "初級", "intermediate": "中級", "advanced": "上級", "foundation": "基礎"}
SUB_LABELS = {"meaning": "意味", "scene": "場面", "cloze": "穴埋め", "main": "", "explicit_information": "書いてあることを探す",
              "sequence": "順番", "cause_purpose": "理由・目的", "main_idea": "要点", "reference": "指すもの", "evidence": "根拠"}
SET_UNITS = ("idiom", "proverb", "fourchar")
STATE_NAMES = {"ok": "身についている", "unstable": "不安定", "weak": "つまずき", "few": "記録が少ない", "none": "未学習"}
KIND_TASK = {
    "knowledge": ("間違えた言葉の意味を例文で教え、数日あけて同じ言葉をもう一度出す",
                  "前提は身についているので、手前をやり直しても正答率は上がりません。足りないのは言葉の数なので、言葉そのものを増やすのが近道です。"),
    "question": ("答える前に「何を聞かれている？」を子どもに言い直させてから選ぶ",
                 "言葉の意味は分かっているので、言葉を増やすより、問いを確かめる習慣のほうが効くためです。"),
    "usage": ("「どんなときに言う？」と聞き、子ども自身に場面や文を作らせる",
              "意味は知っているので、覚え直しではなく、使う練習が要るためです。"),
    "retain": ("新しい言葉を増やす前に、数日あけて同じ言葉をもう一度出す",
               "一度は正解できているので、新しく教えるより、間をあけた復習のほうが効くためです。"),
    "text": ("同じ問題を読み上げありで解き直し、次にふりがなを指でなぞって声に出してから答える",
             "読み上げなら解けるので、言葉の力ではなく、文字を読む練習が要るためです。"),
    "skill": ("文章の中の手がかりに線を引いてから答える", "言葉ではなく、文章の読み取り方でつまずいているためです。"),
}


# 先週と同じ原因が続いたときの課題。（減ったとき＝次の段階へ進める, 減らなかったとき＝やり方を変える）
KIND_NEXT = {
    "knowledge": ("同じ教え方を続け、覚えた言葉を会話の中で1日1回使う段階へ進める",
                  "一度に教える言葉を1日2〜3語にしぼり、教えた翌日に同じ言葉を必ずもう一度出す"),
    "prereq": ("手前の内容の練習を続け、直近5回80%以上になったら、止めていた問題を少しずつ戻す",
               "いまの問題をいったん止めて、手前の内容だけにしぼる。それでも変わらなければ、さらに手前を確かめる"),
    "question": ("問いの言い直しを続け、声に出さず頭の中で言い直す段階へ進める",
                 "親が問いを読み、子どもが「何をさがすか」を声に出して言えてから、選択肢を見せる"),
    "usage": ("子どもが作った場面や文を、その日の会話や日記で1回使う段階へ進める",
              "子どもに場面を作らせる前に、親が場面を2つ示し、どちらで使うかを選ばせる"),
    "retain": ("復習の間隔を、数日から1週間に広げる", "復習の間隔を短くし、教えた翌日と3日後の2回、同じ言葉を出す"),
    "text": ("読み上げなしで解く問題を少しずつ増やす", "まず親と一緒に問題文を声に出して読み、読めない字に印をつけてから解く"),
    "skill": ("同じやり方で、少し長い文章に進む", "答えを選ぶ前に、根拠になる文を指で示させる"),
}
FACTOR_NEXT = {
    "grammar_term": ("「うごき・ようす・名前」の言い分けを続け、アプリの仲間分け（中級）を1日に数問だけ戻す",
                     "アプリの仲間分け（中級）はいったん止め、カードや身の回りの言葉で「うごき・ようす・名前」の仲間分けを先にする。言い分けられるようになってから再開する"),
    "meaning_missing": ("意味の問題を続け、正解できた言葉から場面・穴埋めに戻す", "場面・穴埋めはいったん止め、意味の問題だけにしぼる"),
}
CHANGE_BIG = 15  # 誤答の割合の差がこのポイント以上なら「大きく」改善・悪化（◎・×）
CHANGE_POINTS, CHANGE_MIN_ANSWERS = 5, 5  # 割合の差がこのポイント未満なら「ほぼ同じ」。その週の解答がこれ未満なら比べない


def red(text):
    """判定の中の重要な箇所（結論と決め手の数字）を赤字にする。"""
    return f'<font color="#c62828">{text}</font>'


def week_kinds(u):
    """その週（直近7日）の誤答を、原因の種類ごとに数える。"""
    out = {}
    for f in u.get("factors", []):
        k = KIND_OF.get(f["factor"], "skill")
        out[k] = out.get(k, 0) + (f.get("n7") or 0)
    return out


def report_skills(u):
    return u.get("_skills") or []


def compare(u, d, prev_report):
    """先週の課題 → 今週の実行 → 結果（PDCA の P・D・C）。先週の判定がない単元は None。
    戻り値：plan（先週の課題）, do（今週アプリで解いた数の事実）, text（結果の事実）, mark（◎○△×－・未実施）, task/why（今週の課題を変えるとき）"""
    if not prev_report or not d:
        return None
    pu = next((x for x in prev_report.get("units", []) if x["unit"] == u["unit"]), None)
    pd = diagnose(prev_report, pu) if pu else None
    if not pd or pd["kind"] in ("hold", "check"):
        return None
    kind = pd["kind"]
    a_now, a_prev = u.get("answers_7d") or 0, pu.get("answers_7d") or 0
    same = d["kind"] == kind and d["short"].split("」")[0] == pd["short"].split("」")[0]
    name = UNIT_NAMES.get(u["unit"], u["unit"])
    out = {"prev_title": cause_title(pd), "kind": kind, "same": same, "task": None, "why": None, "plan": pd["task"]}
    if pd.get("root_key"):
        # 先週の真の原因が「手前の内容」だったときは、その内容を今週解いた数と、直近5回の正答率で見る。
        key = pd["root_key"]
        now_row = next((r for r in report_skills(u) if (r["unit"], r["sub"], r["level"]) == key), None)
        old_row = next((r for r in prev_report.get("skills", []) if (r["unit"], r["sub"], r["level"]) == key), None)
        target = skill_label(key)
        done = (now_row["n_all"] - old_row["n_all"]) if now_row and old_row else 0
        out["do"] = f"今週「{target}」を{done}問解いた" if done else f"今週「{target}」は解いていない（0問）"
        if not done:
            return {**out, "status": "undone", "mark": "未実施", "text": "先週の課題に当たる問題を解いていないため、結果は出ていません。"}
        r_now, r_prev = now_row["r5_ok"] / now_row["r5_n"] * 100, old_row["r5_ok"] / old_row["r5_n"] * 100
        figure = f"「{target}」の直近5回の正答率：先週{r_prev:.0f}%→今週{r_now:.0f}%"
        status = "down" if r_now - r_prev >= 20 else "up" if r_prev - r_now >= 20 else "flat"
        big_change = abs(r_now - r_prev) >= 40  # 直近5回で2問分以上の差
    else:
        out["do"] = f"今週「{name}」を{a_now}問解いた" if a_now else f"今週「{name}」は解いていない（0問）"
        if not a_now:
            return {**out, "status": "undone", "mark": "未実施", "text": "この単元を解いていないため、結果は出ていません。"}
        if a_now < CHANGE_MIN_ANSWERS or a_prev < CHANGE_MIN_ANSWERS:
            return {**out, "status": "unknown", "mark": "", "text": f"解いた数が少なく（先週{a_prev}問・今週{a_now}問）、増減は判定できません。"}
        e_now, e_prev = week_kinds(u).get(kind, 0), week_kinds(pu).get(kind, 0)
        r_now, r_prev = e_now / a_now * 100, e_prev / a_prev * 100
        figure = f"「{KINDS[kind]}」の誤答：先週{a_prev}問中{e_prev}問→今週{a_now}問中{e_now}問"
        status = "up" if r_now - r_prev >= CHANGE_POINTS else "down" if r_prev - r_now >= CHANGE_POINTS else "flat"
        big_change = abs(r_now - r_prev) >= CHANGE_BIG
    # 事実だけを書く（増えたら増えたと書く。減った理由が課題かどうかは、記録からは分からないので書かない）。
    word = {"up": red("悪化"), "down": "改善", "flat": "変化なし"}[status]
    # 一覧に出す評価：◎＝大きく改善、○＝改善、△＝悪化、×＝大きく悪化
    mark = {"down": "◎" if big_change else "○", "up": "×" if big_change else "△", "flat": "－"}[status]
    out.update(status=status, mark=mark, text=f"{word}。{figure}")
    if same and kind in KIND_NEXT:
        go_on, change = FACTOR_NEXT.get(d.get("root_factor"), KIND_NEXT[kind])
        if status == "down":
            out["task"] = go_on
            out["why"] = "先週の課題を実行した週に誤答が減ったので、同じ内容をくり返さず、一歩先へ進めます。"
        else:
            out["task"] = change
            out["why"] = ("先週の課題を実行しても誤答が" + ("増えた" if status == "up" else "減らなかった")
                          + "ので、同じ課題をくり返さず、やり方を変えます。")
    return out


def skill_label(key):
    unit, sub, level = key
    name = UNIT_NAMES.get(unit, unit)
    sub_name = SUB_LABELS.get(sub, sub)
    return name + (f"・{sub_name}" if sub_name else "") + (f"（{LEVEL_NAMES.get(level, level)}）" if level else "")


def prereq_rules(key):
    """（前提の単元・形・級, なぜ要るか）。教材の中身から人が決めた仮の対応で、記録から自動で作ったものではない。"""
    unit, sub, level = key
    out = []
    if unit in SET_UNITS and sub in ("scene", "cloze"):
        out.append(((unit, "meaning", level), "その言葉の意味を知っている"))
    if unit == "reading" and sub == "cause_purpose":
        out += [((unit, "explicit_information", level), "書いてあることを文章から探せる"), ((unit, "sequence", level), "出来事の順番を追える")]
    if unit == "reading" and sub == "main_idea":
        out += [((unit, "cause_purpose", level), "理由・目的をつなげられる"), ((unit, "explicit_information", level), "書いてあることを文章から探せる")]
    if level in LEVELS and LEVELS.index(level) > 0:
        out.append(((unit, sub, LEVELS[LEVELS.index(level) - 1]), "やさしい級の言葉で、同じ問い方に答えられる"))
    if unit == "fourchar" and sub == "meaning":
        out += [(("kanji", "main", "beginner"), "漢字1字ずつの意味が分かる"), (("threechar", "meaning", "beginner"), "短い熟語（三字熟語）の意味が分かる")]
    if unit in ("opposite", "synonym"):
        out.append((("kanji", "main", "beginner"), "熟語の意味を、漢字の意味から推し量る") if level != "beginner"
                   else (("wago", "meaning", "beginner"), "ふだんの言葉（和語）の意味が分かる"))
    return out


def skill_state(row):
    if not row or not row.get("n_all"):
        return "none"
    if row["n_all"] < SKILL_MIN_N:
        return "few"
    rate = row["r5_ok"] / row["r5_n"] * 100
    return "ok" if rate >= OK_RATE else "unstable" if rate >= WEAK_RATE else "weak"


def skill_figure(row):
    if not row or not row.get("n_all"):
        return "記録なし"
    m, d = row["last_at"][5:].split("-")
    return (f"直近5回{pct(row['r5_ok'], row['r5_n'])}・通算{pct(row['ok_all'], row['n_all'])}"
            f"（{row['n_all']}問・最後は{int(m)}/{int(d)}）")


def trace(stats, key, depth=1, seen=None):
    """前提を遡った一覧 [(深さ, key, なぜ, 状態, 記録, 子)]。身についている前提の、さらに手前は見ない。"""
    seen = seen if seen is not None else {key}
    nodes = []
    for pre, why in prereq_rules(key):
        if pre in seen:
            continue
        seen.add(pre)
        row = stats.get(pre)
        st = skill_state(row)
        kids = trace(stats, pre, depth + 1, seen) if st != "ok" and depth < 3 else []
        nodes.append({"depth": depth, "key": pre, "why": why, "state": st, "row": row, "kids": kids})
    return nodes


def walk(nodes):
    for n in nodes:
        yield n
        yield from walk(n["kids"])


def diagnose(report, u):
    """単元の「真の原因」。skills（v3）がないときは None。"""
    stats = {(r["unit"], r["sub"], r["level"]): r for r in report.get("skills") or []}
    mine = [r for r in stats.values() if r["unit"] == u["unit"] and r.get("ng4w")]
    if not mine:
        return None
    wrong = u["answers"] - u["correct"]
    kinds = {}
    for f in u.get("factors", []):
        k = KIND_OF.get(f["factor"], "skill")
        kinds[k] = kinds.get(k, 0) + f["n"]
    ranked = sorted(((n, k) for k, n in kinds.items() if k != "hold"), reverse=True)
    main = ranked[0][1] if ranked else None
    focus_row = max(mine, key=lambda r: (r["ng4w"], -r["r5_ok"]))
    focus = (focus_row["unit"], focus_row["sub"], focus_row["level"])
    tree = trace(stats, focus)
    flat = list(walk(tree))
    # いちばん手前のつまずき：つまずき・不安定のうち、その手前に同じ状態のものがない前提
    roots = [n for n in flat if n["state"] in ("weak", "unstable") and not any(k["state"] in ("weak", "unstable") for k in walk(n["kids"]))]
    roots.sort(key=lambda n: (n["row"]["r5_ok"] / n["row"]["r5_n"], -n["depth"]))
    unknown = [n for n in flat if n["state"] in ("few", "none")]
    top = bottleneck(u)
    tips = factor_info(u["unit"], top["factor"])["tips"] if top else []
    where = f"誤答がいちばん多いのは「{skill_label(focus)}」（直近4週の誤答{focus_row['ng4w']}問）です。"
    new = stage_counts(u)[1]
    root_key = root_factor = None
    if roots:
        root_key = roots[0]["key"]
        b = roots[0]
        name = skill_label(b["key"])
        kind = "prereq"
        short = f"「{name}」が{STATE_NAMES[b['state']]}"
        cause = (f"{where}その前提になる「{name}」（{b['why']}）が{STATE_NAMES[b['state']]}でした（{skill_figure(b['row'])}）。"
                 + ("この前提のさらに手前は身についているので、ここは言葉そのものをまだ知らない段階（単純な知識不足）です。" if b["kids"] and all(k["state"] == "ok" for k in walk(b["kids"])) else ""))
        task = f"先に「{name}」を固める（直近5回{OK_RATE}%以上が目安）。「{skill_label(focus)}」はそのあとに進める"
        why = "手前が不安定なままでは、この問題をくり返しても同じ所で止まるためです。"
    elif main == "prereq":
        kind = "prereq"
        fac = max((f for f in u["factors"] if KIND_OF.get(f["factor"]) == "prereq"), key=lambda f: f["n"])
        info = factor_info(u["unit"], fac["factor"])
        root_factor = fac["factor"]
        short = info["name"]
        ok_pre = [n for n in flat if n["state"] == "ok"]
        cause = (where + info["what"] + (f"手前の「{skill_label(ok_pre[0]['key'])}」は身についています（{skill_figure(ok_pre[0]['row'])}）。" if ok_pre else "")
                 + ("この言葉を学ぶ単元は、いまのアプリにありません。" if fac["factor"] == "grammar_term" else ""))
        task = "。".join(info["tips"]) or "手前の内容を先に教える"
        why = "手前の知識がないまま同じ問題をくり返しても、当て推量が続くためです。"
    elif main == "knowledge" and unknown and not [n for n in flat if n["state"] == "ok"]:
        b = unknown[0]
        name = skill_label(b["key"])
        kind = "check"
        short = f"前提の「{name}」が{STATE_NAMES[b['state']]}で、まだ切り分けられない"
        cause = f"{where}前提の「{name}」（{b['why']}）は{STATE_NAMES[b['state']]}で、身についているか判断できません。"
        task = f"「{name}」を1回（8問前後）解いて確かめる。{OK_RATE}%以上なら、単純な知識不足として言葉そのものを教える"
        why = "前提が原因かどうかを先に切り分けると、教える場所をまちがえずに済むためです。"
    else:
        kind = main or "hold"
        pre_ok = "前提は身についているので、手前には戻りません。" if flat and all(n["state"] == "ok" for n in flat) else ""
        if kind == "knowledge":
            level = LEVEL_NAMES.get(focus[2], "")
            short = f"{level}の言葉そのものを、まだ知らない"
            cause = (f"{where}{pre_ok}{level}の言葉そのものを、まだ知らないだけです"
                     f"（知識不足の誤答{kinds['knowledge']}問のうち、初めて出た言葉が{new}問）。")
        else:
            short = factor_info(u["unit"], top["factor"])["name"] if top else KINDS.get(kind, "")
            cause = f"{where}{pre_ok}言葉を知らないのではなく、{KINDS.get(kind, '')}の誤答がいちばん多くなっています。"
        task, why = KIND_TASK.get(kind, ("", ""))
        if tips and top and KIND_OF.get(top["factor"], "skill") == kind:
            task = "。".join(tips)
    second = ranked[1] if len(ranked) > 1 and ranked[1][0] >= 0.7 * ranked[0][0] and kind == main else None
    return {"kinds": ranked, "hold": kinds.get("hold", 0), "kind": kind, "short": short, "cause": cause, "task": task, "why": why,
            "rows": flat, "second": second, "wrong": wrong, "root_key": root_key, "root_factor": root_factor}


def cause_title(d):
    return ("前提を確かめる" if d["kind"] == "check" else KINDS.get(d["kind"], "")) + "：" + d["short"]


S = {
    "title": ParagraphStyle("title", fontName="JP", fontSize=19, leading=25, textColor=GREEN),
    "sub": ParagraphStyle("sub", fontName="JP", fontSize=9, leading=13, textColor=GRAY),
    "h1": ParagraphStyle("h1", fontName="JP", fontSize=13, leading=18, textColor=GREEN, spaceBefore=7, spaceAfter=4,
                         keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="JP", fontSize=10.5, leading=14, spaceAfter=2),
    "body": ParagraphStyle("body", fontName="JP", fontSize=10, leading=15),
    "big": ParagraphStyle("big", fontName="JP", fontSize=14, leading=19, textColor=ACCENT),
    "cell": ParagraphStyle("cell", fontName="JP", fontSize=9, leading=12, wordWrap="CJK"),
    "text": ParagraphStyle("text", fontName="JP", fontSize=9.6, leading=13.5, wordWrap="CJK"),
    "big2": ParagraphStyle("big2", fontName="JP", fontSize=12, leading=16, textColor=ACCENT, wordWrap="CJK", spaceAfter=2),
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


def cause_block(d, name="", trend=None):
    """真の原因：先週からの変化、前提を遡った表、課題・なぜこの課題か。"""
    inner = [Paragraph(f"<b>{name}の真の原因　{cause_title(d)}</b>", S["h2"])]
    if trend:
        inner += [Paragraph("<b>先週からの変化：</b>" + trend["text"], S["cell"]), Spacer(1, 1 * mm)]
    if d["rows"]:
        rows = [["もとになる内容（前提）", "なぜ要るか", "状態", "アプリの記録"]]
        for n in d["rows"]:
            rows.append(["　" * (n["depth"] - 1) + ("└ " if n["depth"] > 1 else "") + skill_label(n["key"]), n["why"],
                         f"<b>{STATE_NAMES[n['state']]}</b>" if n["state"] in ("weak", "unstable") else STATE_NAMES[n["state"]],
                         skill_figure(n["row"])])
        inner.append(table(rows, [40 * mm, 50 * mm, 22 * mm, 52 * mm]))
        inner.append(Spacer(1, 1 * mm))
    else:
        inner.append(Paragraph("この単元には、アプリの中で遡れる前提の単元がありません。", S["note"]))
    inner.append(Paragraph(d["cause"] + (f"次に多いのは「{KINDS[d['second'][1]]}」（{d['second'][0]}問）で、差はわずかです。" if d["second"] else ""), S["cell"]))
    task, why = (trend["task"], trend["why"]) if trend and trend.get("task") else (d["task"], d["why"])
    if task:
        label = "今週の課題（先週から変更）：" if trend and trend.get("task") else "課題："
        inner += [Spacer(1, 1 * mm), Paragraph(f"<b>{label}</b>{task}", S["cell"]),
                  Paragraph(f"<b>なぜこの課題か：</b>{why}", S["cell"])]
    return boxed(inner, bg=colors.white, border=GREEN, pad=6)


def unit_block(u, out, temp, idx, big=False, diag=None, prev_u=None, trend=None):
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
    if diag:
        flows.append(Paragraph("原因の種類：" + "・".join(f"{KINDS[k]} {n}問" for n, k in diag["kinds"])
                               + (f"・判断保留 {diag['hold']}問" if diag["hold"] else ""), S["flow"]))
    elif new or hold:
        flows.append(Paragraph("誤答の内訳：" + "・".join(parts), S["flow"]))
    flows.append(Spacer(1, 1.5 * mm))
    left_w, right_w = 104 * mm, WIDTH - 104 * mm - 3 * mm
    if top:
        info = factor_info(u["unit"], top["factor"])
        inner = [Paragraph(f"<b>{info['name']}</b>", S["big"]),
                 Paragraph(f"判定できた誤答 {sum(f['n'] for f in staged)}問のうち <b>{top['n']}問</b>"
                           f"（{pct(top['n'], sum(f['n'] for f in staged))}）がこの段階です。" + second_note(u, top), S["cell"]),
                 Spacer(1, 1 * mm), Paragraph(info["what"], S["cell"])]
        if prev_u and (prev_u.get("answers_7d") or 0) >= CHANGE_MIN_ANSWERS and (u.get("answers_7d") or 0) >= CHANGE_MIN_ANSWERS:
            before = next((f.get("n7") or 0 for f in prev_u.get("factors", []) if f["factor"] == top["factor"]), 0)
            inner.append(Paragraph(f"この段階の誤答：先週{prev_u['answers_7d']}問中{before}問 → 今週{u['answers_7d']}問中{top.get('n7') or 0}問", S["cell"]))
        if info["tips"]:
            inner += [Spacer(1, 1 * mm), Paragraph("<b>おうちでできること</b>", S["cell"])]
            inner += [Paragraph("・" + t, S["cell"]) for t in info["tips"]]
            if trend and trend.get("task"):
                inner.append(Paragraph("※ここは毎週同じ内容です。今週は、下の「今週の課題（先週から変更）」を優先してください。", S["cell"]))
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


# ── 今週の取り組みの判定（きびしめ。そろばんの週次レポート soroban_weekly_report.py の assess と同じ考え方・同じ言い方）──
def effort_review(report):
    """今週の取り組みの判定。全体の誤答率は解く単元や級が変わると動くので、正確さは
    「前週も今週も10問以上解いた単元・級」だけで比べ、偶然の範囲をこえたときだけ変化とする。
    effort（v3）がないとき、どちらかの週が20問未満のときは None。戻り値：{"verdict", "tone", "lines"}"""
    eff = report.get("effort") or {}
    t, p = eff.get("this"), eff.get("prev")
    if not t or not p or (t.get("n") or 0) < 20 or (p.get("n") or 0) < 20:
        return None
    cells = report.get("effort_cells") or []
    cur = {(c["unit"], c["level"]): c for c in cells if c["wk"] == "this"}
    old = {(c["unit"], c["level"]): c for c in cells if c["wk"] == "prev"}
    # 1) 正確さ：同じ単元・級どうしで比べる（今週の解答数で重みづけ。Cochran-Mantel-Haenszel 検定）
    common = [k for k in cur if k in old and cur[k]["n"] >= 10 and old[k]["n"] >= 10]
    acc = {"dir": None}
    if common:
        n1 = sum(cur[k]["n"] for k in common)
        e1 = sum(cur[k]["n"] - cur[k]["ok"] for k in common)
        std = sum(cur[k]["n"] * (old[k]["n"] - old[k]["ok"]) / old[k]["n"] for k in common)
        a = ex = var = 0.0
        for k in common:
            tn, qn = cur[k]["n"], old[k]["n"]
            te, qe = tn - cur[k]["ok"], qn - old[k]["ok"]
            m, n = te + qe, tn + qn
            a += te
            ex += tn * m / n
            var += tn * qn * m * (n - m) / (n * n * (n - 1))
        chi = (max(0.0, abs(a - ex) - 0.5) ** 2 / var) if var else 0.0
        rt, rp = e1 / n1 * 100, std / n1 * 100
        clear = chi >= 2.71 and abs(rt - rp) >= 5          # 偶然では10回に1回も起きない差
        acc = {"dir": ("up" if rt < rp else "down") if clear else "same", "this": rt, "prev": rp, "n": n1}
    # 2) 内容のレベル：中級以上の問題の割合と、直近4週で解いていなかった単元・級にどれだけ進んだか
    upper = lambda d: sum(c["n"] for k, c in d.items() if k[1] in ("intermediate", "advanced"))
    up_t, up_p = upper(cur) / t["n"] * 100, upper(old) / p["n"] * 100
    four = {}
    for r in report.get("skills") or []:
        four[(r["unit"], r["level"])] = four.get((r["unit"], r["level"]), 0) + (r.get("n4w") or 0)
    new = [k for k, c in cur.items() if k not in old and four.get(k, 0) <= c["n"]]
    nn = sum(cur[k]["n"] for k in new)
    hard = new if nn >= 0.15 * t["n"] else [k for k in cur if k[1] in ("intermediate", "advanced")]
    hn = sum(cur[k]["n"] for k in hard)
    he = sum(cur[k]["n"] - cur[k]["ok"] for k in hard)
    lv = "up" if nn >= 0.15 * t["n"] or up_t - up_p >= 10 else "down" if up_p - up_t >= 10 else "same"
    rate = he / hn * 100 if hn else None
    # 3) 速さ（同じ単元・級の、正解までの時間の中央値）と量
    sp_t = {(c["unit"], c["level"]): c for c in report.get("effort_speed") or [] if c["wk"] == "this"}
    sp_p = {(c["unit"], c["level"]): c for c in report.get("effort_speed") or [] if c["wk"] == "prev"}
    pairs = [(sp_t[k]["med_ms"] / sp_p[k]["med_ms"], sp_t[k]["n"]) for k in common
             if k in sp_t and k in sp_p and sp_t[k]["n"] >= 5 and sp_p[k]["n"] >= 5 and sp_p[k]["med_ms"]]
    speed = sum(r * w for r, w in pairs) / sum(w for _, w in pairs) if pairs else None
    # 判定（そろばんと同じ分け方）
    a = acc["dir"]
    unsettled = lv == "up" and rate is not None and rate >= 25
    if a == "up" and lv != "down":
        verdict, tone = "意味があった" + ("（ただし、むずかしくした問題はまだ身についていない）" if unsettled else ""), "good"
    elif a == "up":
        verdict, tone = "一部に意味があった（正確さは上がったが、内容はやさしくなった）", "mid"
    elif a == "down" and lv == "up":
        verdict, tone = "判断は保留（むずかしくした分、誤答が増えた）", "mid"
    elif a == "down":
        verdict, tone = "後退している", "bad"
    elif lv == "up":
        verdict, tone = ("一部に意味があった（先には進んだが、まだ身についていない）", "mid") if unsettled \
            else ("意味があった（むずかしい内容に進み、正確さを保った）", "good")
    elif a is None:
        verdict, tone = "判定できない（前週と同じ単元を解いていない）", "mid"
    else:
        verdict, tone = "伸びは確認できない", "bad"
    lines = []
    if a is None:
        lines.append("正確さ：前週も今週も10問以上解いた単元・級がなく、比べられません")
    else:
        word = {"up": "はっきり下がりました", "down": "はっきり上がりました", "same": "差は偶然の範囲です"}[a]
        lines.append(f"正確さ（前週と同じ単元・級だけで比較・{acc['n']}問）：誤答率 "
                     + red(f"{acc['prev']:.0f}% → {acc['this']:.0f}%。{word}"))
    if lv == "up":
        if nn >= 0.15 * t["n"]:
            names = "・".join(skill_label((k[0], "main", k[1])) for k in sorted(new, key=lambda k: -cur[k]["n"])[:2])
            what = f"新しい単元・級（{names}{' など' if len(new) > 2 else ''}）が解答の{nn / t['n'] * 100:.0f}%"
        else:
            what = f"中級以上の問題が解答の{up_p:.0f}% → {up_t:.0f}%"
        lines.append(f"内容のレベル：{red('上がりました')}。{what}。"
                     + (red(f"その誤答率は{rate:.0f}%で、まだ身についていません") if unsettled else f"その誤答率は{rate:.0f}%です"))
    else:
        word = "下がりました" if lv == "down" else "変わっていません"
        lines.append(f"内容のレベル：{red(word)}（中級以上の問題は解答の{up_p:.0f}% → {up_t:.0f}%）")
    tail = f"解答 {p['n']}問 → {t['n']}問（学習 {p['days']}日 → {t['days']}日）"
    if speed is not None:
        pc = abs(1 - speed) * 100
        tail += "。同じ単元・級の正解までの時間は" + ("ほぼ同じ" if pc < 10 else
                                         red(f"約{pc:.0f}%{'短く' if speed < 1 else '長く'}なりました"))
    lines.append("量と速さ：" + tail)
    # 国語だけの見方：同じ言葉の前回の答えと比べる
    if (t.get("retry_n") or 0) >= 5 and (p.get("retry_n") or 0) >= 5:
        keep = (f"。前回正解した言葉をまた正解できた割合は {pct(p['keep_ok'], p['keep_n'])} → {pct(t['keep_ok'], t['keep_n'])}"
                if (t.get("keep_n") or 0) >= 5 and (p.get("keep_n") or 0) >= 5 else "")
        lines.append(f"解き直し：前回まちがえた言葉を今回は正解できた割合は {pct(p['retry_ok'], p['retry_n'])} → "
                     f"{pct(t['retry_ok'], t['retry_n'])}（{t['retry_n']}問）" + keep)
    return {"verdict": verdict, "tone": tone, "lines": lines}


def focus_review(report):
    """先週いちばん解いた単元の、今週の正答率とその評価（2027-01-01）。
    単元全体の正答率は級の混ざり方で上下するので、評価は「両週とも5問以上解いた級」どうしで比べ、
    偶然の範囲をこえた差（effort_review と同じ検定・同じ線）だけを「上がった／下がった」とする。
    戻り値：{"unit", "short", "verdict", "tone", "lines"}。effort_cells がない、先週の解答がないときは None。"""
    cells = report.get("effort_cells") or []
    old, cur = {}, {}
    for c in cells:
        (old if c["wk"] == "prev" else cur if c["wk"] == "this" else {}).setdefault(c["unit"], {})[c["level"]] = c
    if not old:
        return None
    tot = lambda d: (sum(c["n"] for c in d.values()), sum(c["ok"] for c in d.values()))
    unit = max(old, key=lambda u: tot(old[u])[0])
    name = UNIT_NAMES.get(unit, unit)
    pn, pok = tot(old[unit])
    tn, tok = tot(cur.get(unit, {}))
    head = f"先週いちばん解いた「{name}」：先週 {pn}問・正答率 {pct(pok, pn)} → 今週 "
    if not tn:
        verdict = "今週は解いていない（評価できない）"
        return {"unit": name, "short": f"{name} {pct(pok, pn)}→今週なし", "verdict": verdict, "tone": "bad",
                "lines": [head + red("0問")]}
    lines = [head + f"{tn}問・正答率 {pct(tok, tn)}"]
    lv = [f"{LEVEL_NAMES.get(l, l)} " + (f"{pct(old[unit][l]['ok'], old[unit][l]['n'])}（{old[unit][l]['n']}問）" if l in old[unit] else "なし")
          + " → " + (f"{pct(cur[unit][l]['ok'], cur[unit][l]['n'])}（{cur[unit][l]['n']}問）" if l in cur[unit] else "なし")
          for l in sorted(set(old[unit]) | set(cur[unit]), key=lambda l: LEVELS.index(l) if l in LEVELS else 9)]
    lines.append("級ごとの正答率：" + "／".join(lv))
    common = [l for l in cur[unit] if l in old[unit] and cur[unit][l]["n"] >= 5 and old[unit][l]["n"] >= 5]
    if not common:
        verdict, tone, short = "比べられない（同じ級を両週とも5問以上解いていない）", "mid", "比べられない"
    else:
        a = ex = var = 0.0
        n1 = e1 = std = 0.0
        for l in common:
            t, q = cur[unit][l], old[unit][l]
            te, qe = t["n"] - t["ok"], q["n"] - q["ok"]
            m, n = te + qe, t["n"] + q["n"]
            a += te
            ex += t["n"] * m / n
            var += t["n"] * q["n"] * m * (n - m) / (n * n * (n - 1)) if n > 1 else 0
            n1 += t["n"]
            e1 += te
            std += t["n"] * qe / q["n"]
        chi = (max(0.0, abs(a - ex) - 0.5) ** 2 / var) if var else 0.0
        rt, rp = 100 - e1 / n1 * 100, 100 - std / n1 * 100   # 正答率（先週は今週の級の配分にそろえた値）
        lvname = "・".join(LEVEL_NAMES.get(l, l) for l in common)
        diff = rt - rp
        if chi >= 2.71 and abs(diff) >= 5:
            verdict, tone = ("上がった", "good") if diff > 0 else ("下がった", "bad")
            verdict += "（偶然では説明しにくい差）"
        elif abs(diff) >= 10:
            verdict, tone = ("上がった傾向" if diff > 0 else "下がった傾向") + "（ただし問題数が少なく、偶然の範囲）", "mid"
        else:
            verdict, tone = "変わらない（差は偶然の範囲）", "mid"
        short = f"{lvname} {rp:.0f}%→{rt:.0f}%"
        lines.append(f"同じ級（{lvname}）どうしで比べた正答率：{rp:.0f}% → {rt:.0f}%（今週 {int(n1)}問）")
    if tn < pn * 0.5:
        lines.append(f"量：{pn}問 → {tn}問（" + red(f"先週の{tn / pn * 100:.0f}%に減りました") + "）")
    return {"unit": name, "short": f"{name} {pct(pok, pn)}→{pct(tok, tn)}（{short}）", "verdict": verdict, "tone": tone,
            "lines": lines}


def slack_text(report, prev_report=None):
    """Slack投稿の本文（短い要約）。"""
    summ = report.get("summary") or {}
    this, prev = summ.get("this", {}), summ.get("prev", {})
    lines = [f"国語（ことば）つまずきレポート（{md(report['week_start'])}〜{md(report['period_end'])}）",
             f"今週 {this.get('answers', 0)}問・正答率 {pct(this.get('correct', 0), this.get('answers', 0))}"
             f"（前週 {pct(prev.get('correct', 0), prev.get('answers', 0))}）"]
    review = effort_review(report)
    if review:
        lines.append("今週の取り組みの判定：" + review["verdict"])
    diags = [(u, diagnose(report, u)) for u in report.get("units", [])]
    diags = [(u, d) for u, d in diags if d and d["kind"] != "hold"][:3]
    tops = [(u, bottleneck(u)) for u in report.get("units", [])]
    tops = [(u, t) for u, t in tops if t][:3]
    if diags:
        lines.append("真の原因：" + "／".join(f"{UNIT_NAMES.get(u['unit'], u['unit'])}＝{cause_title(d)}" for u, d in diags))
    elif tops:
        lines.append("いまのボトルネック：" + "／".join(
            f"{UNIT_NAMES.get(u['unit'], u['unit'])}＝{factor_info(u['unit'], t['factor'])['name']}" for u, t in tops))
    else:
        lines.append("いまのボトルネック：誤答が少なく、まだ判定できる単元がありません")
    trends = [(u, compare({**u, "_skills": report.get("skills") or []}, diagnose(report, u), prev_report)) for u in report.get("units", [])]
    if any(t and t.get("mark") in ("◎", "○", "△", "×", "未実施") for _, t in trends):
        lines.append("先週から：" + "／".join(f"{UNIT_NAMES.get(u['unit'], u['unit'])} {t['mark']}" for u, t in trends if t and t.get("mark") in ("◎", "○", "△", "×", "未実施"))
                     + "（◎○＝改善、△×＝悪化、未実施＝先週の課題を解いていない）")
    focus = focus_review(report)
    if focus:
        lines.append(f"先週いちばん解いた単元：{focus['short']}　評価：{focus['verdict']}")
    if attitude.slack_line(report.get("attitude")):
        lines.append(attitude.slack_line(report["attitude"]))
    return "\n".join(lines)


def build(report, out, prev_report=None):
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
        Spacer(1, 2 * mm),
    ]

    def render():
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

    if report.get("skills") and any(diagnose(report, u) for u in units):
        story += compact_story(report, out, prev_report, temp)
        render()
        return

    # ここから下は、古い判定（v1・v2）の結果を渡されたときの形。
    tops = [(u, bottleneck(u)) for u in units]
    points = []
    review = effort_review(report)
    if this.get("answers"):
        points.append(f"今週は {this['answers']}問（{this.get('units', 0)}単元）、正答率 <b>{pct(this['correct'], this['answers'])}</b>"
                      + (f"（前週 {pct(prev['correct'], prev['answers'])}）" if prev.get("answers") else ""))
    diags = {u["unit"]: diagnose(report, u) for u in units}
    trends = {u["unit"]: compare({**u, "_skills": report.get("skills") or []}, diags[u["unit"]], prev_report) for u in units}
    prev_units = {x["unit"]: x for x in (prev_report or {}).get("units", [])}
    ups = [UNIT_NAMES.get(k, k) for k, t in trends.items() if t and t["status"] == "up"]
    downs = [UNIT_NAMES.get(k, k) for k, t in trends.items() if t and t["status"] == "down"]
    if ups or downs:
        points.append("先週の真の原因の誤答：" + "／".join(x for x in (
            "<b>増えた＝" + "・".join(ups) + "</b>" if ups else "",
            "減った＝" + "・".join(downs) if downs else "") if x))
    shown = 0
    for u, t in tops:
        d = diags.get(u["unit"])
        if shown < 3 and d and d["kind"] != "hold":
            points.append(f"{UNIT_NAMES.get(u['unit'], u['unit'])}：<b>{cause_title(d)}</b>")
            shown += 1
        elif shown < 3 and not d and t:
            points.append(f"{UNIT_NAMES.get(u['unit'], u['unit'])}：<b>{factor_info(u['unit'], t['factor'])['name']}</b>")
            shown += 1
    v, tx = ra.get("voice", {}), ra.get("text", {})
    pair = report.get("read_aloud_paired") or {}
    pair_text = (f"同じ問題を読み上げあり・文字だけの両方で解いた{pair['questions']}問で比べると、正答率は読み上げあり{pair['voice']:.0f}%・"
                 f"文字だけ{pair['text']:.0f}%です（これまでの全記録）。") if pair.get("questions") else ""
    if False:  # 読み上げの比較は「今週と前週」の表の下に出す
        points.append(pair_text)
    elif not pair_text and v.get("answers") and tx.get("answers"):
        points.append(f"正答率は読み上げあり {pct(v['correct'], v['answers'])}・文字だけ {pct(tx['correct'], tx['answers'])}"
                      f"（直近4週、{v['answers'] + tx['answers']}問）")
    if review:
        col = {"good": GREEN, "mid": ACCENT, "bad": colors.HexColor("#b3261e")}[review["tone"]]
        big = ParagraphStyle("verdict", parent=S["big"], textColor=col, wordWrap="CJK")
        head = re.sub(r"（(.+)）$", lambda m: red("（" + m.group(1) + "）"), review["verdict"])
        story += [Paragraph("今週の取り組みの判定", S["h1"]),
                  boxed([Paragraph(head, big)] + [Paragraph("・" + x, S["cell"]) for x in review["lines"]], bg=colors.white, border=col),
                  Paragraph("全体の正答率は、解く単元や級が変わると上下するので、前週も今週も10問以上解いた単元・級どうしで比べ、"
                            "偶然の範囲をこえた差だけを変化としています（そろばんのレポートと同じ判定）。", S["note"])]
    story += [Paragraph("今週のポイント", S["h1"]),
              boxed(Paragraph("<br/>".join("・" + p for p in points) or "今週は解答がありませんでした", S["body"]))]

    story += [Paragraph("今週と前週", S["h1"]),
              table([["項目", "今週", "前週"],
                     ["解答数", f"{this.get('answers', 0)}問", f"{prev.get('answers', 0)}問"],
                     ["正答率", pct(this.get("correct", 0), this.get("answers", 0)),
                      pct(prev.get("correct", 0), prev.get("answers", 0))],
                     ["取り組んだ単元", f"{this.get('units', 0)}", f"{prev.get('units', 0)}"]],
                    [70 * mm, 50 * mm, 50 * mm], number_cols=(1, 2))]
    if pair_text:
        story.append(Paragraph(pair_text, S["note"]))

    # 単元の一覧（判定できた単元すべて）
    if units:
        rows = [["単元", "直近4週", "正答率", "真の原因" if any(diags.values()) else "いま止まっている段階"]]
        for u, t in tops:
            d = diags.get(u["unit"])
            rows.append([UNIT_NAMES.get(u["unit"], u["unit"]), f"{u['answers']}問", pct(u["correct"], u["answers"]),
                         f"<b>{cause_title(d)}</b>" if d and d["kind"] != "hold"
                         else f"<b>{factor_info(u['unit'], t['factor'])['name']}</b>" if t
                         else "判断保留（誤答の多くが初めて出た言葉）" if stage_counts(u)[1] > sum(f["n"] for f in stage_counts(u)[0])
                         else "判断保留（一つに絞れない）"])
        story += [Paragraph("単元ごとの真の原因（誤答5問以上の単元）" if any(diags.values()) else "単元ごとのボトルネック（誤答5問以上の単元）", S["h1"]),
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
        "「真の原因」は、誤答を原因の種類に分けたうえで、誤答がいちばん多い問題の前提を遡り、アプリの記録で状態を確かめたものです"
        f"（直近5回の正答率が{OK_RATE}%以上＝身についている、{WEAK_RATE}%未満＝つまずき、その間＝不安定、{SKILL_MIN_N}問未満＝記録が少ない）。"
        "「単純な知識不足」はその言葉を知らないだけのもの、「前提知識不足」は手前の内容が固まっていないものです。"
        "前提の対応は、教材の中身から人が決めた仮のものです。"
        "「先週からの変化」は、先週の時点の記録を今の判定ルールで計算し直したものと比べています（先週のPDFの表記とは異なる場合があります）。"
        f"比べるのは、その週に単元で解いた数に対する誤答の割合で、差が{CHANGE_POINTS}ポイント未満は「ほぼ変わらない」、"
        f"どちらかの週の解答が{CHANGE_MIN_ANSWERS}問未満なら比べません。誤答が減った理由が家庭での取り組みかどうかは、記録からは断定できません。"
        "「本人：」は、間違えたあとに子ども自身が選んだ理由です。「（入れかえの選択肢）」は、ほかの問題から借りた選択肢で、文字の記録がないものです。"
        "3〜4択のため、以前の正解が当て推量だった場合もあります。数えるのは各問題の最初の答えだけです。"
        f"誤答が{MIN_ERRORS}問未満の単元、いちばん多い段階が{MIN_FACTOR}問未満、または判定できた誤答の{MIN_SHARE * 100:.0f}%未満の単元は判断保留にしています。"
        f"判定ルール：{report.get('rule', '')}", S["note"])]

    # 単元ごとの詳細（1ページ目の残りから順に並べる。1単元は途中で分けない）
    for i, (u, t) in enumerate(tops, 1):
        d = diags.get(u["unit"])
        flows, top = unit_block(u, out, temp, i, big=False, diag=d, prev_u=prev_units.get(u["unit"]), trend=trends.get(u["unit"]))
        # 1単元は「見出し＋段階」「真の原因」「実例」の3つに分け、それぞれは途中で分けない（ページの空きを減らす）。
        story.append(KeepTogether([Paragraph(f"{i}. {UNIT_NAMES.get(u['unit'], u['unit'])}", S["h1"])] + flows))
        if d:
            story += [Spacer(1, 1.5 * mm), cause_block(d, UNIT_NAMES.get(u["unit"], u["unit"]), trends.get(u["unit"]))]
        ex = examples_table(u, top, heading=False)
        if ex:
            story.append(KeepTogether(ex))
        story.append(Spacer(1, 3 * mm))

    others = report.get("other_units") or []
    if others:
        cells = [f"{UNIT_NAMES.get(o['unit'], o['unit'])}　{o['answers']}問・正答率 {pct(o['correct'], o['answers'])}" for o in others[:9]]
        cells += [""] * (-len(cells) % 3)
        rows = [cells[i:i + 3] for i in range(0, len(cells), 3)]
        t = Table([[Paragraph(c, S["cell"]) for c in r] for r in rows], colWidths=[WIDTH / 3] * 3)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story += [Paragraph("そのほかの単元（誤答が少なく判定していない・直近4週）", S["h1"]), t]

    render()


TREND_WORD = {"◎": "◎ 改善", "○": "○ 改善", "△": "△ 悪化", "×": "× 悪化", "－": "－ 同じ", "未実施": "未実施"}  # ◎・×は大きな変化


def compact_story(report, out, prev_report, temp):
    """コンパクト版（v3 の結果のとき）。1ページ目＝判定と一覧。今週解いた単元だけ、真の原因・課題・グラフ・実例を出す。"""
    units = report.get("units", [])
    review = effort_review(report)
    diags = {u["unit"]: diagnose(report, u) for u in units}
    trends = {u["unit"]: compare({**u, "_skills": report.get("skills") or []}, diags[u["unit"]], prev_report) for u in units}
    story = []
    if review:
        col = {"good": GREEN, "mid": ACCENT, "bad": colors.HexColor("#b3261e")}[review["tone"]]
        big = ParagraphStyle("verdict", parent=S["big"], textColor=col, wordWrap="CJK")
        head = re.sub(r"（(.+)）$", lambda m: red("（" + m.group(1) + "）"), review["verdict"])
        story += [Paragraph("今週の取り組みの判定", S["h1"]),
                  boxed([Paragraph(head, big)] + [Paragraph("・" + x, S["text"]) for x in review["lines"]], bg=colors.white, border=col)]
    focus = focus_review(report)
    if focus:
        col = {"good": GREEN, "mid": ACCENT, "bad": colors.HexColor("#b3261e")}[focus["tone"]]
        big = ParagraphStyle("focus", parent=S["big"], textColor=col, wordWrap="CJK")
        story += [Paragraph(f"先週いちばん解いた単元（{focus['unit']}）の今週", S["h1"]),
                  boxed([Paragraph(focus["verdict"], big)] + [Paragraph("・" + x, S["text"]) for x in focus["lines"]], bg=colors.white, border=col),
                  Paragraph("単元全体の正答率は、解いた級（初級・中級）の混ざり方で上下するので、評価は両週とも5問以上解いた級どうしで比べています。"
                            "「上がった／下がった」は偶然の範囲をこえた差だけで、差が10ポイント以上でも問題数が少なく偶然の範囲なら「傾向」としています。", S["note"])]
    rows = [["単元", "今週", "直近4週", "真の原因", "先週から"]]
    for u in units:
        d, t = diags.get(u["unit"]), trends.get(u["unit"])
        top = bottleneck(u)
        rows.append([UNIT_NAMES.get(u["unit"], u["unit"]), f"{u.get('answers_7d', 0)}問", f"{u['answers']}問・{pct(u['correct'], u['answers'])}",
                     cause_title(d) if d and d["kind"] != "hold" else factor_info(u["unit"], top["factor"])["name"] if top else "判断保留",
                     TREND_WORD[t["mark"]] if t and t.get("mark") else ""])
    story += [Paragraph("単元ごとの真の原因", S["h1"]), table(rows, [24 * mm, 14 * mm, 28 * mm, 86 * mm, 18 * mm])]
    others = report.get("other_units") or []
    if others:
        story.append(Paragraph("誤答が少なく判定していない単元（直近4週）：" + "／".join(
            f"{UNIT_NAMES.get(o['unit'], o['unit'])} {o['answers']}問・{pct(o['correct'], o['answers'])}" for o in others)
            + "　　先週から：◎＝大きく改善、○＝改善、△＝悪化、×＝大きく悪化、未実施＝先週の課題に当たる問題を解いていない、空欄＝比べられない", S["note"]))
    story += attitude.block(report.get("attitude"), WIDTH, S["h1"])
    idx = 0
    for u in units:
        d = diags.get(u["unit"])
        if not d or not u.get("answers_7d"):
            continue  # 今週解いていない単元は、一覧だけ（先週から変わる材料がないため）
        idx += 1
        t, top = trends.get(u["unit"]), bottleneck(u)
        name = UNIT_NAMES.get(u["unit"], u["unit"])
        inner = [Paragraph(f"<b>{cause_title(d)}</b>", S["big2"])]
        if t:
            inner += [Paragraph(f"<b>先週の課題：</b>{t['plan']}", S["text"]),
                      Paragraph(f"<b>実行：</b>{t['do']}", S["text"]),
                      Paragraph("<b>結果：</b>" + (t["mark"] + " " if t.get("mark") and t["mark"] not in ("－", "未実施") else "") + t["text"], S["text"]),
                      Spacer(1, 1 * mm)]
        inner.append(Paragraph("<b>原因：</b>" + d["cause"] + (f"次に多いのは「{KINDS[d['second'][1]]}」（{d['second'][0]}問）です。" if d["second"] else ""), S["text"]))
        if d["rows"]:
            inner.append(Paragraph("<b>前提の状態：</b>" + "／".join(
                f"{skill_label(n['key'])}＝" + (red(STATE_NAMES[n["state"]]) if n["state"] in ("weak", "unstable") else STATE_NAMES[n["state"]])
                + (f"（直近5回{pct(n['row']['r5_ok'], n['row']['r5_n'])}）" if n["row"] and n["row"].get("n_all") else "") for n in d["rows"]), S["text"]))
        task, why = (t["task"], t["why"]) if t and t.get("task") else (d["task"], d["why"])
        if task:
            inner += [Spacer(1, 1 * mm), Paragraph(f"<b>{'今週の課題（先週から変更）' if t and t.get('task') else '今週の課題（先週と同じ）' if t and t.get('same') else '今週の課題'}：</b>{task}", S["text"]),
                      Paragraph(f"<b>なぜ：</b>{why}", S["text"])]
        left_w, right_w = 112 * mm, WIDTH - 112 * mm - 3 * mm
        left = boxed(inner, bg=ACCENT_BG, border=ACCENT, pad=6, width=left_w)
        path = f"{out}.unit{idx}.png"
        chart = stage_chart(u, path, right_w / mm / 25.4, highlight=top["factor"] if top else None)
        if chart:
            temp.append(path)
            body = Table([[left, chart]], colWidths=[left_w + 3 * mm, right_w])
            body.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                      ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                      ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        else:
            body = left
        head = Paragraph(f"{idx}. {name}　<font size=9 color='#6b7a75'>直近4週{u['answers']}問・正答率{pct(u['correct'], u['answers'])}"
                         f"・誤答{d['wrong']}問（今週{u['answers_7d']}問）</font>", S["h1"])
        block = [head, body]
        exs = ((u.get("examples") or {}).get(top["factor"], []) if top else [])[:2]
        if exs:
            ex_rows = [["まちがえた問題の例", "選んだ答え", "正しい答え", "根拠"]]
            for e in exs:
                sub = SUB_NAMES.get(e.get("sub"), "")
                ex_rows.append([f"{e.get('word') or ''}" + (f"（{sub}）" if sub else ""), e.get("chosen") or "－", e.get("correct") or "－", e.get("evidence") or "－"])
            block.append(table(ex_rows, [36 * mm, 40 * mm, 44 * mm, 50 * mm]))
        story += [KeepTogether(block), Spacer(1, 2 * mm)]
    return story


def load(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):  # execute_sql の結果をそのまま保存した場合
        data = data[0]
        data = next(iter(data.values())) if isinstance(data, dict) and len(data) == 1 else data
    if isinstance(data, str):
        data = json.loads(data)
    return data


STUDY_STAGES, STUDY_WORDS = 3, 5  # 親と学習しようリストの候補：単元ごとに多い段階を3つまで、段階ごとに5語まで
STUDY_CHUNK = 12  # 取り込み用のファイル1つに入れる件数


def study_candidates(report, report_key):
    """親と学習しようリストに入れる問題（候補をふくむ）。
    一覧に出るのは「単元×段階」ごとに1問だけで、残りは候補として裏に入る（保存先のトリガーがまとめる）。
    「一緒にやった」を押した翌日以降に、候補から1問ずつ一覧に補充される（cm_parent_study_refill_v1）。"""
    import parent_study
    items, seen = [], set()
    for u in report.get("units", []):
        name = UNIT_NAMES.get(u["unit"], u["unit"])
        facs = sorted((f for f in u.get("factors", []) if f["factor"] != "pending"), key=lambda f: -f["n"])[:STUDY_STAGES]
        for f in facs:
            info = factor_info(u["unit"], f["factor"])
            tips = "。".join(t.rstrip("。") for t in info.get("tips") or []) or KIND_TASK.get(KIND_OF.get(f["factor"], "skill"), ("",))[0]
            for e in ((u.get("examples") or {}).get(f["factor"]) or [])[:STUDY_WORDS]:
                qid = e.get("question_id")
                if not qid or qid in seen or not parent_study.plain(e.get("correct")):  # 正しい答えが分からない問題は、教えにくいので載せない
                    continue
                seen.add(qid)
                word, sub = parent_study.plain(e.get("word")), SUB_NAMES.get(e.get("sub"), "")
                items.append({"item_key": qid, "question_id": qid, "unit": "国語・" + name, "gap": info.get("name"),
                              "prompt": f"「{word}」" + (f"（{sub}）" if sub else ""),
                              "wrong": parent_study.plain(e.get("chosen")) or "（答えなし）", "right": parent_study.plain(e.get("correct")),
                              "how": (f"「{word}」で：" + tips + "。") if tips else "", "at": e.get("at")})
    return parent_study.doc("kotoba", report_key, report.get("period_end"), items)


def use_app_names(report):
    """単元の名前を、アプリの台帳の名前（unit_labels）にそろえる。"""
    for unit, label in ((report or {}).get("unit_labels") or {}).items():
        if isinstance(label, str) and label.strip():
            UNIT_NAMES[unit] = label.strip()


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    data = load(sys.argv[1])
    prev_data = None
    if len(sys.argv) == 4:  # 先週の時点の結果。読めなくても、比べる欄を出さないだけでレポートは作る。
        try:
            prev_data = load(sys.argv[3])
        except (OSError, ValueError) as exc:
            print(f"先週の結果を読めませんでした（比べる欄は出しません）: {exc}", file=sys.stderr)
    use_app_names(data)
    build(data, sys.argv[2], prev_data)
    with open(sys.argv[2] + ".slack.txt", "w", encoding="utf-8") as fh:
        fh.write(slack_text(data, prev_data))
    print(sys.argv[2])
    # 親と学習しようリスト用（みまもりに取り込む。一覧に出る問題と、その裏の候補）
    # 取り込みは定期実行がSQLに貼って行うので、1回に貼る量を小さくするため STUDY_CHUNK 件ずつのファイルにも分ける
    # （<PDF>.parent_study.1.json, .2.json, …）。全部入りの <PDF>.parent_study.json も残す。
    import glob
    import parent_study
    base = sys.argv[2] + ".parent_study"
    study = study_candidates(data, os.path.basename(sys.argv[2]).removesuffix(".pdf"))
    for old in glob.glob(glob.escape(base) + ".[0-9]*.json"):
        os.remove(old)
    parent_study.write(base + ".json", study)
    for n, i in enumerate(range(0, len(study["items"]), STUDY_CHUNK), 1):
        parent_study.write(f"{base}.{n}.json", {**study, "items": study["items"][i:i + STUDY_CHUNK]})
