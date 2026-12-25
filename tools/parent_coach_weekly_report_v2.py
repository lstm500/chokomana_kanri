"""「親と学習・復習」ふり返り 週次レポート v2（保護者の教え方のふり返り）。

使い方:
    python3 tools/parent_coach_weekly_report_v2.py --sample out.pdf      … 見本の数値で体裁を確かめる
    python3 tools/parent_coach_weekly_report_v2.py report.json out.pdf   … 集計（cm_mimamori_weekly_report_v1 の結果）から作る。out.pdf.line.txt に通知用の本文も出る

載せる内容:
  1 親と学習の実行（件数・履行率・教えるまでの日数・残っている問題）
  2 復習の定着度（教えた問題を、次の日以降に子どもが自分で解いた結果）
  3 定着しなかった問題・単元と、原因・次にやること（単元は前提をさかのぼる。prereq_trace.py）
  4 復習をやった日・やらなかった日のちがい（始めた時刻・その日の課題の数など）
  5 復習の傾向（どんな問題に何秒かけているか）
  6 復習の量と、単元のおすすめの見直し（まだ早い単元・もうできている単元）
  7 「きょうやること」と復習のバランス
  8 子どもがひとりで進める1日の流れと、生活のリズム（朝に開いた時刻から前日の就寝の目安を逆算）
原因は記録から言える範囲の推定で、断定しない。
"""
import io
import json
import sys
from datetime import date, timedelta

from parent_coach_weekly_report import (ACCENT, ACCENT_BG, ACCENT_HEX, APPS, BODY, CELL, GRAY, GRAY_HEX, GREEN, GREEN_HEX, H1, HEAD,
                                        LIGHT, PALE_HEX, SMALL, SUB, WEEKDAYS, WIDTH, box, esc, fig_image, md, mdw, pct, short, st, table)
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

GOLD_HEX = '#e0b45c'
BIG = st('big2', 12.5, textColor=ACCENT, leading=17)
H2 = st('h2k', 12.5, textColor=GREEN, spaceBefore=8, spaceAfter=3)
CAUSE = st('cause', 8.6, leading=12.4)
CELL = st('cell2', 9.2, leading=12.6)
HEAD = st('head2', 9.2, textColor=colors.white, leading=14)
BODY = st('body2', 10, leading=14.6)
POINT = st('point', 10, leading=14.6, leftIndent=10, firstLineIndent=-10)  # 2行目以降を「・」の後ろにそろえる
SLEEP_HOURS = 10  # 1日に10時間ねる想定。朝に開いた時刻からこの時間をさかのぼって、前日の就寝の目安を出す。


SCALE = 1.0
_BASE = {}


def set_scale(k):
    """文字・行間・図を同じ割合で小さくする（図のたて・よこの比は変えない）。"""
    global SCALE
    SCALE = k
    for style in (BODY, CELL, HEAD, POINT, SMALL, H2, CAUSE):
        size, leading = _BASE.setdefault(style.name, (style.fontSize, style.leading))
        style.fontSize, style.leading = size * k, leading * k


def img(fig, width_mm=165):
    """図を、たて・よこの比を変えずに入れる（決め打ちの高さに押しこむと、つぶれて見えるため）。"""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', pad_inches=0.04)
    plt.close(fig)
    buf.seek(0)
    from PIL import Image as PILImage
    w, h = PILImage.open(buf).size
    buf.seek(0)
    return Image(buf, width=width_mm * SCALE * mm, height=width_mm * SCALE * mm * h / w)

# 復習の量の見立て：1週間に一覧へ出た問題が MANY_LISTED 以上で直近の正答率が LOW_RATE 未満なら「まだ早い」、
# 2週間1問も出ず直近の正答率が HIGH_RATE 以上なら「もうできている」。
MANY_LISTED, LOW_RATE, HIGH_RATE = 4, 70, 90


def volume_advice(u):
    if u['listed'] >= MANY_LISTED and u['rate'] < LOW_RATE:
        return 'many', f"まだ早い → {u['down']}"
    if u['listed2w'] == 0 and u['rate'] >= HIGH_RATE:
        return 'few', f"もうできている → {u['up']}"
    return 'ok', 'このまま続ける'


# 原因の見立て（記録から言える範囲）。返り値：[(原因, 次の教え方)]
FAST_RATIO, SLOW_RATIO, GAP_DAYS, BATCH_COUNT = 0.5, 2.0, 4, 5


def causes(item, typical_sec):
    """いちばん当てはまる原因を1つ。返り値：(原因, 次にやること)"""
    sec, typ = item.get('seconds'), typical_sec.get(item['app'])
    if item.get('repeat'):
        return '教え方が合っていない可能性（教えたあとの誤答が2回目）', '別の教え方に変える（図をかく・具体物・子どもが先生役）'
    if sec and typ and sec <= typ * FAST_RATIO:
        return f'時期尚早の可能性大（{sec}秒・考える前に答えている）', '「時期尚早」にして前提から。出すなら「何を聞かれている？」を先に言ってもらう'
    if sec and typ and sec >= typ * SLOW_RATIO:
        return f'考え方が未定着（{sec}秒・途中で止まっている）', '解き方を1段ずつ説明してもらい、止まった段だけやり直す'
    if item.get('read_alone'):
        return '読みの壁（読み上げなしで自分で読む問題）', '一緒に音読してから、もう一度自分で読んでもらう'
    if (item.get('gap_days') or 0) >= GAP_DAYS:
        return f'復習までの間があいた（{item["gap_days"]}日）', '教えた次の日に復習を終える'
    if (item.get('taught_same_day') or 0) >= BATCH_COUNT:
        return f'まとめて教えすぎ（同じ日に{item["taught_same_day"]}問）', '1日3問までにする'
    return '記録からは決めきれない', '「この問題を開く」で解くところを横で見る'


def chart_days(r):
    days = r['days']
    fig, ax = plt.subplots(figsize=(7.0, 1.65))
    xs = range(len(days))
    ax.bar([x - 0.2 for x in xs], [d['listed'] for d in days], 0.4, color=PALE_HEX, label='一覧に出た問題')
    ax.bar([x + 0.2 for x in xs], [d['taught'] for d in days], 0.4, color=[GREEN_HEX if d['wk'] == 'this' else '#7fb0a5' for d in days], label='教えた問題')
    for x, d in zip(xs, days):
        if d['taught']:
            ax.text(x + 0.2, d['taught'] + 0.2, str(d['taught']), ha='center', fontsize=7.5, color=GREEN_HEX)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([f"{date.fromisoformat(d['d']).day}\n{WEEKDAYS[date.fromisoformat(d['d']).weekday()]}" for d in days], fontsize=7.5)
    first = next((i for i, d in enumerate(days) if d['wk'] == 'this'), 0)
    ax.axvline(first - 0.5, color=GRAY_HEX, lw=0.8, ls='--')
    top = max([d['listed'] for d in days] + [d['taught'] for d in days] + [3])
    ax.set_ylim(0, top * 1.25)
    ax.text(first - 0.6, top * 1.13, '前週', ha='right', fontsize=7.5, color=GRAY_HEX)
    ax.text(first - 0.4, top * 1.13, '今週', ha='left', fontsize=7.5, color=GRAY_HEX)
    ax.tick_params(axis='y', labelsize=7.5)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=7.5, frameon=False, loc='upper left', ncol=2)
    return img(fig)


def chart_retention(r):
    rows = r['retention']['by_app']
    fig, ax = plt.subplots(figsize=(7.0, 0.65 + 0.32 * len(rows)))
    for i, row in enumerate(reversed(rows)):
        left = 0
        for key, color in (('ok', GREEN_HEX), ('ng', ACCENT_HEX), ('undone', '#d7dedb')):
            v = row[key]
            if v:
                ax.barh(i, v, left=left, color=color, height=0.62)
                ax.text(left + v / 2, i, str(v), ha='center', va='center', fontsize=8, color='white' if key != 'undone' else '#333')
                left += v
        done = row['ok'] + row['ng']
        ax.text(left + 0.25, i, f"定着 {pct(row['ok'], done)}", va='center', fontsize=8, color=GREEN_HEX)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([APPS[x['app']] for x in reversed(rows)], fontsize=8.5)
    ax.set_xlim(0, max(x['ok'] + x['ng'] + x['undone'] for x in rows) * 1.28)
    ax.tick_params(axis='x', labelsize=7.5)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (GREEN_HEX, ACCENT_HEX, '#d7dedb')]
    ax.legend(handles, ['復習で正解（定着）', '復習でまちがい', '復習がまだ'], fontsize=7.5, frameon=False, ncol=3, loc='lower center', bbox_to_anchor=(0.45, 1.0))
    return img(fig)


def hm(value):
    h, m = value.split(':')
    return int(h) + int(m) / 60


def chart_review_days(r):
    """復習が出た日ごとに、夕方に始めた時刻と、復習をやったかどうか。"""
    days = [d for d in r['review_days'] if d.get('planned')]
    fig, ax = plt.subplots(figsize=(7.0, 2.05))
    gt = r.get('golden_evening') or ['15:00', '19:00']
    ax.axhspan(hm(gt[0]), hm(gt[1]), color='#fbf1cf', zorder=0)
    for i, d in enumerate(days):
        if d.get('start'):
            done = d['done']
            ax.scatter(i, hm(d['start']), s=110, color=GREEN_HEX if done else 'white', edgecolors=GREEN_HEX if done else ACCENT_HEX, linewidths=2, zorder=3)
            ax.text(i + 0.16, hm(d['start']), d['start'], ha='left', va='center', fontsize=7.4, color='#333')
        else:
            ax.text(i, hm(gt[0]) + 0.4, '開いて\nいない', ha='center', va='center', fontsize=7.2, color=ACCENT_HEX)
        ax.text(i, 12.55, f"{d['items']}件", ha='center', fontsize=7.2, color=GRAY_HEX)
    ax.set_xticks(range(len(days)))
    ax.set_xticklabels([f"{date.fromisoformat(d['d']).month}/{date.fromisoformat(d['d']).day}（{WEEKDAYS[date.fromisoformat(d['d']).weekday()]}）" for d in days], fontsize=7.5)
    ax.set_ylim(21, 12)
    ax.set_yticks([13, 15, 17, 19, 21])
    ax.set_yticklabels(['13時', '15時', '17時', '19時', '21時'], fontsize=7.5)
    ax.set_xlim(-0.6, len(days) - 0.4)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.scatter([], [], s=70, color=GREEN_HEX, label='復習をやった日')
    ax.scatter([], [], s=70, color='white', edgecolors=ACCENT_HEX, linewidths=2, label='やらなかった日')
    ax.legend(fontsize=7.5, frameon=False, loc='lower right', ncol=2, bbox_to_anchor=(1.0, 1.0))
    return img(fig)


def chart_time(r):
    rows = r['tendency']
    fig, ax = plt.subplots(figsize=(7.0, 0.5 + 0.26 * len(rows)))
    for i, row in enumerate(reversed(rows)):
        rate = row['ok'] / row['n'] if row['n'] else 0
        color = GREEN_HEX if rate >= 0.8 else GOLD_HEX if rate >= 0.5 else ACCENT_HEX
        ax.barh(i, row['seconds'], color=color, height=0.62)
        ax.text(row['seconds'] + 1.5, i, f"{row['seconds']}秒　正解 {row['ok']}/{row['n']}", va='center', fontsize=7.8, color='#333')
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{APPS[x['app']]}・{x['label']}" for x in reversed(rows)], fontsize=8)
    ax.set_xlim(0, max(x['seconds'] for x in rows) * 1.38)
    ax.tick_params(axis='x', labelsize=7.5)
    ax.set_xlabel('1問あたりの時間（中央値）', fontsize=7.5, color=GRAY_HEX)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (GREEN_HEX, GOLD_HEX, ACCENT_HEX)]
    ax.legend(handles, ['正解8割以上', '5〜8割', '5割未満'], fontsize=7.5, frameon=False, ncol=3, loc='lower right', bbox_to_anchor=(1.0, 1.0))
    return img(fig)


PREREQ_ITEMS = {'kotoba': 3, 'geometry': 2, 'soroban': 1}  # 3 に載せる単元の件数（教科ごと、正答率の低い順）


def clock(v):
    return '－' if v is None else f"{int(v) % 24}:{int(round((v - int(v)) * 60)) % 60:02d}"


def bedtime(morning):
    """朝に開いた時刻から SLEEP_HOURS さかのぼった、前日の就寝の目安（時刻の小数。24をこえない形）。"""
    return None if not morning else (hm(morning) - SLEEP_HOURS) % 24


def chart_rhythm(r):
    """1日の流れ：朝に開いた時刻・夕方の学習（始め〜終わり）・その夜の就寝の目安（次の朝から逆算）。"""
    days = r['review_days']
    fig, ax = plt.subplots(figsize=(7.0, 0.65 + 0.28 * len(days)))
    for i, d in enumerate(days):
        y = len(days) - 1 - i
        ax.axhline(y, color='#e6ebe8', lw=0.8, zorder=0)
        if d.get('morning_at'):
            ax.scatter(hm(d['morning_at']), y, s=70, color=GOLD_HEX, zorder=3)
            ax.text(hm(d['morning_at']) + 0.25, y + 0.02, d['morning_at'], va='center', fontsize=7.4, color='#333')
        else:
            ax.text(7.2, y, '朝は開いていない', va='center', ha='center', fontsize=7.2, color=ACCENT_HEX)
        if d.get('start') and d.get('end'):
            ax.barh(y, hm(d['end']) - hm(d['start']), left=hm(d['start']), height=0.42, color=ACCENT_HEX if d.get('planned') and not d['done'] else GREEN_HEX, zorder=2)
            ax.text(hm(d['start']) - 0.2, y + 0.02, f"{d['start']}〜{d['end']}", va='center', ha='right', fontsize=7.4, color='#333')
        else:
            ax.text(15.5, y, '夕方は開いていない', va='center', ha='center', fontsize=7.2, color=ACCENT_HEX)
        nxt = days[i + 1].get('morning_at') if i + 1 < len(days) else None
        if nxt:
            bed = bedtime(nxt)
            bed = bed if bed > 12 else bed + 24
            ax.scatter(bed, y, s=90, marker='v', color='#5a6f8a', zorder=3)
            ax.text(bed + 0.25, y + 0.02, clock(bed), va='center', fontsize=7.4, color='#5a6f8a')
    ax.set_yticks(range(len(days)))
    ax.set_yticklabels([mdw(d['d']) for d in reversed(days)], fontsize=8)
    ax.set_xlim(6, 24.6)
    ax.set_xticks(range(6, 25, 2))
    ax.set_xticklabels([f'{h}時' for h in range(6, 25, 2)], fontsize=7.5)
    ax.set_ylim(-0.6, len(days) - 0.3)
    for sp in ('top', 'right', 'left'):
        ax.spines[sp].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.scatter([], [], s=50, color=GOLD_HEX, label='朝に開いた時刻')
    handles = [plt.Line2D([], [], marker='o', ls='', color=GOLD_HEX, markersize=6), plt.Rectangle((0, 0), 1, 1, color=GREEN_HEX), plt.Rectangle((0, 0), 1, 1, color=ACCENT_HEX),
               plt.Line2D([], [], marker='v', ls='', color='#5a6f8a', markersize=7)]
    ax.legend(handles, ['朝に開いた', '夕方の学習', '夕方の学習（復習が残った日）', 'その夜の就寝の目安'], fontsize=7.4, frameon=False, ncol=4, loc='lower center', bbox_to_anchor=(0.5, 1.0))
    return img(fig)


def build(r, out):
    t, p, rt = r['this'], r['prev'], r['retention']
    done = rt['ok'] + rt['ng']
    low = sorted(r['low_items'], key=lambda x: (-(x.get('repeat') or 0), x.get('d') or ''))[:4]
    typical = {x['app']: x['seconds'] for x in r['typical_seconds']}
    rd = [d for d in r['review_days'] if d.get('planned')]
    did, skipped = [d for d in rd if d['done']], [d for d in rd if not d['done']]
    sample = r.get('sample')
    op = r['open']
    story = [Paragraph('親と学習・復習 ふり返りレポート' + ('（見本）' if sample else ''), H1),
             Paragraph(f"{mdw(r['period_start'])}〜{mdw(r['period_end'])}　｜　保護者の教え方を、実行・定着・原因・続け方で見ます", SUB)]
    if sample:
        story.append(box([Paragraph('数字・問題・日付は、体裁を確かめるための見本です（3の「単元」の行だけ実際の記録）。', st('smp', 9.4, textColor=ACCENT))], ACCENT_BG, ACCENT, 5))
    story.append(Spacer(1, 4))
    answered = [x for x in rt['by_app'] if x['ok'] + x['ng']]
    worst = min(answered, key=lambda x: x['ok'] / (x['ok'] + x['ng'])) if answered else None
    def num(v, unit=''):
        return '－' if v is None else f"{v}{unit}"
    story.append(box([Paragraph('今週のポイント', st('pt', 11, textColor=GREEN)),
                      Paragraph(f"・実行：{t['listed']}問中{t['taught']}問を教えた（履行率{pct(t['taught'], t['listed'])}）。残り{op['n']}問、最長{op['days_max']}日。", POINT),
                      Paragraph((f"・定着：復習で解いた{done}問中{rt['ok']}問が正解（定着度{pct(rt['ok'], done)}）。いちばん低いのは{APPS[worst['app']]}（{pct(worst['ok'], worst['ok'] + worst['ng'])}）。"
                                 if worst else '・定着：今週は、復習で解いた問題がまだありません。'), POINT),
                      Paragraph((f"・続け方：復習が出た{len(rd)}日のうち、やったのは{len(did)}日。" if rd else '・続け方：') + esc(r['day_finding']), POINT)], LIGHT, GREEN))

    # 1
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('1　親と学習の実行', H2))
    rows = [('教えた（「一緒にやった」）÷ 一覧に出た問題', f"{t['taught']} / {t['listed']}問（{pct(t['taught'], t['listed'])}）", f"{p['taught']} / {p['listed']}問（{pct(p['taught'], p['listed'])}）"),
            ('教えた日数 ／「親と学習」15分を達成した日', f"{t['days']}日 ／ {t['day_done']}日", f"{p['days']}日 ／ {p['day_done']}日"),
            ('一覧に出てから教えるまで（平均／最長）', f"{num(t['wait_avg'], '日')} ／ {num(t['wait_max'], '日')}", f"{num(p['wait_avg'], '日')} ／ {num(p['wait_max'], '日')}"),
            ('いま残っている問題（最長／8日以上）', f"{op['n']}問（{num(op['days_max'], '日')}／{op['d8']}問）", '—')]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [86 * mm, 42 * mm, 42 * mm]))
    story.append(Spacer(1, 3))
    story.append(chart_days(r))

    # 2
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('2　復習の定着度（教えた問題を、次の日以降に自分で解いた結果）', H2))
    gain = round(rt['ok'] / done * 100 - rt['ctrl_ok'] / rt['ctrl_n'] * 100) if done and rt['ctrl_n'] else None
    rows = [('定着度（復習の1回目で正解）', f"{pct(rt['ok'], done)}（{rt['ok']} / {done}問）", pct(rt['prev_ok'], rt['prev_done'])),
            ('教えていない問題が次に出たときの正解', f"{pct(rt['ctrl_ok'], rt['ctrl_n'])}（{rt['ctrl_ok']} / {rt['ctrl_n']}問）", '—'),
            ('教えた効果の目安（上の2つの差）', '－' if gain is None else f"{gain:+d}ポイント", '—'),
            ('復習までの日数別：次の日／2〜3日後／4日以上', f"{pct(*rt['gap1'])} ／ {pct(*rt['gap23'])} ／ {pct(*rt['gap4'])}", '—')]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [86 * mm, 52 * mm, 32 * mm]))
    story.append(Spacer(1, 3))
    if any(x['ok'] + x['ng'] + x['undone'] for x in rt['by_app']):
        story.append(chart_retention(r))
    if not done:
        story.append(Paragraph('今週は、復習で解いた問題がまだありません（復習は、教えた次の日から「きょうやること」の先頭に出ます）。', BODY))

    # 3（問題と単元を1つの表に）
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('3　定着しなかった問題・単元と、原因', H2))
    data = [[Paragraph(x, HEAD) for x in ('どこで', '状況', '原因（見立て）', '次にやること')]]
    spans, group = [], st('grp', 8.8, textColor=GREEN, leading=12)

    def heading(text):
        data.append([Paragraph(text, group), '', '', ''])
        spans.extend([('SPAN', (0, len(data) - 1), (-1, len(data) - 1)), ('BACKGROUND', (0, len(data) - 1), (-1, len(data) - 1), LIGHT)])

    if low:
        heading('復習でまちがえた問題')
    for it in low:
        cause, action = causes(it, typical)
        data.append([Paragraph(f"{APPS[it['app']]}・{esc(short(it['unit'], 18))}" + (f"<br/><b>{esc(short(it['label'], 20))}</b>" if it.get('label') else ''), CELL),
                     Paragraph((f"{it['gap_days']}日後・" if it.get('gap_days') is not None else '') + f"{it['seconds']}秒" + (f"<br/><font size=7.6 color='{GRAY_HEX}'>{esc(it['wrong'])}</font>" if it.get('wrong') else ''), CELL),
                     Paragraph(f"<font color='{ACCENT_HEX}'>{esc(cause)}</font>", CELL), Paragraph(esc(action), CELL)])
    pre = r.get('prereq') or []
    if pre:
        import prereq_trace as pt
        shown, per_app = [], {}
        for item in pre:  # 教科ごとに、低い順で PREREQ_ITEMS 件まで
            if per_app.get(item['app'], 0) < PREREQ_ITEMS.get(item['app'], 1):
                per_app[item['app']] = per_app.get(item['app'], 0) + 1
                shown.append(item)
        shown.sort(key=lambda x: (list(APPS).index(x['app']), x['row']['last5']))
        heading(f'直近5回の正答率が{pt.WEAK_RATE}%未満の単元（前提をさかのぼった結果）' + ('　※実際の記録' if sample else ''))
        marks = {'ok': '○', 'unstable': '△', 'weak': '×', 'few': '？', 'none': '？'}
        for item in shown:
            def brief(text):  # 「足し算5｜2桁・くり上がりあり」→「足し算5」、「四字熟語・意味（初級）」→「四字熟語・意味」
                return short(text.split('｜')[0].split('（')[0], 10)
            chain = '<br/>'.join(f"<font size=8 color='{GRAY_HEX}'>{'　' * (c['depth'] - 1)}← {esc(brief(c['label']))} {marks[c['state']]}{'' if c['state'] in ('few', 'none') else str(c['short']).split('%')[0] + '%'}</font>" for c in item['chain'][:2])
            data.append([Paragraph(f"<b>{APPS[item['app']]}・{esc(item['label'])}</b>", CELL),
                         Paragraph(f"直近5回 {item['row']['last5']}%" + ('<br/>' + chain if chain else ''), CELL),
                         Paragraph(f"<font color='{ACCENT_HEX}'>{esc(item['cause_short'])}</font>", CELL), Paragraph(esc(item['action_short']), CELL)])
    if len(data) > 1:
        story.append(table(data, [41 * mm, 41 * mm, 46 * mm, 42 * mm], [('VALIGN', (0, 1), (-1, -1), 'TOP'), *spans]))
        story.append(Paragraph('← はその単元で使う前提（○身についている・△不安定・×つまずき・？記録が少ない）。原因は見立てです。', SMALL))
    else:
        story.append(Paragraph('今週は、当てはまる問題・単元がありませんでした。', BODY))
    if r.get('cause_summary'):
        story.append(Paragraph(esc(r['cause_summary']), BODY))

    # 4
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('4　復習をやった日・やらなかった日のちがい', H2))
    def avg(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else None
    def one(v, unit='件'):
        return '－' if v is None else f"{v:.1f}{unit}"
    cmp_rows = [('日数', f"{len(did)}日", f"{len(skipped)}日"),
                ('夕方に始めた時刻（平均）', clock(avg([hm(d['start']) for d in did if d.get('start')])), clock(avg([hm(d['start']) for d in skipped if d.get('start')]))),
                ('その日の「きょうやること」の件数（平均）', one(avg([d['items'] for d in did])), one(avg([d['items'] for d in skipped]))),
                ('朝にアプリを開いた日', f"{sum(1 for d in did if d['morning'])}日 / {len(did)}日", f"{sum(1 for d in skipped if d['morning'])}日 / {len(skipped)}日")]
    if rd:
        data = [[Paragraph(x, HEAD) for x in ('', '復習をやった日', 'やらなかった日')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in cmp_rows]
        story.append(table(data, [90 * mm, 40 * mm, 40 * mm]))
        story.append(Spacer(1, 3))
        story.append(chart_review_days(r))
        story.append(Paragraph('図：夕方に始めた時刻。上の数字はその日の「きょうやること」の件数、黄色の帯はゴールデンタイム。', SMALL))
        story.append(Spacer(1, 2))
        story.append(box([Paragraph('おうちでできること', st('do2', 10.5, textColor=ACCENT)), *[Paragraph(f"{i}. {esc(x)}", BODY) for i, x in enumerate(r['day_actions'], 1)],
                          Paragraph('理由：' + esc(r['day_finding_long']), SMALL)], ACCENT_BG, ACCENT, 6))

    else:
        story.append(Paragraph('今週は、復習が出た日がまだありません。' + esc(r['day_finding']), BODY))

    # 5
    story.append(CondPageBreak(80 * mm))  # 見出しと図を同じページに
    story.append(Paragraph('5　復習の傾向（どんな問題に、どれくらい時間をかけているか）', H2))
    if r['tendency']:
        story.append(chart_time(r))
    story.append(Paragraph(esc(r['tendency_finding']), BODY))
    # 6
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('6　復習の量と、単元のおすすめの見直し', H2))
    vol = r['volume']
    if 'suggestions' in vol:
        words = {'later': '時期尚早にする', 'focus': '重点にする', 'unfocus': '重点から外す', 'required': '必須にする', 'advance': '「次の級へ」を押す（次の級がなければ修了）'}
        story.append(Paragraph('みまもり「分析・管理」の「今週の提案」と同じ内容です。設定は、みまもりのボタンを押したときだけ変わります。', BODY))
        if vol['suggestions']:
            data = [[Paragraph(x, HEAD) for x in ('単元', 'みまもりでやること', '理由')]]
            for u in vol['suggestions']:
                data.append([Paragraph(f"{APPS.get(u['app'], u['app'])}・{esc(u['label'])}", CELL), Paragraph(f"<font color='{ACCENT_HEX}'>{words.get(u['kind'], u['kind'])}</font>", CELL), Paragraph(esc(u['reason']), CELL)])
            story.append(table(data, [50 * mm, 40 * mm, 80 * mm]))
        else:
            story.append(Paragraph('今週は、見直しの提案はありません（このまま続けます）。', BODY))
        if vol.get('finding'):
            story.append(Paragraph(esc(vol['finding']), BODY))
    else:
        story.append(Paragraph('親と学習の一覧にたくさん出る単元は「まだ早い」、2週間まったく出ない単元は「もうできている」と見ます。', BODY))
        data = [[Paragraph(x, HEAD) for x in ('単元', '一覧に出た', '直近5回', 'みまもりでやること')]]
        for u in vol['units']:
            kind, text = volume_advice(u)
            color = {'many': ACCENT_HEX, 'few': '#9a6b00', 'ok': GREEN_HEX}[kind]
            data.append([Paragraph(f"{APPS[u['app']]}・{esc(u['label'])}", CELL), Paragraph(f"{u['listed']}問", CELL), Paragraph(f"{u['rate']}%", CELL),
                         Paragraph(f"<font color='{color}'>{esc(text)}</font>", CELL)])
        story.append(table(data, [46 * mm, 22 * mm, 18 * mm, 84 * mm]))
        story.append(Paragraph(esc(vol['finding']), BODY))
    # 7
    fl = r['flow']
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('7　「きょうやること」と復習のバランス', H2))
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '目安', '判定')]]
    for label, a, goal, ok, verdict in fl['balance']:
        data.append([Paragraph(esc(label), CELL), Paragraph(esc(a), CELL), Paragraph(esc(goal), CELL),
                     Paragraph(f"<font color='{GREEN_HEX if ok else ACCENT_HEX}'>{'○' if ok else '△'} {esc(verdict)}</font>", CELL)])
    story.append(table(data, [52 * mm, 28 * mm, 46 * mm, 44 * mm]))
    story.append(Paragraph('対策：' + esc(fl['balance_finding']), BODY))
    story.append(Paragraph(esc(fl.get('target_note') or '目安の時間は、みまもり「保護者の設定」の「1日の目安」（年齢 × 1歳あたりの分。いまは6歳 × 8.5分 ＝ 51分）です。'), SMALL))
    # 8
    lf = r['life']
    story.append(CondPageBreak(95 * mm))  # 見出しと図を同じページに
    story.append(Paragraph('8　ひとりで進める1日の流れと、生活のリズム', H2))
    story.append(chart_rhythm(r))
    story.append(Paragraph(f'図：▼は、次の朝に開いた時刻から{SLEEP_HOURS:g}時間さかのぼった就寝の目安です（寝た時刻の記録ではありません）。', SMALL))
    def mean_clock(xs, shift=0.0):
        return clock((sum(hm(x) for x in xs) / len(xs) - shift) % 24) if xs else '－'
    def rhythm(days):
        week, rest = [], []
        for d in days:
            if d.get('morning_at'):
                (rest if date.fromisoformat(d['d']).weekday() >= 5 else week).append(d['morning_at'])
        return {'morning': f"{sum(1 for d in days if d.get('morning_at'))}日 / {len(days)}日", 'morning_at': f"{mean_clock(week)} ／ {mean_clock(rest)}",
                'bed': f"{mean_clock(week, SLEEP_HOURS)} ／ {mean_clock(rest, SLEEP_HOURS)}",
                'evening': f"{sum(1 for d in days if d.get('start') and hm(d['start']) <= 17)}日 / {len(days)}日",
                'all_done': f"{sum(1 for d in days if d.get('all_done'))}日 / {len(days)}日"}
    now, before = rhythm(r['review_days']), lf.get('prev') or rhythm(r.get('prev_days') or [])
    rows = [('朝にひとりで開いた日', now['morning'], before['morning']),
            ('朝に開いた時刻（平日／休みの日の平均）', now['morning_at'], before['morning_at']),
            ('前日の就寝の目安（平日／休みの日）', now['bed'], before['bed']),
            ('夕方17時までに始めた日', now['evening'], before['evening']),
            ('「きょうやること」を全部終えた日', lf.get('all_done') or now['all_done'], before['all_done'])]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [86 * mm, 46 * mm, 38 * mm]))
    story.append(Paragraph(esc(lf['finding']) + '生活の様子は、アプリを開いた時刻からの推測です。', BODY))
    story.append(Spacer(1, 2))
    story.append(box([Paragraph('今週ためすこと（子どもがひとりで進める前提。' + esc(lf.get('parent') or '保護者は「親と学習」15分と週1回の見直しだけ') + '）', st('try9', 10, textColor=ACCENT))]
                     + [Paragraph(f"{i}．{esc(x)}", BODY) for i, x in enumerate(lf['actions'], 1)], ACCENT_BG, ACCENT))
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=10 * mm, bottomMargin=9 * mm,
                            title='親と学習・復習 ふり返りレポート', author='ちょこまな みまもり')
    doc.build(story)
    return doc.page


def build_fit(r, out):
    """ふつうの大きさで作り、少し小さくすれば1ページ減るなら、その大きさで作り直す（最後のページに少しだけ残さない）。"""
    set_scale(1.0)
    pages = build(r, out)
    for k in (0.96, 0.92, 0.88):
        set_scale(k)
        if build(r, out) < pages:
            return
    set_scale(1.0)
    build(r, out)


def sample_report():
    """体裁を確かめるための見本（実際の記録ではない）。"""
    end = date(2026, 12, 25)
    listed = [2, 1, 3, 0, 2, 1, 2, 3, 2, 1, 3, 2, 1, 2]
    taught = [1, 0, 6, 0, 1, 0, 1, 2, 2, 0, 3, 1, 3, 0]
    days = [{'d': (end - timedelta(days=13 - i)).isoformat(), 'wk': 'this' if i >= 7 else 'prev', 'listed': listed[i], 'taught': taught[i]} for i in range(14)]
    rdays = []
    # 夕方の始め・終わり、復習をやったか、その日の件数、復習の前に終えた件数、親と学習15分、朝に開いた時刻
    spec = [('16:05', '16:40', True, 9, 3, True, '8:20'), ('15:40', '16:15', True, 8, 2, True, '8:30'), ('18:35', '19:25', False, 13, 9, False, None), ('16:20', '17:00', True, 10, 4, True, '7:05'),
            ('15:55', '16:30', True, 9, 3, False, '7:10'), (None, None, False, 12, 0, False, None), ('16:45', '17:25', True, 10, 5, True, '7:20')]
    for i, (start, finish, done, items, before, pdone, morning) in enumerate(spec):
        rdays.append({'d': (end - timedelta(days=6 - i)).isoformat(), 'planned': True, 'start': start, 'end': finish, 'done': done, 'items': items, 'before': before,
                      'parent_done': pdone, 'morning': bool(morning), 'morning_at': morning})
    return {
        'sample': True, 'period_start': (end - timedelta(days=6)).isoformat(), 'period_end': end.isoformat(), 'days': days,
        'this': {'listed': 14, 'taught': 11, 'days': 5, 'wait_avg': 1.8, 'wait_max': 5, 'day_done': 5, 'day_planned': 7, 'later': 1, 'dismissed': 1},
        'prev': {'listed': 9, 'taught': 9, 'days': 4, 'wait_avg': 2.4, 'wait_max': 6, 'day_done': 3, 'day_planned': 7, 'later': 0, 'dismissed': 2},
        'open': {'n': 6, 'days_max': 9, 'd0_3': 3, 'd4_7': 2, 'd8': 1, 'oldest_label': '算数・高さは底辺に垂直な長さ'},
        'retention': {'planned': 16, 'ok': 9, 'ng': 4, 'prev_ok': 5, 'prev_done': 9, 'ctrl_ok': 6, 'ctrl_n': 11,
                      'by_app': [{'app': 'kotoba', 'ok': 5, 'ng': 1, 'undone': 1}, {'app': 'geometry', 'ok': 2, 'ng': 2, 'undone': 2}, {'app': 'soroban', 'ok': 2, 'ng': 1, 'undone': 0}],
                      'gap1': [7, 8], 'gap23': [2, 3], 'gap4': [0, 2]},
        'typical_seconds': [{'app': 'kotoba', 'seconds': 18}, {'app': 'geometry', 'seconds': 34}, {'app': 'soroban', 'seconds': 27}],
        'low_items': [
            {'app': 'geometry', 'label': '三角形の底辺は8cm、高さは4cm。面積は？', 'unit': '準中級・三角形の面積（÷2）', 'taught': '2026-12-21', 'd': '2026-12-22', 'gap_days': 1, 'seconds': 9, 'wrong': '答え 32（正しくは 16）', 'taught_same_day': 3},
            {'app': 'geometry', 'label': '底辺が3cmから6cmに。面積は何倍？', 'unit': '準中級・何倍かはわり算', 'taught': '2026-12-19', 'd': '2026-12-23', 'gap_days': 4, 'seconds': 88, 'wrong': '答え 3倍（正しくは 2倍）', 'taught_same_day': 6},
            {'app': 'kotoba', 'label': '「口が堅い」（場面）', 'unit': '慣用句・初級', 'taught': '2026-12-22', 'd': '2026-12-23', 'gap_days': 1, 'seconds': 21, 'wrong': '「むやみに話す」を選んだ', 'taught_same_day': 2, 'read_alone': True},
            {'app': 'soroban', 'label': '54 − 8 − 12', 'unit': '初級・引き算｜2桁−1桁−2桁', 'taught': '2026-12-23', 'd': '2026-12-24', 'gap_days': 1, 'seconds': 31, 'wrong': '答え 44（正しくは 34）', 'taught_same_day': 1, 'repeat': 1}],
        'cause_summary': '算数は、問題でも単元でも手前の「底辺と高さ」に行き着きます。今週教えるなら、ここが先です。',
        'review_days': rdays, 'golden_evening': ['15:00', '19:00'],
        'day_finding': 'やらなかった2日は、夕方に始めるのが18時半以降か、アプリを開いていない日でした。',
        'day_finding_long': 'やらなかった2日は、始めたのが18時35分（課題13件）の日と、夕方に開かなかった日。やった5日は16時前後に始め、課題は8〜10件でした。',
        'day_actions': ['夕方は17時までに始める', '課題が12件をこえる日は、みまもりで1日の目安の時間を下げる'],
        'tendency': [{'app': 'kotoba', 'label': '反対語', 'seconds': 14, 'ok': 3, 'n': 3}, {'app': 'kotoba', 'label': '慣用句（場面）', 'seconds': 24, 'ok': 1, 'n': 2},
                     {'app': 'kotoba', 'label': 'ことわざ', 'seconds': 19, 'ok': 1, 'n': 1}, {'app': 'geometry', 'label': '三角形の面積', 'seconds': 11, 'ok': 0, 'n': 2},
                     {'app': 'geometry', 'label': '何倍かを考える', 'seconds': 88, 'ok': 0, 'n': 1}, {'app': 'geometry', 'label': '回した図の印', 'seconds': 41, 'ok': 2, 'n': 2},
                     {'app': 'soroban', 'label': '2桁を4つ足す', 'seconds': 36, 'ok': 2, 'n': 2}, {'app': 'soroban', 'label': '2桁−1桁−2桁', 'seconds': 31, 'ok': 0, 'n': 1}],
        'volume': {'cap_days': {'kotoba': 4, 'geometry': 1, 'soroban': 0}, 'units': [
            {'app': 'geometry', 'label': '図形チャレンジ 準中級', 'listed': 7, 'listed2w': 12, 'rate': 58, 'down': '「重点」を外し、面積の3単元だけを親と学習で先に教える', 'up': ''},
            {'app': 'kotoba', 'label': '慣用句 初級', 'listed': 5, 'listed2w': 8, 'rate': 64, 'down': '場面の問題は「時期尚早」にして、意味の問題を先に固める', 'up': ''},
            {'app': 'kotoba', 'label': 'ことわざ 初級', 'listed': 2, 'listed2w': 4, 'rate': 78, 'down': '', 'up': ''},
            {'app': 'kotoba', 'label': '反対語 中級', 'listed': 0, 'listed2w': 0, 'rate': 94, 'down': '', 'up': '「次の級へ」を押して上級を試す'},
            {'app': 'soroban', 'label': '初級・足し算6', 'listed': 0, 'listed2w': 0, 'rate': 96, 'down': '', 'up': '「修了」にして、足し算7（3桁）を重点にする'}],
            'finding': '国語は復習が4日つづけて上限の6問。慣用句の場面を止めると、1日3〜4問におさまる見込みです。'},
        'flow': {
            'balance': [('1日の件数（平均）', '10.1件', '9〜10件（終えられた日の量）', False, 'やや多い'),
                        ('かかった時間（平均）', '58分', '51分以内（みまもりの設定）', False, '7分こえている'),
                        ('復習が占める割合（時間）', '16%（9分）', '全体の2割まで', True, '目安の内'),
                        ('全部終えた日', '4日 / 7日', '週5日以上', False, '1日足りない')],
            'balance_finding': '復習はそのままにして、新しい単元を1〜2件へらす（多いのは復習ではなく1日の総量）。'},
        'life': {
            'all_done': '4日 / 7日',
            'prev': {'morning': '6日 / 7日', 'morning_at': '7:05 ／ 8:10', 'bed': '21:05 ／ 22:10', 'evening': '4日 / 7日', 'all_done': '5日 / 7日', 'latest': '18:05'},
            'finding': '朝は5日、ほぼ同じ時刻にひとりで開けています。くずれたのは月曜と木曜で、夕方が遅いか開いておらず、朝も開いていません。'
                       '月曜は学習が19時25分に終わり、就寝の目安（21時05分）まで1時間40分でした。',
            'actions': ['夕方に始める合図を、毎日同じ行動の後（おやつの後など）に決める。声かけはその時の1回だけ',
                        '件数は、ひとりで終えられた日の量（9〜10件）に合わせる',
                        '平日の就寝の目安は21時ごろ。学習が19時をすぎた日は残りを翌日に回し、寝る時刻を優先する'],
            'parent': '保護者は「親と学習」15分と金曜の見直しだけ'},
        'tendency_finding': '時間が短いのに正解が少ないのは「三角形の面積」（11秒・0/2問）で、考える前に答えています。時期尚早の可能性が高い単元です。'
                            '時間をかけて正解しているのは「回した図の印」（41秒・2/2問）で、自分の頭で考えて解けています（がんばりを伝える候補）。'
                            '「何倍かを考える」は88秒かけて誤答で、考え方がまだ入っていません。教えるならここが先です。'}


def real_report(raw):
    """cm_mimamori_weekly_report_v1 の結果（材料）から、build に渡す形を作る。見立ての文もここで作る。"""
    import statistics
    import prereq_trace
    c = raw['coach']

    def week(wk):
        ds = [x for x in c['days'] if x['wk'] == wk]
        waits = [e['waited'] for e in c.get('events') or [] if e.get('wk') == wk and e.get('waited') is not None]
        return {'listed': sum(x['listed'] for x in ds), 'taught': sum(x['taught'] for x in ds), 'days': sum(1 for x in ds if x['taught']),
                'day_done': sum(1 for x in ds if x.get('day_done')), 'wait_avg': round(sum(waits) / len(waits), 1) if waits else None, 'wait_max': max(waits) if waits else None}

    answers = [a for a in raw['review_answers'] if a['wk'] == 'this']
    before = [a for a in raw['review_answers'] if a['wk'] == 'prev']
    plans = [x for x in raw['review_plans'] if x['wk'] == 'this']
    by_app = []
    for app in APPS:
        planned = sum(x['n'] for x in plans if x['app'] == app)
        ok = sum(1 for a in answers if a['app'] == app and a['ok'])
        ng = sum(1 for a in answers if a['app'] == app and not a['ok'])
        if planned or ok or ng:
            by_app.append({'app': app, 'ok': ok, 'ng': ng, 'undone': max(0, planned - ok - ng)})

    def gap(a):
        return (date.fromisoformat(a['d']) - date.fromisoformat(a['taught'])).days if a.get('taught') else None

    def bucket(lo, hi):
        xs = [a for a in answers if gap(a) is not None and lo <= gap(a) <= hi]
        return [sum(1 for a in xs if a['ok']), len(xs)]

    typical = {x['app']: x['seconds'] for x in raw['typical_seconds']}
    low = [{'app': a['app'], 'label': a.get('label') or '', 'unit': a.get('unit') or '', 'taught': a.get('taught'), 'd': a['d'], 'gap_days': gap(a),
            'seconds': int(a['seconds'] or 0), 'wrong': '', 'taught_same_day': 0} for a in answers if not a['ok']]
    groups = {}
    for a in answers:
        groups.setdefault((a['app'], a.get('unit') or ''), []).append(a)
    tendency = [{'app': app, 'label': short(unit.split('｜')[0], 16), 'seconds': int(statistics.median(x['seconds'] or 0 for x in xs)), 'ok': sum(1 for x in xs if x['ok']), 'n': len(xs)}
                for (app, unit), xs in groups.items()][:10]
    fast = [t for t in tendency if typical.get(t['app']) and t['seconds'] <= typical[t['app']] * FAST_RATIO and t['ok'] * 2 < t['n']]
    slow_ok = [t for t in tendency if typical.get(t['app']) and t['seconds'] >= typical[t['app']] * 1.5 and t['ok'] == t['n']]
    slow_ng = [t for t in tendency if typical.get(t['app']) and t['seconds'] >= typical[t['app']] * SLOW_RATIO and t['ok'] == 0]
    names = lambda ts: '、'.join(f"「{t['label']}」（{t['seconds']}秒・{t['ok']}/{t['n']}問）" for t in ts[:2])
    finding = ''.join([f"時間が短いのに正解が少ないのは{names(fast)}で、時期尚早の可能性が高い単元です。" if fast else '',
                       f"時間をかけて正解しているのは{names(slow_ok)}で、自分の頭で考えて解けています。" if slow_ok else '',
                       f"{names(slow_ng)}は時間をかけて誤答で、考え方がまだ入っていません。教えるならここが先です。" if slow_ng else ''])
    if not tendency:
        finding = '今週は、復習で解いた問題がまだありません。'
    elif not finding:
        finding = '時間と正解の関係で、目立つ単元はありませんでした。'

    def day(x):
        return {'d': x['d'], 'planned': bool(x.get('planned')), 'start': x.get('start'), 'end': x.get('end'), 'done': bool(x.get('done')), 'items': x.get('items') or 0, 'before': 0,
                'parent_done': bool(x.get('parent_done')), 'morning': bool(x.get('morning_at')), 'morning_at': x.get('morning_at'), 'all_done': bool(x.get('all_done')),
                'spent_min': x.get('spent_min')}

    days = [day(x) for x in raw['days'] if x['wk'] == 'this']
    prev_days = [day(x) for x in raw['days'] if x['wk'] == 'prev']
    rd = [d for d in days if d['planned']]
    did, skipped = [d for d in rd if d['done']], [d for d in rd if not d['done']]
    starts = [hm(d['start']) for d in skipped if d['start']]
    if not rd:
        day_finding, actions = '復習が出た日はまだありません。', []
    elif not skipped:
        day_finding, actions = '復習が出た日は、すべてやれています。', ['今のまま続ける']
    else:
        closed = sum(1 for d in skipped if not d['start'])
        day_finding = f"やらなかった{len(skipped)}日は、" + '、'.join(x for x in [f"夕方に始めたのが平均{clock(sum(starts) / len(starts))}" if starts else '', f"夕方に開いていない日が{closed}日" if closed else ''] if x) + 'でした。'
        actions = (['夕方は17時までに始める'] if starts and sum(starts) / len(starts) > 17 else []) + (['夕方に始める合図を、毎日同じ行動の後に決める'] if closed else []) or ['復習は先頭に出るので、最初にやる']
    did_starts = [hm(d['start']) for d in did if d['start']]
    day_long = day_finding + (f"やった{len(did)}日は、平均{clock(sum(did_starts) / len(did_starts))}に始めています。" if did_starts else '')

    counted = [d for d in days if d['items']]
    target = float(raw['settings']['age']) * float(raw['settings']['minutes_per_year']) if raw.get('settings') else None
    items_avg = sum(d['items'] for d in counted) / len(counted) if counted else None
    spent = [d['spent_min'] for d in days if d.get('spent_min')]
    spent_avg = sum(spent) / len(spent) if spent else None
    all_done = sum(1 for d in days if d['all_done'])
    balance = [('1日の件数（平均）', '－' if items_avg is None else f"{items_avg:.1f}件", '全部終えた日が週5日以上になる量', all_done >= 5, '終えられている' if all_done >= 5 else '終えられない日がある'),
               ('アプリで学習した時間（平均）', '－' if spent_avg is None else f"{spent_avg:.0f}分", '－' if target is None else f"{target:g}分（みまもりの設定）", True,
                '－' if not (spent_avg and target) else f"設定の{spent_avg / target:.1f}倍"),
               ('全部終えた日', f"{all_done}日 / {len(days)}日", '週5日以上', all_done >= 5, '目安の内' if all_done >= 5 else f"{5 - all_done}日足りない"),
               ('復習まで終えた日', f"{len(did)}日 / {len(rd)}日" if rd else '－', '復習が出た日は毎日', len(did) == len(rd), '復習が出た日なし' if not rd else 'できている' if len(did) == len(rd) else f"{len(rd) - len(did)}日届いていない")]
    balance_finding = ('全部終えられない日があるので、みまもりで1日の目安の時間を下げて件数をへらす。' if all_done < 5 else
                       '復習まで届いていない日があります。復習は先頭に出るので、最初にやる。' if len(did) < len(rd) else '今の量のまま続ける。')

    mornings = [d for d in days if d['morning_at']]
    week_m = [hm(d['morning_at']) for d in mornings if date.fromisoformat(d['d']).weekday() < 5]
    bed = clock((sum(week_m) / len(week_m) - SLEEP_HOURS) % 24) if week_m else None
    tight = None  # 学習の終わりから、次の朝から逆算した就寝の目安までが、いちばん短い日
    for today, tomorrow in zip(days, days[1:]):
        if today['end'] and tomorrow['morning_at']:
            left = (hm(tomorrow['morning_at']) - SLEEP_HOURS) % 24 - hm(today['end'])
            if tight is None or left < tight[0]:
                tight = (left, today, clock((hm(tomorrow['morning_at']) - SLEEP_HOURS) % 24))
    evening = [d['start'] for d in days if d['start']]
    life_finding = f"朝は{len(mornings)}日、ひとりで開けています。" + (f"夕方に始めた時刻は{min(evening, key=hm)}〜{max(evening, key=hm)}でした。" if evening else '')
    if tight:
        left = tight[0]
        life_finding += (f"{mdw(tight[1]['d'])}は学習が{tight[1]['end']}に終わり、就寝の目安（{tight[2]}）" +
                         (f"まで{int(left * 60) // 60}時間{int(left * 60) % 60:02d}分でした。" if left >= 0 else 'をすぎていました。'))
    volume = [v for v in raw.get('volume') or [] if v.get('listed')][:3]
    report = {
        'period_start': raw['period_start'], 'period_end': raw['period_end'],
        'days': [{'d': x['d'], 'wk': x['wk'], 'listed': x['listed'], 'taught': x['taught']} for x in c['days']],
        'this': week('this'), 'prev': week('prev'),
        'open': {'n': c['open'].get('n') or 0, 'days_max': c['open'].get('days_max'), 'd8': sum(1 for o in c['open'].get('oldest') or [] if (o.get('days') or 0) >= 8)},
        'retention': {'planned': sum(x['n'] for x in plans), 'ok': sum(1 for a in answers if a['ok']), 'ng': sum(1 for a in answers if not a['ok']),
                      'prev_ok': sum(1 for a in before if a['ok']), 'prev_done': len(before),
                      'ctrl_ok': sum(x['ok'] for x in c.get('control') or []), 'ctrl_n': sum(x['n'] for x in c.get('control') or []),
                      'by_app': by_app, 'gap1': bucket(0, 1), 'gap23': bucket(2, 3), 'gap4': bucket(4, 999)},
        'typical_seconds': raw['typical_seconds'], 'low_items': low, 'cause_summary': '',
        'review_days': days, 'prev_days': prev_days, 'golden_evening': ['15:00', '19:00'],
        'day_finding': day_finding, 'day_finding_long': day_long, 'day_actions': actions,
        'tendency': tendency, 'tendency_finding': finding,
        'volume': {'suggestions': [x for x in raw.get('suggestions') or [] if x.get('status') in ('open', 'applied')],
                   'finding': ('今週、親と学習に多く出たのは：' + '、'.join(f"{v['label']}（{v['listed']}問）" for v in volume) + '。') if volume else ''},
        'flow': {'balance': balance, 'balance_finding': balance_finding,
                 'target_note': '目安の時間は、みまもり「保護者の設定」の「1日の目安」（年齢 × 1歳あたりの分）です。学習した時間には、きょうやること以外の学習もふくみます。'},
        'life': {'finding': life_finding, 'actions': ['夕方に始める合図を、毎日同じ行動の後（おやつの後など）に決める。声かけはその時の1回だけ',
                                                      '件数は、ひとりで終えられた日の量に合わせる',
                                                      (f"平日の就寝の目安は{bed}ごろ。" if bed else '') + '学習が19時をすぎた日は残りを翌日に回し、寝る時刻を優先する']},
    }
    report['prereq'] = [x for x in prereq_trace.analyse(raw.get('unit_stats') or []) if x['app'] != 'kotoba']
    try:
        report['prereq'] += prereq_trace.analyse_kotoba(raw['kotoba'])
    except Exception:  # 国語の言葉ごとの判定が取れない週は、単元の正答率だけでさかのぼる
        report['prereq'] += [x for x in prereq_trace.analyse(raw.get('unit_stats') or []) if x['app'] == 'kotoba']
    return report


def line_text(r):
    """LINE・Slack用の短い本文（4行）。"""
    t, rt = r['this'], r['retention']
    done = rt['ok'] + rt['ng']
    return '\n'.join([f"みまもり ふり返りレポート（{mdw(r['period_start'])}〜{mdw(r['period_end'])}）",
                      f"親と学習：{t['listed']}問中{t['taught']}問を教えた（履行率{pct(t['taught'], t['listed'])}）。残り{r['open']['n']}問",
                      f"復習：{done}問中{rt['ok']}問が正解（定着度{pct(rt['ok'], done)}）" if done else '復習：今週は、解いた問題がまだありません',
                      f"今週の提案：{len(r['volume'].get('suggestions') or [])}件（みまもり「分析・管理」で設定できます）"])


if __name__ == '__main__':
    if len(sys.argv) in (3, 4, 5) and sys.argv[1] == '--sample':
        report = sample_report()
        if len(sys.argv) >= 4:  # 単元ごとの記録（prereq_trace.py の入力）があれば、3-2 を実際の記録で出す。
            import prereq_trace
            with open(sys.argv[3], encoding='utf-8') as fh:
                report['prereq'] = prereq_trace.analyse(json.load(fh))
            if len(sys.argv) == 5:  # 国語の言葉ごとの判定（cm_kotoba_weekly_report_v3）があれば、国語はそちらでさかのぼる。
                with open(sys.argv[4], encoding='utf-8') as fh:
                    report['prereq'] = [x for x in report['prereq'] if x['app'] != 'kotoba'] + prereq_trace.analyse_kotoba(json.load(fh))
        build_fit(report, sys.argv[2])
    elif len(sys.argv) == 3:
        with open(sys.argv[1], encoding='utf-8') as fh:
            report = real_report(json.load(fh))
        build_fit(report, sys.argv[2])
        with open(sys.argv[2] + '.line.txt', 'w', encoding='utf-8') as fh:
            fh.write(line_text(report))
    else:
        sys.exit(__doc__)
    print(sys.argv[2])
