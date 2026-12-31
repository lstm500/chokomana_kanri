"""教科ごとの「学習への向き合い方」：数値（表）と、数値から書く文章。各教科の週次レポートと「今日やること」で使う。

数値は Supabase の cm_learning_attitude_v1（定義は tools/cm_learning_attitude_v1.sql）。レポートの JSON の "attitude" に入っている。
方針：
  - 数字で言えることだけを書く。気持ちは記録から分からないので「〜かもしれません」と書く。
  - 「心がけ」は、ふだんの声かけや接し方だけを書く。問題を選び出す・出し直すなど、親の手作業が要ることは書かない。
  - 件数が足りない指標は、割合も文章も出さない（MIN の件数）。教科どうしは比べず、同じ教科の前の4週間と並べる。
"""
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import KeepTogether, Paragraph, Spacer, Table, TableStyle

GREEN, LIGHT = colors.HexColor("#247968"), colors.HexColor("#eaf4f1")
GRAY, LINE = colors.HexColor("#6b7a75"), colors.HexColor("#d5e0dc")
MIN = {"think": 20, "help": 20, "fix": 15, "quit": 10, "sure": 10}
WAIT = "記録待ち"
TITLE = "学習への向き合い方"


def _get(att, key, wk="this"):
    return ((att or {}).get(key) or {}).get(wk) or {}


def _pct(k, n):
    return f"{k / n * 100:.0f}%"


def _ratio_cell(x, key, unit, num, wk="this"):
    n = x.get("n") or 0
    if not n:
        return "－"
    return f"{_pct(x[num], n)}（{x[num]}/{n}{unit}）" if n >= MIN[key] else f"{x[num]}/{n}{unit}"


def sure_gap(att):
    """④：正解した問題と間違えた問題の、自信の平均点の差（絶対これ2・多分これ1・迷っている0）と、間違いのうち「絶対これ」の割合。"""
    s = (att or {}).get("sure") or {}
    pts = {"sure": 2, "maybe": 1, "unsure": 0}
    rows = [(pts[k], v["n"], v["ok"]) for k, v in s.items() if k in pts]
    n, ok = sum(r[1] for r in rows), sum(r[2] for r in rows)
    out = {"right": ok, "wrong": n - ok, "gap": None, "over": None}
    if ok < MIN["sure"] or n - ok < MIN["sure"] or max(r[1] for r in rows) > 0.9 * n:
        return out  # 件数が足りない、または1つのボタンにかたよっていて判断できない
    out["gap"] = sum(p * k for p, _, k in rows) / ok - sum(p * (m - k) for p, m, k in rows) / (n - ok)
    sure = s.get("sure") or {"n": 0, "ok": 0}
    out["over"] = (sure["n"] - sure["ok"]) / (n - ok)
    return out


def cells(att):
    """表の列：（見出し, 今の4週間, 前の4週間）。"""
    p = att.get("persist") or {}
    t, tp = _get(att, "think"), _get(att, "think", "prev")
    q, qp = _get(att, "quit"), _get(att, "quit", "prev")

    def think(x):
        return f"{x['ratio']}倍" if (x.get("wrong") or 0) >= MIN["think"] and x.get("ratio") is not None else WAIT if x is t else "－"
    out = [("苦労した単元を<br/>自分のものにした", f"{p['kept']}/{p['judged']}単元" if p.get("judged") else "対象なし", "（これまで）"),
           ("間違えた問題の<br/>時間（正解＝1）", think(t), think(tp)),
           ("苦手な場面で<br/>助けを使った", _ratio_cell(_get(att, "help"), "help", "問", "used"), _ratio_cell(_get(att, "help", "prev"), "help", "問", "used")),
           ("間違えた問題を<br/>別の日に正解", _ratio_cell(_get(att, "fix"), "fix", "問", "ok"), _ratio_cell(_get(att, "fix", "prev"), "fix", "問", "ok")),
           ("間違えた後に<br/>途中でやめた", _ratio_cell(q, "quit", "回", "quit"), _ratio_cell(qp, "quit", "回", "quit"))]
    if att.get("app") == "kotoba":
        s = sure_gap(att)
        out.append(("自信と正解の<br/>一致（0〜2）", f"{s['gap']:.1f}" if s["gap"] is not None else WAIT, "－"))
    return out


def read(att):
    """数値から読み取れること。戻り値：(ひとことの見立て, 文のリスト, 親の心がけ)。言えることがなければ (None, [], None)。"""
    if not att:
        return None, [], None
    think, help_, fix, quit_ = (_get(att, k) for k in ("think", "help", "fix", "quit"))
    lines = []
    qr = quit_["quit"] / quit_["n"] if (quit_.get("n") or 0) >= MIN["quit"] else None
    redo = qr is not None and quit_["quit"] and quit_["redo"] * 2 >= quit_["quit"]
    if qr is not None:
        if qr >= 0.25:
            lines.append(f"間違えると、途中で切り上げることが多いです。"
                         + (f"ただし{quit_['quit']}回のうち{quit_['redo']}回はすぐに最初からやり直していて、投げ出すというより、間違いのない形で終えたいのかもしれません。" if redo else
                            "そのまま離れることのほうが多く、間違いが続ける気持ちを弱めているのかもしれません。"))
        elif qr < 0.1:
            lines.append("間違えても、ほとんどの回で最後まで続けています。")
        else:
            lines.append(f"間違えた回のうち{_pct(quit_['quit'], quit_['n'])}で、途中でやめています。")
    tk = None
    if (think.get("wrong") or 0) >= MIN["think"] and think.get("z") is not None and think.get("ratio") is not None:
        tk = "long" if think["z"] >= 2 and think["ratio"] >= 1.1 else "quick" if think["z"] <= -2 and think["ratio"] <= 0.95 else "same"
        lines.append({"long": "分からない問題には長めに時間をかけ、すぐにあきらめず考えようとしています。",
                      "quick": "間違えた問題のほうが答えが早く、考えきる前に決めているのかもしれません。",
                      "same": "間違えた問題でも、かける時間は正解した問題とほぼ同じです。悩んだ末の間違いより、気づかないまま進んだ間違いが多いのかもしれません。"}[tk])
    fr = fix["ok"] / fix["n"] if (fix.get("n") or 0) >= MIN["fix"] else None
    if fr is not None:
        lines.append("一度間違えた問題の多くは、別の日に自分で正解でき、間違いを次に生かせています。" if fr >= 0.7 else
                     f"一度間違えた問題を、別の日も{fix['n']}問中{fix['n'] - fix['ok']}問で間違えています。答えに納得しても、解き方までは残っていないのかもしれません。" if fr < 0.6 else
                     "一度間違えた問題は、別の日に6割ほど正解しています。直せる問題と、残っている問題が混ざっています。")
    spin = [x for x in (att.get("persist") or {}).get("open") or [] if x["st"] == "spin"]
    if spin:
        x = spin[0]
        lines.append(f"「{x['label']}」は{x['n']}問中{x['ok']}問の正解で、ひとりでくり返すだけでは足りない段階です。")
    hr = help_["used"] / help_["n"] if (help_.get("n") or 0) >= MIN["help"] else None
    if hr is not None and hr < 0.1:
        lines.append("苦手な場面でも、ヒントや質問をほとんど使わず、ひとりで進めています。")
    s = sure_gap(att)
    if s["gap"] is not None:
        lines.append("自信があるときほど正解していて、分かっている所と迷う所を見分けています。" if s["gap"] >= 0.4 else
                     "自信の強さと正解が、まだ結びついていません。")
        if s["over"] >= 0.5:
            lines.append(f"間違えた問題の{s['over'] * 100:.0f}%で「絶対これ」を選んでいて、思い込みで答えることがあるようです。")
    # ひとことの見立て：続ける → 直す → 考える の順に、いちばん目立つものを1つ
    if qr is not None and qr >= 0.25:
        return (("間違えると、続けるより最初からやり直すほうを選びやすい", lines, "間違いが出たら「最後まで行ってみよう」と声をかける。全問正解かどうかより、やり切ったことを認める") if redo else
                ("間違えると、続けにくくなりやすい", lines, "間違えても続けたときに、その場で「やめなかったね」と伝える。間違いを責めたり、すぐ答えを教えたりしない"))
    if fr is not None and fr < 0.6:
        head = "よく考えているが、間違いが次に生きにくい" if tk == "long" else \
            "最後まで続けるが、同じ問題でまた間違えやすい" if qr is not None and qr < 0.1 else "同じ問題でまた間違えやすい"
        return head, lines, "正解か間違いかより先に「どう考えたの？」と聞く。答えが分かったところで終わらせず、わけまで話せたことを認める"
    if tk == "quick":
        return "答えを早めに決めやすい" + ("が、後で直せている" if fr is not None and fr >= 0.7 else ""), lines, "早く答えたことより、よく考えてから答えたことをほめる。「ゆっくりでいいよ」と声をかける"
    if fr is not None and fr >= 0.7:
        return ("間違えても続け、後から自分で直せている" if qr is not None and qr < 0.1 else "間違いを後から自分で直せている"), lines, \
            "「前はできなかったのに、できるようになったね」と、直せたことを言葉にして伝える。間違いは伸びるもとだと話す"
    if tk == "long":
        return "分からない問題にも、時間をかけて向き合っている", lines, "考えている間は急がせずに待つ。答えが違っても、長く考えたことを認める"
    if not lines:
        return None, [], None
    return "はっきりした傾向は、まだ言えない", lines, None


def slack_line(att):
    head = read(att)[0]
    return f"学習への向き合い方：{head}" if head else None


def _style(name, size, lead, sc, color=colors.black, **kw):
    return ParagraphStyle(name, fontName="JP", fontSize=size * sc, leading=lead * sc, textColor=color, wordWrap="CJK", **kw)


def table(rows, width, sc=1.0, first=None):
    """rows の1行目は見出し。"""
    head, cell = _style("ah", 8, 10.5, sc, GREEN), _style("ac", 9, 12, sc)
    n = len(rows[0])
    widths = [first] + [(width - first) / (n - 1)] * (n - 1) if first else [width / n] * n
    t = Table([[Paragraph(c, head if i == 0 else cell) for c in r] for i, r in enumerate(rows)], colWidths=widths)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), LIGHT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN),
                           ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                           ("TOPPADDING", (0, 0), (-1, -1), 2.5 * sc), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 * sc)]))
    return t


def box(att, width, sc=1.0, name="", size=10):
    head, lines, home = read(att)
    if not head:
        return None
    body = _style("ab", size, size * 1.45, sc)
    inner = [Paragraph(f"<b>{name}{head}</b>", _style("al", size + 2, (size + 2) * 1.4, sc, GREEN, spaceAfter=2 * sc)),
             Paragraph("".join(lines), body)]
    if home:
        inner.append(Paragraph(f"<b>心がけ</b>：{home}", _style("ao", size, size * 1.45, sc, colors.HexColor("#c2571a"), spaceBefore=2 * sc)))
    t = Table([[inner]], colWidths=[width])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.9, GREEN),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 6 * sc), ("BOTTOMPADDING", (0, 0), (-1, -1), 7 * sc)]))
    return t


def block(att, width, h1, sc=1.0, size=10, split=False):
    """1教科ぶん。見出し・数値の表・文章。記録がなければ空のリスト。split：表と文章の間でページが分かれてもよい。"""
    b = box(att, width, sc, size=size) if att else None
    if b is None:
        return []
    cs = cells(att)
    first = 21 * 2.8346
    rows = [[""] + [c[0] for c in cs], ["直近4週間"] + [f"<b>{c[1]}</b>" for c in cs], ["前の4週間"] + [c[2] for c in cs]]
    top = [Paragraph(TITLE, h1), table(rows, width, sc, first), Spacer(1, 5 * sc)]
    return [KeepTogether(top), b] if split else [KeepTogether(top + [b])]


def multi_block(atts, names, width, h1, sc=1.0):
    """自分のレポートがない教科（ちり・英語など）をまとめて出す。"""
    use = [a for a in atts if a and read(a)[0]]
    if not use:
        return []
    heads = [c[0] for c in cells(use[0])]
    rows = [["教科"] + heads] + [[names.get(a["app"], a["app"])] + [c[1] for c in cells(a)[:len(heads)]] for a in use]
    out = [KeepTogether([Paragraph(TITLE + "（" + "・".join(names.get(a["app"], a["app"]) for a in use) + "、直近4週間）", h1),
                         table(rows, width, sc, 16 * 2.8346)])]
    for a in use:
        out += [Spacer(1, 4 * sc), box(a, width, sc, names.get(a["app"], a["app"]) + "：")]
    return out
