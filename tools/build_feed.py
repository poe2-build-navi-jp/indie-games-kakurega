#!/usr/bin/env python3
"""隠れ家: RSS 2.0 フィード生成（ゲームメディア記事の新着）。

使い方: python3 site/tools/build_feed.py [--count N]
- 日本語記事 site/articles/*.html から新しい順に N 本を選び site/feed.xml を生成。
- 英語記事 site/en/articles/*.html から site/en/feed.xml を生成。
- 記事を追加・更新したら再実行して再デプロイする。
"""
import argparse
import html as htmlmod
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from xml.sax.saxutils import escape

SITE = "https://indie-games-kakurega.pages.dev"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # site/
JST = timezone(timedelta(hours=9))


def rfc822(date_str):
    d = datetime.strptime(date_str, "%Y-%m-%d").replace(
        hour=12, minute=0, second=0, tzinfo=JST)
    return d.strftime("%a, %d %b %Y %H:%M:%S +0900")


def parse_article(path, lang):
    s = open(path, encoding="utf-8").read()
    slug = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r'<link rel="canonical" href="([^"]+)"', s)
    prefix = "/en" if lang == "en" else ""
    link = m.group(1) if m else f"{SITE}{prefix}/articles/{slug}"
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    title = re.sub(r"<[^>]+>", "", m.group(1)) if m else slug
    title = htmlmod.unescape(title)
    title = re.sub(r"｜インディーズゲームの隠れ家.*$", "", title).strip()
    title = re.sub(r"\s*\|\s*Indie Games Kakurega.*$", "", title).strip()
    m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})">', s)
    if not m:
        m = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})"', s)
    if not m:
        raise ValueError(f"{slug}: 公開日が見つかりません")
    date = m.group(1)
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    desc = htmlmod.unescape(m.group(1)) if m else ""
    return {"slug": slug, "link": link, "title": title,
            "date": date, "desc": desc}


def collect(articles_dir, lang, count):
    today = datetime.now(JST).date().isoformat()
    items = []
    for fname in sorted(os.listdir(articles_dir)):
        if not fname.endswith(".html") or fname in ("index.html", "template-article.html"):
            continue
        try:
            it = parse_article(os.path.join(articles_dir, fname), lang)
        except ValueError as e:
            print(f"  SKIP: {e}", file=sys.stderr)
            continue
        if it["date"] > today:
            continue
        items.append(it)
    items.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    return items[:count]


def build(items, lang):
    if lang == "en":
        ch_title = "Indie Games Kakurega"
        ch_desc = "New articles about indie games by solo developers"
        ch_link = SITE + "/en/"
        self_link = SITE + "/en/feed.xml"
    else:
        ch_title = "インディーズゲームの隠れ家"
        ch_desc = "個人開発ゲームの紹介メディア。新着記事フィード"
        ch_link = SITE + "/"
        self_link = SITE + "/feed.xml"
    now = datetime.now(JST).strftime("%a, %d %b %Y %H:%M:%S +0900")
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
           "<channel>",
           f"<title>{escape(ch_title)}</title>",
           f"<link>{ch_link}</link>",
           f"<description>{escape(ch_desc)}</description>",
           f"<language>{lang}</language>",
           f'<atom:link href="{self_link}" rel="self" type="application/rss+xml" />',
           f"<lastBuildDate>{now}</lastBuildDate>"]
    for it in items:
        out.append("<item>")
        out.append(f"<title>{escape(it['title'])}</title>")
        out.append(f"<link>{escape(it['link'])}</link>")
        out.append(f'<guid isPermaLink="true">{escape(it["link"])}</guid>')
        out.append(f"<pubDate>{rfc822(it['date'])}</pubDate>")
        if it["desc"]:
            out.append(f"<description>{escape(it['desc'])}</description>")
        out.append("</item>")
    out += ["</channel>", "</rss>"]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=50)
    args = ap.parse_args()
    for lang, sub, out_rel in (("ja", "articles", "feed.xml"),
                               ("en", os.path.join("en", "articles"),
                                os.path.join("en", "feed.xml"))):
        items = collect(os.path.join(BASE, sub), lang, args.count)
        out_path = os.path.join(BASE, out_rel)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(build(items, lang))
        print(f"生成: {out_path} ({len(items)} 本)")


if __name__ == "__main__":
    main()
