#!/usr/bin/env python3
"""週間ランキングを、GA4 の play_click 集計からサイトに書き込む。

使い方（リポジトリのルートで実行。Python 3 の標準ライブラリだけで動きます）:

    python3 tools/build_ranking.py clicks.csv --from 2026-12-01 --to 2026-12-06

clicks.csv の作り方（GA4）:
  レポート > エンゲージメント > イベント > play_click を開き、
  ディメンションを「ページパス」にした表を CSV でダウンロードする。
  1列目がページパス（/games/cursed-storage など）、どこかの列が
  「イベント数」になっていれば、そのまま読めます。
  自分で作る場合は「作品スラッグ,クリック数」の2列でも構いません。

日本語ページと英語ページのクリックは同じ作品として合算します。
書き込み先は次の4ページの <!-- ranking:start --> 〜 <!-- ranking:end --> の間です。
  index.html / en/index.html（上位5作品）
  ranking/index.html / en/ranking/index.html（全作品）
"""
import argparse, csv, datetime, html, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_thumbs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOP_N = 5

L = {
    'ja': dict(period='集計期間：{a}〜{b}（{n}回の「遊ぶ」クリック）', clicks='クリック',
               heading='<h2>今週のランキング<span class="sub">{b}までの1週間</span></h2>', date='{y}年{m}月{d}日',
               empty='この期間に集計できたクリックはありませんでした。'),
    'en': dict(period='Period: {a} – {b} ({n} Play clicks)', clicks='clicks',
               heading='<h2>This week\'s ranking<span class="sub">Week ending {b}</span></h2>', date='{mon} {d}, {y}',
               empty='No clicks were counted in this period.'),
}
MONTHS = 'January February March April May June July August September October November December'.split()


def fmt_date(lang, iso):
    d = datetime.date.fromisoformat(iso)
    return L[lang]['date'].format(y=d.year, m=d.month, d=d.day, mon=MONTHS[d.month - 1])


def slug_of(key):
    key = key.strip()
    m = re.search(r'/games/([a-z0-9-]+)', key)
    if m:
        return m[1]
    return key if re.fullmatch(r'[a-z0-9-]+', key) else None


def read_counts(path):
    counts = {}
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = [r for r in csv.reader(f) if r and not r[0].startswith('#')]
    count_col = None
    for r in rows:
        low = [c.strip().lower() for c in r]
        for k, c in enumerate(low):
            if c in ('イベント数', 'event count', 'eventcount', 'clicks', 'クリック数'):
                count_col = k
        slug = slug_of(r[0])
        if not slug:
            continue
        cell = r[count_col] if count_col is not None and count_col < len(r) else r[-1]
        try:
            n = int(float(cell.replace(',', '')))
        except ValueError:
            continue
        counts[slug] = counts.get(slug, 0) + n
    return counts


def games(lang):
    """作品名・タグ・カプセル画像を、各言語のトップページの一覧から読む。"""
    src = (ROOT / ('index.html' if lang == 'ja' else 'en/index.html')).read_text(encoding='utf-8')
    out = {}
    for row in re.findall(r'<article class="game-row".*?</article>', src, re.S):
        slug = re.search(r'/games/([a-z0-9-]+)', row)[1]
        title = re.search(r'<h3><a[^>]*>(.*?)</a>', row, re.S)[1]
        tags = re.findall(r'<span class="tag-chip">(.*?)</span>', row)
        out[slug] = dict(title=title, tags=tags)
    return out


def ranked(counts, known):
    items = sorted(((n, s) for s, n in counts.items() if s in known and n > 0), key=lambda x: (-x[0], x[1]))
    out, prev, rank = [], None, 0
    for i, (n, s) in enumerate(items, 1):
        if n != prev:
            rank, prev = i, n
        out.append((rank, s, n))
    return out


def render(lang, rows, meta, a, b, total, limit, full):
    t = L[lang]
    prefix = '' if lang == 'ja' else '/en'
    parts = []
    if full:
        parts.append(t['heading'].format(b=fmt_date(lang, b)))
    parts.append('<p class="rank-period">%s</p>' % html.escape(
        t['period'].format(a=fmt_date(lang, a), b=fmt_date(lang, b), n='{:,}'.format(total))))
    if not rows:
        parts.append('<div class="empty-box">%s</div>' % t['empty'])
    else:
        parts.append('<div class="rank-list">')
        for rank, slug, n in rows[:limit]:
            g = meta[slug]
            tags = ''.join('<span class="tag-chip">%s</span>' % x for x in g['tags'][:3])
            parts.append(
                '<a class="rank-row" href="%s/games/%s"><span class="rank-no">%d</span>'
                '<img src="/assets/capsules/%s.jpg" alt="" width="920" height="430" loading="lazy">'
                '<span class="rank-title">%s<span class="tag-row">%s</span></span>'
                '<span class="rank-count"><strong>%s</strong>%s</span></a>'
                % (prefix, slug, rank, slug, g['title'], tags, '{:,}'.format(n), t['clicks']))
        parts.append('</div>')
    return '\n'.join(parts)


def write(rel, block):
    p = ROOT / rel
    s = p.read_text(encoding='utf-8')
    new, n = re.subn(r'(<!-- ranking:start -->\n).*?(\n<!-- ranking:end -->)',
                     lambda m: m[1] + block + m[2], s, count=1, flags=re.S)
    if not n:
        sys.exit('%s に ranking:start / ranking:end の目印がありません' % rel)
    p.write_text(new, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv')
    ap.add_argument('--from', dest='start', required=True, help='集計開始日 YYYY-MM-DD')
    ap.add_argument('--to', dest='end', required=True, help='集計終了日 YYYY-MM-DD')
    ap.add_argument('--exclude', default='', help='集計から外す作品スラッグ（カンマ区切り）')
    args = ap.parse_args()

    counts = read_counts(args.csv)
    for s in filter(None, args.exclude.split(',')):
        counts.pop(s.strip(), None)
    for lang in ('ja', 'en'):
        meta = games(lang)
        unknown = sorted(set(counts) - set(meta))
        if unknown and lang == 'ja':
            print('掲載作品にないスラッグは無視しました:', ', '.join(unknown))
        rows = ranked(counts, meta)
        total = sum(n for _, _, n in rows)
        pre = '' if lang == 'ja' else 'en/'
        write(pre + 'index.html', render(lang, rows, meta, args.start, args.end, total, TOP_N, False))
        write(pre + 'ranking/index.html', render(lang, rows, meta, args.start, args.end, total, 999, True))
    make_thumbs.apply_all()
    print('書き込みました:')
    for rank, slug, n in ranked(counts, games('ja')):
        print('  %d位 %s（%d）' % (rank, slug, n))
    print('ランキングページの「集計方法」以外の説明文（初回公開予定日など）は、必要に応じて手で直してください。')


if __name__ == '__main__':
    main()
