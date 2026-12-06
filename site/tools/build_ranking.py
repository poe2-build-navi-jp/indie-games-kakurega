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

あわせて次も行います:
  - 初回の公開時だけ、「12月7日に公開予定」などの予告の文言を、公開後の言い方に書き換える
  - 上位3作品を並べたSNS用画像 assets/ranking-og.jpg を作り、ランキングページの共有画像にする
    （Pillow がある場合。ない場合は共通の画像のまま）
  - sitemap.xml のトップとランキングページの更新日を今日にする
  - その週の過去回ページ /ranking/<集計終了日>/（日英）を作り、ランキングページに
    「過去のランキング」の一覧を出す（sitemap にも追加）

本番に書き込む前に、--dry-run で順位だけ確認できます。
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


# 初回公開時に書き換える予告の文言（見つかったときだけ置き換えるので、2回目以降は何もしない）
LAUNCH_TEXT = [
    ('ranking/index.html', '（初回のみ、12月7日に公開します）', ''),
    ('en/ranking/index.html', ' (the first ranking, covering a partial first week, appears on December 7)', ''),
    ('articles/promote-your-indie-game.html',
     'なお、計測は2026年12月1日に始めたばかりで、最初のランキング公開は12月7日の予定です。',
     '週間ランキングは{ja}から毎週公開しています。'),
    ('en/articles/promote-your-indie-game.html',
     'Measurement began on December 1, 2026, and the first ranking is scheduled for December 7.',
     'The weekly ranking has been published every week since {en}.'),
]


ARCHIVE = {
    'ja': dict(title='週間ランキング（{a}〜{b}）｜インディーズゲームの隠れ家',
               desc='インディーズゲームの隠れ家の週間ランキング（{a}〜{b}）。掲載作品の「遊ぶ」ボタンのクリック数で集計した順位です。',
               h1='週間ランキング（{a}〜{b}）', crumb_top='トップ', crumb_rank='週間ランキング',
               back='最新の週間ランキングと集計方法 →', list_h='過去のランキング', list_sub='週ごとの順位',
               item='{a}〜{b}'),
    'en': dict(title='Weekly ranking ({a} – {b}) — Indie Games Kakurega',
               desc='Weekly ranking of Indie Games Kakurega for {a} – {b}, based on Play-button clicks on listed games.',
               h1='Weekly ranking ({a} – {b})', crumb_top='Home', crumb_rank='Weekly ranking',
               back='Latest weekly ranking and how we count →', list_h='Past rankings', list_sub='Week by week',
               item='{a} – {b}'),
}
BASE = 'https://indie-games-kakurega.pages.dev'


def build_archive(lang, rows, meta, a, b, total, has_image):
    """その週の順位を /ranking/<b>/ に残す。ランキングページを土台にして作る。"""
    import json
    t, pre = ARCHIVE[lang], ('' if lang == 'ja' else '/en')
    fa, fb = fmt_date(lang, a), fmt_date(lang, b)
    src = (ROOT / (pre.lstrip('/') + ('/' if pre else '') + 'ranking/index.html')).read_text(encoding='utf-8')
    url = '%s%s/ranking/%s/' % (BASE, pre, b)
    title, desc = t['title'].format(a=fa, b=fb), t['desc'].format(a=fa, b=fb)
    e = lambda x: html.escape(x, quote=True)
    s = re.sub(r'<title>.*?</title>', '<title>%s</title>' % e(title), src, count=1)
    for prop, val in (('description', desc),):
        s = re.sub(r'<meta name="%s" content="[^"]*">' % prop, '<meta name="%s" content="%s">' % (prop, e(val)), s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="%s">' % e(title), s, count=1)
    s = re.sub(r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="%s">' % e(desc), s, count=1)
    s = re.sub(r'<meta property="og:url" content="[^"]*">', '<meta property="og:url" content="%s">' % url, s, count=1)
    s = re.sub(r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="%s">' % url, s, count=1)
    s = re.sub(r'(hreflang="(?:ja|x-default)" href=")[^"]*', r'\g<1>%s/ranking/%s/' % (BASE, b), s)
    s = re.sub(r'(hreflang="en" href=")[^"]*', r'\g<1>%s/en/ranking/%s/' % (BASE, b), s)
    if has_image:
        img = '%s/assets/ranking/%s.jpg' % (BASE, b)
        s = re.sub(r'<meta property="og:image" content="[^"]*">', '<meta property="og:image" content="%s">' % img, s, count=1)
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': t['crumb_top'], 'item': BASE + (pre or '') + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': t['crumb_rank'], 'item': '%s%s/ranking/' % (BASE, pre)},
            {'@type': 'ListItem', 'position': 3, 'name': t['item'].format(a=fa, b=fb), 'item': url}]},
        {'@type': 'ItemList', 'itemListOrder': 'https://schema.org/ItemListOrderAscending',
         'itemListElement': [{'@type': 'ListItem', 'position': n, 'url': '%s%s/games/%s' % (BASE, pre, slug)}
                             for n, (_, slug, _) in enumerate(rows, 1)]}]}
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\n', '', s, flags=re.S)
    s = s.replace('<link rel="icon"', '<script type="application/ld+json">\n%s\n</script>\n<link rel="icon"'
                  % json.dumps(ld, ensure_ascii=False, indent=1), 1)
    s = re.sub(r'<p class="lang-switch">.*?</p>',
               '<p class="lang-switch"><a href="/ranking/%s/"%s>日本語</a> / <a href="/en/ranking/%s/"%s>English</a></p>'
               % (b, ' aria-current="page"' if lang == 'ja' else '', b, ' aria-current="page"' if lang == 'en' else ''),
               s, count=1, flags=re.S)
    body = render(lang, rows, meta, a, b, total, 999, False)
    main = ('<main id="main" class="wrap">\n\n<p class="breadcrumb"><a href="%s/">%s</a> ＞ <a href="%s/ranking/">%s</a> ＞ %s</p>\n\n'
            '<h1>%s</h1>\n\n<section class="block">\n%s\n</section>\n\n<p><a href="%s/ranking/">%s</a></p>\n\n</main>'
            % (pre, t['crumb_top'], pre, t['crumb_rank'], e(t['item'].format(a=fa, b=fb)), e(t['h1'].format(a=fa, b=fb)),
               body, pre, t['back']))
    s = re.sub(r'<main id="main" class="wrap">.*?</main>', lambda m: main, s, count=1, flags=re.S)
    # フッターの言語リンクも対応する過去回ページへ
    other = '/en/ranking/%s/' % b if lang == 'ja' else '/ranking/%s/' % b
    s = re.sub(r'(<footer class="site-footer">.*?)<a href="(?:/en)?/ranking/">(English|日本語)</a>',
               lambda m: m[1] + '<a href="%s">%s</a>' % (other, m[2]), s, count=1, flags=re.S)
    s = re.sub(r'(<footer class="site-footer">.*?)<a href="(?:/en/|/)">(English|日本語)</a>',
               lambda m: m[1] + '<a href="%s">%s</a>' % (other, m[2]), s, count=1, flags=re.S)
    out = ROOT / (pre.lstrip('/') + ('/' if pre else '') + 'ranking/%s/index.html' % b)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s, encoding='utf-8')
    return out


def archive_list(lang):
    """ランキングページに「過去のランキング」の一覧を入れる（新しい順）。"""
    t, pre = ARCHIVE[lang], ('' if lang == 'ja' else 'en/')
    page = ROOT / (pre + 'ranking/index.html')
    weeks = sorted((d.name for d in (ROOT / (pre + 'ranking')).iterdir()
                    if d.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', d.name)), reverse=True)
    items = []
    for b in weeks:
        a_page = (ROOT / (pre + 'ranking/%s/index.html' % b)).read_text(encoding='utf-8')
        h1 = re.search(r'<h1>(.*?)</h1>', a_page)[1]
        items.append('<li><a href="/%sranking/%s/">%s</a></li>' % (pre, b, h1))
    block = ('<section class="block" id="archive">\n<h2>%s<span class="sub">%s</span></h2>\n<ul class="article-links">\n%s\n</ul>\n</section>'
             % (t['list_h'], t['list_sub'], '\n'.join(items)))
    s = page.read_text(encoding='utf-8')
    if '<!-- ranking-archive:start -->' in s:
        s = re.sub(r'<!-- ranking-archive:start -->.*?<!-- ranking-archive:end -->',
                   lambda m: '<!-- ranking-archive:start -->\n%s\n<!-- ranking-archive:end -->' % block, s, count=1, flags=re.S)
    else:
        anchor = '<section class="block">\n<h2>%s' % ('集計方法' if lang == 'ja' else 'How we count')
        if anchor not in s:
            print('  ※ %s に過去のランキング一覧を入れる場所が見つかりませんでした' % (pre + 'ranking/index.html'))
            return
        s = s.replace(anchor, '<!-- ranking-archive:start -->\n%s\n<!-- ranking-archive:end -->\n\n%s' % (block, anchor), 1)
    page.write_text(s, encoding='utf-8')


def add_archive_to_sitemap(b, today):
    p = ROOT / 'sitemap.xml'
    s = p.read_text(encoding='utf-8')
    for pre in ('', '/en'):
        loc = '%s%s/ranking/%s/' % (BASE, pre, b)
        if '<loc>%s</loc>' % loc in s:
            continue
        s = s.replace('</urlset>', '  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n'
                      '    <xhtml:link rel="alternate" hreflang="ja" href="%s/ranking/%s/"/>\n'
                      '    <xhtml:link rel="alternate" hreflang="en" href="%s/en/ranking/%s/"/>\n  </url>\n</urlset>'
                      % (loc, today, BASE, b, BASE, b))
    p.write_text(s, encoding='utf-8')


def launch_text(today):
    changed = []
    for rel, old, new in LAUNCH_TEXT:
        p = ROOT / rel
        s = p.read_text(encoding='utf-8')
        if old in s:
            p.write_text(s.replace(old, new.format(ja=fmt_date('ja', today), en=fmt_date('en', today))), encoding='utf-8')
            changed.append(rel)
    return changed


def ranking_image(rows, a, b):
    """上位3作品を並べた 1200x630 の共有画像を作る。作れなければ None。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    def font(size):
        try:
            return ImageFont.load_default(size=size)
        except TypeError:  # 古い Pillow
            return ImageFont.load_default()
    im = Image.new('RGB', (1200, 630), '#171a21')
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1200, 8], fill='#82ccf7')
    da, db = datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)
    d.text((60, 44), 'WEEKLY RANKING', font=font(64), fill='#ffffff')
    d.text((64, 124), '%s %d - %s %d, %d' % (MONTHS[da.month - 1][:3], da.day, MONTHS[db.month - 1][:3], db.day, db.year),
           font=font(30), fill='#a3b8c9')
    d.text((64, 164), 'indie-games-kakurega.pages.dev', font=font(24), fill='#82ccf7')
    top = rows[:3]
    tw, th, gap = 344, 161, 24
    left = (1200 - (len(top) * tw + (len(top) - 1) * gap)) // 2
    for k, (rank, slug, n) in enumerate(top):
        x, y = left + k * (tw + gap), 360
        cap = ROOT / ('assets/capsules/%s.jpg' % slug)
        if cap.exists():
            im.paste(Image.open(cap).convert('RGB').resize((tw, th), Image.LANCZOS), (x, y))
        d.rectangle([x - 1, y - 1, x + tw, y + th], outline='#3a4a5c')
        d.rectangle([x, y - 64, x + 64, y], fill='#1a9fff' if rank == 1 else '#2a475e')
        d.text((x + 32, y - 32), str(rank), font=font(44), fill='#ffffff', anchor='mm')
        d.text((x + 76, y - 32), '{:,} clicks'.format(n), font=font(26), fill='#ccd9e4', anchor='lm')
    out = ROOT / 'assets/ranking-og.jpg'
    im.save(out, quality=85, optimize=True)
    week = ROOT / 'assets/ranking' / ('%s.jpg' % b)
    week.parent.mkdir(parents=True, exist_ok=True)
    im.save(week, quality=85, optimize=True)
    return out


def set_og_image(rel, url, w, h):
    p = ROOT / rel
    s = p.read_text(encoding='utf-8')
    s = re.sub(r'<meta property="og:image" content="[^"]*">', '<meta property="og:image" content="%s">' % url, s, count=1)
    s = re.sub(r'<meta property="og:image:width" content="\d+">', '<meta property="og:image:width" content="%d">' % w, s, count=1)
    s = re.sub(r'<meta property="og:image:height" content="\d+">', '<meta property="og:image:height" content="%d">' % h, s, count=1)
    p.write_text(s, encoding='utf-8')


def touch_sitemap(today):
    p = ROOT / 'sitemap.xml'
    s = p.read_text(encoding='utf-8')
    for path in ('/', '/en/', '/ranking/', '/en/ranking/'):
        s = re.sub(r'(<loc>https://indie-games-kakurega\.pages\.dev%s</loc>\n\s*<lastmod>)[^<]*' % re.escape(path),
                   lambda m: m[1] + today, s, count=1)
    p.write_text(s, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv')
    ap.add_argument('--from', dest='start', required=True, help='集計開始日 YYYY-MM-DD')
    ap.add_argument('--to', dest='end', required=True, help='集計終了日 YYYY-MM-DD')
    ap.add_argument('--exclude', default='', help='集計から外す作品スラッグ（カンマ区切り）')
    ap.add_argument('--dry-run', action='store_true', help='サイトは変えずに、順位だけ表示する')
    args = ap.parse_args()
    today = datetime.date.today().isoformat()

    counts = read_counts(args.csv)
    for s in filter(None, args.exclude.split(',')):
        counts.pop(s.strip(), None)
    if args.dry_run:
        print('【確認のみ・何も変更していません】')
        for rank, slug, n in ranked(counts, games('ja')):
            print('  %d位 %s（%d）' % (rank, slug, n))
        return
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
    rows = ranked(counts, games('ja'))
    print('書き込みました:')
    for rank, slug, n in rows:
        print('  %d位 %s（%d）' % (rank, slug, n))
    for rel in launch_text(today):
        print('  予告の文言を公開後の言い方に変えました: ' + rel)
    img = ranking_image(rows, args.start, args.end) if rows else None
    if img:
        url = 'https://indie-games-kakurega.pages.dev/assets/ranking-og.jpg?v=' + today.replace('-', '')
        for rel in ('ranking/index.html', 'en/ranking/index.html'):
            set_og_image(rel, url, 1200, 630)
        print('  共有画像を作りました: assets/ranking-og.jpg')
    elif rows:
        print('  Pillow がないので共有画像は作りませんでした（共通の画像のままです）')
    touch_sitemap(today)
    if rows:
        for lang in ('ja', 'en'):
            meta = games(lang)
            lrows = ranked(counts, meta)
            build_archive(lang, lrows, meta, args.start, args.end, sum(n for _, _, n in lrows), bool(img))
            archive_list(lang)
        add_archive_to_sitemap(args.end, today)
        make_thumbs.apply_all()
        print('  過去回ページを作りました: ranking/%s/（日英）' % args.end)
    print('ブラウザでトップとランキングページを確認してから、デプロイしてください。')


if __name__ == '__main__':
    main()
