#!/usr/bin/env python3
"""隠れ家: 内部リンク強化（トップ新着記事＋関連記事の補完）。

使い方: python3 site/tools/update_internal_links.py
- トップページ (index.html / en/index.html) の
  <!-- latest-articles:start --> ... <!-- latest-articles:end -->
  ブロックを最新24記事のカードで再生成する。
- 「関連記事」セクションのない記事ページに、最新3記事への
  関連記事リンクを article-cta の前に追加する（既にある記事は触らない）。
記事を追加したら build_feed.py とあわせて再実行して再デプロイする。
"""
import html as htmlmod
import os
import re
import sys
from datetime import datetime

SITE = "https://indie-games-kakurega.pages.dev"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # site/
LATEST_COUNT = 24
RELATED_COUNT = 3


def parse_article(path, lang):
    s = open(path, encoding="utf-8").read()
    slug = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    title = htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(1))) if m else slug
    title = re.sub(r"｜インディーズゲームの隠れ家.*$", "", title).strip()
    title = re.sub(r"\s*\|\s*Indie Games Kakurega.*$", "", title).strip()
    m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})">', s)
    if not m:
        m = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})"', s)
    date = m.group(1) if m else "2000-01-01"
    m = re.search(r'<meta property="og:image" content="([^"]+)"', s)
    thumb = m.group(1) if m else f"{SITE}/assets/og-default-small.jpg"
    # カード用サムネイルはサイト内パスにする
    thumb_path = re.sub(r"^https?://[^/]+", "", thumb)
    prefix = "/en" if lang == "en" else ""
    return {"slug": slug, "title": title, "date": date,
            "href": f"{prefix}/articles/{slug}", "thumb": thumb_path}


def collect(lang):
    sub = os.path.join("en", "articles") if lang == "en" else "articles"
    items = []
    for fname in sorted(os.listdir(os.path.join(BASE, sub))):
        if not fname.endswith(".html") or fname in ("index.html", "template-article.html"):
            continue
        items.append(parse_article(os.path.join(BASE, sub, fname), lang))
    items.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    return items


def date_label(date, lang):
    d = datetime.strptime(date, "%Y-%m-%d")
    if lang == "en":
        return d.strftime("%B %-d, %Y")
    return f"{d.year}年{d.month}月{d.day}日"


def card(it, lang):
    return (
        '<div class="card">\n'
        f'<a class="card-thumb" href="{it["href"]}" tabindex="-1" aria-hidden="true">'
        f'<img src="{it["thumb"]}" alt="" width="920" height="430" loading="lazy"></a>\n'
        f'<h3><a href="{it["href"]}">{htmlmod.escape(it["title"])}</a></h3>\n'
        f'<p class="date">{date_label(it["date"], lang)}</p>\n'
        "</div>"
    )


def update_top(lang, items):
    path = os.path.join(BASE, "en", "index.html") if lang == "en" else os.path.join(BASE, "index.html")
    s = open(path, encoding="utf-8").read()
    block = ('<div class="cards">\n'
             + "\n".join(card(it, lang) for it in items[:LATEST_COUNT])
             + "\n</div>")
    new, n = re.subn(
        r"(<!-- latest-articles:start -->).*?(<!-- latest-articles:end -->)",
        lambda m: m.group(1) + "\n" + block + "\n" + m.group(2),
        s, flags=re.S)
    if n == 0:
        print(f"WARNING: {path} に latest-articles マーカーがありません", file=sys.stderr)
        return 0
    if new != s:
        open(path, "w", encoding="utf-8").write(new)
    return min(LATEST_COUNT, len(items))


def fill_related(lang, items):
    sub = os.path.join("en", "articles") if lang == "en" else "articles"
    heading = "Related Articles" if lang == "en" else "関連記事"
    changed = 0
    for fname in sorted(os.listdir(os.path.join(BASE, sub))):
        if not fname.endswith(".html") or fname in ("index.html", "template-article.html"):
            continue
        path = os.path.join(BASE, sub, fname)
        s = open(path, encoding="utf-8").read()
        if "関連記事" in s or "Related Articles" in s or "Related articles" in s:
            continue
        slug = os.path.splitext(fname)[0]
        rel = [it for it in items if it["slug"] != slug][:RELATED_COUNT]
        lis = "\n".join(
            f'      <li><a href="{it["href"]}">{htmlmod.escape(it["title"])}</a></li>'
            for it in rel)
        section = f"    <h2>{heading}</h2>\n    <ul>\n{lis}\n    </ul>\n\n    "
        if '<div class="article-cta">' in s:
            s = s.replace('<div class="article-cta">', section + '<div class="article-cta">', 1)
        elif "</article>" in s:
            s = s.replace("</article>", section + "</article>", 1)
        else:
            print(f"WARNING: {path} に挿入位置がありません", file=sys.stderr)
            continue
        open(path, "w", encoding="utf-8").write(s)
        changed += 1
        print(f"  関連記事を追加: {sub}/{fname}")
    return changed


def main():
    for lang in ("ja", "en"):
        items = collect(lang)
        n_top = update_top(lang, items)
        n_rel = fill_related(lang, items)
        print(f"{lang}: トップ新着 {n_top} 件、関連記事を補完した記事 {n_rel} 本")


if __name__ == "__main__":
    main()
