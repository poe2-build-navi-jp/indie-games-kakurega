#!/usr/bin/env python3
"""サイト内検索の候補データ assets/search-index.json を、今のページから作り直す。

使い方（リポジトリのルートで実行）:

    python3 tools/update_search_index.py

作品（トップの一覧）、記事（読みもの一覧のカード）、ジャンルの棚を読みます。
記事や作品を追加・取り込みしたあとに実行してください。何度実行しても構いません。
"""
import html, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_thumbs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHELVES = {'ja': [('ホラー', '/horror/', '和風・異変探し・心理ホラー'), ('脱出・謎解き', '/escape/', '一室脱出からWeb謎解きまで')],
           'en': [('Horror', '/en/horror/', 'Japanese, anomaly and psychological horror'),
                  ('Escape & Mystery', '/en/escape/', 'From one-room escapes to web puzzles')]}


def text(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def build(lang):
    pre = '' if lang == 'ja' else 'en/'
    items, seen = [], set()
    top = (ROOT / (pre + 'index.html')).read_text(encoding='utf-8')
    for row in re.findall(r'<article class="game-row".*?</article>', top, re.S):
        href = re.search(r'href="(/(?:en/)?games/([a-z0-9-]+))"', row)
        if href[1] in seen:
            continue
        seen.add(href[1])
        items.append({'t': text(re.search(r'<h3><a[^>]*>(.*?)</a>', row, re.S)[1]), 'u': href[1],
                      'i': make_thumbs.small_cap(href[2]),
                      'k': ' '.join(text(t) for t in re.findall(r'<span class="tag-chip">(.*?)</span>', row))})
    arts = (ROOT / (pre + 'articles/index.html')).read_text(encoding='utf-8')
    arts = re.sub(r'<!--.*?-->', '', arts, flags=re.S)
    for href, title in re.findall(r'<h3><a href="(/[^"]+)">(.*?)</a></h3>', arts, re.S):
        if href not in seen:
            seen.add(href)
            items.append({'t': text(title), 'u': href, 'k': ''})
    for name, href, sub in SHELVES[lang]:
        items.append({'t': name, 'u': href, 'k': sub})
    return items


def main():
    idx = {lang: build(lang) for lang in ('ja', 'en')}
    path = ROOT / 'assets/search-index.json'
    path.write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for lang, items in idx.items():
        print('%s: 作品・記事・棚 %d 件' % (lang, len(items)))


if __name__ == '__main__':
    main()
