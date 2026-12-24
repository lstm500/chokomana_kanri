"""そろばんの誤答の原因推定（ルール soroban-cause-v3）。

答えのずれだけでなく、問題を「そろばんの運珠（どの珠をどう動かすか）」までたどり、
  1) そのずれを起こしうる「1か所のミス」を手順の中から探す（どの数の・どの位の・どの技か）
  2) 候補が複数あるときは、正解した問題もふくめた「その技が出た回数あたりのミスの起きやすさ」で重みを分ける
という2段階で推定する。1問の重みの合計は必ず1（重複して数えない）。
"""
import itertools
import statistics

MINUS = ("－", "-", "−")
RULE = "soroban-cause-v3"

# 原因（kind）→ つまずきの分類（group）
KIND_GROUP = {
    "skip": "input", "double": "input", "sign": "input", "read_swap": "input",
    "carry_forgot": "carry", "carry_double": "carry", "ten_comp": "carry", "cascade": "carry",
    "mc_ten": "carry", "mc_ten_five": "carry",
    "five": "bead", "mc_five": "bead", "mc_direct": "bead", "bead_five": "bead",
    "ans_swap": "focus", "ans_drop": "focus", "ans_extra": "focus", "partial": "focus",
    "is_term": "focus", "noise": "focus", "far_off": "focus", "rushed": "focus", "timeout": "focus",
    "place_only": "unknown", "other": "unknown",
}

# 原因（kind）→ 対策を決める細かい分類（sub）
KIND_SUB = {
    "skip": "skip", "double": "double", "sign": "sign", "read_swap": "read",
    "mc_ten": "comp", "mc_ten_five": "comp", "ten_comp": "comp",
    "carry_forgot": "carry1", "carry_double": "carry1", "cascade": "carry1",
    "five": "five", "mc_five": "five", "bead_five": "five", "mc_direct": "one",
    "ans_swap": "write", "ans_drop": "write", "ans_extra": "write", "noise": "write",
    "partial": "lost", "is_term": "lost", "far_off": "lost", "rushed": "rush", "timeout": "rush",
    "place_only": "unknown", "other": "unknown",
}
SUB_GROUP = {KIND_SUB[k]: g for k, g in KIND_GROUP.items()}
PLACE = ["一の位", "十の位", "百の位", "千の位", "万の位"]


def place_name(p):
    p = int(p)
    return PLACE[p] if 0 <= p < len(PLACE) else f"{10 ** p:,}の位"


def step_text(d):
    """運珠の説明（例：「9に9を足す（1をはらって上の位に1）」）。"""
    on, a, add, tech = d.get("on"), d.get("a"), d.get("add", True), d.get("tech")
    head = f"{on}に{a}を足す" if add else f"{on}から{a}を引く"
    if tech == "ten":
        return head + (f"（{10 - a}をはらって上の位に1）" if add else f"（上の位から1を取って{10 - a}を入れる）")
    if tech == "ten_five":
        return head + (f"（{10 - a}をはらうのに5の珠をくずし、上の位に1）" if add
                       else f"（上の位から1を取り、{10 - a}を入れるのに5の珠を使う）")
    if tech == "five":
        return head + (f"（5を入れて{5 - a}をはらう）" if add else f"（5をはらって{5 - a}を入れる）")
    return head


def where_text(d):
    if "index" not in d or "term" not in d:
        return ""
    w = f"{d['index']}つ目の{d['term']}"
    if "place" in d and len(str(d["term"])) > 1:
        w += f"の{place_name(d['place'])}"
    return w


def kind_text(k, d):
    """1つのミスの説明（「〜可能性」は呼び出し側で付ける）。"""
    w = where_text(d)
    if k == "skip":
        return f"{w}を飛ばした" if d.get("what") == "term" else f"{w}（{d['value']:,}）を入れ忘れた"
    if k == "double":
        return f"{w}を2回入れた" if d.get("what") == "term" else f"{w}（{d['value']:,}）を2回入れた"
    if k == "sign":
        return f"{w}を足すと引くを逆にした"
    if k == "read_swap":
        return f"{w}を{d['read']}と読んだ"
    if k in ("mc_ten", "mc_ten_five", "mc_five", "mc_direct"):
        return f"{w}で珠を1つ数えちがえた：{step_text(d)}"
    if k == "carry_forgot":
        return f"{w}で上の位の1を{'入れ' if d['add'] else '取り'}忘れた：{step_text(d)}"
    if k == "carry_double":
        return f"{w}で上の位の1を2回{'入れた' if d['add'] else '取った'}：{step_text(d)}"
    if k == "ten_comp":
        return f"{w}で{10 - d['a']}を{'はらい' if d['add'] else '入れ'}忘れた：{step_text(d)}"
    if k == "cascade":
        return f"{w}で、9（0）がならぶ位をこえるくり上がり・くり下がりがずれた"
    if k == "five":
        return f"{w}で5の珠と1の珠の組み合わせがずれた：{step_text(d)}"
    if k == "bead_five":
        return f"{w}で5の珠を入れ忘れた・はらい忘れた"
    return {"ans_swap": "答えの数字の順番が入れかわった", "ans_drop": "答えの数字が1つ抜けた",
            "ans_extra": "答えに余分な数字が1つ入った", "partial": f"{d.get('index', '')}つ目までの途中の答えを書いた",
            "is_term": f"問題の数（{d.get('term', '')}）をそのまま答えた", "noise": "数字を入れすぎた",
            "far_off": "答えが大きく外れている", "rushed": "考える時間がとても短いまま答えた",
            "timeout": "時間内に答えられなかった", "place_only": f"{place_name(d.get('place', 0))}の数字だけが違う",
            "other": "原因をしぼれない"}.get(k, k)


def cause_text(r, sub=None):
    """誤答1問の推定の文。sub を指定すると、その分類にあたる説明を優先して選ぶ。"""
    cs = r["cause"]
    pick = next((c for c in cs if sub and any(KIND_SUB[k] == sub for k in c["kinds"])), cs[0])
    parts = [kind_text(k, d) for k, d in zip(pick["kinds"], pick["details"])]
    text = ("2つ重なった可能性：" + " ＋ ".join(parts)) if len(parts) > 1 else parts[0] + "可能性"
    if pick["kinds"][0] in ("far_off", "place_only", "other"):
        text = parts[0]
    return text + ("（ほかの可能性もあり）" if pick["w"] < 0.6 else "")


def digit_moves(c, a, add):
    """列の数字 c に a を足す（引く）ときの運珠。返り値：(技, [(役割, 量)], 上の位へ +1/-1/0)"""
    low, up = c % 5, c // 5
    if add:
        if c + a <= 9:
            if a % 5 <= 4 - low and (a < 5 or up == 0):
                return "direct", [("direct", a)], 0
            return "five", [("five_a", 5), ("five_b", -(5 - a))], 0
        s = 10 - a
        if s % 5 <= low and s // 5 <= up:
            return "ten", [("comp", -s)], 1
        return "ten_five", [("comp5_a", -5), ("comp5_b", 5 - s)], 1
    if c >= a:
        if a % 5 <= low and a // 5 <= up:
            return "direct", [("direct", -a)], 0
        return "five", [("five_a", -5), ("five_b", 5 - a)], 0
    s = 10 - a
    if s % 5 <= 4 - low and (s < 5 or up == 0):
        return "ten", [("comp", s)], -1
    return "ten_five", [("comp5_a", 5), ("comp5_b", -(5 - s))], -1


def simulate(terms, ops):
    """1つ目の数を置いたあと、2つ目以降を大きい位から入れていく手順。計算の途中で負になる問題は None。"""
    cur, steps = terms[0], []
    for i in range(1, len(terms)):
        add = ops[i - 1] not in MINUS
        t = abs(terms[i])
        for p in range(len(str(t)) - 1, -1, -1):
            a = (t // 10 ** p) % 10
            if a == 0:
                continue
            tech, moves, car = digit_moves((cur // 10 ** p) % 10, a, add)
            st = {"i": i + 1, "term": t, "place": p, "a": a, "add": add, "tech": tech, "cur": cur,
                  "moves": [(r, m * 10 ** p) for r, m in moves], "carry": car * 10 ** (p + 1),
                  "cascade": 0, "carry_five": False}
            q = p + 1
            while car:
                cq = (cur // 10 ** q) % 10
                if (car == 1 and cq == 9) or (car == -1 and cq == 0):
                    if car == -1 and cur // 10 ** q == 0:
                        return None
                    st["cascade"] += 1
                    q += 1
                    continue
                t2, mv2, _ = digit_moves(cq, 1, car == 1)
                if t2 == "five":
                    st["carry_five"] = True
                    st["moves"] += [("carry5_a", mv2[0][1] * 10 ** q), ("carry5_b", mv2[1][1] * 10 ** q)]
                st["carry_place"] = q
                break
            steps.append(st)
            cur += (1 if add else -1) * a * 10 ** p
            if cur < 0:
                return None
    return steps


def opportunities(terms, ops, steps):
    """この問題で、それぞれのミスが起こりうる回数（正解した問題もふくめて数える）。"""
    digits = sum(1 for t in terms for ch in str(abs(t)) if ch != "0")
    carries = sum(1 for s in steps if s["carry"])
    fives = sum((s["tech"] in ("five", "ten_five")) + s["carry_five"] for s in steps)
    return {"skip": digits, "double": digits, "sign": len(terms) - 1,
            "read_swap": sum(1 for t in terms if 10 <= abs(t) <= 99 and abs(t) % 10 and abs(t) % 11),
            "carry_forgot": carries, "carry_double": carries, "ten_comp": carries,
            "cascade": sum(s["cascade"] for s in steps), "five": fives,
            "mc_direct": sum(1 for s in steps if s["tech"] == "direct") + len(str(abs(terms[0])).replace("0", "")),
            "mc_five": sum(1 for s in steps if s["tech"] == "five"),
            "mc_ten": sum(1 for s in steps if s["tech"] == "ten"),
            "mc_ten_five": sum(1 for s in steps if s["tech"] == "ten_five"),
            "bead_five": len(steps) + len(str(abs(terms[0])).replace("0", ""))}


def single_slips(terms, ops, steps):
    """1か所のミスの候補：[(ずれ, kind, 詳細)]"""
    out = []
    n = len(terms)
    for i, t in enumerate(terms):
        t = abs(t)
        sg = -1 if i and ops[i - 1] in MINUS else 1
        whole = len([ch for ch in str(t) if ch != "0"]) >= 2
        if whole:
            out.append((-sg * t, "skip", {"what": "term", "index": i + 1, "term": t}))
            out.append((sg * t, "double", {"what": "term", "index": i + 1, "term": t}))
        for p, ch in enumerate(reversed(str(t))):
            if ch != "0":
                v = int(ch) * 10 ** p
                w = "place" if whole else "term"
                out.append((-sg * v, "skip", {"what": w, "index": i + 1, "term": t, "place": p, "value": v}))
                out.append((sg * v, "double", {"what": w, "index": i + 1, "term": t, "place": p, "value": v}))
        if i:
            out.append((-2 * sg * t, "sign", {"index": i + 1, "term": t}))
        if 10 <= t <= 99 and t % 10 and t % 11:
            r = (t % 10) * 10 + t // 10
            out.append((sg * (r - t), "read_swap", {"index": i + 1, "term": t, "read": r}))
    for s in steps:
        d = {"index": s["i"], "term": s["term"], "place": s["place"], "a": s["a"], "add": s["add"],
             "tech": s["tech"], "on": (s["cur"] // 10 ** s["place"]) % 10}
        for sgn in (1, -1):
            out.append((sgn * 10 ** s["place"], "mc_" + s["tech"], d))
            out.append((sgn * 5 * 10 ** s["place"], "bead_five", d))
        if s["carry"]:
            out.append((-s["carry"], "carry_forgot", d))
            out.append((s["carry"], "carry_double", d))
            comp = sum(m for r, m in s["moves"] if r.startswith("comp"))
            out.append((-comp, "ten_comp", d))
            for k in range(s["cascade"]):
                # 9（0）の列を飛ばして上の位に入れた・飛ばさず止めた
                q = s["place"] + 1 + k
                out.append(((9 if s["add"] else -9) * 10 ** q, "cascade", d))
        for r, m in s["moves"]:
            if r in ("five_a", "five_b", "comp5_a", "comp5_b", "carry5_a", "carry5_b"):
                out.append((-m, "five", dict(d, part=r, move=m)))
    for p, ch in enumerate(reversed(str(abs(terms[0])))):
        if ch != "0":
            d0 = {"index": 1, "term": abs(terms[0]), "place": p, "a": int(ch), "tech": "direct", "on": 0, "add": True}
            for sgn in (1, -1):
                out.append((sgn * 10 ** p, "mc_direct", d0))
                out.append((sgn * 5 * 10 ** p, "bead_five", d0))
    return out


def answer_slips(terms, ops, answer, given):
    """答えを書く・入力するところのミス（計算のずれでは説明しない）。"""
    a, g = str(answer), str(given)
    out = []
    if answer < 0 or given < 0:
        return out
    if len(a) == len(g) >= 2:
        for j in range(len(a) - 1):
            if a[:j] + a[j + 1] + a[j] + a[j + 2:] == g and a[j] != a[j + 1]:
                out.append(("ans_swap", {}))
    if len(a) >= 2 and any(a[:j] + a[j + 1:] == g for j in range(len(a))):
        out.append(("ans_drop", {}))
    if len(g) >= 2 and any(g[:j] + g[j + 1:] == a for j in range(len(g))):
        out.append(("ans_extra", {}))
    s = 0
    for i, t in enumerate(terms):
        s += (-1 if i and ops[i - 1] in MINUS else 1) * abs(t)
        if 0 < i < len(terms) - 1 and s == given:
            out.append(("partial", {"index": i + 1}))
    for i, t in enumerate(terms):
        if abs(t) == given:
            out.append(("is_term", {"index": i + 1, "term": abs(t)}))
    return out


def candidates(row):
    """1つの誤答に対する説明の候補：[(kinds のタプル, 詳細のタプル)]。先に見つかった段階で打ち切る。"""
    terms, ops, answer, given = row["terms"], row["ops"], row["answer"], row["given"]
    d = given - answer
    singles = single_slips(terms, ops, row["steps"])
    c = [((k,), (dt,)) for dv, k, dt in singles if dv == d]
    c += [((k,), (dt,)) for k, dt in answer_slips(terms, ops, answer, given)]
    if c:
        return c
    a, g = str(answer), str(given)
    if answer > 0 and given >= 0 and (len(g) >= len(a) + 2):
        return [(("noise",), ({},))]
    if answer > 0 and given >= 0 and (given * 3 < answer or given > answer * 3):
        return [(("far_off",), ({},))]
    # 2か所のミスが重なった（同じ数の同じ位に2つは組み合わせない）
    for (d1, k1, t1), (d2, k2, t2) in itertools.combinations_with_replacement(singles, 2):
        if d1 + d2 != d:
            continue
        if k1 in ("skip", "double", "sign", "read_swap") and k2 in ("skip", "double", "sign", "read_swap") \
                and t1.get("index") == t2.get("index"):
            continue
        if t1 is t2:
            continue
        c.append(((k1, k2), (t1, t2)))
    if c:
        return c
    if answer >= 0 and given >= 0:
        w = max(len(a), len(g))
        diff = [w - 1 - j for j in range(w) if a.zfill(w)[j] != g.zfill(w)[j]]
        if len(diff) == 1:
            return [(("place_only",), ({"place": diff[0]},))]
    return [(("other",), ({},))]


def analyze(rows, rounds=30):
    """rows: [{terms, ops, answer, given, ok, latency_ms, unit, ...}]（足し算・引き算の1回目の解答）。
    各行に steps / opp / cause（[{kinds, details, w}]）/ groups（{group: 重み}）を付け、技ごとのミス率 theta を返す。"""
    use = []
    for r in rows:
        r["steps"] = simulate(r["terms"], r["ops"])
        if r["steps"] is None:
            continue
        r["opp"] = opportunities(r["terms"], r["ops"], r["steps"])
        use.append(r)
    # 急いで答えた誤答：その単元の正解の考える時間（中央値）の4分の1未満、かつ5秒未満
    med = {}
    for u in {r["unit"] for r in use}:
        v = [r["latency_ms"] for r in use if r["unit"] == u and r["ok"] and r.get("latency_ms")]
        med[u] = statistics.median(v) if len(v) >= 5 else None
    errs = [r for r in use if not r["ok"]]
    for r in errs:
        lat, m = r.get("latency_ms"), med.get(r["unit"])
        r["rushed"] = bool(lat is not None and m and lat < 5000 and lat < m / 4)
        if r.get("given") is None:
            r["cands"] = [(("timeout",), ({},))]
        else:
            r["cands"] = [(("rushed",), ({},))] if r["rushed"] else candidates(r)
    total = {}
    for r in use:
        for k, n in r["opp"].items():
            total[k] = total.get(k, 0) + n
    n_all = max(1, len(use))
    theta = {k: 0.02 for k in KIND_GROUP}
    for _ in range(rounds):
        got = {k: 0.0 for k in KIND_GROUP}
        for r in errs:
            ws = []
            for kinds, _d in r["cands"]:
                w = 1.0
                for k in kinds:
                    w *= theta[k]
                ws.append(w)
            z = sum(ws) or 1.0
            r["w"] = [w / z for w in ws]
            for (kinds, _d), w in zip(r["cands"], r["w"]):
                for k in kinds:
                    got[k] += w / len(kinds)
        for k in theta:
            theta[k] = max(1e-4, (got[k] + 0.5) / (total.get(k, n_all) + 20))
    for r in errs:
        order = sorted(zip(r["cands"], r["w"]), key=lambda x: -x[1])
        r["cause"] = [{"kinds": c[0], "details": c[1], "w": w} for c, w in order]
        r["kinds"], r["groups"], r["subs"] = {}, {}, {}
        for c in r["cause"]:
            for k in c["kinds"]:
                share = c["w"] / len(c["kinds"])
                r["kinds"][k] = r["kinds"].get(k, 0) + share
                r["groups"][KIND_GROUP[k]] = r["groups"].get(KIND_GROUP[k], 0) + share
                r["subs"][KIND_SUB[k]] = r["subs"].get(KIND_SUB[k], 0) + share
        r["sure"] = max(r["groups"].values())
    return use, theta, total
