"""「親と学習・復習」ふり返り 週次レポート v2（保護者の教え方のふり返り）。

使い方:
    python3 tools/parent_coach_weekly_report_v2.py --sample out.pdf      … 見本の数値で体裁を確かめる
    python3 tools/parent_coach_weekly_report_v2.py report.json out.pdf   … 集計結果（JSON）から作る

載せる内容:
  1 親と学習の実行（件数・履行率・教えるまでの日数・放置日数・15分の達成）
  2 復習の定着度（教えた問題を、次の日以降に子どもが自分で解いた結果）
  3 定着しなかった問題と、考えられる原因・次の教え方
  4 復習をやった日・やらなかった日のちがい（始めた時刻・その日の課題の数など）
  5 復習の傾向（どんな問題に何秒かけているか）
  6 復習の量と、単元のおすすめの見直し（多すぎる単元・少なすぎる単元）
原因は記録から言える範囲の推定で、断定しない。
"""
import json
import sys
from datetime import date, timedelta

from parent_coach_weekly_report import (ACCENT, ACCENT_BG, ACCENT_HEX, APPS, BODY, CELL, GRAY, GRAY_HEX, GREEN, GREEN_HEX, H1, HEAD,
                                        LIGHT, PALE_HEX, SMALL, SUB, WEEKDAYS, WIDTH, box, esc, fig_image, md, mdw, pct, short, st, table)
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

GOLD_HEX = '#e0b45c'
BIG = st('big2', 12.5, textColor=ACCENT, leading=17)
H2 = st('h2k', 12, textColor=GREEN, spaceBefore=8, spaceAfter=3, keepWithNext=1)
CAUSE = st('cause', 8.6, leading=12.4)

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
    out = []
    sec, typ = item.get('seconds'), typical_sec.get(item['app'])
    if sec and typ and sec <= typ * FAST_RATIO:
        out.append((f'答えるまで{sec}秒（ふだんの半分以下）。問題を最後まで見ずに、覚えた形で答えた可能性',
                    '教えるとき、答えの前に「何を聞かれている？」を子どもの言葉で言ってもらう'))
    if sec and typ and sec >= typ * SLOW_RATIO:
        out.append((f'答えるまで{sec}秒（ふだんの2倍以上）。考え方の途中で止まり、最後は当てにいった可能性',
                    '解き方を1段ずつ子どもに説明してもらい、止まった段だけを一緒にやり直す'))
    if (item.get('gap_days') or 0) >= GAP_DAYS:
        out.append((f'教えてから復習まで{item["gap_days"]}日あいた。覚えたことが薄れた可能性',
                    '復習は教えた次の日に出るので、その日のうちに終える'))
    if (item.get('taught_same_day') or 0) >= BATCH_COUNT:
        out.append((f'同じ日に{item["taught_same_day"]}問まとめて教えた。1問ごとの理解が浅くなった可能性',
                    '1日3問までにして、1問ごとに「一緒にやった」を押す'))
    if item.get('repeat'):
        out.append(('教えたあとの誤答が2回目。説明のしかたが合っていない可能性',
                    '前回と別の教え方（図をかく・具体物を動かす・子どもに先生役をしてもらう）に変える'))
    if item.get('read_alone'):
        out.append(('読み上げなしで自分で読む問題。意味は分かるが、文を読むところで止まった可能性',
                    '問題の文を指でなぞりながら一緒に音読してから、もう一度自分で読んでもらう'))
    if not out:
        out.append(('記録からは原因を決めきれません', '「この問題を開く」で解くところを横で見て、どこで止まるかを確かめる'))
    return out[:2]


def chart_days(r):
    days = r['days']
    fig, ax = plt.subplots(figsize=(8.2, 2.1))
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
    return fig_image(fig, 165, 43)


def chart_retention(r):
    rows = r['retention']['by_app']
    fig, ax = plt.subplots(figsize=(8.2, 0.5 + 0.34 * len(rows)))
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
    return fig_image(fig, 165, 5 + 4.2 * len(rows))


def hm(value):
    h, m = value.split(':')
    return int(h) + int(m) / 60


def chart_review_days(r):
    """復習が出た日ごとに、夕方に始めた時刻と、復習をやったかどうか。"""
    days = [d for d in r['review_days'] if d.get('planned')]
    fig, ax = plt.subplots(figsize=(8.2, 1.85))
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
    return fig_image(fig, 165, 35)


def chart_time(r):
    rows = r['tendency']
    fig, ax = plt.subplots(figsize=(8.2, 0.5 + 0.33 * len(rows)))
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
    return fig_image(fig, 165, 14 + 6.8 * len(rows))


PREREQ_ITEMS = {'kotoba': 3, 'geometry': 2, 'soroban': 1}  # 3-2 に載せる件数（教科ごと、正答率の低い順）


def build(r, out):
    t, p, rt = r['this'], r['prev'], r['retention']
    done = rt['ok'] + rt['ng']
    low = sorted(r['low_items'], key=lambda x: (-(x.get('repeat') or 0), x.get('d') or ''))[:4]
    typical = {x['app']: x['seconds'] for x in r['typical_seconds']}
    rd = [d for d in r['review_days'] if d.get('planned')]
    did, skipped = [d for d in rd if d['done']], [d for d in rd if not d['done']]
    sample = r.get('sample')
    story = [Paragraph('親と学習・復習 ふり返りレポート' + ('（見本）' if sample else ''), H1),
             Paragraph(f"{mdw(r['period_start'])}〜{mdw(r['period_end'])}　｜　保護者の教え方を、実行・定着・原因・続け方で見ます", SUB)]
    if sample:
        story.append(box([Paragraph('このページの数字・問題・日付は、体裁を確かめるための見本です。実際の記録ではありません。', st('smp', 9.4, textColor=ACCENT))], ACCENT_BG, ACCENT, 5))
    story.append(Spacer(1, 4))
    worst = min(rt['by_app'], key=lambda x: (x['ok'] / max(1, x['ok'] + x['ng'])))
    story.append(box([Paragraph('今週のポイント', st('pt', 11, textColor=GREEN)),
                      Paragraph(f"・実行：一覧に出た{t['listed']}問のうち{t['taught']}問を教えました（履行率 {pct(t['taught'], t['listed'])}）。いま{r['open']['n']}問が残り、いちばん長いものは{r['open']['days_max']}日たっています。", BODY),
                      Paragraph(f"・定着：復習で解いた{done}問のうち{rt['ok']}問が正解（定着度 {pct(rt['ok'], done)}）。いちばん低いのは{APPS[worst['app']]}（{pct(worst['ok'], worst['ok'] + worst['ng'])}）です。", BODY),
                      Paragraph(f"・続け方：復習が出た{len(rd)}日のうち、やったのは{len(did)}日。" + esc(r['day_finding']), BODY)], LIGHT, GREEN))

    # 1
    story.append(Paragraph('1　親と学習の実行（件数・履行率・放置）', H2))
    rows = [('一覧に出た問題', f"{t['listed']}問", f"{p['listed']}問"),
            ('教えた問題（「一緒にやった」）', f"{t['taught']}問", f"{p['taught']}問"),
            ('履行率（教えた ÷ 一覧に出た）', pct(t['taught'], t['listed']), pct(p['taught'], p['listed'])),
            ('教えた日数', f"{t['days']}日 / 7日", f"{p['days']}日 / 7日"),
            ('一覧に出てから教えるまで（平均／最長）', f"{t['wait_avg']}日 ／ {t['wait_max']}日", f"{p['wait_avg']}日 ／ {p['wait_max']}日"),
            ('「親と学習」15分を達成した日', f"{t['day_done']}日 / {t['day_planned']}日", f"{p['day_done']}日 / {p['day_planned']}日"),
            ('時期尚早・今は不要にした問題', f"{t['later']}問・{t['dismissed']}問", f"{p['later']}問・{p['dismissed']}問")]
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週')]] + [[Paragraph(a, CELL), Paragraph(b, CELL), Paragraph(c, CELL)] for a, b, c in rows]
    story.append(table(data, [90 * mm, 40 * mm, 40 * mm]))
    story.append(Spacer(1, 3))
    story.append(chart_days(r))
    op = r['open']
    story.append(Paragraph(esc(f"いま残っている{op['n']}問の放置日数：3日以内 {op['d0_3']}問・4〜7日 {op['d4_7']}問・8日以上 {op['d8']}問。"
                               f"いちばん長いのは「{op['oldest_label']}」（{op['days_max']}日）です。"), BODY))

    # 2
    story.append(Paragraph('2　復習の定着度（教えた問題を、次の日以降に自分で解いた結果）', H2))
    story.append(Paragraph(esc(f"復習に出た{rt['planned']}問のうち、解いたのは{done}問（{pct(done, rt['planned'])}）。その1回目の答えで{rt['ok']}問が正解でした（定着度 {pct(rt['ok'], done)}・前週 {pct(rt['prev_ok'], rt['prev_done'])}）。"
                               f"教えていない問題が次に出たときの正解は{pct(rt['ctrl_ok'], rt['ctrl_n'])}（{rt['ctrl_ok']}/{rt['ctrl_n']}問）なので、差の{round(rt['ok'] / done * 100 - rt['ctrl_ok'] / rt['ctrl_n'] * 100)}ポイントが教えた効果の目安です。"), BODY))
    story.append(Spacer(1, 2))
    story.append(chart_retention(r))
    story.append(Paragraph(esc(f"教えてから復習までの日数別の定着度：次の日 {pct(*rt['gap1'])}（{rt['gap1'][0]}/{rt['gap1'][1]}問）・2〜3日後 {pct(*rt['gap23'])}（{rt['gap23'][0]}/{rt['gap23'][1]}問）・4日以上 {pct(*rt['gap4'])}（{rt['gap4'][0]}/{rt['gap4'][1]}問）。"), BODY))

    # 3
    story.append(Paragraph('3　定着しなかった問題と、考えられる原因', H2))
    head = [Paragraph(x, HEAD) for x in ('問題', '教えた日 → 復習', '考えられる原因 ／ 次の教え方')]
    data = [head]
    for it in low:
        cs = causes(it, typical)
        cause = '<br/>'.join(f"<font color='{ACCENT_HEX}'>原因</font>　{esc(c)}<br/><font color='{GREEN_HEX}'>次は</font>　{esc(n)}" for c, n in cs)
        data.append([Paragraph(f"{APPS[it['app']]}<br/><b>{esc(short(it['label'], 22))}</b><br/><font size=7.4 color='{GRAY_HEX}'>{esc(short(it['unit'], 20))}</font>", CELL),
                     Paragraph(f"{md(it['taught'])} → {md(it['d'])}<br/><font size=7.6 color='{GRAY_HEX}'>{it['gap_days']}日後・{it['seconds']}秒<br/>{esc(it['wrong'])}</font>", CELL),
                     Paragraph(cause, CAUSE)])
    story.append(table(data, [42 * mm, 30 * mm, 98 * mm], [('VALIGN', (0, 1), (-1, -1), 'TOP')]))
    story.append(Paragraph(esc(r['cause_summary']), BODY))

    # 3-2
    pre = r.get('prereq') or []
    if pre:
        import prereq_trace as pt
        story.append(Paragraph('3-2　理解不足の単元は、前提をさかのぼる' + ('（この項目だけ実際の記録）' if sample else ''), H2))
        story.append(Paragraph(f'直近5回の正答率が{pt.WEAK_RATE}%未満の単元について、使う前提をさかのぼり、いちばん手前のつまずきを探します'
                               f'（{pt.OK_RATE}%以上＝身についている、{pt.WEAK_RATE}〜{pt.OK_RATE - 1}%＝不安定、{pt.MIN_N}問未満＝記録が少ない）。', BODY))
        colors = {'ok': GREEN_HEX, 'unstable': '#9a6b00', 'weak': ACCENT_HEX, 'few': GRAY_HEX, 'none': GRAY_HEX}
        shown, per_app = [], {}
        for item in pre:  # 教科ごとに、低い順で PREREQ_ITEMS 件まで
            if per_app.get(item['app'], 0) < PREREQ_ITEMS.get(item['app'], 1):
                per_app[item['app']] = per_app.get(item['app'], 0) + 1
                shown.append(item)
        shown.sort(key=lambda x: (list(APPS).index(x['app']), x['row']['last5']))
        for item in shown:
            data = [[Paragraph(x, HEAD) for x in ('単元（下ほど手前の前提）', 'この単元で使う力', '状態', '直近5回／通算（問数・日）')],
                    [Paragraph(f"<b>{APPS[item['app']]}・{esc(item['label'])}</b>", CELL), Paragraph('—', CELL),
                     Paragraph(f"<font color='{ACCENT_HEX}'>つまずき</font>", CELL), Paragraph(esc(item['short']), CELL)]]
            for c in item['chain']:
                data.append([Paragraph('　' * c['depth'] + '└ ' + esc(c['label']), CELL), Paragraph(esc(c['why']), CELL),
                             Paragraph(f"<font color='{colors[c['state']]}'>{pt.STATE_NAMES[c['state']]}</font>", CELL), Paragraph(esc(c['short']), CELL)])
            story.append(table(data, [56 * mm, 46 * mm, 24 * mm, 44 * mm]))
            if item.get('breakdown'):
                story.append(Paragraph('誤答の内わけ（直近4週）：' + '、'.join(f"{esc(a)} {b}問" for a, b in item['breakdown']), SMALL))
            story.append(Paragraph(f"<font color='{ACCENT_HEX}'>見立て</font>　{esc(item['reason'])}", BODY))
            story.append(Paragraph(f"<font color='{GREEN_HEX}'>提案</font>　{esc(item['action'])}。{esc(item['why'])}", BODY))
            story.append(Spacer(1, 3))
        story.append(Paragraph('※ 国語は、言葉ごとに「意味の問題を正解できているか」まで見ています。前提のつながりは教材の中身から決めた仮の地図です。直近5回は1問で20ポイント動くので目安です。算数と国語は級ごとの出題のため、この種類だけを選んで出すことは今はできません。', SMALL))
    # 4
    story.append(Paragraph('4　復習をやった日・やらなかった日のちがい', H2))
    def avg(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else None
    def clock(v):
        return '－' if v is None else f"{int(v)}:{int(round((v - int(v)) * 60)):02d}"
    cmp_rows = [('日数', f"{len(did)}日", f"{len(skipped)}日"),
                ('夕方に始めた時刻（平均）', clock(avg([hm(d['start']) for d in did if d.get('start')])), clock(avg([hm(d['start']) for d in skipped if d.get('start')]))),
                ('その日の「きょうやること」の件数（平均）', f"{avg([d['items'] for d in did]):.1f}件", f"{avg([d['items'] for d in skipped]):.1f}件" if skipped else '－'),
                ('復習より前に終えていた課題（平均）', f"{avg([d['before'] for d in did]):.1f}件", f"{avg([d['before'] for d in skipped]):.1f}件" if skipped else '－'),
                ('同じ日に「親と学習」15分を達成', f"{sum(1 for d in did if d['parent_done'])}日 / {len(did)}日", f"{sum(1 for d in skipped if d['parent_done'])}日 / {len(skipped)}日"),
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
    story.append(Paragraph('5　復習の傾向（どんな問題に、どれくらい時間をかけているか）', H2))
    story.append(chart_time(r))
    story.append(Paragraph(esc(r['tendency_finding']), BODY))
    # 6
    story.append(Paragraph('6　復習の量と、単元のおすすめの見直し', H2))
    vol = r['volume']
    story.append(Paragraph(esc(f"今週、復習が上限の6問に達した日は、国語{vol['cap_days']['kotoba']}日・算数{vol['cap_days']['geometry']}日・そろばん{vol['cap_days']['soroban']}日でした。"
                               "一覧に出る問題が多い単元はその級がまだ早く、まったく出ない単元はもうできていると考えられます。"), BODY))
    data = [[Paragraph(x, HEAD) for x in ('単元', '一覧に出た', '直近5回', '見立てと、みまもりでの見直し')]]
    extra = []
    for i, u in enumerate(vol['units'], 1):
        kind, text = volume_advice(u)
        color = {'many': ACCENT_HEX, 'few': '#9a6b00', 'ok': GREEN_HEX}[kind]
        data.append([Paragraph(f"{APPS[u['app']]}・{esc(u['label'])}", CELL), Paragraph(f"{u['listed']}問", CELL), Paragraph(f"{u['rate']}%", CELL),
                     Paragraph(f"<font color='{color}'>{esc(text)}</font>", CELL)])
    story.append(table(data, [46 * mm, 22 * mm, 18 * mm, 84 * mm]))
    story.append(Paragraph(esc(vol['finding']), BODY))
    # 7
    fl = r['flow']
    story.append(Paragraph('7　「きょうやること」と復習のバランス', H2))
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週', '目安')]]
    for label, a, b, c in fl['balance']:
        data.append([Paragraph(esc(label), CELL), Paragraph(esc(a), CELL), Paragraph(esc(b), CELL), Paragraph(esc(c), CELL)])
    story.append(table(data, [60 * mm, 24 * mm, 24 * mm, 62 * mm]))
    story.append(Paragraph(esc(fl['balance_finding']), BODY))
    # 8
    story.append(Paragraph('8　毎日の回し方（子どもの流れと、保護者の流れ）', H2))
    data = [[Paragraph(x, HEAD) for x in ('いつ', '子ども', '保護者')]]
    for when, child, parent in fl['daily']:
        data.append([Paragraph(esc(when), CELL), Paragraph(esc(child), CELL), Paragraph(esc(parent), CELL)])
    story.append(table(data, [36 * mm, 56 * mm, 78 * mm]))
    story.append(Paragraph(esc(fl['daily_finding']), BODY))
    # 9
    story.append(Paragraph('9　子どもが自分で進めるための仕組み', H2))
    data = [[Paragraph(x, HEAD) for x in ('自分で進めた度合い', '今週', '前週')]]
    for label, a, b in fl['self']:
        data.append([Paragraph(esc(label), CELL), Paragraph(esc(a), CELL), Paragraph(esc(b), CELL)])
    story.append(table(data, [100 * mm, 35 * mm, 35 * mm]))
    story.append(Spacer(1, 3))
    story.append(box([Paragraph('今週ためすこと', st('try9', 10.5, textColor=ACCENT))]
                     + [Paragraph(f"{i}．{esc(x)}", BODY) for i, x in enumerate(fl['self_actions'], 1)], ACCENT_BG, ACCENT))
    # 10
    lf = r['life']
    story.append(Paragraph('10　生活のリズム（朝と夕方の学習の記録から見えること）', H2))
    data = [[Paragraph(x, HEAD) for x in ('', '今週', '前週', '読み取れること')]]
    for label, a, b, c in lf['rows']:
        data.append([Paragraph(esc(label), CELL), Paragraph(esc(a), CELL), Paragraph(esc(b), CELL), Paragraph(esc(c), CELL)])
    story.append(table(data, [52 * mm, 32 * mm, 30 * mm, 56 * mm]))
    story.append(Paragraph(esc(lf['finding']), BODY))
    story.append(Paragraph(esc(lf['note']), SMALL))
    story.append(Paragraph('数え方：「教えた」は「一緒にやった」を押した記録、定着度は復習での1回目の正解率。原因は見立てで、断定はできません。', SMALL))
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=12 * mm, bottomMargin=11 * mm,
                            title='親と学習・復習 ふり返りレポート', author='ちょこまな みまもり')
    doc.build(story)


def sample_report():
    """体裁を確かめるための見本（実際の記録ではない）。"""
    end = date(2027, 1, 9)
    listed = [2, 1, 3, 0, 2, 1, 2, 3, 2, 1, 3, 2, 1, 2]
    taught = [1, 0, 6, 0, 1, 0, 1, 2, 2, 0, 3, 1, 3, 0]
    days = [{'d': (end - timedelta(days=13 - i)).isoformat(), 'wk': 'this' if i >= 7 else 'prev', 'listed': listed[i], 'taught': taught[i]} for i in range(14)]
    rdays = []
    spec = [('16:05', True, 9, 3, True, True), ('15:40', True, 8, 2, True, True), ('18:35', False, 13, 9, False, False), ('16:20', True, 10, 4, True, True),
            ('15:55', True, 9, 3, False, True), (None, False, 12, 0, False, False), ('16:45', True, 10, 5, True, True)]
    for i, (start, done, items, before, pdone, morning) in enumerate(spec):
        rdays.append({'d': (end - timedelta(days=6 - i)).isoformat(), 'planned': True, 'start': start, 'done': done, 'items': items, 'before': before, 'parent_done': pdone, 'morning': morning})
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
            {'app': 'geometry', 'label': '三角形の底辺は8cm、高さは4cm。面積は？', 'unit': '準中級・三角形の面積（÷2）', 'taught': '2027-01-05', 'd': '2027-01-06', 'gap_days': 1, 'seconds': 9, 'wrong': '答え 32（正しくは 16）', 'taught_same_day': 3},
            {'app': 'geometry', 'label': '底辺が3cmから6cmに。面積は何倍？', 'unit': '準中級・何倍かはわり算', 'taught': '2027-01-03', 'd': '2027-01-07', 'gap_days': 4, 'seconds': 88, 'wrong': '答え 3倍（正しくは 2倍）', 'taught_same_day': 6},
            {'app': 'kotoba', 'label': '「口が堅い」（場面）', 'unit': '慣用句・初級', 'taught': '2027-01-06', 'd': '2027-01-07', 'gap_days': 1, 'seconds': 21, 'wrong': '「むやみに話す」を選んだ', 'taught_same_day': 2, 'read_alone': True},
            {'app': 'soroban', 'label': '54 − 8 − 12', 'unit': '初級・引き算｜2桁−1桁−2桁', 'taught': '2027-01-07', 'd': '2027-01-08', 'gap_days': 1, 'seconds': 31, 'wrong': '答え 44（正しくは 34）', 'taught_same_day': 1, 'repeat': 1}],
        'cause_summary': '4問のうち2問は算数の準中級で、どちらも「式の形だけを当てはめた」答えでした。図を動かして考える段を、子ども自身の手でやる時間を取ると変わりやすいところです。',
        'review_days': rdays, 'golden_evening': ['15:00', '19:00'],
        'day_finding': 'やらなかった2日は、夕方に始めるのが18時半以降か、アプリを開いていない日でした。',
        'day_finding_long': '復習をやった5日は、夕方16時前後に始め、その日の課題が8〜10件の日でした。やらなかった2日は、始めたのが18時35分（課題13件・復習の前に9件終えたところで終了）と、夕方に開かなかった日です。'
                            '復習は課題の最後に並ぶため、始めるのが遅い日・課題が多い日に届いていません。朝に開いた日は、5日とも復習までやれています。',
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
            'balance': [('「きょうやること」の件数（1日平均）', '10.1件', '9.4件', '全部終えた日が週5日以上になる量'),
                        ('かかった時間（1日平均）', '38分', '33分', 'みまもりの目安の時間（30分）以内'),
                        ('うち復習の件数・時間', '2.1件・6分', '—', '全体の時間の2割まで'),
                        ('復習が全体に占める割合（時間）', '16%', '—', '2割をこえたら6の見直しへ'),
                        ('全部終えた日', '4日 / 7日', '5日 / 7日', '週5日以上'),
                        ('復習まで終えた日', '5日 / 7日', '—', '週6日以上')],
            'balance_finding': '復習は全体の16%で、量そのものは目安の内です。一方、全部終えた日は4日に減り、時間も目安を8分こえています。'
                               '足りないのは復習の枠ではなく1日の総量なので、復習を減らすより、目安の時間に合わせて新しい単元の件数を1〜2件下げる方が合っています。',
            'daily': [('朝（1分）', 'アプリを開く', '声をかけない。開いたかは、みまもりで見る'),
                      ('夕方・決めた合図の後', '学習前の短い黙想 → 復習 → 「きょうやること」の残り', '始めと終わりだけ見る。途中のまちがいは直さない（一覧に自動で入るため）'),
                      ('終わった直後（1分）', 'できたことを1つ自分の言葉で話す', '聞いて、やり方のよかった点を具体的に1つ伝える'),
                      ('夕食の後など（15分）', '親と学習。先に自分の考えを説明する', '1日3問まで。止まった所だけ教え、似た問題を1問自分で解かせてから「一緒にやった」を押す'),
                      ('寝る前（2分）', '—', 'みまもりで残りの問題数だけ見る。4日以上残った問題は翌日の1問目にする'),
                      ('金曜（10分）', '来週がんばることを1つ決める', 'このレポートを見て、単元のおすすめを1〜2個だけ見直す')],
            'daily_finding': '今週できていないのは「復習を先にやる」と「1日3問まで」の2つです（1日に6問教えた日がある）。',
            'self': [('夕方の時間帯（みまもりの設定）に始めた日', '4日 / 7日', '3日 / 7日'),
                     ('始めてから10分以上の中断なしで終えた日', '3日 / 7日', '4日 / 7日'),
                     ('朝にアプリを開いた日', '5日 / 7日', '6日 / 7日')],
            'self_actions': ['始める合図を毎日同じ行動の後（おやつの後など）に決め、声かけはその時の1回だけにする',
                             '中断が多いのは11件以上の日。自分で終えられる量（今週の実績は9〜10件）に合わせる',
                             '復習以外の順番は子どもが選ぶ。「どれからやる？」と聞くだけにして、順番に口を出さない',
                             '金曜に本人と「自分で始めた日数」を一緒に見て、来週の目標を1つだけ本人に決めてもらう']},
        'life': {
            'rows': [('朝に開いた時刻（平均・幅）', '7:12（6:55〜7:40）', '7:05（幅30分）', '朝の流れは安定。幅は45分に'),
                     ('朝に開かなかった日', '2日（火・金）', '1日（金）', 'どちらも前日の終わりが19時以降'),
                     ('夕方に始めた時刻の幅', '15:40〜18:35', '15:50〜17:10', '帰宅後の過ごし方が日で変わる'),
                     ('学習が終わった時刻（最も遅い）', '19:25', '18:05', '夕食・就寝が後ろにずれる日がある'),
                     ('18時以降の正答率', '61%（17時まで82%）', '—', '遅い時刻は疲れが出ている可能性'),
                     ('18時以降の1問あたりの時間', '17時までの0.7倍', '—', '急いで答えている可能性'),
                     ('休みの日の朝に開いた時刻', '8:30', '8:10', '平日との差は約1時間20分'),
                     ('つづけて学習した日数', '6日', '9日', '夕方に開かなかった金曜でとぎれた')],
            'finding': '朝はほぼ同じ時刻に自分で開けていて、朝の流れは身についています。くずれやすいのは夕方で、「遅く始める → 急いで解く → 終わりが遅くなる → 次の朝に開けない」'
                       'という並びが2回ありました。学習の量より、夕方に始める時刻をそろえることが生活のリズムに効きそうです。',
            'note': '※ わかるのはアプリを開いた時刻と解いた結果だけです。生活の様子は推測です。'},
        'tendency_finding': '時間が短いのに正解が少ないのは「三角形の面積」（11秒・0/2問）で、考える前に答えている形です。時間をかけて正解しているのは「回した図の印」（41秒・2/2問）で、'
                            '手順をたどれば解ける段階です。「何倍かを考える」は88秒かけて誤答で、考え方そのものがまだ入っていません。教える時間は、この3つの中では「何倍かを考える」に先に使うのがよさそうです。'}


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
