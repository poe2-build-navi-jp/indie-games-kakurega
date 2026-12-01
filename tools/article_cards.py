#!/usr/bin/env python3
"""記事の中の「『作品名』の紹介ページ →」のようなリンクだけの段落を、作品カードに置き換える。

使い方（リポジトリのルートで実行）:

    python3 tools/article_cards.py            # 置き換える
    python3 tools/article_cards.py --dry-run  # 何か所変わるかだけ表示

対象は articles/ と en/articles/ の記事です。何度実行しても同じ結果になるので、
記事を追加・取り込みしたあとに毎回実行して構いません。
カードの中身（画像・作品名・一言紹介・タグ）は、トップページの一覧から読みます。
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
    print(('【確認のみ】' if args.dry_run else '') + '作品カードに置き換えた段落: %d' % total)


if __name__ == '__main__':
    main()
