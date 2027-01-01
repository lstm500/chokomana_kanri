"""そろばん ミスの傾向 週次PDFレポート（A4・2ページ）。

使い方:
    python3 tools/soroban_weekly_report.py report.json out.pdf

report.json は Supabase の
    select public.cm_soroban_weekly_report_v3('<profile_id>')::text j;
の結果（JSON）をそのまま保存したもの（tools/save_sql_json.py で取り出せる）。
原因の推定は tools/soroban_cause.py（ルール soroban-cause-v3）。

方針：
  - 目的は、子どもの力を伸ばすための「家庭での親子の学習」のPDCAを回すこと。
    Check＝今週の取り組みの判定と先週の対策の結果 → Act/Plan＝いまのボトルネックと対策 → Do＝おうちでできること →
    次の Check＝「来週の確認」に書いた数字（このミスが25%以上減ったか）を翌週のレポートで判定する。
  - 客観的な事実を書く。よく見せるための言い回しはしない（差が偶然の範囲ならそう書く。未達成は未達成と書く）。

書き出すもの：
    out.pdf                    レポート（今週の誤答が0問のときは作らない）
    out.pdf.slack.txt          Slack に投稿する本文
    out.pdf.parent_study.json  親と学習しようリスト用
"""
import json
import os
import re
import statistics
import sys
from datetime import datetime, timedelta, timezone

import matplotlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attitude  # noqa: E402
import parent_study  # noqa: E402
import soroban_cause as sc  # noqa: E402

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

# つまずきの分類（4つ＋特定しにくい）と、その中の細かい原因（対策はこの細かい原因ごとに決める）
GROUPS = {
    "input": {"name": "数の入れ方（数の飛ばし・入れ忘れ・2回入れ）", "short": "数の入れ方"},
    "carry": {"name": "くり上がり・くり下がり（10をつくる・くずす）", "short": "くり上がり・下がり"},
    "bead": {"name": "珠の動かし方（5の珠・1の珠）", "short": "珠の動かし方"},
    "focus": {"name": "答えの書き方・集中", "short": "答えの書き方・集中"},
    "unknown": {"name": "特定しにくいずれ", "short": "特定しにくい"},
}
SUBS = {
    "skip": {"name": "数や位を入れ忘れる",
             "what": "計算の手順よりも、「いまどの数のどの位を入れているか」を保つところで抜けています。",
             "tips": ["1つ入れたら、指（えんぴつ）で次の数をおさえてから入れる", "数を位ごとに区切って声に出してから入れる（59なら「ごじゅう・きゅう」）"],
             "goal": "同じ単元を12問、数を声に出しながらやって、入れ忘れが1問以下"},
    "double": {"name": "同じ数や位を2回入れる",
               "what": "入れ終わった数をもう一度入れています。どこまで入れたかの目じるしがない可能性があります。",
               "tips": ["入れ終わった数に指をずらしていく（入れた数は指の左側）", "1つ入れるごとに「1つ目」「2つ目」と数える"],
               "goal": "12問やって、2回入れが1問以下"},
    "sign": {"name": "足すと引くを逆にする",
             "what": "記号（＋・−）を見ずに、前の数と同じ動きを続けている可能性があります。",
             "tips": ["数を入れる前に「たす」「ひく」を声に出す", "引き算の記号に、問題を始める前に指でしるしをつける"],
             "goal": "足し算・引き算がまざる問題を12問やって、逆にするのが0問"},
    "read": {"name": "数字を逆に読む（59を95など）",
             "what": "2けたの数の十の位と一の位を入れかえて読んでいる可能性があります。",
             "tips": ["数を「ごじゅう・きゅう」と十の位から区切って読む", "十の位を入れるときは十の位の数字を指さす"],
             "goal": "12問やって、読みちがいが0問"},
    "comp": {"name": "10をつくるときの「のこりの数」を1つ数えちがえる",
             "what": "くり上がり（くり下がり）そのものは忘れていません。はらう数・入れる数（10の補数）が1つずれて、答えがその位で1ずれている可能性があります。",
             "tips": ["{pairs}を、1けたのそろばんで1日3回ずつ。{say}と、動かす数を先に声に出す",
                      "アプリの「補数名人」で、10の補数（1と9、2と8、3と7、4と6）をすぐ言えるようにする"],
             "goal": "{pairs}を3回続けて、止まらずに正しく動かせる"},
    "carry1": {"name": "上の位の1を入れ忘れる・2回入れる",
               "what": "一の位（十の位）の珠は正しく動かしていますが、となりの位に1を入れる・取るところが抜けている可能性があります。",
               "tips": ["{pairs}を1日3回ずつ。珠をはらったら、すぐ「ひとつ上がる」と声に出して上の位に1を入れる",
                        "アプリの「初級・足し算2｜1桁・繰り上がりあり」を12問、声に出しながらやる"],
               "goal": "くり上がりのある1けたの足し算を12問やって、10ずれが0問"},
    "five": {"name": "5の珠の合わせ・分け（5を入れて、のこりをはらう）",
             "what": "5の珠を使う動き（例：4を足す＝5を入れて1をはらう）で、5の珠か1の珠のどちらかが抜けている可能性があります。",
             "tips": ["{pairs}を、1けたのそろばんで1日3回ずつ。{say}と声に出す",
                      "アプリの「補数名人」で、5の補数（1と4、2と3）をすぐ言えるようにする"],
             "goal": "{pairs}を3回続けて、止まらずに正しく動かせる"},
    "one": {"name": "1の珠の数ちがい（そのまま入れる数が1つずれる）",
            "what": "補数を使わない、そのまま入れる・はらう動きで、1の珠が1つ多い（少ない）可能性があります。急いで珠をはじいていないか見てください。",
            "tips": ["入れたあとに、その位の珠の形を見て数を言ってから次へ進む", "はやさより正しさ：1問ごとに、親指と人さし指を止めてから次の数を見る"],
            "goal": "12問やって、1ずれ・10ずれが1問以下"},
    "write": {"name": "答えの書きまちがい（数字の抜け・入れかわり）",
              "what": "計算は合っていても、答えを入力するところで数字が抜けたり入れかわったりしている可能性があります。",
              "tips": ["答えを入れる前に、そろばんの数を声に出して読む", "入れた数字を指でなぞって見直してから決定をおす"],
              "goal": "12問やって、書きまちがいが0問"},
    "lost": {"name": "途中でわからなくなる（大きく外れた答え・途中の答え）",
             "what": "計算の途中でどこまで入れたかを見失い、大きく外れた答えになっている可能性があります。",
             "tips": ["「全部入れた？」と聞いて、うなずいてから答えを入れる", "わからなくなったら、ご破算（はじめから）にしてよいと決めておく"],
             "goal": "12問やって、大きく外れた答えが1問以下"},
    "rush": {"name": "急いで答える・時間切れ",
             "what": "ふだんの4分の1より短い時間で答えた誤答（または時間切れ）です。計算せずに答えている可能性があります。",
             "tips": ["疲れていないか見て、1回の問題数を減らす", "「はやさは見ないよ、正しければ金メダル」と始める前に伝える"],
             "goal": "12問やって、急いで答えた誤答が0問"},
    "unknown": {"name": "原因をしぼれない", "what": "答えのずれ方だけでは原因をしぼれないミスです。", "tips": [], "goal": ""},
}
SURE = [(0.7, "高"), (0.4, "中"), (0.0, "低")]

# 先週のレポートと同じ原因がボトルネックのときの対策（同じ助言をくり返さない）
#   next：ミスが減っているとき（支えを少しずつ外す・次の段階へ）
#   alt ：ミスが増えている・変わらないとき（やり方を変える）
STAGE_TIPS = {
    "skip": {"next": ["指でおさえるのをやめ、目だけで次の数を追う（抜けたら指に戻す）",
                      "声は小さく、または心の中で読む。入れ終わったら「いくつ入れた？」を自分で言う"],
             "alt": ["問題の数を紙でかくし、1つずつ見せながら入れる（1つ入れたら紙をずらす）",
                     "1回の問題数を半分にして、1問ごとに親が「何を入れた？」と聞く"]},
    "double": {"next": ["指をずらすのをやめ、入れた数を目で追う（2回入れが出たら指に戻す）",
                        "入れ終わったら「いくつ入れた？」と自分で数を言う"],
               "alt": ["入れ終わった数を紙でかくしていく", "親が数を1つずつ読み上げ、子どもは入れるだけにする"]},
    "sign": {"next": ["声に出すのをやめ、記号を指さすだけにする", "足し算と引き算がまざる単元を1日6問だけ続ける"],
             "alt": ["引く数に、始める前にえんぴつで丸をつける", "親が「たす8、ひく3」と読み上げ、子どもは入れるだけにする"]},
    "read": {"next": ["区切って読むのを心の中でやる", "十の位を指ささずに入れる（読みちがいが出たら戻す）"],
             "alt": ["2けたの数を読むだけの練習を1日10こ（そろばんは使わない）", "数の一の位を指でかくし、十の位→一の位の順に見せる"]},
    "comp": {"next": ["{pairs}を声に出さずに1日3回ずつ。止まらずにできたら、アプリの「初級・足し算5｜2桁・繰り上がりあり」で同じ動きを確かめる",
                      "「補数名人」は続け、10の補数を1秒で言えるかを見る"],
             "alt": ["そろばんを動かす前に、口だけで10の補数（「7の友だちは3」）を10回言う。言えてから{pairs}を動かす",
                     "{pairs}を、はらう珠を親が指さして見せてから、同じ動きをまねさせる（1日3回）"]},
    "carry1": {"next": ["声に出すのをやめ、「はらう→上の位に1」を続けて動かす（{pairs}を1日3回）",
                        "アプリの「初級・足し算5｜2桁・繰り上がりあり」を12問"],
               "alt": ["順番を逆にする：先に上の位に1を入れてから、のこりをはらう（{pairs}）",
                       "くり上がるたびに、親が「上は？」と一言だけ声をかける"]},
    "five": {"next": ["{pairs}を声に出さずに1日3回ずつ。止まらずにできたら2けたの問題で確かめる",
                      "「補数名人」で5の補数を1秒で言えるかを見る"],
             "alt": ["そろばんを動かす前に、口だけで5の補数（「4の友だちは1」）を10回言う。言えてから{pairs}を動かす",
                     "5の珠と1の珠を同時に動かさず、「5を入れる→のこりをはらう」と2つに分けてゆっくり動かす"]},
    "one": {"next": ["数を言うのは3問に1回にへらす（ずれが出たら毎回に戻す）", "同じ単元で、止まる回数をへらして続ける"],
            "alt": ["入れる前に、入れる珠の数を指で数えてから一度に動かす", "1けたの数を置いて読むだけの練習を1日10こ（置く→数を言う）"]},
    "write": {"next": ["声に出さず、目でそろばんと入力を見くらべてから決定をおす", "見直しを自分から始められたかだけを見る"],
              "alt": ["答えを先に紙に書き、それを見て入力する", "決定をおす前に、親に答えを言ってからおす"]},
    "lost": {"next": ["合図なしで、自分で「全部入れた」と言ってから答える", "ご破算にした回数を数え、へっているかを見る"],
             "alt": ["数が少ない単元（数が2つ・3つ）に1つ戻して12問", "問題を紙でかくし、1つずつ見せながら入れる"]},
    "rush": {"next": ["問題数を元に戻し、急いだ誤答が出たらまたへらす", "終わったあとに「いちばんゆっくりやった問題」を聞く"],
             "alt": ["学習の時間帯を変える（疲れていない時間に）", "答える前に、そろばんの答えを声に出すことを約束にする"]},
}
STAGE_HEAD = {"first": "おうちでできること", "next": "おうちでできること（次の段階）", "alt": "おうちでできること（やり方を変えます）"}


def rows_of(report):
    keys = ("at", "wk", "unit", "terms", "ops", "answer", "given", "ok", "latency_ms", "status")
    return [dict(zip(keys, r)) for r in report.get("rows") or []]


def summarize(report):
    """原因を推定して、レポートに使う数字をまとめる。"""
    use, theta, total = sc.analyze(rows_of(report))
    out = {"use": use, "weeks": {}, "units": {}}
    for wk in ("this", "prev"):
        rs = [r for r in use if r["wk"] == wk]
        es = [r for r in rs if not r["ok"]]
        g, s = {}, {}
        for r in es:
            for k, v in r["groups"].items():
                g[k] = g.get(k, 0) + v
            for k, v in r["subs"].items():
                s[k] = s.get(k, 0) + v
        out["weeks"][wk] = {"n": len(rs), "e": len(es), "groups": g, "subs": s, "errors": es}
    for r in use:
        if r["wk"] not in ("this", "prev"):
            continue
        u = out["units"].setdefault(r["unit"], {"unit": r["unit"], "n_this": 0, "e_this": 0, "n_prev": 0, "e_prev": 0,
                                                "subs": {}, "groups": {}, "other": False})
        u["n_" + r["wk"]] += 1
        if not r["ok"]:
            u["e_" + r["wk"]] += 1
            if r["wk"] == "this":
                for k, v in r["subs"].items():
                    u["subs"][k] = u["subs"].get(k, 0) + v
                for k, v in r["groups"].items():
                    u["groups"][k] = u["groups"].get(k, 0) + v
    out["assess"] = assess(out)
    for o in report.get("other_units") or []:
        out["units"][o["unit"]] = dict(o, subs={}, groups={}, other=True)
    # いまのボトルネック：今週の重みが最大の分類と、その中でいちばん多い細かい原因
    tw = out["weeks"]["this"]
    known = {k: v for k, v in tw["groups"].items() if k != "unknown" and v > 0}
    out["top"] = out["sub"] = None
    if known:
        top = max(known, key=lambda k: (known[k], -out["weeks"]["prev"]["groups"].get(k, 0)))
        subs = {k: v for k, v in tw["subs"].items() if sc.SUB_GROUP[k] == top}
        sub = max(subs, key=subs.get)
        clear = sum(r["groups"].get(top, 0) for r in tw["errors"] if r["groups"].get(top, 0) >= 0.8)
        out.update(top=top, sub=sub, sure=next(lab for th, lab in SURE if clear / known[top] >= th))
        out["pairs"] = pairs(use, sub)
        out.update(history(out, sub))
        # 復習-そろばん に入れる単元：今週、この原因の誤答がいちばん多い単元（同じなら解答の多いほう）。1日3問・合計12問。
        cand = [u for u in out["units"].values() if not u.get("other") and u["subs"].get(sub, 0) > 0]
        out["goal"] = None
        if cand:
            u = max(cand, key=lambda u: (round(u["subs"][sub], 1), u["n_this"]))
            out["goal"] = {"unit": u["unit"], "total": 12, "per_day": 3, "gap": SUBS[sub]["name"]}
        out["evidence"] = evidence(use, total, sub)
        ex = sorted((r for r in tw["errors"] if r["subs"].get(sub, 0) >= 0.3),
                    key=lambda r: (round(r["subs"][sub], 1), r["at"]), reverse=True)
        out["examples"] = ex[:3]
    return out


def red(text):
    """判定の中の重要な箇所（結論と決め手の数字）を赤字にする。"""
    return f'<font color="#c62828">{text}</font>'


def unit_rank(unit):
    """単元名から（足し算か引き算か, 番号）を取り出す（例：「初級・足し算7｜…」→ ("足し算", 7)）。番号がなければ None。"""
    m = re.search(r"(足し算|引き算)([0-9]+)｜", unit or "")
    return (m.group(1), int(m.group(2))) if m else None


def assess(sm):
    """今週の取り組みの判定（きびしめ）。全体の誤答率は解く単元が変わると動くので、
    正確さは「今週10問以上、その前の3週間に15問以上解いた単元」だけで比べ、偶然の範囲をこえたときだけ変化とする。
    （前週だけと比べると、集計の区切りが1日ずれただけで判定が変わるため、その前の3週間をまとめて比べる）"""
    use = sm["use"]
    this = [r for r in use if r["wk"] == "this"]
    prev = [r for r in use if r["wk"] == "prev"]
    if len(this) < 20 or len(prev) < 20:
        return None
    by = {}
    for r in use:
        by.setdefault(r["unit"], {"this": [], "prev": [], "base": []})[r["wk"]].append(r)
    for v in by.values():
        v["past"] = v["prev"] + v["base"]
    # 1) 正確さ：同じ単元どうしで比べる（今週の解答数で重みづけ。Cochran-Mantel-Haenszel 検定）
    common = [u for u, v in by.items() if len(v["this"]) >= 10 and len(v["past"]) >= 15]
    acc = {"dir": None}
    if common:
        n1 = sum(len(by[u]["this"]) for u in common)
        e1 = sum(not r["ok"] for u in common for r in by[u]["this"])
        std = sum(len(by[u]["this"]) * sum(not r["ok"] for r in by[u]["past"]) / len(by[u]["past"]) for u in common)
        a = ex = var = 0.0
        for u in common:
            t, q = by[u]["this"], by[u]["past"]
            m, n = sum(not r["ok"] for r in t + q), len(t) + len(q)
            a += sum(not r["ok"] for r in t)
            ex += len(t) * m / n
            var += len(t) * len(q) * m * (n - m) / (n * n * (n - 1))
        chi = (max(0.0, abs(a - ex) - 0.5) ** 2 / var) if var else 0.0
        rt, rp = e1 / n1 * 100, std / n1 * 100
        clear = chi >= 2.71 and abs(rt - rp) >= 5          # 偶然では10回に1回も起きない差
        acc = {"dir": ("up" if rt < rp else "down") if clear else "same", "this": rt, "prev": rp, "n": n1}
    # 2) 内容のレベル：その前の3週間にほとんど解いていなかった（15問未満）、番号が上の単元にどれだけ進んだか
    before = {}
    for u, v in by.items():
        k = unit_rank(u)
        if k and len(v["past"]) >= 15:
            before[k[0]] = max(before.get(k[0], 0), k[1])
    new = [u for u, v in by.items() if v["this"] and len(v["past"]) < 15
           and unit_rank(u) and unit_rank(u)[1] > before.get(unit_rank(u)[0], 0)]
    nn = sum(len(by[u]["this"]) for u in new)
    ne = sum(not r["ok"] for u in new for r in by[u]["this"])

    def load(rs):
        return sum(r["opp"]["carry_forgot"] + r["opp"]["five"] for r in rs) / len(rs)
    lt, lp = load(this), load(prev)
    level = {"dir": "up" if nn >= 0.15 * len(this) else "same",
             "new": sorted(new, key=lambda u: -len(by[u]["this"])), "n": nn, "share": nn / len(this) * 100,
             "rate": ne / nn * 100 if nn else None, "load_this": lt, "load_prev": lp}
    # 3) 速さ（同じ単元の、正解までの時間の中央値）と量
    ratios, weights = [], []
    for u in common:
        t = [r["latency_ms"] for r in by[u]["this"] if r["ok"] and r.get("latency_ms")]
        q = [r["latency_ms"] for r in by[u]["past"] if r["ok"] and r.get("latency_ms")]
        if len(t) >= 5 and len(q) >= 5:
            ratios.append(statistics.median(t) / statistics.median(q))
            weights.append(len(t))
    speed = sum(r * w for r, w in zip(ratios, weights)) / sum(weights) if weights else None
    days = {wk: len({r["at"][:5] for r in rs}) for wk, rs in (("this", this), ("prev", prev))}
    # 全体の誤答率の差が偶然の範囲かどうか
    et, ep = sum(not r["ok"] for r in this), sum(not r["ok"] for r in prev)
    pool = (et + ep) / (len(this) + len(prev))
    se = (pool * (1 - pool) * (1 / len(this) + 1 / len(prev))) ** 0.5
    raw_clear = bool(se) and abs(et / len(this) - ep / len(prev)) / se >= 1.64
    # 判定
    a, lv = acc["dir"], level["dir"]
    unsettled = lv == "up" and level["rate"] is not None and level["rate"] >= 25
    if a == "up" and lv != "down":
        verdict, tone = "意味があった" + ("（ただし、新しい単元はまだ身についていない）" if unsettled else ""), "good"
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
        verdict, tone = "判定できない（これまでと同じ単元を解いていない）", "mid"
    else:
        verdict, tone = "伸びは確認できない", "bad"
    lines = []
    if a is None:
        lines.append("正確さ：その前の3週間にも十分に解いた単元がなく、比べられません")
    else:
        word = {"up": "はっきり下がりました", "down": "はっきり上がりました", "same": "差は偶然の範囲です"}[a]
        lines.append(f"正確さ（同じ単元を、その前の3週間と比較・{acc['n']}問）：誤答率 "
                     + red(f"{acc['prev']:.0f}% → {acc['this']:.0f}%。{word}"))
    lines.append(top_prev_line(by))
    if lv == "up":
        names = "・".join(u.split("｜")[0].replace("初級・", "") for u in level["new"][:2])
        lines.append(f"内容のレベル：{red('上がりました')}。新しい単元（{names}{'など' if len(level['new']) > 2 else ''}）が解答の{level['share']:.0f}%。"
                     + (red(f"その誤答率は{level['rate']:.0f}%で、まだ身についていません") if unsettled
                        else f"その誤答率は{level['rate']:.0f}%です"))
    else:
        lines.append(f"内容のレベル：{red('変わっていません')}（新しく進んだ単元はありません）")
    tail = f"解答 {len(prev)}問 → {len(this)}問（学習 {days['prev']}日 → {days['this']}日）"
    if speed is not None:
        pc = abs(1 - speed) * 100
        tail += "。同じ単元の正解までの時間は" + ("ほぼ同じ" if pc < 10 else
                                       red(f"約{pc:.0f}%{'短く' if speed < 1 else '長く'}なりました"))
    lines.append("量と速さ：" + tail)
    return {"verdict": verdict, "tone": tone, "lines": lines, "acc": acc, "level": level, "raw_clear": raw_clear}


def top_prev_line(by):
    """先週いちばん多く解いた単元の、今週の誤答率とその評価。今週解いていなければ、今週も解いた単元で先週いちばん多いものも添える。"""
    def short(u):
        return (u.split("｜")[0] if unit_rank(u) else u).replace("初級・", "")

    def judge(u):
        t, q = by[u]["this"], by[u]["prev"]
        et, ep = sum(not r["ok"] for r in t), sum(not r["ok"] for r in q)
        rt, rp = et / len(t) * 100, ep / len(q) * 100
        head = f"{short(u)}（{len(q)}問 → {len(t)}問）：誤答率 {rp:.0f}% → {rt:.0f}%。"
        if len(t) < 10:
            return head + "今週の問題数が少なく、評価できません"
        pool = (et + ep) / (len(t) + len(q))
        se = (pool * (1 - pool) * (1 / len(t) + 1 / len(q))) ** 0.5
        if se and abs(rt - rp) / 100 / se >= 1.64 and abs(rt - rp) >= 5:   # 偶然では10回に1回も起きない差
            return head + red("はっきり良くなりました（身につき始めています）" if rt < rp else "はっきり悪くなりました（見直しが必要です）")
        return head + ("良くなった傾向です（差は偶然の範囲なので、来週も確かめます）" if rt < rp else
                       "悪くなった傾向です（差は偶然の範囲なので、来週も確かめます）" if rt > rp else "変わっていません")
    ranked = sorted((u for u, v in by.items() if v["prev"]), key=lambda u: -len(by[u]["prev"]))
    if not ranked:
        return "先週いちばん多く解いた単元：先週の解答がありません"
    top = ranked[0]
    if by[top]["this"]:
        return "先週いちばん多く解いた単元 " + judge(top)
    text = f"先週いちばん多く解いた単元：{short(top)}（{len(by[top]['prev'])}問）は、今週は解いていません"
    alt = next((u for u in ranked[1:] if by[u]["this"]), None)
    if alt:
        text += "。今週も解いた中で先週いちばん多い " + judge(alt)
    return text


def per100(week, sub):
    return week["subs"].get(sub, 0) / week["n"] * 100 if week["n"] else None


def trend(sm, sub):
    """先週→今週の、解答100問あたりのミスの数。返り値：(up / down / flat / None, 先週, 今週)"""
    tw, pw = sm["weeks"]["this"], sm["weeks"]["prev"]
    t, p = per100(tw, sub), per100(pw, sub)
    if t is None or p is None or pw["n"] < 20 or tw["n"] < 20:
        return None, p, t
    if max(tw["subs"].get(sub, 0), pw["subs"].get(sub, 0)) < 1.5:
        return "flat", p, t
    return ("down" if t <= p * 0.75 else "up" if t >= p * 1.25 else "flat"), p, t


def history(sm, sub):
    """先週のレポートを踏まえた文と、対策の段階（first=はじめて / next=次の段階 / alt=やり方を変える）。
    先週のボトルネックは、同じルールで前週の7日間から出す（先週のレポートと同じ出し方）。"""
    pw = sm["weeks"]["prev"]
    known = {k: v for k, v in pw["groups"].items() if k != "unknown" and v > 0}
    prev_sub = None
    if known and pw["n"] >= 20:
        ptop = max(known, key=known.get)
        subs = {k: v for k, v in pw["subs"].items() if sc.SUB_GROUP[k] == ptop}
        prev_sub = max(subs, key=subs.get)
    name = SUBS[sub]["name"].split("（")[0]
    tr, p, t = trend(sm, sub)
    num = f"解答100問あたり 約{p:.1f}問 → 約{t:.1f}問" if tr else ""
    lines, stage = [], "first"

    def result(direction, before, after):
        """先週の対策の結果：基準（解答100問あたりで25%以上の減少）を達成したか。"""
        if direction is None:
            return ""
        return f"基準（25%以上の減少＝約{before * 0.75:.1f}問以下）は{'達成' if after <= before * 0.75 else '未達成'}です。"
    if prev_sub == sub and tr:
        if tr == "down":
            stage = "next"
            lines.append(f"先週のレポートでも同じ原因がボトルネックでした。{num}に減りました。{result(tr, p, t)}"
                         "おうちでの取り組みの効果が出ている可能性があります。今週は次の段階に進みます。")
        elif tr == "up":
            stage = "alt"
            lines.append(f"先週より増えています（{num}）。{result(tr, p, t)}先週のレポートでも同じ原因がボトルネックでした。"
                         "先週のやり方だけでは足りない可能性があるので、やり方を変えます。")
        else:
            stage = "alt"
            lines.append(f"先週のレポートでも同じ原因がボトルネックで、ほぼ変わっていません（{num}）。{result(tr, p, t)}やり方を変えます。")
    else:
        if tr == "up":
            lines.append(f"「{name}」は先週より増えています（{num}）。")
        if prev_sub and prev_sub != sub:
            ptr, pp, pt = trend(sm, prev_sub)
            pname = SUBS[prev_sub]["name"].split("（")[0]
            pnum = f"解答100問あたり 約{pp:.1f}問 → 約{pt:.1f}問" if ptr else ""
            if ptr == "down":
                lines.append(f"先週のボトルネック「{pname}」は減りました（{pnum}）。{result(ptr, pp, pt)}おうちでの取り組みの効果が出ている可能性があります。")
            elif ptr == "up":
                lines.insert(0, f"先週のボトルネック「{pname}」も増えています（{pnum}）。{result(ptr, pp, pt)}先週の取り組みも続けてください。")
            elif ptr == "flat":
                lines.append(f"先週のボトルネック「{pname}」はほぼ変わっていません（{pnum}）。{result(ptr, pp, pt)}先週の取り組みも続けてください。")
    now = per100(sm["weeks"]["this"], sub)
    check = (f"このミスが解答100問あたり 約{now * 0.75:.1f}問以下（今週 約{now:.1f}問）になれば、対策の効果があったと判定します"
             if now and sm["weeks"]["this"]["n"] >= 20 else "")
    return {"stage": stage, "history": lines, "trend": tr, "prev_sub": prev_sub, "check": check}


def pairs(use, sub):
    """その原因が出た運珠（今週を2倍の重み）。[(今の数, 足す・引く数, 足し算か, 技)]"""
    score = {}
    for r in use:
        if r["ok"] or r["wk"] == "base" and sub in ("skip", "double"):
            continue
        for c in r["cause"]:
            for k, d in zip(c["kinds"], c["details"]):
                if sc.KIND_SUB[k] == sub and d.get("tech") in ("ten", "ten_five", "five") and "on" in d:
                    key = (d["on"], d["a"], d["add"], d["tech"])
                    score[key] = score.get(key, 0) + c["w"] * (2 if r["wk"] == "this" else 1)
    best = sorted(score, key=lambda k: -score[k])[:3]
    default = {"comp": [(8, 7, True, "ten"), (6, 8, True, "ten_five"), (7, 6, True, "ten_five")],
               "carry1": [(9, 9, True, "ten"), (8, 7, True, "ten"), (7, 8, True, "ten")],
               "five": [(3, 4, True, "five"), (4, 3, True, "five"), (2, 4, True, "five")]}
    return best or default.get(sub, [])


def pair_text(ps):
    return "「" + "」「".join(f"{on}{'＋' if add else '−'}{a}" for on, a, add, _ in ps) + "」"


def say_text(ps):
    on, a, add, tech = ps[0]
    if tech == "five":
        return f"「{a}を足す＝5を入れて{5 - a}をはらう」" if add else f"「{a}を引く＝5をはらって{5 - a}を入れる」"
    return f"「{a}を足す＝{10 - a}をはらって10を入れる」" if add else f"「{a}を引く＝10をはらって{10 - a}を入れる」"


def tips_of(sub, ps, stage="first"):
    info = SUBS[sub]
    fill = {"pairs": pair_text(ps) if ps else "", "say": say_text(ps) if ps else ""}
    tips = STAGE_TIPS.get(sub, {}).get(stage) or info["tips"]
    return [t.format(**fill) for t in tips], info["goal"].format(**fill)


def evidence(use, total, sub):
    """根拠の1文：直近4週間の「その動きが出た回数あたりのミス率」を、そのまま入れる動きとくらべる。"""
    def rate(kinds, opp):
        w = sum(r["kinds"].get(k, 0) for r in use if not r["ok"] for k in kinds)
        n = total.get(opp, 0)
        return (w / n * 100, n) if n else (None, 0)
    base, _ = rate(["mc_direct"], "mc_direct")
    if sub == "comp":
        v, n = rate(["mc_ten", "mc_ten_five", "ten_comp"], "carry_forgot")
        name = "くり上がり・くり下がりの動き"
    elif sub == "carry1":
        v, n = rate(["carry_forgot", "carry_double", "cascade"], "carry_forgot")
        name = "くり上がり・くり下がりの動き"
    elif sub == "five":
        v, n = rate(["five", "mc_five"], "five")
        name = "5の珠を合わせる・分ける動き"
    elif sub in ("skip", "double"):
        v, n = rate([sub], sub)
        return (f"直近4週間では、数字1つを入れるごとに約{v:.1f}%の割合で起きています"
                f"（数字を8つ入れる問題なら、およそ{min(99, v * 8):.0f}%の問題で起きる計算）。") if v else ""
    else:
        return ""
    if v is None or n < 30 or not base:
        return ""
    return (f"直近4週間では、{name}1回あたり約{v:.1f}%でこのミスが起きています"
            f"（そのまま入れる動きの数えちがいは約{base:.1f}%）。")


def approx(v):
    return f"約{v:.0f}問" if v >= 0.95 else "1問未満"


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
        # wordWrap="CJK"：日本語を行の端まで詰めて折り返す（指定しないと空白の位置でしか折り返さず、行が途中で切れる）
        return ParagraphStyle(name, fontName="JP", fontSize=size * sc, leading=lead * sc, wordWrap="CJK", **kw)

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


def build_once(report, sm, out, short=False):
    """short：2ページに収めるため、「原因の内わけ」と重なる分類別のグラフを省き、内わけを上位5つにする。"""
    tw, pw = sm["weeks"]["this"], sm["weeks"]["prev"]
    rt, rp, et, ep = tw["n"], pw["n"], tw["e"], pw["e"]
    start, end = md(report["period_start"]), md(report["period_end"])
    top, sub = sm["top"], sm["sub"]
    temp = []
    story = [
        Paragraph("そろばん ミスの傾向レポート", S["title"]),
        Paragraph(f"対象：{start}〜{end}（直近7日間）　前週と比較　／　作成："
                  f"{datetime.now(timezone(timedelta(hours=9))):%Y/%m/%d %H:%M}", S["sub"]),
        GAP(5),
    ]

    # 今週のポイント
    units = sorted(sm["units"].values(), key=lambda u: (-u["n_this"], -u["n_prev"]))
    by_err = sorted((u for u in units if not u["other"]), key=lambda u: -u["e_this"])
    points = []
    if rt and rp:
        diff = et / rt * 100 - ep / rp * 100
        points.append(f"誤答率は {pct(ep, rp)} → <b>{pct(et, rt)}</b>（{abs(diff):.1f}ポイント"
                      f"{'下がりました' if diff < 0 else '上がりました'}"
                      + ("" if not sm["assess"] or sm["assess"]["raw_clear"] else "。ただし差は偶然の範囲") + "）")
    elif rt:
        points.append(f"誤答率は <b>{pct(et, rt)}</b>（前週は解答なし）")
    if top:
        points.append(f"一番多い原因：<b>{SUBS[sub]['name']}</b>（{approx(tw['subs'][sub])}）")
    if by_err and by_err[0]["e_this"]:
        points.append(f"誤答が一番多い単元：<b>{by_err[0]['unit']}</b>（{by_err[0]['e_this']}問）")
    # 「今週のポイント」の枠は出さない（2ページに収めるため。中身は、判定・ボトルネック・単元の表と重なる）
    story += [KeepTogether([Paragraph("今週と前週", S["h1"]),
              table([["項目", "今週", "前週"], ["解答数（足し算・引き算）", f"{rt}問", f"{rp}問"],
                     ["誤答数", f"{et}問", f"{ep}問"], ["誤答率", pct(et, rt), pct(ep, rp)]],
                    [70 * mm, 50 * mm, 50 * mm], number_cols=(1, 2))])]
    if sm["assess"] and not sm["assess"]["raw_clear"] and rt and rp:
        story.append(Paragraph("※全体の誤答率の差は偶然の範囲です（解いた単元の入れかわりの影響もふくみます）。", S["note"]))

    # 今週の取り組みの判定（きびしめ）
    if sm["assess"]:
        a = sm["assess"]
        col = {"good": GREEN, "mid": ACCENT, "bad": colors.HexColor("#b3261e")}[a["tone"]]
        big = ParagraphStyle("verdict", parent=S["big"], textColor=col, fontSize=S["big"].fontSize * 0.9)
        story += [KeepTogether([Paragraph("今週の取り組みの判定", S["h1"]),
                  boxed([Paragraph(re.sub(r"（(.+)）$", lambda m: red("（" + m.group(1) + "）"), a["verdict"]), big)] + [Paragraph("・" + x, S["body"]) for x in a["lines"]],
                        bg=colors.white, border=col)])]

    # いまのボトルネック
    story.append(Paragraph("いまのボトルネック", S["h1"]))
    if top:
        g, gp = tw["groups"][top], pw["groups"].get(top, 0)
        info = SUBS[sub]
        tips, goal = tips_of(sub, sm["pairs"], sm["stage"])
        inner = [Paragraph(f"<b>{GROUPS[top]['name']}</b>", S["big"]),
                 Paragraph(f"今週の誤答{et}問のうち <b>{share(g, et)}%</b>（{approx(g)}）がこの分類と推定されます"
                           f"（前週 {share(gp, ep)}%）。推定の確かさ：<b>{sm['sure']}</b>", S["body"]),
                 GAP(2),
                 Paragraph(f"中でも多いのは：<b>{info['name']}</b>（{approx(tw['subs'][sub])}）", S["body"]),
                 Paragraph(info["what"] + sm["evidence"], S["body"])]
        rest = sorted((k for k in tw["groups"] if k not in (top, "unknown")), key=lambda k: -tw["groups"][k])
        if rest and tw["groups"][rest[0]] >= 0.75 * g:
            inner.insert(2, Paragraph(f"次に多い「{GROUPS[rest[0]]['short']}」（{approx(tw['groups'][rest[0]])}）との差は小さく、"
                                      "来週入れかわることがあります。", S["body"]))
        if tips:
            inner += [GAP(2)] + [Paragraph(h, S["body"]) for h in sm["history"]]
            inner += [GAP(2) if sm["history"] else GAP(0), Paragraph(f"<b>{STAGE_HEAD[sm['stage']]}</b>", S["body"])]
            inner += [Paragraph("・" + t, S["body"]) for t in tips]
            inner += [Paragraph(f"<b>できたかの目安</b>：{goal}", S["body"])]
            if sm.get("goal"):
                gl = sm["goal"]
                inner += [Paragraph(f"<b>アプリの復習</b>：「きょう やること」の「復習-そろばん」に、この原因が多い単元"
                                    f"「{gl['unit']}」を1日{gl['per_day']}問ずつ（合計{gl['total']}問）入れます", S["body"])]
            if sm["check"]:
                inner += [Paragraph(f"<b>来週の確認</b>：{sm['check']}", S["body"])]
        story += [boxed(inner, bg=ACCENT_BG, border=ACCENT, pad=11), GAP(3)]
        order = ["input", "carry", "bead", "focus", "unknown"]
        items = [(GROUPS[k]["short"], round(tw["groups"].get(k, 0), 1), round(pw["groups"].get(k, 0), 1))
                 for k in order if tw["groups"].get(k) or pw["groups"].get(k)]
        p = out + ".groups.png"
        temp.append(p)
        if not short:
            story.append(KeepTogether([Paragraph("つまずきの分類別の誤答数（候補が複数ある誤答は、確からしさで分けて数えます）", S["note"]),
                                       hbar(items, p, 6.6, highlight=GROUPS[top]["short"])]))
    else:
        story.append(Paragraph("今週は、原因を推定できる誤答がありませんでした。", S["body"]))

    # ここからはページで区切らず続けて流す（ページの埋まりは文字と余白の倍率で調整する）
    story.append(GAP(4))
    story += attitude.block(report.get("attitude"), WIDTH, S["h1"], SC, split=short)
    keys = sorted(set(tw["subs"]) | set(pw["subs"]), key=lambda k: (-tw["subs"].get(k, 0), -pw["subs"].get(k, 0)))[:5 if short else 8]
    if keys:
        p = out + ".types.png"
        temp.append(p)
        lab = {k: SUBS[k]["name"].split("（")[0] for k in keys}
        story.append(KeepTogether([Paragraph("原因の内わけ（全体" + ("・上位5つ" if short else "") + "）", S["h1"]),
                                   hbar([(lab[k], round(tw["subs"].get(k, 0), 1), round(pw["subs"].get(k, 0), 1))
                                         for k in keys], p, 6.6, highlight=lab.get(sub))]))

    unit_head = [Paragraph("練習量の多い単元（上位2つ）", S["h1"])]
    for u in [u for u in units if u["n_this"]][:2]:
        head = (f"<b>{u['unit']}</b>　解答 {u['n_this']}問・誤答率 <b>{pct(u['e_this'], u['n_this'])}</b>"
                f"（前週 {pct(u['e_prev'], u['n_prev'])}）")
        flow = [Paragraph(head, S["h2"])]
        if u["other"]:
            flow.append(Paragraph("掛け算・割り算は誤答率だけを出しています（原因の推定は足し算・引き算が対象）。", S["body"]))
        elif 0 < u["e_this"] < 5:
            flow.append(Paragraph(f"誤答が{u['e_this']}問と少ないため、原因の内わけは出しません。", S["body"]))
        elif u["subs"]:
            ks = sorted((k for k in u["subs"] if k != "unknown"), key=lambda k: -u["subs"][k])[:3]
            if ks:
                flow.append(Paragraph(f"この単元で多い原因：<b>{SUBS[ks[0]]['name']}</b>"
                                      f"（誤答の{share(u['subs'][ks[0]], u['e_this'])}%）", S["body"]))
                rows = [["原因（多い順）", "今週"]] + [[SUBS[k]["name"], approx(u["subs"][k])] for k in ks]
                flow += [GAP(1.5), table(rows, [135 * mm, 35 * mm], number_cols=(1,))]
        else:
            flow.append(Paragraph("今週の誤答はありません。", S["body"]))
        story += [KeepTogether(unit_head + flow), GAP(3)]
        unit_head = []

    if top and sm["examples"]:
        rows = [["日時", "式", "答え（ずれ）", "推定"]]
        for e in sm["examples"]:
            d = int(e["given"]) - int(e["answer"]) if e["given"] is not None else None
            rows.append([e["at"], formula(e), "（答えなし）" if d is None else f"{int(e['given'])}（{'+' if d > 0 else ''}{d}）",
                         sc.cause_text(e, sub)])
        story.append(KeepTogether([Paragraph(f"「{SUBS[sub]['name'].split('（')[0]}」の誤答例", S["h1"]),
                                   table(rows, [22 * mm, 36 * mm, 24 * mm, 88 * mm])]))

    story += [GAP(3), Paragraph(
        "※答えのずれと、その問題で必要な珠の動き（5の珠の合わせ・分け、10のくり上がり・くり下がり）を照らし合わせた推定です"
        "（実際の珠の動きは記録していません）。候補が複数ある誤答は、直近4週間の正解もふくめた起こりやすさで分けて数えます。"
        "解答数・誤答率は足し算・引き算だけで数えています。"
        f"判定ルール：{sc.RULE}", S["note"])]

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


def build(report, sm, out):
    """ページで区切らずに流し、文字と余白の倍率を変えて何回か作る。
    2ページ以内に収まり、1ページ目が75%以上・最後のページが30%以上埋まるもののうち、文字がいちばん大きいものを選ぶ。
    文字を0.9倍より小さくしないと収まらない週は、先にグラフを減らす（分類別を省き、原因の内わけは上位5つ）。
    満たすものがなければ、2ページ以内で空きが最も少ないもの（それもなければ最も小さい倍率）。"""
    best = None
    scales = (1.3, 1.25, 1.2, 1.15, 1.1, 1.05, 1.0, 0.95, 0.9)
    for scale, short in [(x, False) for x in scales] + [(x, True) for x in scales] + [(0.85, False), (0.85, True)]:
        set_scale(scale)
        fills = build_once(report, sm, out, short)
        bad = sum(1 for f in fills[:-1] if f < 0.75) + (1 if fills[-1] < 0.30 else 0)
        if len(fills) <= 2 and bad == 0:
            return scale, fills
        key = (len(fills) > 2, bad, short, -scale)
        if best is None or key < best[0]:
            best = (key, scale, short)
    set_scale(best[1])
    return best[1], build_once(report, sm, out, best[2])


def slack_text(report, sm):
    """Slack に投稿する本文（最後の「詳しくは添付のPDF…」の行は投稿する側で足す）。"""
    tw, pw = sm["weeks"]["this"], sm["weeks"]["prev"]
    lines = [f"そろばん ミスの傾向（{md(report['period_start'])}〜{md(report['period_end'])}）"]
    if not tw["e"]:
        return "\n".join(lines + ["今週は集計対象の誤答はありませんでした"])
    lines.append(f"誤答率 {pct(tw['e'], tw['n'])}（前週 {pct(pw['e'], pw['n'])}）※足し算・引き算"
                 + (f"｜今週の判定：{sm['assess']['verdict']}" if sm["assess"] else ""))
    if sm["top"]:
        tips, _ = tips_of(sm["sub"], sm["pairs"], sm["stage"])
        lines.append(f"いまのボトルネック：{GROUPS[sm['top']]['short']}｜{SUBS[sm['sub']]['name']}"
                     f"（誤答の約{share(tw['groups'][sm['top']], tw['e'])}%・推定の確かさ：{sm['sure']}）")
        if tips:
            note = {"up": "先週より増加", "down": "先週より減少", "flat": "先週とほぼ同じ"}.get(sm["trend"])
            head = "・".join(x for x in (note, {"next": "次の段階", "alt": "やり方を変えます"}.get(sm["stage"])) if x)
            lines.append(f"おうちで{'（' + head + '）' if head else ''}：{tips[0]}")
    else:
        lines.append("いまのボトルネック：今週は原因をしぼれる誤答がありませんでした")
    if attitude.slack_line(report.get("attitude")):
        lines.append(attitude.slack_line(report["attitude"]))
    return "\n".join(lines)


def study_examples(sm):
    """親と学習しようリスト：ボトルネックの誤答例（最大3問）に、その問題で見るところと教え方を付ける。"""
    if not sm["top"]:
        return []
    sub = sm["sub"]
    tips, goal = tips_of(sub, sm["pairs"], sm["stage"])
    out = []
    for e in sm["examples"]:
        if e["given"] is None:
            continue
        how = "見るところ：" + sc.cause_text(e, sub) + "。" + "".join(t.rstrip("。") + "。" for t in tips)
        out.append({"at": e["at"], "unit": e["unit"], "terms": e["terms"], "ops": e["ops"], "answer": e["answer"],
                    "given": e["given"], "gap": f"{GROUPS[sm['top']]['short']}｜{SUBS[sub]['name']}",
                    "prompt": formula(e).rsplit("＝", 1)[0] + "＝？", "how": how})
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    data = parent_study.load_report(sys.argv[1])
    if "rows" not in data:
        # 旧形式（cm_soroban_weekly_report_v2 の結果）は、これまでどおりのレポートを作る
        import runpy
        runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "soroban_weekly_report_v2.py"),
                       run_name="__main__")
        sys.exit(0)
    summary = summarize(data)
    key = os.path.basename(sys.argv[2]).removesuffix(".pdf")
    with open(sys.argv[2] + ".slack.txt", "w", encoding="utf-8") as fh:
        fh.write(slack_text(data, summary))
    parent_study.write(sys.argv[2] + ".parent_study.json",
                       parent_study.from_soroban(data.get("period_end"), key, study_examples(summary),
                                                 goal=summary.get("goal")))
    if not summary["weeks"]["this"]["e"]:
        print("NO_ERRORS 今週は集計対象の誤答がないため、PDFは作りません")
        sys.exit(0)
    scale, fills = build(data, summary, sys.argv[2])
    print(sys.argv[2], "文字の倍率", scale, "ページの埋まり", [round(f, 2) for f in fills])
