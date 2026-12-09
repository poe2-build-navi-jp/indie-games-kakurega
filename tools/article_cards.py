#!/usr/bin/env python3
"""記事の中の「『作品名』の紹介ページ →」のようなリンクだけの段落を、作品カードに置き換える。

使い方（リポジトリのルートで実行）:

    python3 tools/article_cards.py            # 置き換える
    python3 tools/article_cards.py --dry-run  # 何か所変わるかだけ表示

対象は articles/ と en/articles/ の記事です。何度実行しても同じ結果になるので、
記事を追加・取り込みしたあとに毎回実行して構いません。
カードの中身（画像・作品名・一言紹介・タグ）は、トップページの一覧から読みます。

あわせて、記事へリンクしている一覧のカード（読みもの一覧や、棚ページの「切り口から探す」）に
サムネイルを付けます。記事ごとのアイキャッチ（assets/eyecatch/<slug>.webp、英語版は <slug>-en.webp）が
あればそれを使い、なければその記事で最初に紹介している作品の画像、それもなければサイト共通の画像の
縮小版を使います。
"""
import argparse, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_thumbs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
LABEL = {'ja': ('無料', '紹介ページを見る →'), 'en': ('Free', 'See the game page →')}


def games(lang):
    src = (ROOT / ('index.html' if lang == 'ja' else 'en/index.html')).read_text(encoding='utf-8')
    out = {}
    for row in re.findall(r'<article class="game-row".*?</article>', src, re.S):
        slug = re.search(r'/games/([a-z0-9-]+)', row)[1]
        out.setdefault(slug, dict(
            title=re.search(r'<h3><a[^>]*>(.*?)</a>', row, re.S)[1],
            desc=re.search(r'<p class="game-row-desc">(.*?)</p>', row, re.S)[1],
            tags=re.findall(r'<span class="tag-chip">(.*?)</span>', row)[:4]))
    return out


def card(lang, slug, g):
    free, more = LABEL[lang]
    pre = '' if lang == 'ja' else '/en'
    tags = ''.join('<span class="tag-chip">%s</span>' % t for t in g['tags'])
    return ('<a class="game-card" href="%s/games/%s">'
            '<img src="/assets/capsules/%s.jpg" alt="" width="920" height="430" loading="lazy">'
            '<span class="game-card-body"><span class="game-card-title">%s</span>'
            '<span class="game-card-desc">%s</span><span class="tag-row">%s</span>'
            '<span class="game-card-foot"><span class="price-badge">%s</span><span class="game-card-more">%s</span></span>'
            '</span></a>') % (pre, slug, slug, g['title'], g['desc'], tags, free, more)


CARD = re.compile(r'(<div class="card">\s*)(?:<a class="card-thumb"[^>]*>.*?</a>\s*)?(<h3><a href="(/(?:en/)?articles/[a-z0-9-]+)">)', re.S)


def first_game(article_href):
    """記事で最初に紹介している作品のスラッグ（なければ None）。"""
    p = ROOT / (article_href.lstrip('/') + '.html')
    if not p.exists():
        return None
    body = p.read_text(encoding='utf-8')
    body = body[body.find('<main'):]
    m = re.search(r'href="(?:/en)?/games/([a-z0-9-]+)"', re.sub(r'<!--.*?-->', '', body, flags=re.S))
    return m[1] if m and (ROOT / ('assets/capsules/%s.jpg' % m[1])).exists() else None


def eyecatch(article_href):
    """記事のアイキャッチ（assets/eyecatch/<slug>.webp、英語版は <slug>-en.webp）。なければ None。"""
    m = re.fullmatch(r'/(en/)?articles/([a-z0-9-]+)', article_href)
    if not m:
        return None
    name = m[2] + ('-en' if m[1] else '')
    for ext in ('webp', 'jpg'):
        if (ROOT / ('assets/eyecatch/%s.%s' % (name, ext))).exists():
            return '/assets/eyecatch/%s.%s' % (name, ext)
    return None


def refresh_card_thumbs(dry=False):
    """記事へリンクしているカードのサムネイルを、今の記事の中身に合わせて付け直す。"""
    changed = 0
    for p in sorted(ROOT.rglob('*.html')):
        if '.git' in p.parts:
            continue
        s = p.read_text(encoding='utf-8')
        def rep(m):
            slug = first_game(m[3])
            img = eyecatch(m[3])
            if img:
                pass  # 記事ごとのアイキャッチがあれば、それを使う
            elif slug:
                img = make_thumbs.small_cap(slug)
            elif (ROOT / 'assets/og-default-small.jpg').exists():
                img = '/assets/og-default-small.jpg'  # 外部の作品だけを紹介している記事
            else:
                img = None
            thumb = ('<a class="card-thumb" href="%s" tabindex="-1" aria-hidden="true"><img src="%s" alt="" width="920" height="430" loading="lazy"></a>\n'
                     % (m[3], img)) if img else ''
            return m[1] + thumb + m[2]
        s2 = CARD.sub(rep, s)
        if s2 != s:
            changed += 1
            if not dry:
                p.write_text(s2, encoding='utf-8')
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    data = {lang: games(lang) for lang in ('ja', 'en')}
    total = 0
    for lang, folder in (('ja', 'articles'), ('en', 'en/articles')):
        for p in sorted((ROOT / folder).glob('*.html')):
            s = p.read_text(encoding='utf-8')
            missing = []

            def rep(m):
                slug = m[2]
                if slug not in data[lang]:
                    missing.append(slug)
                    return m[0]
                return m[1] + card(lang, slug, data[lang][slug])

            s2, n = re.subn(r'([ \t]*)<p><a href="(?:/en)?/games/([a-z0-9-]+)">[^<]*</a></p>', rep, s)
            n -= len(missing)
            for slug in missing:
                print('  ※ %s: %s はトップの一覧にない作品なので、そのままにしました' % (p.relative_to(ROOT), slug))
            if n:
                total += n
                print('  %s（%d か所）' % (p.relative_to(ROOT), n))
                if not args.dry_run:
                    p.write_text(s2, encoding='utf-8')
    if total and not args.dry_run:
        make_thumbs.apply_all()
    print(('【確認のみ】' if args.dry_run else '') + 'サムネイルを付け直したページ: %d' % refresh_card_thumbs(args.dry_run))
    print(('【確認のみ】' if args.dry_run else '') + '作品カードに置き換えた段落: %d' % total)


if __name__ == '__main__':
    main()
