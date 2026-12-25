"""「親と学習・復習」ふり返り 週次レポート v2（保護者の教え方のふり返り）。

使い方:
    python3 tools/parent_coach_weekly_report_v2.py --sample out.pdf      … 見本の数値で体裁を確かめる
    python3 tools/parent_coach_weekly_report_v2.py report.json out.pdf   … 集計結果（JSON）から作る

載せる内容:
  1 親と学習の実行（件数・履行率・教えるまでの日数・残っている問題）
  2 復習の定着度（教えた問題を、次の日以降に子どもが自分で解いた結果）
  3 定着しなかった問題・単元と、原因・次にやること（単元は前提をさかのぼる。prereq_trace.py）
  4 復習をやった日・やらなかった日のちがい（始めた時刻・その日の課題の数など）
  5 復習の傾向（どんな問題に何秒かけているか）
  6 復習の量と、単元のおすすめの見直し（多すぎる単元・少なすぎる単元）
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
SLEEP_HOURS = 9.25  # 1日に9時間強ねる想定。朝に開いた時刻からこの時間をさかのぼって、前日の就寝の目安を出す。


def img(fig, width_mm=165):
    """図を、たて・よこの比を変えずに入れる（決め打ちの高さに押しこむと、つぶれて見えるため）。"""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', pad_inches=0.04)
    plt.close(fig)
    buf.seek(0)
    from PIL import Image as PILImage
    w, h = PILImage.open(buf).size
    buf.seek(0)
    return Image(buf, width=width_mm * mm, height=width_mm * mm * h / w)

# 復習の量の見立て：1週間に一覧へ出た問題が MANY_LISTED 以上で直近の正答率が LOW_RATE 未満なら「多すぎ」、
# 2週間1問も出ず直近の正答率が HIGH_RATE 以上なら「少なすぎ」。
MANY_LISTED, LOW_RATE, HIGH_RATE = 4, 70, 90


def volume_advice(u):
    if u['listed'] >= MANY_LISTED and u['rate'] < LOW_RATE:
        return 'many', f"多すぎ：この級はまだ早い可能性。{u['down']}"
    if u['listed2w'] == 0 and u['rate'] >= HIGH_RATE:
        return 'few', f"少なすぎ：もうできている可能性。{u['up']}"
    return 'ok', 'ちょうどよい：このまま続ける'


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
            ax.barh(y, hm(d['end']) - hm(d['start']), left=hm(d['start']), height=0.42, color=GREEN_HEX if d['done'] else ACCENT_HEX, zorder=2)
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
    ax.legend(handles, ['朝に開いた', '夕方の学習（復習まで）', '夕方の学習（復習は未）', 'その夜の就寝の目安'], fontsize=7.4, frameon=False, ncol=4, loc='lower center', bbox_to_anchor=(0.5, 1.0))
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
    worst = min(rt['by_app'], key=lambda x: (x['ok'] / max(1, x['ok'] + x['ng'])))
    story.append(box([Paragraph('今週のポイント', st('pt', 11, textColor=GREEN)),
                      Paragraph(f"・実行：{t['listed']}問中{t['taught']}問を教えた（履行率{pct(t['taught'], t['listed'])}）。残り{op['n']}問、最長{op['days_max']}日。", POINT),
                      Paragraph(f"・定着：復習で解いた{done}問中{rt['ok']}問が正解（定着度{pct(rt['ok'], done)}）。いちばん低いのは{APPS[worst['app']]}（{pct(worst['ok'], worst['ok'] + worst['ng'])}）。", POINT),
                      Paragraph(f"・続け方：復習が出た{len(rd)}日のうち、やったのは{len(did)}日。" + esc(r['day_finding']), POINT)], LIGHT, GREEN))

    # 1
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('1　親と学習の実行', H2))
    rows = [('教えた（「一緒にやった」）÷ 一覧に出た問題', f"{t['taught']} / {t['listed']}問（{pct(t['taught'], t['listed'])}）", f"{p['taught']} / {p['listed']}問（{pct(p['taught'], p['listed'])}）"),
            ('教えた日数 ／「親と学習」15分を達成した日', f"{t['days']}日 ／ {t['day_done']}日", f"{p['days']}日 ／ {p['day_done']}日"),
            ('一覧に出てから教えるまで（平均／最長）', f"{t['wait_avg']}日 ／ {t['wait_max']}日", f"{p['wait_avg']}日 ／ {p['wait_max']}日"),
            ('いま残っている問題（最長／8日以上）', f"{op['n']}問（{op['days_max']}日／{op['d8']}問）", '—')]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [86 * mm, 42 * mm, 42 * mm]))
    story.append(Spacer(1, 3))
    story.append(chart_days(r))

    # 2
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('2　復習の定着度（教えた問題を、次の日以降に自分で解いた結果）', H2))
    gain = round(rt['ok'] / done * 100 - rt['ctrl_ok'] / rt['ctrl_n'] * 100)
    rows = [('定着度（復習の1回目で正解）', f"{pct(rt['ok'], done)}（{rt['ok']} / {done}問）", pct(rt['prev_ok'], rt['prev_done'])),
            ('教えていない問題が次に出たときの正解', f"{pct(rt['ctrl_ok'], rt['ctrl_n'])}（{rt['ctrl_ok']} / {rt['ctrl_n']}問）", '—'),
            ('教えた効果の目安（上の2つの差）', f"{gain:+d}ポイント", '—'),
            ('復習までの日数別：次の日／2〜3日後／4日以上', f"{pct(*rt['gap1'])} ／ {pct(*rt['gap23'])} ／ {pct(*rt['gap4'])}", '—')]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [86 * mm, 52 * mm, 32 * mm]))
    story.append(Spacer(1, 3))
    story.append(chart_retention(r))

    # 3（問題と単元を1つの表に）
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('3　定着しなかった問題・単元と、原因', H2))
    data = [[Paragraph(x, HEAD) for x in ('どこで', '状況', '原因（見立て）', '次にやること')]]
    spans, group = [], st('grp', 8.8, textColor=GREEN, leading=12)

    def heading(text):
        data.append([Paragraph(text, group), '', '', ''])
        spans.extend([('SPAN', (0, len(data) - 1), (-1, len(data) - 1)), ('BACKGROUND', (0, len(data) - 1), (-1, len(data) - 1), LIGHT)])

    heading('復習でまちがえた問題')
    for it in low:
        cause, action = causes(it, typical)
        data.append([Paragraph(f"{APPS[it['app']]}・{esc(short(it['unit'], 18))}<br/><b>{esc(short(it['label'], 20))}</b>", CELL),
                     Paragraph(f"{it['gap_days']}日後・{it['seconds']}秒<br/><font size=7.6 color='{GRAY_HEX}'>{esc(it['wrong'])}</font>", CELL),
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
    story.append(table(data, [41 * mm, 41 * mm, 46 * mm, 42 * mm], [('VALIGN', (0, 1), (-1, -1), 'TOP'), *spans]))
    story.append(Paragraph('← はその単元で使う前提（○身についている・△不安定・×つまずき・？記録が少ない）。原因は見立てです。', SMALL))
    story.append(Paragraph(esc(r['cause_summary']), BODY))

    # 4
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('4　復習をやった日・やらなかった日のちがい', H2))
    def avg(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else None
    cmp_rows = [('日数', f"{len(did)}日", f"{len(skipped)}日"),
                ('夕方に始めた時刻（平均）', clock(avg([hm(d['start']) for d in did if d.get('start')])), clock(avg([hm(d['start']) for d in skipped if d.get('start')]))),
                ('その日の「きょうやること」の件数（平均）', f"{avg([d['items'] for d in did]):.1f}件", f"{avg([d['items'] for d in skipped]):.1f}件" if skipped else '－'),
                ('朝にアプリを開いた日', f"{sum(1 for d in did if d['morning'])}日 / {len(did)}日", f"{sum(1 for d in skipped if d['morning'])}日 / {len(skipped)}日")]
    data = [[Paragraph(x, HEAD) for x in ('', '復習をやった日', 'やらなかった日')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in cmp_rows]
    story.append(table(data, [90 * mm, 40 * mm, 40 * mm]))
    story.append(Spacer(1, 3))
    story.append(chart_review_days(r))
    story.append(Paragraph('図：夕方に始めた時刻。上の数字はその日の「きょうやること」の件数、黄色の帯はゴールデンタイム。', SMALL))
    story.append(Spacer(1, 2))
    story.append(box([Paragraph('ちがいから言えること', st('say', 10, textColor=ACCENT)), Paragraph(esc(r['day_finding_long']), BODY),
                      Paragraph('おうちでできること', st('do2', 10, textColor=ACCENT)), *[Paragraph(f"{i}. {esc(x)}", BODY) for i, x in enumerate(r['day_actions'], 1)]], ACCENT_BG, ACCENT, 6))

    # 5
    story.append(CondPageBreak(80 * mm))  # 見出しと図を同じページに
    story.append(Paragraph('5　復習の傾向（どんな問題に、どれくらい時間をかけているか）', H2))
    story.append(chart_time(r))
    story.append(Paragraph(esc(r['tendency_finding']), BODY))
    # 6
    story.append(CondPageBreak(34 * mm))
    story.append(Paragraph('6　復習の量と、単元のおすすめの見直し', H2))
    vol = r['volume']
    story.append(Paragraph(esc(f"今週、復習が上限の6問に達した日は、国語{vol['cap_days']['kotoba']}日・算数{vol['cap_days']['geometry']}日・そろばん{vol['cap_days']['soroban']}日でした。"
                               ), BODY))
    data = [[Paragraph(x, HEAD) for x in ('単元', '一覧に出た', '直近5回', '見立てと、みまもりでの見直し')]]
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
    story.append(Paragraph(esc(fl['balance_finding']), BODY))
    # 8
    lf = r['life']
    story.append(CondPageBreak(95 * mm))  # 見出しと図を同じページに
    story.append(Paragraph('8　ひとりで進める1日の流れと、生活のリズム', H2))
    story.append(chart_rhythm(r))
    story.append(Paragraph(f'図：▼は、次の朝に開いた時刻から{int(SLEEP_HOURS)}時間{int(round((SLEEP_HOURS % 1) * 60))}分さかのぼった就寝の目安です（寝た時刻の記録ではありません）。', SMALL))
    days = r['review_days']
    week, rest = [], []
    for d in days:
        if d.get('morning_at'):
            (rest if date.fromisoformat(d['d']).weekday() >= 5 else week).append(d['morning_at'])
    def mean_clock(xs, shift=0.0):
        return clock((sum(hm(x) for x in xs) / len(xs) - shift) % 24) if xs else '－'
    rows = [('朝にひとりで開いた日', f"{sum(1 for d in days if d.get('morning_at'))}日 / {len(days)}日", lf['prev']['morning']),
            ('朝に開いた時刻（平日／休みの日の平均）', f"{mean_clock(week)} ／ {mean_clock(rest)}", lf['prev']['morning_at']),
            ('前日の就寝の目安（平日／休みの日）', f"{mean_clock(week, SLEEP_HOURS)} ／ {mean_clock(rest, SLEEP_HOURS)}", lf['prev']['bed']),
            ('夕方17時までに始めた日', f"{sum(1 for d in days if d.get('start') and hm(d['start']) <= 17)}日 / {len(days)}日", lf['prev']['evening']),
            ('「きょうやること」を全部終えた日', lf['all_done'], lf['prev']['all_done'])]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [86 * mm, 46 * mm, 38 * mm]))
    story.append(Paragraph(esc(lf['finding']) + '生活の様子は、アプリを開いた時刻からの推測です。', BODY))
    story.append(Spacer(1, 2))
    story.append(box([Paragraph('今週ためすこと（子どもがひとりで進める前提。' + esc(lf['parent']) + '）', st('try9', 10, textColor=ACCENT))]
                     + [Paragraph(f"{i}．{esc(x)}", BODY) for i, x in enumerate(lf['actions'], 1)], ACCENT_BG, ACCENT))
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=10 * mm, bottomMargin=9 * mm,
                            title='親と学習・復習 ふり返りレポート', author='ちょこまな みまもり')
    doc.build(story)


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
        'day_finding_long': '復習をやった5日は、夕方16時前後に始め、課題が8〜10件の日でした。やらなかった2日は、始めたのが18時35分（課題13件）の日と、夕方に開かなかった日です。'
                            '始めるのが遅い日・課題が多い日に、復習まで届いていません。朝に開いた日は、5日とも復習までやれています。',
        'day_actions': ['夕方は17時までに始める。遅くなる日は、復習だけ先にやる', '課題が12件をこえる日は、みまもりで目安の時間を下げて件数を減らす'],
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
            'finding': '国語は4日つづけて上限の6問に達していて、教える量が追いついていません。慣用句の場面の問題をいったん止めると、1日の復習は3〜4問におさまる見込みです。'
                       '反対語・中級とそろばん・足し算6は2週間1問も一覧に出ていないので、先へ進めてよい段階です。'},
        'flow': {
            'balance': [('1日の件数（平均）', '10.1件', 'ひとりで終えられた量（9〜10件）', False, 'やや多い'),
                        ('かかった時間（平均）', '38分', 'みまもりの目安（30分）以内', False, '8分こえている'),
                        ('復習が占める割合（時間）', '16%（6分）', '全体の2割まで', True, '目安の内'),
                        ('全部終えた日', '4日 / 7日', '週5日以上', False, '1日足りない')],
            'balance_finding': '多いのは復習ではなく1日の総量です。復習はそのままにして、新しい単元を1〜2件へらします。'},
        'life': {
            'all_done': '4日 / 7日',
            'prev': {'morning': '6日 / 7日', 'morning_at': '7:05 ／ 8:10', 'bed': '21:50 ／ 22:55', 'evening': '4日 / 7日', 'all_done': '5日 / 7日', 'latest': '18:05'},
            'finding': '朝は5日、ほぼ同じ時刻にひとりで開けています。くずれたのは月曜と木曜で、夕方が遅いか開いておらず、朝も開いていません。'
                       '月曜は学習が19時25分に終わり、就寝の目安（21時50分）まで2時間半ほどでした。',
            'actions': ['夕方に始める合図を、毎日同じ行動の後（おやつの後など）に決める。声かけはその時の1回だけ',
                        '件数は、ひとりで終えられた日の量（9〜10件）に合わせる',
                        '平日の就寝の目安は22時ごろ。学習が19時をすぎた日は残りを翌日に回し、寝る時刻を優先する'],
            'parent': '保護者は「親と学習」15分と金曜の見直しだけ'},
        'tendency_finding': '時間が短いのに正解が少ないのは「三角形の面積」（11秒・0/2問）で、考える前に答えています。時期尚早の可能性が高い単元です。'
                            '時間をかけて正解しているのは「回した図の印」（41秒・2/2問）で、自分の頭で考えて解けています（がんばりを伝える候補）。'
                            '「何倍かを考える」は88秒かけて誤答で、考え方がまだ入っていません。教えるならここが先です。'}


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
        build(report, sys.argv[2])
    elif len(sys.argv) == 3:
        with open(sys.argv[1], encoding='utf-8') as fh:
            build(json.load(fh), sys.argv[2])
    else:
        sys.exit(__doc__)
    print(sys.argv[2])
