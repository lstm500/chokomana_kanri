"""前提をさかのぼって、つまずきのいちばん手前（ボトルネック）を探す。

使い方: python3 prereq_trace.py unit_stats.json [kotoba_v3.json]
  kotoba_v3.json は {"report": cm_kotoba_weekly_report_v3 の結果, "facts": cm_kotoba_unit_facts_v3 の直近4週の誤答}。
  これがあると、国語は言葉ごとの判定（意味の問題の正誤）を使ってさかのぼる。
  unit_stats.json は、単元（問題の種類）ごとの記録。1件は
  {"app","fam","n","pct","n5","last5","n14","ng14","last"}（初回の答えだけで数える。last5 は直近5回の正答率）。

前提の地図（PREREQ）は、教材の中身から人が決めた仮のもの。記録から自動で作ったものではない。
判定の線（OK_RATE など）も仮の値。
"""
import json
import sys

OK_RATE = 80       # 直近5回がこれ以上なら「身についている」
WEAK_RATE = 60     # これ未満なら「つまずき」。間は「不安定」
MIN_N = 5          # これより少ないと「記録が少ない」
TARGET_DAYS_N = 3  # 直近14日にこれ以上解いた単元だけを、調べる対象にする
MAX_DEPTH = 4

# 単元 → 前提（単元, なぜ要るか）
G = 'geometry.'
PREREQ = {
    # 算数：準中級（橋わたし）
    G + 'bridge_intro_half': [(G + 'bridge_intro_height', '底辺に対する高さを図から選ぶ'), (G + 'bridge_intro_base', '長方形・平行四辺形の面積を出す'),
                              (G + 'bridge_intro_diagonal', '対角線で2つの三角形に分ける'), (G + 'equal_parts', '「半分」が同じ広さ2つだと分かる')],
    G + 'bridge_tri_half': [(G + 'bridge_intro_half', '三角形は長方形の半分だと分かる'), (G + 'bridge_intro_height', '底辺に対する高さを図から選ぶ'), (G + 'bridge_rect', 'たて×よこで面積を出す')],
    G + 'bridge_para': [(G + 'bridge_intro_base', '底辺×高さで面積を出す'), (G + 'bridge_intro_height', 'ななめの辺ではなく高さを選ぶ'), (G + 'compose', '切って移しても広さは同じだと分かる')],
    G + 'bridge_intro_base': [(G + 'bridge_rect', 'たて×よこで面積を出す'), (G + 'bridge_intro_height', '底辺に対する高さを図から選ぶ')],
    G + 'bridge_intro_height': [(G + 'right_corner', '高さは底辺と直角に交わる'), (G + 'bridge_grid', '方眼のマスで長さを読む')],
    G + 'bridge_rect': [(G + 'bridge_intro_centi', '1cm²のマスがいくつ分かで広さを表す'), (G + 'tile_compare', 'タイルの数で広さを比べる')],
    G + 'bridge_intro_centi': [(G + 'tile_compare', 'タイルの数で広さを比べる')],
    G + 'bridge_intro_metre': [(G + 'bridge_intro_centi', '1cm²のマスがいくつ分かで広さを表す')],
    G + 'bridge_grid': [(G + 'bridge_intro_centi', '1cm²のマスがいくつ分かで広さを表す'), (G + 'equal_parts', '半分のマスを合わせて1マスにする')],
    G + 'bridge_intro_edge': [(G + 'perimeter', '周りを1周たどって足す')],
    G + 'bridge_times': [(G + 'bridge_intro_ratio', '「何倍」は「何個分」だと分かる')],
    G + 'bridge_turn': [(G + 'bridge_intro_angle', '直角が90°だと分かる'), (G + 'grid_turn', '回したあとの向きを思いうかべる')],
    G + 'bridge_intro_angle': [(G + 'right_corner', '直角のかどを見つける')],
    G + 'bridge_straight': [(G + 'bridge_intro_angle', '直角2つで180°だと分かる')],
    G + 'bridge_intro_equal': [(G + 'bridge_straight', '一直線は180°だと分かる')],
    G + 'bridge_tri_sum': [(G + 'bridge_straight', '一直線は180°だと分かる')],
    G + 'bridge_poly_sum': [(G + 'bridge_tri_sum', '三角形の角の和は180°だと分かる'), (G + 'bridge_intro_diagonal', '対角線で三角形に分ける'), (G + 'bridge_intro_angle', '直角が90°だと分かる')],
    G + 'bridge_congruent': [(G + 'bridge_intro_same', '合同なら対応する辺が同じ長さ'), (G + 'grid_turn', '回した形を思いうかべる'), (G + 'grid_reflect', '裏返した形を思いうかべる')],
    G + 'bridge_intro_same': [(G + 'equal_sides', '辺の長さを比べる')],
    G + 'bridge_intro_diagonal': [(G + 'compose', '切り分けた形を見分ける')],
    # 算数：初級
    G + 'rectangle_test': [(G + 'right_corner', '直角のかどを見つける'), (G + 'equal_sides', '辺の長さを比べる'), (G + 'sides', '辺とかどを数える')],
    G + 'equal_sides': [(G + 'sides', '辺を1本ずつ見分ける')],
    G + 'circle_chain': [(G + 'diameter', '直径は半径2つ分')],
    G + 'diameter': [(G + 'equal_radii', '半径はどこでも同じ長さ')],
    G + 'solid_print': [(G + 'box_parts', '立体の面を見分ける')],
    G + 'sphere_slice': [(G + 'solid_print', '立体の面や切り口の形を思いうかべる')],
    G + 'compose': [(G + 'equal_parts', '同じ広さに分ける')],
    G + 'perimeter': [(G + 'sides', '辺を1本ずつ見分ける')],
    G + 'block_view': [(G + 'blocks', '積み木を数える')],
    G + 'shared_sticks': [(G + 'box_parts', '箱の辺を数える')],
    # 算数：中級
    G + 'triangle_area': [(G + 'bridge_tri_half', '底辺×高さ÷2の意味が分かる')],
    G + 'parallelogram': [(G + 'bridge_para', '底辺×高さで出す意味が分かる')],
    G + 'trapezoid': [(G + 'parallelogram', '平行四辺形の面積を出す'), (G + 'triangle_area', '半分にする意味が分かる')],
    G + 'diagonal_half': [(G + 'bridge_intro_half', '対角線で半分になると分かる'), (G + 'bridge_rect', 'たて×よこで面積を出す')],
    G + 'diamond': [(G + 'triangle_area', '三角形の面積を出す')],
    G + 'lshape_area': [(G + 'bridge_rect', 'たて×よこで面積を出す')],
    G + 'frame': [(G + 'bridge_rect', 'たて×よこで面積を出す')],
    G + 'tiles': [(G + 'bridge_rect', 'たて×よこで面積を出す')],
    G + 'isosceles_angle': [(G + 'bridge_tri_sum', '三角形の角の和は180°だと分かる'), (G + 'equal_sides', '同じ長さの辺を見つける')],
    G + 'pentagon': [(G + 'bridge_poly_sum', '三角形に分けて角を足す')],
    G + 'turn': [(G + 'bridge_turn', '回した角度を度で表す')],
    G + 'match': [(G + 'bridge_congruent', '合同な形の対応を見つける')],
    G + 'fold': [(G + 'grid_reflect', '折ると重なる場所が分かる')],
    G + 'step_outline': [(G + 'bridge_intro_edge', '周りの長さを足す')],
    G + 'notch': [(G + 'bridge_intro_edge', '周りの長さを足す')],
    G + 'volume': [(G + 'bridge_rect', '1段分をたて×よこで出す'), (G + 'blocks', '積み木を段ごとに数える')],
    G + 'layers': [(G + 'blocks', '積み木を段ごとに数える')],
    G + 'net_volume': [(G + 'volume', '直方体の体積を出す'), (G + 'box_parts', '箱の面を見分ける')],
    G + 'net': [(G + 'bridge_rect', '面1つの面積を出す'), (G + 'box_parts', '箱の面を見分ける')],
    G + 'prism': [(G + 'triangle_area', '底面の三角形の面積を出す'), (G + 'volume', '底面×高さで体積を出す')],
    G + 'sector': [(G + 'diameter', '半径と直径が分かる'), (G + 'bridge_turn', '角度を1周の何分のいくつかで見る')],
}

S = 'soroban:calculation:'
_soroban = {'ba2': ['ba1'], 'ba21': ['ba2'], 'ba2x4': ['ba21'], 'ba3': ['ba1'], 'ba4': ['ba3', 'ba2'], 'ba212': ['ba4', 'ba21'], 'ba4x4': ['ba212', 'ba2x4'], 'ba5': ['ba4'], 'ba5x4': ['ba5', 'ba4x4'],
            'bs2': ['bs1'], 'bs21': ['bs2'], 'bs2x4': ['bs21'], 'bs3': ['bs1'], 'bs4': ['bs3', 'bs2'], 'bs212': ['bs4', 'bs21'], 'bs4x4': ['bs212', 'bs2x4'], 'bs5': ['bs4'], 'bs5x4': ['bs5', 'bs4x4'],
            'mm2': ['mm1', 'ba4'], 'mm3': ['mm2'], 'md2': ['md1', 'bs4'], 'md3': ['md2', 'mm2']}
_why = {'ba1': '1桁をそのまま入れる', 'ba2': '1桁のくり上がり', 'ba21': '2桁に1桁を足すくり上がり', 'ba2x4': '1桁を続けて足す', 'ba3': '2桁を位ごとに入れる', 'ba4': '2桁のくり上がり', 'ba212': '桁のちがう数を続けて足す',
        'ba4x4': '2桁を続けて足す', 'ba5': '3桁の足し算', 'bs1': '1桁をそのまま引く', 'bs2': '1桁のくり下がり', 'bs21': '2桁から1桁を引くくり下がり', 'bs2x4': '1桁を続けて引く', 'bs3': '2桁を位ごとに引く',
        'bs4': '2桁のくり下がり', 'bs212': '桁のちがう数を続けて引く', 'bs4x4': '2桁を続けて引く', 'bs5': '3桁の引き算', 'mm1': '九九をそろばんに置く', 'mm2': '2桁×1桁', 'md1': '九九の逆で割る', 'md2': '3桁÷1桁'}
for unit, pres in _soroban.items():
    PREREQ[S + unit] = [(S + p, _why[p]) for p in pres]
PREREQ[S + 'mm1'] = [('soroban:kuku:3', '九九をばらばらの順で言える')]
PREREQ[S + 'md1'] = [('soroban:kuku:3', '九九をばらばらの順で言える')]
PREREQ['soroban:anzan:2'] = [('soroban:anzan:1', 'かんたんな数を頭の中の珠で足し引きする')]

# 国語：語彙は前提のつながりが弱いので、「意味 → 文の穴うめ → 場面」の順だけを見る。
for kind in ('idiom', 'proverb', 'fourchar'):
    PREREQ[f'kotoba.{kind}.cloze'] = [(f'kotoba.{kind}.meaning', '言葉の意味を知っている')]
    PREREQ[f'kotoba.{kind}.scene'] = [(f'kotoba.{kind}.meaning', '言葉の意味を知っている'), (f'kotoba.{kind}.cloze', '言葉の形を正しく覚えている')]
PREREQ['kotoba.fourchar.meaning'] = [('kotoba.kanji.choice', '漢字1字ずつの意味が分かる')]

LABELS = { "geometry.sides": "辺とかど", "geometry.right_corner": "直角を見つける", "geometry.equal_sides": "同じ長さの辺", "geometry.diameter": "半径と直径", "geometry.perimeter": "周りの長さ", "geometry.compose": "切り分けと重なり", "geometry.blocks": "積み木を数える", "geometry.fold_match": "折って重ねる", "geometry.triangle_area": "三角形の面積", "geometry.parallelogram": "切って移す", "geometry.trapezoid": "台形を2つ合わせる", "geometry.diagonal_half": "補助線で二等分", "geometry.lshape_area": "分割と差し引き", "geometry.isosceles_angle": "二等辺三角形の角", "geometry.sector": "おうぎ形", "geometry.volume": "直方体の体積", "geometry.same_height": "等しい高さと面積比", "geometry.similarity": "相似と面積比", "geometry.butterfly": "交差する相似", "geometry.circle_difference": "円と正方形の差", "geometry.rectangle_motion": "移動と重なり", "geometry.reflection": "折り返しと角度", "geometry.cube_net": "展開図と向かい合う面", "geometry.cylinder": "円柱の体積", "geometry.cevians": "2つの面積比をつなぐ", "geometry.trapezoid_cross": "台形の4領域", "geometry.lens": "曲線部分の移し替え", "geometry.offset_path": "円の移動と軌跡", "geometry.cube_cut": "立体切断と体積比", "geometry.triangle_motion": "相似と面積の変化", "geometry.shortest_surface": "展開図上の最短経路", "geometry.quad_reduce": "等積変形の補助線選択", "geometry.coordinate_area": "座標と面積", "geometry.linear_map": "変換と行列式", "geometry.circle_power": "円と積の不変量", "geometry.pythagoras": "面積で説明する三平方", "geometry.integral_area": "小片の和から積分へ", "geometry.optimize": "変数と最大値", "geometry.centroid": "ベクトルと重心", "geometry.euler": "多面体の不変量", "geometry.closed_shape": "閉じた形を見つける", "geometry.rectangle_test": "四角形のなかま分け", "geometry.grid_corner": "点をつないで作る", "geometry.triangle_tiles": "三角形で形づくり", "geometry.equal_parts": "半分に分ける", "geometry.tile_compare": "タイルで広さくらべ", "geometry.equal_radii": "半径の長さくらべ", "geometry.circle_chain": "円を並べた長さ", "geometry.box_parts": "箱の面・辺・頂点", "geometry.solid_print": "立体の面を写す", "geometry.sphere_slice": "球の切り口", "geometry.shared_sticks": "立体で共有する棒を数える", "geometry.circle_partition": "円をぴったり分ける", "geometry.rolling_circle": "円のまわりを転がす", "geometry.grid_turn": "回した図の印をさがす", "geometry.grid_reflect": "折ると重なる場所をさがす", "geometry.path_piece": "道のピースをはめる", "geometry.block_view": "積み木を別の向きから見る", "geometry.story_add": "数を合わせる・ふえる", "geometry.story_subtract": "残り・ちがい", "geometry.story_reverse": "もとの数を考える", "geometry.story_order": "ならび順", "geometry.story_change": "数が変わる順番", "geometry.story_money": "ねだんとおつり", "geometry.story_times": "時こくと時間", "geometry.story_groups": "同じ数ずつ", "geometry.story_measure": "長さとかさ", "geometry.story_logic": "条件から場所をさがす", "geometry.story_half": "半分を考える", "geometry.story_rule": "きまりで進む", "geometry.story_share": "同じ数ずつ分ける", "geometry.story_relation": "多い・少ないの関係", "geometry.story_overlap": "重なりを考える", "geometry.step_outline": "階段形の周り", "geometry.notch": "くぼみのある周り", "geometry.diamond": "ひし形の面積", "geometry.frame": "額ぶちの面積", "geometry.fold": "折り目と位置", "geometry.turn": "回転と向き", "geometry.match": "合同な三角形", "geometry.pentagon": "五角形の角", "geometry.tiles": "長方形の敷き詰め", "geometry.prism": "三角柱の体積", "geometry.net": "箱の表面積", "geometry.layers": "段になった積み木", "geometry.net_volume": "展開図から体積", "geometry.trial_combination": "組み合わせを全部見つける", "geometry.trial_triangle": "三角形ができる3本", "geometry.trial_detective": "数の探偵", "geometry.trial_train": "電車の編成", "geometry.bridge_turn": "角の大きさ（度）", "geometry.bridge_straight": "一直線は180°", "geometry.bridge_tri_sum": "三角形の角の和", "geometry.bridge_poly_sum": "正方形の角の和", "geometry.bridge_congruent": "合同", "geometry.bridge_grid": "方眼で面積", "geometry.bridge_rect": "長方形の面積", "geometry.bridge_tri_half": "三角形の面積のもと", "geometry.bridge_para": "平行四辺形の面積のもと", "geometry.bridge_times": "何倍かを考える（比のもと）", "geometry.bridge_intro_angle": "角度", "geometry.bridge_intro_metre": "平方メートル（m²）", "geometry.bridge_intro_centi": "平方センチメートル（cm²）", "geometry.bridge_intro_edge": "周りの長さ", "geometry.bridge_intro_height": "底辺と高さ", "geometry.bridge_intro_diagonal": "対角線", "geometry.bridge_intro_ratio": "何倍と何個分", "geometry.bridge_intro_same": "合同と辺の長さ", "geometry.bridge_intro_equal": "角の等分", "geometry.bridge_intro_base": "長方形と平行四辺形の面積", "geometry.bridge_intro_half": "三角形の面積と半分の意味" }

LABELS.update({S + k: v for k, v in {
    'ba1': '足し算1｜1桁・くり上がりなし', 'ba2': '足し算2｜1桁・くり上がりあり', 'ba21': '足し算｜1桁と2桁・くり上がりあり', 'ba2x4': '足し算3｜1桁を4つ足す', 'ba3': '足し算4｜2桁・くり上がりなし',
    'ba4': '足し算5｜2桁・くり上がりあり', 'ba212': '足し算｜1桁・2桁を混ぜて3つ足す', 'ba4x4': '足し算6｜2桁を4つ足す', 'ba5': '足し算7｜3桁', 'ba5x4': '足し算8｜3桁を4つ足す',
    'bs1': '引き算1｜1桁・くり下がりなし', 'bs2': '引き算2｜1桁を引く・くり下がりあり', 'bs21': '引き算｜2桁−1桁・くり下がりあり', 'bs2x4': '引き算3｜2桁から1桁を3回引く', 'bs3': '引き算4｜2桁・くり下がりなし',
    'bs4': '引き算5｜2桁・くり下がりあり', 'bs212': '引き算｜2桁−1桁−2桁', 'bs4x4': '引き算6｜2桁を4つ使う', 'bs5': '引き算7｜3桁', 'bs5x4': '引き算8｜3桁から2桁を4回引く',
    'mm1': '掛け算1｜1桁×1桁', 'mm2': '掛け算2｜2桁×1桁', 'mm3': '掛け算3｜2桁×2桁', 'md1': '割り算1｜1〜81÷1桁', 'md2': '割り算2｜3桁÷1桁', 'md3': '割り算3｜3桁÷2桁'}.items()})
LABELS.update({'soroban:kuku:3': '九九名人・上級', 'soroban:anzan:1': '暗算名人・初級', 'soroban:anzan:2': '暗算名人・中級', 'kotoba.kanji.choice': '漢字',
               'kotoba.idiom.meaning': '慣用句・意味', 'kotoba.idiom.cloze': '慣用句・穴うめ', 'kotoba.idiom.scene': '慣用句・場面',
               'kotoba.proverb.meaning': 'ことわざ・意味', 'kotoba.proverb.cloze': 'ことわざ・穴うめ', 'kotoba.proverb.scene': 'ことわざ・場面',
               'kotoba.fourchar.meaning': '四字熟語・意味', 'kotoba.fourchar.cloze': '四字熟語・穴うめ', 'kotoba.fourchar.scene': '四字熟語・場面'})
APP_NAMES = {'geometry': '算数', 'soroban': 'そろばん', 'kotoba': '国語'}
STATE_NAMES = {'ok': '身についている', 'unstable': '不安定', 'weak': 'つまずき', 'few': '記録が少ない', 'none': '未学習'}


def label(fam):
    return LABELS.get(fam, fam)


def state(row):
    if not row or not row.get('n'):
        return 'none'
    if row['n'] < MIN_N:
        return 'few'
    rate = row['last5']
    return 'ok' if rate >= OK_RATE else 'unstable' if rate >= WEAK_RATE else 'weak'


def figure(row):
    if not row or not row.get('n'):
        return '記録なし'
    return f"直近5回{row['last5']}%・通算{row['pct']}%（{row['n']}問・{int(row['last'][5:7])}/{int(row['last'][8:10])}）"


def short(row):
    if not row or not row.get('n'):
        return '記録なし'
    return f"{row['last5']}%／{row['pct']}%（{row['n']}問・{int(row['last'][5:7])}/{int(row['last'][8:10])}）"


def trace(stats, fam, depth=0, seen=None):
    """前提の木。node = {fam, why, state, row, children}"""
    seen = seen if seen is not None else {fam}
    children = []
    if depth < MAX_DEPTH:
        for pre, why in PREREQ.get(fam, ()):
            if pre in seen:
                continue
            seen.add(pre)
            row = stats.get(pre)
            node = {'fam': pre, 'why': why, 'state': state(row), 'row': row, 'children': []}
            # 身についている前提の、さらに前は見ない。
            if node['state'] != 'ok':
                node['children'] = trace(stats, pre, depth + 1, seen)
            children.append(node)
    return children


def walk(nodes, depth=1):
    for node in nodes:
        yield depth, node
        yield from walk(node['children'], depth + 1)


def bottlenecks(nodes):
    """つまずき・不安定のうち、その前提に同じ状態のものがない単元（いちばん手前）。"""
    found = []
    for depth, node in walk(nodes):
        if node['state'] in ('weak', 'unstable') and not any(n['state'] in ('weak', 'unstable') for _, n in walk(node['children'])):
            found.append((depth, node))
    found.sort(key=lambda x: (x[1]['row']['last5'], -x[0]))
    return found


def analyse(rows):
    stats = {r['fam']: r for r in rows}
    out = []
    for r in rows:
        if r['fam'] not in PREREQ or state(r) != 'weak' or (r.get('n14') or 0) < TARGET_DAYS_N:
            continue
        app = r['app']
        tree = trace(stats, r['fam'])
        flat = list(walk(tree))
        roots = bottlenecks(tree)
        unknown = [n for _, n in flat if n['state'] in ('few', 'none')]
        name = f"「{label(r['fam'])}」"
        if roots:
            _, b = roots[0]
            bname = f"「{label(b['fam'])}」"
            kind = 'prereq'
            reason = (f"{name}は「{b['why']}」力を使います。それを学ぶ{bname}が{STATE_NAMES[b['state']]}で、"
                      + ('さらに手前の単元は身についています。' if b['children'] and all(n['state'] == 'ok' for _, n in walk(b['children'])) else
                         'さらに手前は記録が足りません。' if b['children'] else 'これより手前の単元はありません。'))
            action = (f"先に{bname}を「重点」にして直近5回{OK_RATE}%以上まで戻す。その間、{name}は「時期尚早」にして止める" if app == 'soroban' else
                      f"親と学習で、先に{bname}を教える（直近5回{OK_RATE}%以上が目安）。{name}の解き方はそのあとに教える")
            why = "なぜ手前からか：手前が不安定なままでは、この単元をくり返しても同じ所で止まるためです。"
            cause_short = f"時期尚早の可能性大：前提の{bname}が{STATE_NAMES[b['state']]}（直近5回{b['row']['last5']}%）"
            action_short = f"{bname}を「重点」に。この単元は「時期尚早」に" if app == 'soroban' else f"親と学習で{bname}を先に教える"
        elif unknown:
            b = unknown[0]
            bname = f"「{label(b['fam'])}」"
            kind = 'check'
            reason = f"前提のうち{bname}（{b['why']}）は{STATE_NAMES[b['state']]}で、身についているか判断できません。ほかの前提は身についています。"
            action = f"{bname}を1回（8問前後）出して確かめる。{OK_RATE}%以上なら、{name}そのものの考え方を親と学習で教える"
            why = "なぜ先に確かめるか：前提が原因かどうかを切り分けると、教える場所をまちがえずに済むためです。"
            cause_short, action_short = f"前提の{bname}が未確認（記録が少ない）", f"{bname}を1回出して確かめる"
        else:
            kind = 'self'
            reason = '前提の単元はどれも身についています。' if flat else ''
            action = f"手前へ戻らず、{name}そのものの考え方を親と学習で教える"
            why = "なぜこの単元そのものか：前提はできているので、手前をやり直しても正答率は上がらないと考えられるためです。"
            cause_short, action_short = '前提はできている。この単元そのものの考え方', 'この単元の考え方を親と学習で教える'
        pre_node = roots[0][1] if roots else unknown[0] if unknown else None
        out.append({'app': app, 'cause_short': cause_short, 'action_short': action_short,
                    'pre_fam': pre_node['fam'] if pre_node else None, 'pre_label': label(pre_node['fam']) if pre_node else None,
                    'pre_last5': pre_node['row']['last5'] if pre_node and pre_node.get('row') else None, 'pre_last': pre_node['row']['last'] if pre_node and pre_node.get('row') else None, 'fam': r['fam'], 'label': label(r['fam']), 'row': r, 'figure': figure(r), 'short': short(r),
                    'chain': [{'depth': d, 'label': label(n['fam']), 'why': n['why'], 'state': n['state'], 'figure': figure(n['row']), 'short': short(n['row'])} for d, n in flat],
                    'kind': kind, 'reason': reason, 'action': action, 'why': why})
    out.sort(key=lambda x: (x['row']['last5'], -(x['row'].get('ng14') or 0)))
    return out


# ---------- 国語：言葉ごとの判定（cm_kotoba_weekly_report_v3 / cm_kotoba_unit_facts_v3）を使ってさかのぼる ----------
K_UNITS = {'fourchar': '四字熟語', 'threechar': '三字熟語', 'idiom': '慣用句', 'proverb': 'ことわざ', 'group': '仲間分け', 'opposite': '反対語', 'synonym': '類義語',
           'kanji': '漢字', 'wago': '和語', 'usage': '言葉の使い方', 'meaning': '言葉の意味', 'reading': '短文読解', 'logic': '論理', 'summary': '要約'}
K_SUBS = {'meaning': '意味', 'cloze': '穴うめ', 'scene': '場面'}
K_LEVELS = ['foundation', 'beginner', 'intermediate', 'advanced']
K_LEVEL_NAMES = {'foundation': '基礎', 'beginner': '初級', 'intermediate': '中級', 'advanced': '上級'}
# 誤答の判定（factor）→ 原因のまとまり
K_CAUSE = {'meaning_missing': 'pre_missing', 'pending': 'pre_unseen', 'not_known': 'unknown', 'new_word': 'new', 'scene_link': 'own', 'form_vague': 'own',
           'axis_swap': 'own', 'shape': 'own', 'cant_reject': 'own', 'context': 'own', 'reverse': 'own', 'fading': 'fading', 'text_barrier': 'text', 'grammar_term': 'term'}
K_CAUSE_NAMES = {'pre_missing': '前提不足（その言葉の意味の問題もまちがえている）', 'pre_unseen': '前提が未確認（その言葉の意味の問題がまだ出ていない）',
                 'unknown': '知識不足（くり返し出ても正解がない）', 'new': '初めて出た言葉', 'own': 'この形そのもの（意味は分かっている）', 'fading': '前は正解（忘れた）',
                 'text': '読み上げなしだと読めない', 'term': '品詞の名前（動詞・形容詞など）を知らない', 'other': 'その他'}


def k_label(key):
    unit, sub, level = key
    return K_UNITS.get(unit, unit) + ('・' + K_SUBS[sub] if sub in K_SUBS else '') + '（' + K_LEVEL_NAMES.get(level, level) + '）'


def k_prereq(key, skills):
    unit, sub, level = key
    out = []
    if sub in ('scene', 'cloze'):
        out.append(((unit, 'meaning', level), '言葉の意味を知っている'))
    if sub == 'scene':
        out.append(((unit, 'cloze', level), '言葉の形を正しく覚えている'))
    if unit in ('fourchar', 'threechar') and sub == 'meaning':
        out.append((('kanji', 'main', 'beginner'), '漢字1字ずつの意味が分かる'))
    i = K_LEVELS.index(level) if level in K_LEVELS else 0
    for lower in reversed(K_LEVELS[:i]):
        if (unit, sub, lower) in skills:
            out.append(((unit, sub, lower), '1つ下の級の言葉・分け方が分かる'))
            break
    return out


def k_row(sk):
    if not sk:
        return None
    return {'n': sk['n_all'], 'pct': round(100 * sk['ok_all'] / sk['n_all']), 'n5': sk['r5_n'], 'last5': round(100 * sk['r5_ok'] / sk['r5_n']), 'last': sk['last_at'], 'n14': sk['n4w'], 'ng14': sk['ng4w']}


def k_trace(skills, key, depth=0, seen=None):
    seen = seen if seen is not None else {key}
    children = []
    if depth < MAX_DEPTH:
        for pre, why in k_prereq(key, skills):
            if pre in seen:
                continue
            seen.add(pre)
            row = k_row(skills.get(pre))
            node = {'fam': pre, 'why': why, 'state': state(row), 'row': row, 'children': []}
            if node['state'] != 'ok':
                node['children'] = k_trace(skills, pre, depth + 1, seen)
            children.append(node)
    return children


def analyse_kotoba(data):
    """data = {'report': cm_kotoba_weekly_report_v3 の結果, 'facts': 直近4週の誤答（cm_kotoba_unit_facts_v3）}"""
    skills = {(s['unit'], s['sub'], s['level']): s for s in data['report']['skills']}
    out = []
    for key, sk in skills.items():
        row = k_row(sk)
        if key[0] in ('reading', 'logic', 'summary') or state(row) != 'weak' or sk['n4w'] < TARGET_DAYS_N:
            continue
        tree = k_trace(skills, key)
        flat = list(walk(tree))
        wrong = [f for f in data['facts'] if (f['unit'], f['sub'], f['level']) == key]
        groups = {}
        for f in wrong:
            cause = K_CAUSE.get(f['factor'], 'other')
            if cause == 'new' and key[1] in ('scene', 'cloze'):
                cause = 'pre_unseen'  # 場面・穴うめで初めて出た言葉＝意味の問題より先に出ている
            groups.setdefault(cause, []).append(f)
        order = sorted(groups.items(), key=lambda kv: -len(kv[1]))
        top, top_rows = order[0] if order else ('other', [])
        words = []
        for f in top_rows:
            if f['word'] and f['word'] not in words:
                words.append(f['word'])
        name = f"「{k_label(key)}」"
        share = f"誤答{len(wrong)}問のうち{len(top_rows)}問"
        weak_pre = [n for _, n in flat if n['state'] in ('weak', 'unstable')]
        pre_text = ('手前の' + '、'.join(f"「{k_label(n['fam'])}」は{STATE_NAMES[n['state']]}" for n in weak_pre[:2]) + 'です。') if weak_pre else \
                   ('前提の単元は身についています。' if flat else '')
        wtext = '・'.join(words[:5])
        if top in ('pre_missing', 'pre_unseen'):
            reason = f"{share}は、その言葉の意味を{'まちがえた' if top == 'pre_missing' else 'まだ問われていない'}まま{K_SUBS.get(key[1], '')}の問題に進んだものです。{pre_text}"
            action = f"親と学習で、先に言葉の意味を教える（{wtext}）。{K_SUBS.get(key[1], 'この形')}の解き方はそのあとに教える"
            why = 'なぜ意味からか：意味を知らない言葉は、場面や穴うめで選びようがないためです。'
            cause_short = f"時期尚早の可能性大：意味を{'まちがえた' if top == 'pre_missing' else 'まだ出していない'}言葉が{K_SUBS.get(key[1], '')}で出ている（{len(top_rows)}/{len(wrong)}問）"
            action_short = '先に意味を教える：' + '・'.join(words[:3])
        elif top == 'term':
            reason = f"{share}は、仲間の名前が品詞（動詞・形容詞・名詞・副詞・接続詞）の問題です。{pre_text}言葉を仲間に分ける力ではなく、仲間の呼び名を知らないことが原因と考えられます。"
            action = '親と学習で、品詞の名前5つを例の言葉と一緒に教える（アプリにこの呼び名を教える単元はありません）'
            why = 'なぜ品詞の名前からか：分け方は分かっていても、名前を知らなければ答えを選べないためです。'
            cause_short, action_short = f"品詞の名前を知らない（{len(top_rows)}/{len(wrong)}問）。分け方はできている", '品詞の名前5つを、例の言葉と一緒に教える'
        elif top in ('unknown', 'new'):
            reason = f"{share}は、{'くり返し出ても正解がない' if top == 'unknown' else '初めて出た'}言葉です。{pre_text}" + ('手前に戻る必要はなく、単純に言葉を知らない状態です。' if not weak_pre else '')
            action = f"親と学習で、言葉そのものを教える（{wtext}）"
            why = 'なぜこの単元そのものか：前提はできているので、手前をやり直しても正答率は上がらないと考えられるためです。' if not weak_pre else 'なぜ言葉そのものか：まちがいが特定の言葉に集まっているためです。'
            cause_short = f"言葉を知らない（{len(top_rows)}/{len(wrong)}問）" + ('' if weak_pre else '。前提はできている')
            action_short = '言葉そのものを教える：' + '・'.join(words[:3])
        elif top == 'own':
            reason = f"{share}は、言葉の意味は正解できているのに、この形でまちがえたものです。{pre_text}"
            action = f"手前へ戻らず、この形の解き方を教える（{wtext}）。子ども自身の生活の場面で例を言ってもらう"
            why = 'なぜこの形そのものか：意味は分かっているので、意味をやり直しても変わらないと考えられるためです。'
            cause_short, action_short = f"意味は分かるが、この形でまちがう（{len(top_rows)}/{len(wrong)}問）", 'この形の解き方を、生活の場面の例で教える'
        else:
            reason = f"{share}は「{K_CAUSE_NAMES[top]}」です。{pre_text}"
            action = f"親と学習で確かめる（{wtext}）"
            why = ''
            cause_short, action_short = K_CAUSE_NAMES[top], '親と学習で確かめる'
        out.append({'app': 'kotoba', 'cause_short': cause_short, 'action_short': action_short, 'fam': key, 'label': k_label(key), 'row': row, 'figure': figure(row), 'short': short(row),
                    'chain': [{'depth': d, 'label': k_label(n['fam']), 'why': n['why'], 'state': n['state'], 'figure': figure(n['row']), 'short': short(n['row'])} for d, n in flat],
                    'breakdown': [(K_CAUSE_NAMES[c], len(rows)) for c, rows in order], 'words': words[:5],
                    'kind': top, 'reason': reason, 'action': action, 'why': why})
    out.sort(key=lambda x: (x['row']['last5'], -(x['row'].get('ng14') or 0)))
    return out


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8') as fh:
        items = analyse(json.load(fh))
    if len(sys.argv) > 2:  # 国語は、言葉ごとの判定があるときはそちらを使う。
        with open(sys.argv[2], encoding='utf-8') as fh:
            items = [x for x in items if x['app'] != 'kotoba'] + analyse_kotoba(json.load(fh))
    for item in items:
        print(f"\n■ {APP_NAMES[item['app']]}・{item['label']}　{item['figure']}")
        for c in item['chain']:
            print('  ' * c['depth'] + f"└ {c['label']}（{c['why']}）: {STATE_NAMES[c['state']]}　{c['figure']}")
        if item.get('breakdown'):
            print('  誤答の内わけ:', '、'.join(f"{a} {b}問" for a, b in item['breakdown']))
        print('  見立て:', item['reason'])
        print('  提案:', item['action'])
        print('  ', item['why'])
