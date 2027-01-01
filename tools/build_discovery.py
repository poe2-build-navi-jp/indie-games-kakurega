#!/usr/bin/env python3
"""検索・絞り込み／似た作品3件／開発者ページ／ランキング過去回／英語版同期を生成する。

使い方（site/ で実行）: python3 tools/build_discovery.py
何度実行しても同じ結果になる（冪等）。
"""
import hashlib, html, json, pathlib, re, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = 'https://indie-games-kakurega.pages.dev'
GENRES = [('horror', 'ホラー', 'Horror'), ('escape', '脱出・謎解き', 'Escape & Mystery'),
          ('simulation', 'シミュレーション', 'Simulation'), ('rpg', 'RPG', 'RPG'),
          ('action', 'アクション', 'Action'), ('puzzle', 'パズル', 'Puzzle'),
          ('shooting', 'シューティング', 'Shooting'), ('roguelike', 'ローグライク', 'Roguelike'),
          ('card', 'カードゲーム', 'Card Games')]
PLATFORMS = [('browser', 'ブラウザ', 'Browser', ['ブラウザ', 'Browser']),
             ('windows', 'Windows', 'Windows', ['Windows']),
             ('ios', 'iOS', 'iOS', ['iOS', 'iPhone', 'App Store']),
             ('android', 'Android', 'Android', ['Android', 'Google Play']),
             ('steam', 'Steam', 'Steam', ['Steam']),
             ('itch', 'itch.io', 'itch.io', ['itch.io']),
             ('mobile', 'スマホ対応', 'Mobile OK', ['スマホ', 'Mobile', 'Smartphone'])]


def text(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s or '')).strip()


def esc(s):
    return html.escape(s or '', quote=True)


def parse_rows(lang):
    f = ROOT / ('ranking/index.html' if lang == 'ja' else 'en/ranking/index.html')
    s = f.read_text(encoding='utf-8')
    out, order = {}, []
    for row in re.findall(r'<article class="game-row".*?</article>', s, re.S):
        slug = re.search(r'/games/([a-z0-9-]+)', row)[1]
        if slug in out:
            continue
        order.append(slug)
        out[slug] = dict(
            slug=slug,
            title=text(re.search(r'<h3><a[^>]*>(.*?)</a>', row, re.S)[1]),
            meta=text(re.search(r'game-row-meta">(.*?)</p>', row, re.S)[1]),
            tags=[text(t) for t in re.findall(r'tag-chip">(.*?)</span>', row)],
            desc=text(re.search(r'game-row-desc">(.*?)</p>', row, re.S)[1]),
            badge=text(re.search(r'price-badge">(.*?)</span>', row)[1]),
            img=f'/assets/capsules/small/{slug}.jpg',
        )
    return out, order


def author_of(lang, slug):
    f = ROOT / ('games' if lang == 'ja' else 'en/games') / f'{slug}.html'
    s = f.read_text(encoding='utf-8')
    m = re.search(r'<p class="author">(.*?)</p>', s, re.S)
    a = text(m[1]) if m else ''
    return re.sub(r'^(作者：|By |Developer: )', '', a).strip()


def genre_map():
    m = collections.defaultdict(list)
    for key, _, _ in GENRES:
        s = (ROOT / key / 'index.html').read_text(encoding='utf-8')
        for slug in set(re.findall(r'href="/games/([a-z0-9-]+)"', s)):
            m[slug].append(key)
    return m


def price_cat(badge, tags):
    b = badge.lower()
    if any(x in badge for x in ['無料', 'Free']) or '無料' in tags or 'Free' in tags:
        return 'free'
    if '有料' in badge or 'Paid' in badge or '¥' in badge or '$' in badge:
        return 'paid'
    return 'unknown'


def platforms_of(g):
    hay = g['meta'] + ' ' + ' '.join(g['tags'])
    return [key for key, _, _, kws in PLATFORMS if any(k in hay for k in kws)]


JA, ORDER = parse_rows('ja')
EN, _ = parse_rows('en')
GMAP = genre_map()
for lang, data in [('ja', JA), ('en', EN)]:
    for slug, g in data.items():
        g['author'] = author_of(lang, slug)
        g['genres'] = GMAP.get(slug, [])
        g['platforms'] = platforms_of(g)
        g['price'] = price_cat(g['badge'], g['tags'])
        g['url'] = f"/games/{slug}" if lang == 'ja' else f"/en/games/{slug}"

# 開発者（日本語作者名を正とし、2作品以上）
by_author = collections.defaultdict(list)
for slug in ORDER:
    by_author[JA[slug]['author']].append(slug)
DEVS = {a: slugs for a, slugs in by_author.items() if len(slugs) >= 2 and a}


def dev_slug(author):
    ascii_slug = re.sub(r'[^a-z0-9]+', '-', author.lower()).strip('-')
    if ascii_slug and len(ascii_slug) >= 3 and all(ord(c) < 128 for c in author):
        return ascii_slug
    return 'dev-' + hashlib.sha1(author.encode()).hexdigest()[:8]


DEV_SLUG = {a: dev_slug(a) for a in DEVS}
# 英語表示名は、その作者の英語ページで最頻の作者名
DEV_EN_NAME = {}
for a, slugs in DEVS.items():
    names = collections.Counter(EN[s]['author'] for s in slugs)
    DEV_EN_NAME[a] = names.most_common(1)[0][0] or a


def shell(lang, path_ja, path_en, title, desc, main):
    """既存ランキングページの head/header/footer を借りて1ページ作る。"""
    src = (ROOT / ('ranking/index.html' if lang == 'ja' else 'en/ranking/index.html')).read_text(encoding='utf-8')
    head = src.split('<main id="main"')[0]
    footer = '</main>\n' + src.split('</main>', 1)[1]
    path = path_ja if lang == 'ja' else path_en
    head = re.sub(r'<title>.*?</title>', f'<title>{esc(title)}</title>', head, flags=re.S)
    head = re.sub(r'(<meta name="description" content=").*?(">)', r'\g<1>' + esc(desc) + r'\g<2>', head, flags=re.S)
    head = re.sub(r'(<link rel="alternate" hreflang="ja" href=").*?(">)', r'\g<1>' + BASE + path_ja + r'\g<2>', head)
    head = re.sub(r'(<link rel="alternate" hreflang="en" href=").*?(">)', r'\g<1>' + BASE + path_en + r'\g<2>', head)
    head = re.sub(r'(<link rel="alternate" hreflang="x-default" href=").*?(">)', r'\g<1>' + BASE + path_ja + r'\g<2>', head)
    head = re.sub(r'(<link rel="canonical" href=").*?(">)', r'\g<1>' + BASE + path + r'\g<2>', head)
    head = re.sub(r'(<meta property="og:title" content=").*?(">)', r'\g<1>' + esc(title) + r'\g<2>', head, flags=re.S)
    head = re.sub(r'(<meta property="og:description" content=").*?(">)', r'\g<1>' + esc(desc) + r'\g<2>', head, flags=re.S)
    head = re.sub(r'(<meta property="og:url" content=").*?(">)', r'\g<1>' + BASE + path + r'\g<2>', head)
    # 構造化データ（ランキング用ItemList等）は落とす
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\n', '', head, flags=re.S)
    # 言語切替リンクをこのページへ
    if lang == 'ja':
        switch = f'<p class="lang-switch"><a href="{path_ja}" aria-current="page">日本語</a> / <a href="{path_en}">English</a></p>'
    else:
        switch = f'<p class="lang-switch"><a href="{path_ja}">日本語</a> / <a href="{path_en}" aria-current="page">English</a></p>'
    head = re.sub(r'<p class="lang-switch">.*?</p>', switch, head, count=1, flags=re.S)
    # ナビの現在地表示は新規ページでは外す
    head = head.replace(' aria-current="page">ランキング<', '>ランキング<').replace(' aria-current="page">Ranking<', '>Ranking<')
    if lang == 'ja':
        footer = footer.replace('<a href="/en/ranking/">English</a>', f'<a href="{path_en}">English</a>')
    else:
        footer = footer.replace('<a href="/ranking/">日本語</a>', f'<a href="{path_ja}">日本語</a>')
    return head + '<main id="main" class="wrap">\n' + main + '\n' + footer


def write_page(rel, content):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')


def game_card(lang, slug):
    g = (JA if lang == 'ja' else EN)[slug]
    tags = ''.join(f'<span class="tag-chip">{esc(t)}</span>' for t in g['tags'][:5])
    return (f'<article class="game-row"><a class="game-row-thumb" href="{g["url"]}">'
            f'<img src="{g["img"]}" alt="{esc(g["title"])}" width="920" height="430" loading="lazy"></a>'
            f'<div class="game-row-body"><h3><a href="{g["url"]}">{esc(g["title"])}</a></h3>'
            f'<p class="game-row-meta">{esc(g["meta"])}</p><div class="tag-row">{tags}</div>'
            f'<p class="game-row-desc">{esc(g["desc"])}</p></div>'
            f'<div class="game-row-side"><span class="price-badge">{esc(g["badge"])}</span></div></article>')


# ---------- 1. 検索・絞り込み ----------
def search_page(lang):
    data = JA if lang == 'ja' else EN
    items = [dict(t=data[s]['title'], u=data[s]['url'], i=data[s]['img'], a=data[s]['author'],
                  m=data[s]['meta'], d=data[s]['desc'], tags=data[s]['tags'], badge=data[s]['badge'],
                  genres=data[s]['genres'], platforms=data[s]['platforms'], price=data[s]['price'])
             for s in ORDER]
    genre_opts = ''.join(f'<option value="{k}">{esc(ja if lang == "ja" else en)}</option>' for k, ja, en in GENRES)
    plat_opts = ''.join(f'<option value="{k}">{esc(ja if lang == "ja" else en)}</option>' for k, ja, en, _ in PLATFORMS)
    if lang == 'ja':
        title = '作品を探す｜ジャンル・プラットフォーム・無料／有料で絞り込み｜インディーズゲームの隠れ家'
        desc = '掲載113作品を、ジャンル・プラットフォーム（ブラウザ／Windows／iOS／Android／Steam／itch.io／スマホ対応）・無料／有料で絞り込んで探せるページです。'
        h1, lead = '作品を探す', '掲載113作品を、ジャンル・プラットフォーム・無料／有料で絞り込めます。作品名や作者名でも検索できます。'
        labels = ('キーワード', 'ジャンル', 'プラットフォーム', '価格', 'すべて', '無料', '有料', '未確認', '絞り込みをリセット', '作品名・作者名・タグ')
        count_suffix = '作品'
    else:
        title = 'Find a game | Filter by genre, platform, free / paid | Indie Games Kakurega'
        desc = 'Filter all 113 listed games by genre, platform (browser / Windows / iOS / Android / Steam / itch.io / mobile) and free or paid.'
        h1, lead = 'Find a game', 'Filter all 113 listed games by genre, platform, and free or paid. You can also search by title or developer.'
        labels = ('Keyword', 'Genre', 'Platform', 'Price', 'All', 'Free', 'Paid', 'Unconfirmed', 'Reset filters', 'Title, developer, tags')
        count_suffix = 'games'
    main = f'''<p class="breadcrumb"><a href="{'/' if lang=='ja' else '/en/'}">{'トップ' if lang=='ja' else 'Top'}</a> ＞ {h1}</p>
<h1>{h1}</h1>
<p class="lead">{lead}</p>
<section class="block">
<div class="filter-bar">
<label>{labels[0]}<input type="search" id="f-q" placeholder="{labels[9]}" autocomplete="off"></label>
<label>{labels[1]}<select id="f-genre"><option value="">{labels[4]}</option>{genre_opts}</select></label>
<label>{labels[2]}<select id="f-platform"><option value="">{labels[4]}</option>{plat_opts}</select></label>
<label>{labels[3]}<select id="f-price"><option value="">{labels[4]}</option><option value="free">{labels[5]}</option><option value="paid">{labels[6]}</option><option value="unknown">{labels[7]}</option></select></label>
<button type="button" class="sub-button" id="f-reset">{labels[8]}</button>
</div>
<p class="filter-count" id="f-count" aria-live="polite"></p>
<div class="game-rows" id="f-results"></div>
</section>
<script>
var GAMES={json.dumps(items, ensure_ascii=False)};
var q=document.getElementById('f-q'),genre=document.getElementById('f-genre'),platform=document.getElementById('f-platform'),price=document.getElementById('f-price'),box=document.getElementById('f-results'),count=document.getElementById('f-count');
function el(tag,cls,text){{var e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e;}}
function render(){{
 var kw=q.value.trim().toLowerCase(),n=0;box.textContent='';
 GAMES.forEach(function(g){{
  if(genre.value&&g.genres.indexOf(genre.value)<0)return;
  if(platform.value&&g.platforms.indexOf(platform.value)<0)return;
  if(price.value&&g.price!==price.value)return;
  if(kw&&(g.t+' '+g.a+' '+g.tags.join(' ')+' '+g.d).toLowerCase().indexOf(kw)<0)return;
  n++;
  var art=el('article','game-row'),a=el('a','game-row-thumb');a.href=g.u;
  var img=el('img');img.src=g.i;img.alt=g.t;img.width=920;img.height=430;img.loading='lazy';a.appendChild(img);art.appendChild(a);
  var body=el('div','game-row-body'),h=el('h3'),link=el('a','',g.t);link.href=g.u;h.appendChild(link);body.appendChild(h);
  body.appendChild(el('p','game-row-meta',g.m));
  var tr=el('div','tag-row');g.tags.slice(0,5).forEach(function(t){{tr.appendChild(el('span','tag-chip',t));}});body.appendChild(tr);
  body.appendChild(el('p','game-row-desc',g.d));art.appendChild(body);
  var side=el('div','game-row-side');side.appendChild(el('span','price-badge',g.badge));art.appendChild(side);
  box.appendChild(art);
 }});
 count.textContent=n+' {count_suffix}';
}}
[q,genre,platform,price].forEach(function(e){{e.addEventListener('input',render);e.addEventListener('change',render);}});
document.getElementById('f-reset').addEventListener('click',function(){{q.value='';genre.value='';platform.value='';price.value='';render();}});
render();
</script>'''
    return shell(lang, '/search/', '/en/search/', title, desc, main)


write_page('search/index.html', search_page('ja'))
write_page('en/search/index.html', search_page('en'))

# トップに「作品を探す」導線（日英）
for rel, label, href in [('index.html', '作品を探す（絞り込み）', '/search/'),
                         ('en/index.html', 'Find a game (filters)', '/en/search/')]:
    p = ROOT / rel
    s = p.read_text(encoding='utf-8')
    if href not in s:
        s = s.replace('<div class="hero-cta">', f'<div class="hero-cta">\n      <a class="sub-button" href="{href}">{label}</a>', 1)
        p.write_text(s, encoding='utf-8')

# ---------- 2. 似た作品3件 ----------
def similar(slug):
    base = set(JA[slug]['tags'])
    scored = []
    for other in ORDER:
        if other == slug:
            continue
        score = len(base & set(JA[other]['tags'])) * 2
        score += len(set(JA[slug]['genres']) & set(JA[other]['genres'])) * 3
        if JA[other]['author'] == JA[slug]['author']:
            score += 2
        scored.append((-score, ORDER.index(other), other))
    return [s for _, _, s in sorted(scored)[:3]]


for lang in ('ja', 'en'):
    data = JA if lang == 'ja' else EN
    for slug in ORDER:
        p = ROOT / ('games' if lang == 'ja' else 'en/games') / f'{slug}.html'
        s = p.read_text(encoding='utf-8')
        items = '\n'.join(
            f'<a class="rel-item" href="{data[o]["url"]}"><img src="{data[o]["img"]}" alt="" width="920" height="430" loading="lazy">'
            f'<span class="rel-title">{esc(data[o]["title"])}</span><span class="price-badge">{esc(data[o]["badge"])}</span></a>'
            for o in similar(slug))
        heading = '似た作品<span class="sub">タグ・ジャンルが近い3作品</span>' if lang == 'ja' else 'Similar games<span class="sub">3 games with close tags and genres</span>'
        s2 = re.sub(r'<h2>(?:こちらもおすすめ|More like this|You may also like|Similar games).*?</h2>\s*<div class="rel-list">.*?</div>',
                    f'<h2>{heading}</h2>\n<div class="rel-list">\n{items}\n</div>', s, count=1, flags=re.S)
        if s2 != s:
            p.write_text(s2, encoding='utf-8')

# ---------- 3. 掲載開発者ページ ----------
devs_sorted = sorted(DEVS.items(), key=lambda kv: (-len(kv[1]), kv[0]))
for lang in ('ja', 'en'):
    pre = '' if lang == 'ja' else 'en/'
    # 一覧
    lis = ''.join(
        f'<li><a href="/{pre}developers/{DEV_SLUG[a]}/">{esc(a if lang == "ja" else DEV_EN_NAME[a])}</a>'
        f'<span class="dev-count">{len(slugs)}{"作品" if lang == "ja" else " games"}</span></li>'
        for a, slugs in devs_sorted)
    if lang == 'ja':
        title = '掲載開発者一覧｜インディーズゲームの隠れ家'
        desc = 'インディーズゲームの隠れ家に2作品以上掲載している開発者の一覧です。作者ごとに、掲載作品をまとめて見られます。'
        main = (f'<p class="breadcrumb"><a href="/">トップ</a> ＞ 掲載開発者</p>\n<h1>掲載開発者</h1>\n'
                f'<p class="lead">当サイトに2作品以上掲載している開発者の一覧です。作者名を選ぶと、その作者の掲載作品をまとめて見られます。</p>\n'
                f'<section class="block"><ul class="dev-list">{lis}</ul></section>')
    else:
        title = 'Developers | Indie Games Kakurega'
        desc = 'Developers with two or more games listed on Indie Games Kakurega. Browse each developer\'s listed games together.'
        main = (f'<p class="breadcrumb"><a href="/en/">Top</a> &gt; Developers</p>\n<h1>Developers</h1>\n'
                f'<p class="lead">Developers with two or more games listed here. Pick a name to see all of their listed games together.</p>\n'
                f'<section class="block"><ul class="dev-list">{lis}</ul></section>')
    write_page(f'{pre}developers/index.html', shell(lang, '/developers/', '/en/developers/', title, desc, main))
    # 個別
    for author, slugs in devs_sorted:
        name = author if lang == 'ja' else DEV_EN_NAME[author]
        cards = '\n'.join(game_card(lang, s) for s in slugs)
        if lang == 'ja':
            title = f'{name}の掲載作品｜インディーズゲームの隠れ家'
            desc = f'{name}さんの、インディーズゲームの隠れ家への掲載作品{len(slugs)}作品の一覧です。'
            main = (f'<p class="breadcrumb"><a href="/">トップ</a> ＞ <a href="/developers/">掲載開発者</a> ＞ {esc(name)}</p>\n'
                    f'<h1>{esc(name)}</h1>\n<p class="lead">掲載作品 {len(slugs)}作品</p>\n'
                    f'<section class="block"><div class="game-rows">{cards}</div></section>')
        else:
            title = f'Games by {name} | Indie Games Kakurega'
            desc = f'{len(slugs)} games by {name} listed on Indie Games Kakurega.'
            main = (f'<p class="breadcrumb"><a href="/en/">Top</a> &gt; <a href="/en/developers/">Developers</a> &gt; {esc(name)}</p>\n'
                    f'<h1>{esc(name)}</h1>\n<p class="lead">{len(slugs)} listed games</p>\n'
                    f'<section class="block"><div class="game-rows">{cards}</div></section>')
        write_page(f'{pre}developers/{DEV_SLUG[author]}/index.html',
                   shell(lang, f'/developers/{DEV_SLUG[author]}/', f'/en/developers/{DEV_SLUG[author]}/', title, desc, main))

# 作品ページの作者名から開発者ページへ（2作品以上の作者のみ）
for slug in ORDER:
    author = JA[slug]['author']
    if author not in DEVS:
        continue
    for lang in ('ja', 'en'):
        p = ROOT / ('games' if lang == 'ja' else 'en/games') / f'{slug}.html'
        s = p.read_text(encoding='utf-8')
        if '/developers/' in s:
            continue
        pre = '' if lang == 'ja' else 'en/'
        s2 = re.sub(r'(<p class="author">(?:作者：|By |Developer: ))(.*?)(</p>)',
                    lambda m: m[1] + f'<a href="/{pre}developers/{DEV_SLUG[author]}/">{m[2]}</a>' + m[3],
                    s, count=1, flags=re.S)
        if s2 != s:
            p.write_text(s2, encoding='utf-8')

# ---------- 4. ランキング週次アーカイブ ----------
WEEKS = [('2026-12-20', '2026年12月14日〜12月20日', 'December 14–20, 2026', 'zero')]
for lang in ('ja', 'en'):
    pre = '' if lang == 'ja' else 'en/'
    lis = ''.join(
        f'<li><a href="/{pre}ranking/{end}/">{esc(ja if lang == "ja" else en)}</a>'
        f'<span class="dev-count">{"計測なし（プレイ開始0件）" if lang == "ja" else "No plays recorded"}</span></li>'
        for end, ja, en, _ in WEEKS)
    if lang == 'ja':
        title = '週間ランキング過去回｜インディーズゲームの隠れ家'
        desc = 'インディーズゲームの隠れ家の週間ランキングの過去回一覧です。週ごとに集計結果を残しています。'
        main = (f'<p class="breadcrumb"><a href="/">トップ</a> ＞ <a href="/ranking/">週間ランキング</a> ＞ 過去回</p>\n'
                f'<h1>週間ランキング過去回</h1>\n<p class="lead">週ごとの集計結果を、ここに残していきます。計測できたプレイ開始がなかった週は、順位表を作らず「計測なし」として記録します。</p>\n'
                f'<section class="block"><ul class="dev-list">{lis}</ul></section>')
    else:
        title = 'Weekly Ranking Archive | Indie Games Kakurega'
        desc = 'Past weeks of the Indie Games Kakurega weekly ranking.'
        main = (f'<p class="breadcrumb"><a href="/en/">Top</a> &gt; <a href="/en/ranking/">Weekly Ranking</a> &gt; Archive</p>\n'
                f'<h1>Weekly Ranking Archive</h1>\n<p class="lead">Each week\'s results are kept here. Weeks with no recorded play starts are recorded as "no plays recorded" without a ranking table.</p>\n'
                f'<section class="block"><ul class="dev-list">{lis}</ul></section>')
    write_page(f'{pre}ranking/archive/index.html', shell(lang, '/ranking/archive/', '/en/ranking/archive/', title, desc, main))
    for end, ja, en, kind in WEEKS:
        if lang == 'ja':
            title = f'週間ランキング {ja}｜インディーズゲームの隠れ家'
            desc = f'{ja}の週間ランキングです。この週は計測できたプレイ開始がありませんでした。'
            main = (f'<p class="breadcrumb"><a href="/">トップ</a> ＞ <a href="/ranking/">週間ランキング</a> ＞ <a href="/ranking/archive/">過去回</a> ＞ {ja}</p>\n'
                    f'<h1>週間ランキング<span class="sub">集計期間：{ja}</span></h1>\n'
                    f'<section class="block"><div class="empty-box"><span class="big">この週はプレイ開始が記録されませんでした</span>'
                    f'{ja}の週は、計測できたプレイ開始（「遊ぶ」ボタンのクリック数）がありませんでした。順位表は作らず、0件は0件として記録しています。</div></section>')
        else:
            title = f'Weekly Ranking {en} | Indie Games Kakurega'
            desc = f'Weekly ranking for {en}. No play starts were recorded this week.'
            main = (f'<p class="breadcrumb"><a href="/en/">Top</a> &gt; <a href="/en/ranking/">Weekly Ranking</a> &gt; <a href="/en/ranking/archive/">Archive</a> &gt; {en}</p>\n'
                    f'<h1>Weekly Ranking<span class="sub">Counting period: {en}</span></h1>\n'
                    f'<section class="block"><div class="empty-box"><span class="big">No plays were recorded this week</span>'
                    f'For the week of {en}, no play starts (Play-button clicks) were recorded. We do not publish a ranking table for a zero week; zero is recorded as zero.</div></section>')
        write_page(f'{pre}ranking/{end}/index.html', shell(lang, f'/ranking/{end}/', f'/en/ranking/{end}/', title, desc, main))

# ランキングページから過去回へ
for rel, href, label, body in [
        ('ranking/index.html', '/ranking/archive/', '過去のランキング',
         '週ごとの集計結果は<a href="/ranking/archive/">過去回一覧</a>に残しています。'),
        ('en/ranking/index.html', '/en/ranking/archive/', 'Past rankings',
         'Each week\'s results are kept in the <a href="/en/ranking/archive/">ranking archive</a>.')]:
    p = ROOT / rel
    s = p.read_text(encoding='utf-8')
    if 'ranking/archive' not in s:
        sec = f'<section class="block" id="rank-archive">\n<h2>{label}</h2>\n<p class="rank-prev">{body}</p>\n</section>\n\n'
        s = s.replace('<section class="block">\n<h2>集計方法', sec + '<section class="block">\n<h2>集計方法', 1)
        s = s.replace('<section class="block">\n<h2>How we count', sec + '<section class="block">\n<h2>How we count', 1)
        p.write_text(s, encoding='utf-8')

# ---------- 5. 英語版の手取り導線とジャンル枠の同期 ----------
p = ROOT / 'en/index.html'
s = p.read_text(encoding='utf-8')
if 'tedori-hikaku' not in s:
    s = s.replace('<a class="sub-button" href="/en/submit">Made a game? Submit it for listing</a>',
                  '<a class="sub-button" href="/en/submit">Made a game? Submit it for listing</a>\n'
                  '      <a class="sub-button" href="https://tedori-hikaku.pages.dev/" target="_blank" rel="noopener">Compare your take-home pay by store (Japanese tool)</a>', 1)
if 'id="genre-picks"' not in s:
    chips = ''.join(f'<li><a href="/en/{k}/">{esc(en)}</a></li>' for k, _, en in GENRES)
    sec = (f'  <section class="block" id="genre-picks">\n    <h2>Browse by genre<span class="sub">Pick by mood</span></h2>\n'
           f'    <ul class="genre-chips">{chips}</ul>\n  </section>\n\n')
    s = s.replace('  <section class="block">\n    <h2>For developers</h2>', sec + '  <section class="block">\n    <h2>For developers</h2>', 1)
p.write_text(s, encoding='utf-8')

# 英語版作品ページにも手取り導線（日本語版と同期）
for slug in ORDER:
    p = ROOT / 'en/games' / f'{slug}.html'
    s = p.read_text(encoding='utf-8')
    if 'tedori-hikaku' not in s and '</main>' in s:
        note = ('<p class="tedori-note">Selling your game? Compare your take-home pay by store with the free '
                '<a href="https://tedori-hikaku.pages.dev/" target="_blank" rel="noopener">take-home pay comparison for indie developers</a> (Japanese tool).</p>\n')
        s = s.replace('</main>', note + '</main>', 1)
        p.write_text(s, encoding='utf-8')

# ---------- CSS ----------
css = ROOT / 'assets/style.css'
s = css.read_text(encoding='utf-8')
if '.filter-bar' not in s:
    s += """
/* 2026-12-27 追加: 検索・絞り込み／開発者一覧／ランキング過去回 */
.filter-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin:0 0 12px}
.filter-bar label{display:flex;flex-direction:column;gap:4px;font-size:.82rem;color:var(--text-dim);flex:1 1 140px;min-width:0}
.filter-bar input,.filter-bar select{width:100%;box-sizing:border-box;padding:9px 10px;border:1px solid var(--line);border-radius:4px;background:rgba(0,0,0,.25);color:inherit;font:inherit}
.filter-count{font-size:.9rem;color:var(--text-dim);margin:0 0 10px}
.dev-list{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.dev-list li{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:baseline;border:1px solid var(--line);padding:10px 12px}
.dev-count{margin-left:auto;font-size:.85rem;color:var(--text-dim);white-space:nowrap}
"""
    css.write_text(s, encoding='utf-8')

# ---------- sitemap.xml ----------
sm = ROOT / 'sitemap.xml'
s = sm.read_text(encoding='utf-8')
new_pairs = [('/search/', '/en/search/'), ('/developers/', '/en/developers/'),
             ('/ranking/archive/', '/en/ranking/archive/'), ('/ranking/2026-12-20/', '/en/ranking/2026-12-20/')]
new_pairs += [(f'/developers/{DEV_SLUG[a]}/', f'/en/developers/{DEV_SLUG[a]}/') for a, _ in devs_sorted]
add = ''
for ja_path, en_path in new_pairs:
    for loc in (ja_path, en_path):
        if f'<loc>{BASE}{loc}</loc>' in s:
            continue
        add += (f'  <url>\n    <loc>{BASE}{loc}</loc>\n    <lastmod>2026-12-27</lastmod>\n'
                f'    <xhtml:link rel="alternate" hreflang="ja" href="{BASE}{ja_path}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="en" href="{BASE}{en_path}"/>\n  </url>\n')
if add:
    s = s.replace('</urlset>', add + '</urlset>')
    sm.write_text(s, encoding='utf-8')

print(f'games={len(ORDER)} developers={len(DEVS)} dev_games={sum(len(v) for v in DEVS.values())}')
print('search/developers/archive pages written')
