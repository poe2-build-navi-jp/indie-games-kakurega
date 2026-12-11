#!/usr/bin/env python3
"""掲載作品をサイトからまとめて取り下げる。

使い方（リポジトリのルートで実行）:

    python3 tools/remove_game.py cursed-storage            # 取り下げる
    python3 tools/remove_game.py cursed-storage --dry-run  # 何が変わるかだけ表示
    python3 tools/remove_game.py a b c                     # 複数まとめて

自動で消すもの:
  - 作品ページ（games/<slug>.html と en/games/<slug>.html）
  - トップのカルーセル、各一覧（トップ・ホラー・脱出・ランキング）の行
  - 他の作品ページの「こちらもおすすめ」、ランキング表の行
  - 一覧ページの ItemList（構造化データ）、sitemap.xml、検索候補データ
  - カテゴリータイル・404ページの背景画像（残っている別の作品の画像に差し替え）
  - 共通OGP画像 assets/og-default.jpg のサムネイル部分（Pillow がある場合）
  - 画像ファイル（assets/shots/<slug>/ と assets/capsules/<slug>.jpg）

文章の中のリンク:
  - 記事の作品カードと、「紹介ページへ →」のようなリンクだけの段落は消します
  - 文章の途中のリンクは、リンクだけ外して文字は残します。作品ページがなくなると
    文章の意味が変わることがあるので、該当する行を最後に表示します。読み直してください
"""
import argparse, json, pathlib, re, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from add_game import all_games, fix_carousel_lazy, rebuild_related  # noqa: E402
import make_thumbs  # noqa: E402
from article_cards import refresh_card_thumbs  # noqa: E402
import check_articles  # noqa: E402  # 2026-12-10: <article 欠けの崩れ防止

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = 'https://indie-games-kakurega.pages.dev'
REVIEW = []  # リンクを外した文章の行（あとで人が読み直す）


def html_files():
    return sorted(p for p in ROOT.rglob('*.html') if '.git' not in p.parts)


def rel(p):
    return p.relative_to(ROOT).as_posix()


def block_end(s, start, tag):
    """start で開く <tag> に対応する閉じタグの直後の位置を返す。"""
    depth = 0
    for m in re.finditer(r'<%s\b|</%s>' % (tag, tag), s[start:]):
        depth += 1 if not m[0].startswith('</') else -1
        if depth == 0:
            return start + m.end()
    raise ValueError('閉じタグが見つかりません: ' + tag)


def remove_blocks(s, open_re, tag, slug):
    """open_re に合う要素のうち、/games/<slug> へのリンクを含むものを丸ごと消す。"""
    out, pos, n = [], 0, 0
    link = re.compile(r'/games/%s(?:\.html)?["#]' % re.escape(slug))
    for m in re.finditer(open_re, s):
        if m.start() < pos:
            continue
        end = block_end(s, m.start(), tag)
        if link.search(s[m.start():end]):
            # 直前のインデントと直後の改行もいっしょに消す
            a = m.start()
            while a > pos and s[a - 1] in ' \t':
                a -= 1
            b = end + 1 if s[end:end + 1] == '\n' else end
            out.append(s[pos:a])
            pos = b
            n += 1
    out.append(s[pos:])
    return ''.join(out), n


def remaining_slugs():
    src = (ROOT / 'index.html').read_text(encoding='utf-8')
    seen = []
    for slug in re.findall(r'<article class="game-row"[^>]*>.*?/games/([a-z0-9-]+)', src, re.S):
        if slug not in seen:
            seen.append(slug)
    return seen


def fix_carousel_labels(s):
    caps = list(re.finditer(r'(<article class="main-cap" aria-roledescription="slide" aria-label="\S+ )\d+ / \d+(")', s))
    total = len(caps)
    for k, m in reversed(list(enumerate(caps, 1))):
        s = s[:m.start()] + m[1] + '%d / %d' % (k, total) + m[2] + s[m.end():]
    return s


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


def redraw_og(remaining, dry):
    og = ROOT / 'assets/og-default.jpg'
    if not og.exists():
        return 'assets/og-default.jpg がないので飛ばしました'
    if dry:
        return 'assets/og-default.jpg のサムネイル部分を描き直します'
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return ('Pillow が入っていないため assets/og-default.jpg は描き直していません。'
                '`pip install pillow` のあとにもう一度実行するか、画像を手で差し替えてください')
    im = Image.open(og).convert('RGB')
    d = ImageDraw.Draw(im)
    d.rectangle([0, 262, im.width, im.height], fill='#171a21')  # 上部のタイトル文字は残す
    tw, th, gap = 344, 161, 24
    slugs = remaining[:5]
    rows = {0: [], 1: [1], 2: [2], 3: [3], 4: [2, 2], 5: [3, 2]}[len(slugs)]
    top = 262 + (im.height - 262 - (len(rows) * th + (len(rows) - 1) * 19)) // 2
    pos = []
    for k, n in enumerate(rows):
        left = (im.width - (n * tw + (n - 1) * gap)) // 2
        pos += [(left + c * (tw + gap), top + k * (th + 19)) for c in range(n)]
    for slug, (x, y) in zip(slugs, pos):
        cap = ROOT / ('assets/capsules/%s.jpg' % slug)
        if not cap.exists():
            continue
        c = Image.open(cap).convert('RGB').resize((tw, th), Image.LANCZOS)
        im.paste(c, (x, y))
        d.rectangle([x - 1, y - 1, x + tw, y + th], outline='#3a4a5c')
    im.save(og, quality=85, optimize=True)
    return 'assets/og-default.jpg のサムネイル部分を描き直しました'


def remove(slug, dry):
    report = []
    others = [s for s in remaining_slugs() if s != slug]
    fallback = others[0] if others else None

    for p in html_files():
        r = rel(p)
        if r in ('games/%s.html' % slug, 'en/games/%s.html' % slug):
            continue
        s0 = s = p.read_text(encoding='utf-8')
        counts = {}
        s, counts['一覧の行'] = remove_blocks(s, r'<article class="game-row"', 'article', slug)
        s, counts['カルーセル'] = remove_blocks(s, r'<article class="main-cap"', 'article', slug)
        s, counts['おすすめ'] = remove_blocks(s, r'<a class="rel-item"', 'a', slug)
        s, counts['ランキング'] = remove_blocks(s, r'<a class="rank-row"', 'a', slug)
        s, counts['記事の作品カード'] = remove_blocks(s, r'<a class="game-card"', 'a', slug)
        # 記事などにある「紹介ページへ →」だけの段落（リンクだけで文章を含まないもの）
        s, counts['紹介リンク'] = re.subn(
            r'[ \t]*<p><a href="(?:/en)?/games/%s">[^<]*</a></p>\n' % re.escape(slug), '', s)
        # 文章の中のリンクは外して文字だけ残す（行は最後に「要確認」として表示する）
        inline = re.compile(r'<a href="(?:/en)?/games/%s"[^>]*>(.*?)</a>' % re.escape(slug), re.S)
        for n, line in enumerate(s.splitlines(), 1):
            if inline.search(line):
                REVIEW.append('  %s:%d  %s' % (r, n, re.sub(r'<[^>]+>', '', line).strip()[:80]))
        s, counts['文中リンク'] = inline.subn(lambda m: m[1], s)
        if counts['カルーセル']:
            s = fix_carousel_labels(s)
            s = fix_carousel_lazy(s)
        if fallback:
            s, counts['背景画像'] = re.subn(
                r'(<a class="cat-tile" href="[^"]*"><img src="/assets/capsules/(?:small/)?)%s(\.jpg")' % re.escape(slug),
                lambda m: m[1] + fallback + m[2], s)
        if '"ItemList"' in s:
            s = fix_itemlist(s)
        if s != s0:
            done = '、'.join('%s %d' % (k, v) for k, v in counts.items() if v)
            report.append('  更新 %s（%s）' % (r, done or '構造化データ'))
            if not dry:
                p.write_text(s, encoding='utf-8')

    for page in ('games/%s.html' % slug, 'en/games/%s.html' % slug):
        if (ROOT / page).exists():
            report.append('  削除 ' + page)
            if not dry:
                (ROOT / page).unlink()

    # 「こちらもおすすめ」を残りの作品で作り直す（減った分を補充する）
    if not dry:
        for lang in ('ja', 'en'):
            top = ROOT / ('index.html' if lang == 'ja' else 'en/index.html')
            files = {}
            rebuild_related(lang, all_games(lang, top.read_text(encoding='utf-8')), files)
            for p, body in files.items():
                (ROOT / p).write_text(body, encoding='utf-8')

    if not dry:
        refresh_card_thumbs()

    sm = ROOT / 'sitemap.xml'
    s0 = sm.read_text(encoding='utf-8')
    s = re.sub(r'  <url>\n    <loc>[^<]*/games/%s</loc>.*?</url>\n' % re.escape(slug), '', s0, flags=re.S)
    if s != s0:
        report.append('  更新 sitemap.xml（%d件）' % (s0.count('<url>') - s.count('<url>')))
        if not dry:
            sm.write_text(s, encoding='utf-8')

    idx_p = ROOT / 'assets/search-index.json'
    if idx_p.exists():
        idx = json.loads(idx_p.read_text(encoding='utf-8'))
        before = sum(len(v) for v in idx.values())
        idx = {k: [it for it in v if not re.search(r'/games/%s$' % re.escape(slug), it['u'])] for k, v in idx.items()}
        for v in idx.values():
            for it in v:
                if it.get('i') in ('/assets/capsules/%s.jpg' % slug, '/assets/capsules/small/%s.jpg' % slug):
                    it.pop('i')
        after = sum(len(v) for v in idx.values())
        if before != after:
            report.append('  更新 assets/search-index.json（%d件）' % (before - after))
            if not dry:
                idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    return report, others


def leftovers(slug):
    pat = re.compile(r'/games/%s\b|/assets/(?:shots/%s/|capsules/(?:small/)?%s\.jpg)' % ((re.escape(slug),) * 3))
    hits = []
    for p in html_files() + [ROOT / 'sitemap.xml']:
        for n, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
            if pat.search(line):
                hits.append('  %s:%d  %s' % (rel(p), n, re.sub(r'<[^>]+>', '', line).strip()[:80]))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slugs', nargs='+', help='取り下げる作品のスラッグ（games/ の下のファイル名）')
    ap.add_argument('--dry-run', action='store_true', help='変更せず、何が変わるかだけ表示する')
    ap.add_argument('--keep-assets', action='store_true', help='画像ファイルは消さずに残す')
    args = ap.parse_args()

    known = remaining_slugs()
    for slug in args.slugs:
        if slug not in known and not (ROOT / ('games/%s.html' % slug)).exists():
            sys.exit('「%s」という掲載作品は見つかりません。掲載中: %s' % (slug, ', '.join(known)))

    head = '【確認のみ・何も変更していません】\n' if args.dry_run else ''
    print(head, end='')
    others = known
    for slug in args.slugs:
        print('■ %s' % slug)
        report, others = remove(slug, args.dry_run)
        print('\n'.join(report) or '  変更なし')

    print('■ 共通OGP画像\n  ' + redraw_og(others, args.dry_run))
    if not args.dry_run:
        try:
            make_thumbs.generate()  # 共通画像の縮小版（記事カード用）も描き直す
        except ImportError:
            pass

    needs_hand = False
    if REVIEW:
        needs_hand = True
        print('■ 文章の中のリンクを外しました。作品ページがなくなったので、文章がおかしくないか読み直してください')
        print('\n'.join(REVIEW))
    for slug in args.slugs:
        hits = leftovers(slug)
        if hits and not args.dry_run:
            needs_hand = True
            print('■ %s への参照がまだ残っています（手で直してください）' % slug)
            print('\n'.join(hits))

    if not args.keep_assets:
        for slug in args.slugs:
            for path in (ROOT / 'assets/shots' / slug, ROOT / ('assets/capsules/%s.jpg' % slug),
                         ROOT / ('assets/capsules/small/%s.jpg' % slug)):
                if path.exists():
                    print('  画像を削除 ' + rel(path))
                    if not args.dry_run:
                        shutil.rmtree(path) if path.is_dir() else path.unlink()

    if not args.dry_run:
        make_thumbs.apply_all()
        # 2026-12-10 の <article 欠け崩れの再発防止：書き込み後に全 HTML を検査する。
        if check_articles.main() != 0:
            sys.exit('article タグ検査に失敗しました。デプロイしないでください。')
        print('完了しました。' + ('上の残りを直してから' if needs_hand else '') + 'デプロイしてください。')
        if not others:
            print('※ 掲載作品が0になりました。トップのカルーセルなどが空になるので、表示を確認してください。')


if __name__ == '__main__':
    main()
