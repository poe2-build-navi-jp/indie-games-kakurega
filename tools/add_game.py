#!/usr/bin/env python3
"""申請作品をサイトに追加する（日英の作品ページ作成と、各所への登録をまとめて行う）。

使い方（リポジトリのルートで実行。Python 3 の標準ライブラリだけで動きます）:

    1. tools/game-template.json をコピーして、作品の情報を書く（例: tools/new/my-game.json）
    2. 画像を置く
         assets/capsules/<slug>.jpg        横長のカプセル画像（920×430）
         assets/shots/<slug>/main.jpg      メイン画像
         assets/shots/<slug>/shot-1.jpg …  スクリーンショット（JSONの shots の数だけ）
    3. python3 tools/add_game.py tools/new/my-game.json --dry-run   # 確認だけ
       python3 tools/add_game.py tools/new/my-game.json             # 追加する

自動で行うこと:
  - games/<slug>.html と en/games/<slug>.html を作る（構造化データ・OGP込み）
  - トップの注目カルーセルの先頭と、新着・おすすめ一覧の先頭に追加
  - ホラー／脱出・謎解きの棚（shelves の指定どおり）と、ランキング対象一覧に追加
  - 全作品ページの「こちらもおすすめ」をタグの近さで作り直す
  - 一覧ページの ItemList、sitemap.xml、検索候補データを更新
  - 共通OGP画像 assets/og-default.jpg を新しい順に描き直し、一覧用の縮小画像を作る（Pillow がある場合）
取り下げは tools/remove_game.py で行えます。
"""
import argparse, datetime, html, json, pathlib, re, struct, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_thumbs  # noqa: E402
import check_articles  # noqa: E402  # 2026-12-10: <article 欠けの崩れ防止

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = 'https://indie-games-kakurega.pages.dev'
CAROUSEL_MAX = 8      # 注目カルーセルに並べる最大数（古いものから外れる。作品ページや一覧には残る）
RELATED_MAX = 4

SHELF = {
    'horror': {'ja': ('ホラー', '/horror/'), 'en': ('Horror', '/en/horror/')},
    'escape': {'ja': ('脱出・謎解き', '/escape/'), 'en': ('Escape & Mystery', '/en/escape/')},
    'simulation': {'ja': ('シミュレーション', '/simulation/'), 'en': ('Simulation', '/en/simulation/')},
    'roguelike': {'ja': ('ローグライク', '/roguelike/'), 'en': ('Roguelike', '/en/roguelike/')},
    'action': {'ja': ('アクション', '/action/'), 'en': ('Action', '/en/action/')},
    'card': {'ja': ('カードゲーム', '/card/'), 'en': ('Card Games', '/en/card/')},
    'puzzle': {'ja': ('パズル', '/puzzle/'), 'en': ('Puzzle', '/en/puzzle/')},
    'rpg': {'ja': ('RPG', '/rpg/'), 'en': ('RPG', '/en/rpg/')},
    'shooting': {'ja': ('シューティング', '/shooting/'), 'en': ('Shooting', '/en/shooting/')},
}
T = {
    'ja': dict(pre='', site='インディーズゲームの隠れ家', top='トップ', free='無料', slide='作品',
               title='{t}｜インディーズゲームの隠れ家', title_alt='{t}（{a}）｜インディーズゲームの隠れ家',
               desc='{t}（作者：{au}）の紹介ページ。作品の見どころ、プレイ時間、対応言語・スマホ対応の情報と、作者のページへのプレイリンク。',
               author='作者：{au}', meta='作者：{au} ・ {m}', play='▶ 作者のページで遊ぶ',
               play_h='「{t}」をプレイ', play_note='リンク先は作者のサイト（{p}）です。ダウンロード不要で遊べます。',
               credit='画像：作者の配信ページ（{p}）より', shots='スクリーンショット',
               review_h='作品の見どころ', notes_h='遊ぶときのメモ', players_h='プレイヤーレビュー',
               players_p='レビューはまだありません。最初のレビューを書いてみませんか？',
               players_btn='レビューを書く（Googleフォーム）', players_note='いただいたレビューは、運営が確認してからこのページに掲載します。',
               details='作品の詳細', more='こちらもおすすめ', more_sub='タグが近い作品', locale='ja_JP', cur='JPY'),
    'en': dict(pre='/en', site='Indie Games Kakurega', top='Home', free='Free', slide='Game',
               title='{t} — Indie Games Kakurega', title_alt='{t} ({a}) — Indie Games Kakurega',
               desc="{t} by {au} — the game's highlights, play time, language and smartphone support, and a link to play on the developer's page.",
               author='By {au}', meta='By {au} · {m}', play="▶ Play on the developer's page",
               play_h='Play {t}', play_note="The link goes to the developer's page ({p}). No download needed.",
               credit="Images: from the developer's {p} page", shots='Screenshots',
               review_h="Game highlights", notes_h='Notes before you play', players_h='Player reviews',
               players_p='No reviews yet. Why not write the first one?',
               players_btn='Write a review (Google Form)', players_note='Reviews are checked by the editor before they appear on this page.',
               details='Game details', more='More like this', more_sub='Games with similar tags', locale='en_US', cur='USD'),
}
LANG_FIELDS = ['title', 'author', 'short', 'meta', 'tags', 'genre', 'main_alt', 'shot_alts', 'details', 'review']

e = lambda s: html.escape(str(s), quote=True)


def rd(p):
    return (ROOT / p).read_text(encoding='utf-8')


def lang_path(lang, p):
    return p if lang == 'ja' else 'en/' + p


# ---------- 画像サイズ（Pillow 不要） ----------
def image_size(path):
    b = path.read_bytes()
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', b[16:24])
    if b[:2] != b'\xff\xd8':
        raise ValueError('%s はJPEGでもPNGでもありません' % path)
    i = 2
    while i < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        marker = b[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg = struct.unpack('>H', b[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack('>HH', b[i + 5:i + 9])
            return w, h
        i += 2 + seg
    raise ValueError('%s のサイズが読めません' % path)


# ---------- 既存ページからの部品 ----------
def head_tail(lang):
    """favicon から </head> まで（CSS・GAタグ・スクリプト）をトップページからそのまま借りる。"""
    s = rd(lang_path(lang, 'index.html'))
    return s[s.index('<link rel="icon"'):s.index('</head>')]


def header(lang, slug):
    s = rd(lang_path(lang, 'index.html'))
    h = re.search(r'<header class="site-header">.*?</header>', s, re.S)[0]
    h = h.replace(' aria-current="page"', '')
    ja, en = '/games/%s' % slug, '/en/games/%s' % slug
    switch = ('<p class="lang-switch"><a href="%s"%s>日本語</a> / <a href="%s"%s>English</a></p>'
              % (ja, ' aria-current="page"' if lang == 'ja' else '', en, ' aria-current="page"' if lang == 'en' else ''))
    return re.sub(r'<p class="lang-switch">.*?</p>', switch, h, flags=re.S)


def footer(lang, slug):
    s = rd(lang_path(lang, 'index.html'))
    f = re.search(r'<footer class="site-footer">.*?</footer>', s, re.S)[0]
    other = '/games/%s' % slug if lang == 'en' else '/en/games/%s' % slug
    return re.sub(r'<a href="(?:/en/|/)">(English|日本語)</a>', lambda m: '<a href="%s">%s</a>' % (other, m[1]), f)


def review_form_url():
    for p in sorted((ROOT / 'games').glob('*.html')):
        m = re.search(r'href="(https://docs\.google\.com/forms/[^"]+)"', p.read_text(encoding='utf-8'))
        if m:
            return m[1]
    return None


# ---------- 部品の組み立て ----------
def tags_html(tags):
    return '<div class="tag-row">' + ''.join('<span class="tag-chip">%s</span>' % e(t) for t in tags) + '</div>'


def shot_paths(g):
    return ['/assets/shots/%s/main.jpg' % g['slug']] + ['/assets/shots/%s/shot-%d.jpg' % (g['slug'], n)
                                                        for n in range(1, len(g['ja']['shot_alts']) + 1)]


def row_html(g, lang):
    L, t = g[lang], T[lang]
    url = '%s/games/%s' % (t['pre'], g['slug'])
    stat = e(g.get('stat_' + lang) or g['platform'])
    return ('      <article class="game-row" data-shots="%s">\n'
            '        <a class="game-row-thumb" href="%s"><img src="/assets/capsules/%s.jpg" alt="%s" width="920" height="430" loading="lazy"></a>\n'
            '        <div class="game-row-body">\n'
            '          <h3><a href="%s">%s</a></h3>\n'
            '          <p class="game-row-meta">%s</p>\n'
            '          %s\n'
            '          <p class="game-row-desc">%s</p>\n'
            '        </div>\n'
            '        <div class="game-row-side"><span class="price-badge">%s</span><span class="game-row-stat">%s</span></div>\n'
            '      </article>\n') % (
        ','.join(shot_paths(g)[:4]), url, g['slug'], e(L['title']), url, e(L['title']),
        e(t['meta'].format(au=L['author'], m=L['meta'])), tags_html(L['tags']), e(L['short']), t['free'], stat)


def slide_html(g, lang):
    L, t = g[lang], T[lang]
    url = '%s/games/%s' % (t['pre'], g['slug'])
    thumbs = ''.join('<img src="%s" alt="" width="160" height="90" loading="lazy">' % p for p in shot_paths(g)[1:5])
    return ('<article class="main-cap" aria-roledescription="slide" aria-label="%s 0 / 0">\n'
            '<a class="main-cap-art" href="%s"><img src="/assets/capsules/%s.jpg" alt="%s" width="920" height="430"></a>\n'
            '<div class="main-cap-side">\n<h3><a href="%s">%s</a></h3>\n%s'
            '<p class="main-cap-desc">%s</p>\n<p class="main-cap-now">%s</p>\n%s\n<span class="price-badge">%s</span>\n</div>\n</article>\n') % (
        t['slide'], url, g['slug'], e(L['title']), url, e(L['title']),
        ('<div class="main-cap-shots">%s</div>\n' % thumbs) if thumbs else '',
        e(L['short']), '今すぐ遊べる' if lang == 'ja' else 'Play now', tags_html(L['tags'][:4]), t['free'])


def page_html(g, lang, sizes, form_url):
    L, t, slug = g[lang], T[lang], g['slug']
    url = '%s%s/games/%s' % (BASE, t['pre'], slug)
    title = (t['title_alt'] if L.get('title_alt') else t['title']).format(t=L['title'], a=L.get('title_alt', ''))
    desc = t['desc'].format(t=L['title'], au=L['author'])
    shelf_name, shelf_url = SHELF[g['shelves'][0]][lang]
    home = '/' if lang == 'ja' else '/en/'
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': t['top'], 'item': BASE + home},
            {'@type': 'ListItem', 'position': 2, 'name': shelf_name, 'item': BASE + shelf_url},
            {'@type': 'ListItem', 'position': 3, 'name': L['title'], 'item': url}]},
        {'@type': 'VideoGame', 'name': L['title'], 'url': url, 'description': desc,
         'image': BASE + '/assets/shots/%s/main.jpg' % slug, 'genre': L['genre'], 'gamePlatform': 'Web browser',
         'applicationCategory': 'Game', 'operatingSystem': 'Any', 'sameAs': g['play_url'], 'inLanguage': lang,
         'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': t['cur'],
                    'availability': 'https://schema.org/InStock', 'url': g['play_url']},
         'author': {'@type': 'Person', 'name': L['author']}}]}
    paths = shot_paths(g)
    alts = [L['main_alt']] + L['shot_alts']
    w0, h0 = sizes[paths[0]]
    strip = ''
    if len(paths) > 1:
        strip = '<div class="media-strip" aria-label="%s">\n%s\n</div>\n' % (t['shots'], '\n'.join(
            '<a class="media-thumb%s" href="%s"><img src="%s" alt="%s" width="%d" height="%d" loading="lazy"></a>'
            % (' is-active' if k == 0 else '', p, p, '' if k == 0 else e(alts[k]), sizes[p][0], sizes[p][1])
            for k, p in enumerate(paths)))
    details = '\n'.join('<div><dt>%s</dt><dd>%s</dd></div>' % (e(k), e(v)) for k, v in L['details'])
    review = '\n'.join('<p>%s</p>' % e(p) for p in L['review'])
    notes = ('<section class="block">\n<h2>%s</h2>\n<p class="lead">%s</p>\n</section>\n\n' % (t['notes_h'], e(L['notes']))
             if L.get('notes') else '')
    form = ('<p><a class="sub-button" href="%s" target="_blank" rel="noopener">%s</a></p>\n' % (e(form_url), t['players_btn'])
            if form_url else '')
    credit = L.get('credit') or t['credit'].format(p=g.get('platform_' + lang) or ('browser' if lang == 'en' and g['platform'] == 'ブラウザ' else g['platform']))
    return f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="alternate" hreflang="ja" href="{BASE}/games/{slug}">
<link rel="alternate" hreflang="en" href="{BASE}/en/games/{slug}">
<link rel="alternate" hreflang="x-default" href="{BASE}/games/{slug}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{t['site']}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/assets/capsules/{slug}.jpg">
<meta property="og:image:width" content="920">
<meta property="og:image:height" content="430">
<meta property="og:locale" content="{t['locale']}">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=1).replace('</', '<\\/')}
</script>
{head_tail(lang)}</head>
<body>
<a class="skip-link" href="#main">{'本文へスキップ' if lang == 'ja' else 'Skip to main content'}</a>

{header(lang, slug)}

<main id="main" class="wrap">

<p class="breadcrumb"><a href="{home}">{t['top']}</a> ＞ <a href="{shelf_url}">{e(shelf_name)}</a> ＞ {e(L['title'])}</p>

<div class="app-title">
<h1>{e(L['title'])}</h1>
<p class="author">{e(t['author'].format(au=L['author']))}</p>
</div>

<div class="app-top">
<div class="app-media">
<div class="media-main"><img class="media-main-img" src="{paths[0]}" alt="{e(L['main_alt'])}" width="{w0}" height="{h0}"></div>
{strip}<p class="img-credit">{e(credit)}</p>
</div>
<aside class="app-summary">
<img class="app-capsule" src="/assets/capsules/{slug}.jpg" alt="{e(L['title'])}" width="920" height="430">
<p class="app-desc">{e(L['short'])}</p>
<p class="app-meta">{e(t['meta'].format(au=L['author'], m=L['meta']))}</p>
{tags_html(L['tags'])}
</aside>
</div>

<div class="app-body">
<div class="app-main">
<div class="play-box">
<h2>{e(t['play_h'].format(t=L['title']))}</h2>
<div class="play-box-action"><span class="price-badge">{t['free']}</span><a class="play-button" href="{e(g['play_url'])}" target="_blank" rel="noopener">{t['play']}</a></div>
<p class="play-note">{e(t['play_note'].format(p=g.get('platform_' + lang) or ('browser' if lang == 'en' and g['platform'] == 'ブラウザ' else g['platform'])))}</p>
</div>

<section class="block">
<h2>{t['review_h']}</h2>
<div class="review-box">
{review}
</div>
</section>

{notes}<section class="block">
<h2>{t['players_h']}</h2>
<p class="lead">{t['players_p']}</p>
{form}<p class="play-note">{t['players_note']}</p>
</section>
</div>

<aside class="app-side">
<div class="side-box">
<h2>{t['details']}</h2>
<dl class="info-list">
{details}
</dl>
</div>
<div class="side-box">
<h2>{t['more']}<span class="sub">{t['more_sub']}</span></h2>
<div class="rel-list">
</div>
</div>
</aside>
</div>

</main>

{footer(lang, slug)}

</body>
</html>
'''


# ---------- 既存ページへの登録 ----------
def prepend_row(s, row):
    i = s.index('<div class="game-rows">') + len('<div class="game-rows">\n')
    return s[:i] + row + s[i:]


TOP_MAX = 12  # トップの新着は12件まで（2026-12-26 スリム化）


def trim_top(s):
    rows = list(re.finditer(r'      <article class="game-row".*?</article>\n', s, re.S))
    for r in reversed(rows[TOP_MAX:]):
        s = s[:r.start()] + s[r.end():]
    return s


def add_slide(s, slide, lang):
    # トップにカルーセルがない場合は何もしない（2026-12-26 スリム化で撤去）
    m = re.search(r'<div class="carousel-track">\n', s)
    if not m:
        return trim_top(s)
    s = s[:m.end()] + slide + s[m.end():]
    caps = list(re.finditer(r'<article class="main-cap".*?</article>\n', s, re.S))
    for c in reversed(caps[CAROUSEL_MAX:]):
        s = s[:c.start()] + s[c.end():]
    caps = list(re.finditer(r'(<article class="main-cap" aria-roledescription="slide" aria-label="\S+ )\d+ / \d+(")', s))
    for k, c in reversed(list(enumerate(caps, 1))):
        s = s[:c.start()] + c[1] + '%d / %d' % (k, len(caps)) + c[2] + s[c.end():]
    return fix_carousel_lazy(s)


def fix_carousel_lazy(s):
    """カルーセルの1枚目の画像だけすぐ読み込み、2枚目以降は遅延読み込みにする。"""
    first = True
    def lazy(m):
        nonlocal first
        tag = m[0].replace(' loading="lazy"', '')
        if first:
            first = False
            return tag
        return tag[:-1] + ' loading="lazy">'
    return re.sub(r'<a class="main-cap-art" href="[^"]+"><img [^>]+>', lazy, s)


def fix_itemlist(s):
    def rebuild(m):
        data = json.loads(m[1])
        if data.get('@type') != 'ItemList':
            return m[0]
        urls = []
        for h in re.findall(r'<h3><a href="(/(?:en/)?games/[a-z0-9-]+)">', s):
            if BASE + h not in urls:
                urls.append(BASE + h)
        data['itemListElement'] = [{'@type': 'ListItem', 'position': n, 'url': u} for n, u in enumerate(urls, 1)]
        return '<script type="application/ld+json">\n%s\n</script>' % json.dumps(data, ensure_ascii=False, indent=1)
    return re.sub(r'<script type="application/ld\+json">\n(.*?)\n</script>', rebuild, s, flags=re.S)


def all_games(lang, top_html):
    out = []
    for row in re.findall(r'<article class="game-row".*?</article>', top_html, re.S):
        slug = re.search(r'/games/([a-z0-9-]+)', row)[1]
        if slug in [x[0] for x in out]:
            continue
        out.append((slug, re.search(r'<h3><a[^>]*>(.*?)</a>', row, re.S)[1],
                    re.findall(r'<span class="tag-chip">(.*?)</span>', row)))
    return out


def rebuild_related(lang, games, files):
    t = T[lang]
    for slug, _, tags in games:
        p = lang_path(lang, 'games/%s.html' % slug)
        s = files.get(p) or rd(p)
        others = sorted((g for g in games if g[0] != slug), key=lambda g: -len(set(g[2]) & set(tags)))[:RELATED_MAX]
        items = '\n'.join('<a class="rel-item" href="%s/games/%s"><img src="/assets/capsules/%s.jpg" alt="" width="920" height="430" loading="lazy">'
                          '<span class="rel-title">%s</span><span class="price-badge">%s</span></a>'
                          % (t['pre'], o[0], o[0], o[1], t['free']) for o in others)
        s2 = re.sub(r'(<div class="rel-list">\n).*?(</div>\n</div>\n</aside>)', lambda m: m[1] + (items + '\n' if items else '') + m[2],
                    s, count=1, flags=re.S)
        if s2 != s:
            files[p] = s2


def redraw_og(order):
    og = ROOT / 'assets/og-default.jpg'
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return 'Pillow が入っていないため assets/og-default.jpg は描き直していません（なくても動作に問題はありません）'
    im = Image.open(og).convert('RGB')
    d = ImageDraw.Draw(im)
    d.rectangle([0, 262, im.width, im.height], fill='#171a21')
    tw, th, gap = 344, 161, 24
    slugs = [s for s in order if (ROOT / ('assets/capsules/%s.jpg' % s)).exists()][:5]
    rows = {0: [], 1: [1], 2: [2], 3: [3], 4: [2, 2], 5: [3, 2]}[len(slugs)]
    top = 262 + (im.height - 262 - (len(rows) * th + (len(rows) - 1) * 19)) // 2
    pos = []
    for k, n in enumerate(rows):
        left = (im.width - (n * tw + (n - 1) * gap)) // 2
        pos += [(left + c * (tw + gap), top + k * (th + 19)) for c in range(n)]
    for slug, (x, y) in zip(slugs, pos):
        c = Image.open(ROOT / ('assets/capsules/%s.jpg' % slug)).convert('RGB').resize((tw, th), Image.LANCZOS)
        im.paste(c, (x, y))
        d.rectangle([x - 1, y - 1, x + tw, y + th], outline='#3a4a5c')
    im.save(og, quality=85, optimize=True)
    return 'assets/og-default.jpg を新しい順に描き直しました'


# ---------- 入力チェック ----------
def load(path):
    try:
        g = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    except json.JSONDecodeError as err:
        sys.exit('JSONの書き方に誤りがあります（%d行目）: %s' % (err.lineno, err.msg))
    errs = []
    slug = g.get('slug', '')
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
        errs.append('slug は半角英小文字・数字・ハイフンだけにしてください（例: my-game）')
    if (ROOT / ('games/%s.html' % slug)).exists():
        errs.append('games/%s.html はもうあります。別の slug にするか、先に tools/remove_game.py で取り下げてください' % slug)
    for k in ('play_url', 'platform', 'shelves'):
        if not g.get(k):
            errs.append('%s が空です' % k)
    if not str(g.get('play_url', '')).startswith('https://'):
        errs.append('play_url は https:// で始まるURLにしてください')
    for sh in g.get('shelves', []):
        if sh not in SHELF:
            errs.append('shelves に使えるのは %s です（%s は不可）' % (' / '.join(SHELF), sh))
    for lang in ('ja', 'en'):
        L = g.get(lang) or {}
        for k in LANG_FIELDS:
            if not L.get(k):
                errs.append('%s.%s が空です' % (lang, k))
        if not all(isinstance(x, list) and len(x) == 2 for x in L.get('details', [])):
            errs.append('%s.details は ["項目名", "内容"] の組を並べてください' % lang)
    if len(g.get('ja', {}).get('shot_alts', [])) != len(g.get('en', {}).get('shot_alts', [])):
        errs.append('ja.shot_alts と en.shot_alts の数をそろえてください（スクリーンショットの枚数）')
    sizes = {}
    if not errs:
        need = ['/assets/capsules/%s.jpg' % slug] + shot_paths(g)
        for p in need:
            f = ROOT / p.lstrip('/')
            if not f.exists():
                errs.append('画像がありません: %s' % p.lstrip('/'))
                continue
            try:
                sizes[p] = image_size(f)
            except ValueError as err:
                errs.append(str(err))
        cap = sizes.get('/assets/capsules/%s.jpg' % slug)
        if cap and abs(cap[0] / cap[1] - 920 / 430) > 0.05:
            errs.append('カプセル画像は 920×430 の比率にしてください（今は %d×%d）' % cap)
    if errs:
        sys.exit('追加できませんでした。次の点を直してください:\n  - ' + '\n  - '.join(errs))
    return g, sizes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('json', help='作品情報のJSON（tools/game-template.json をコピーして書く）')
    ap.add_argument('--dry-run', action='store_true', help='変更せず、何が変わるかだけ表示する')
    args = ap.parse_args()

    g, sizes = load(args.json)
    slug = g['slug']
    form_url = review_form_url()
    files = {}   # 相対パス -> 新しい中身

    for lang in ('ja', 'en'):
        files[lang_path(lang, 'games/%s.html' % slug)] = page_html(g, lang, sizes, form_url)
        row = row_html(g, lang)
        top = lang_path(lang, 'index.html')
        s = prepend_row(rd(top), row)
        files[top] = add_slide(s, slide_html(g, lang), lang)
        targets = [lang_path(lang, 'ranking/index.html')] + [lang_path(lang, '%s/index.html' % sh) for sh in g['shelves']]
        for p in targets:
            s = files.get(p) or rd(p)
            if '<div class="game-rows">' not in s:
                print('  ※ %s に一覧がないので追加していません。手で確認してください' % p)
                continue
            files[p] = fix_itemlist(prepend_row(s, row))
        rebuild_related(lang, all_games(lang, files[top]), files)

    today = datetime.date.today().isoformat()
    sm = rd('sitemap.xml')
    entry = ''.join('  <url>\n    <loc>%s%s/games/%s</loc>\n    <lastmod>%s</lastmod>\n'
                    '    <xhtml:link rel="alternate" hreflang="ja" href="%s/games/%s"/>\n'
                    '    <xhtml:link rel="alternate" hreflang="en" href="%s/en/games/%s"/>\n  </url>\n'
                    % (BASE, pre, slug, today, BASE, slug, BASE, slug) for pre in ('', '/en'))
    files['sitemap.xml'] = sm.replace('</urlset>', entry + '</urlset>')

    idx = json.loads(rd('assets/search-index.json'))
    for lang in ('ja', 'en'):
        idx[lang].insert(0, {'t': g[lang]['title'], 'u': '%s/games/%s' % (T[lang]['pre'], slug),
                             'i': '/assets/capsules/%s.jpg' % slug, 'k': ' '.join(g[lang]['tags'])})
    files['assets/search-index.json'] = json.dumps(idx, ensure_ascii=False, indent=1) + '\n'

    print(('【確認のみ・何も変更していません】\n' if args.dry_run else '') + '■ %s' % slug)
    for p in sorted(files):
        print('  %s %s' % ('作成' if not (ROOT / p).exists() else '更新', p))
        if not args.dry_run:
            (ROOT / p).write_text(files[p], encoding='utf-8')
    if not args.dry_run:
        try:
            print('■ 縮小画像\n  %d 枚作りました' % make_thumbs.generate())
        except ImportError:
            print('■ 縮小画像\n  Pillow がないので作りませんでした（元の画像のまま表示されます。あとで tools/make_thumbs.py を実行できます）')
        make_thumbs.apply_all()
        order = [x[0] for x in all_games('ja', files['index.html'])]
        print('■ 共通OGP画像\n  ' + redraw_og(order))
        # 2026-12-10 の <article 欠け崩れの再発防止：書き込み後に全 HTML を検査する。
        # 失敗したらデプロイせず、原因を直してから add_game.py を再実行する。
        if check_articles.main() != 0:
            sys.exit('article タグ検査に失敗しました。デプロイしないでください。')
        print('完了しました。作品ページを開いて表示を確認してから、デプロイしてください。')
        print('ジャンルページの説明文（「掲載作品はまだ1本だけです」など）は自動では変わらないので、必要なら手で直してください。')


if __name__ == '__main__':
    main()
