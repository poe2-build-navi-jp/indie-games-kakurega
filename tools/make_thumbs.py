#!/usr/bin/env python3
"""一覧やサムネイル用の、軽い縮小画像を作る（Pillow が必要: pip install pillow）。

使い方（リポジトリのルートで実行）:

    python3 tools/make_thumbs.py

作るもの:
  assets/shots/<slug>/thumb/<元のファイル名>   横480pxのスクリーンショット縮小版
  assets/capsules/small/<slug>.jpg              横460pxのカプセル画像縮小版

元の画像が新しくなったものだけ作り直します。何度実行しても構いません。
縮小版を作ったあと、全ページの「小さく表示する場所」（カルーセル横のスクショ、
一覧のサムネイル、おすすめ欄、カテゴリータイル、記事の作品カード、検索候補など）を
縮小版に差し替えます。縮小版がない画像は元の画像のままにします（表示は崩れません）。
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOT_W, CAP_W = 480, 460


def resize(src, dst, width):
    from PIL import Image
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return False
    im = Image.open(src).convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=78, optimize=True, progressive=True)
    return True


def _shot(m):
    """/assets/shots/<slug>/<name>.jpg -> 縮小版があればそのパス"""
    slug, name = m[1], m[2]
    if (ROOT / 'assets/shots' / slug / 'thumb' / name).exists():
        return '/assets/shots/%s/thumb/%s' % (slug, name)
    return m[0]


SHOT = re.compile(r'/assets/shots/([a-z0-9-]+)/([^/"\s,]+\.jpg)')
SMALL_CAP_CONTEXT = re.compile(
    r'(<a class="(?:game-row-thumb|rel-item|cat-tile|game-card|rank-row)"[^>]*>(?:<span[^>]*>[^<]*</span>)?<img src=")'
    r'/assets/capsules/([a-z0-9-]+)\.jpg"')


def small_cap(slug):
    if (ROOT / ('assets/capsules/small/%s.jpg' % slug)).exists():
        return '/assets/capsules/small/%s.jpg' % slug
    return '/assets/capsules/%s.jpg' % slug


def apply_html(s):
    """小さく表示する場所の画像パスを縮小版に差し替える（何度実行しても同じ結果）。"""
    s = re.sub(r'<div class="main-cap-shots">.*?</div>', lambda m: SHOT.sub(_shot, m[0]), s, flags=re.S)
    s = re.sub(r'data-shots="[^"]*"', lambda m: SHOT.sub(_shot, m[0]), s)
    s = re.sub(r'(<a class="media-thumb[^"]*" href="[^"]+"><img src=")([^"]+)', lambda m: m[1] + SHOT.sub(_shot, m[2]), s)
    s = SMALL_CAP_CONTEXT.sub(lambda m: m[1] + small_cap(m[2]) + '"', s)
    return s


def apply_all():
    changed = 0
    for p in sorted(ROOT.rglob('*.html')):
        if '.git' in p.parts:
            continue
        s = p.read_text(encoding='utf-8')
        s2 = apply_html(s)
        if s2 != s:
            p.write_text(s2, encoding='utf-8')
            changed += 1
    idx_p = ROOT / 'assets/search-index.json'
    if idx_p.exists():
        idx = json.loads(idx_p.read_text(encoding='utf-8'))
        for items in idx.values():
            for it in items:
                m = re.fullmatch(r'/assets/capsules/([a-z0-9-]+)\.jpg', it.get('i', ''))
                if m:
                    it['i'] = small_cap(m[1])
        idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return changed


def generate():
    """縮小画像を作る。Pillow がなければ ImportError。"""
    import PIL  # noqa: F401
    made = 0
    for src in sorted((ROOT / 'assets/shots').glob('*/*.jpg')):
        made += resize(src, src.parent / 'thumb' / src.name, SHOT_W)
    for src in sorted((ROOT / 'assets/capsules').glob('*.jpg')):
        made += resize(src, src.parent / 'small' / src.name, CAP_W)
    og = ROOT / 'assets/og-default.jpg'
    if og.exists():  # 作品を紹介していない記事のカード用
        made += resize(og, ROOT / 'assets/og-default-small.jpg', CAP_W)
    return made


def main():
    try:
        made = generate()
    except ImportError:
        sys.exit('Pillow が入っていません。pip install pillow のあとにもう一度実行してください。')
    print('縮小画像を %d 枚作りました' % made)
    print('縮小画像に差し替えたページ: %d' % apply_all())


if __name__ == '__main__':
    main()
