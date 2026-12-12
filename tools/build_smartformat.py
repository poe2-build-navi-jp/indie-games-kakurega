#!/usr/bin/env python3
"""隠れ家: SmartFormat (RSS 2.0) フィード生成。

使い方: python3 site/tools/build_smartformat.py [--count N] [--out PATH]
- 日本語のゲームメディア記事 (site/articles/*.html) から新しい順に N 本を選び、
  site/smartformat.xml を生成する。記事を追加・更新したら再実行して再デプロイする。
- 参照: SmartFormat v2.2 (RSS 2.0 準拠)。

フィード内容の整形ルール (SmartNews の外部リンク・ガイドライン対応):
- content:encoded は <article class="prose"> の全文。見出し(h1)・日付・パンくずは除く。
- 先頭にアイキャッチ画像 (og:image, 1200x630) を絶対 URL で入れる。
- 記事末尾の定型フッター (.article-cta = 自社サービスへの誘導) は除く。
- 「関連記事」セクション (自サイト内リンク集) は除く。
- 「出典」セクションのリンクは最初の 3 本だけ残し、残りはリンクを外して本文にする
  (最終パラグラフ後のリンクは 3 本までのガイドライン対応)。
- 残った自サイト内リンク (href="/...") はリンクを外してテキストだけ残す。
- href/src はすべて絶対 URL にする。相対パスは残さない。
"""
import argparse
import html
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from xml.sax.saxutils import escape

SITE = "https://indie-games-kakurega.pages.dev"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # site/
ARTICLES_DIR = os.path.join(BASE, "articles")
GA4_ID = "G-L5C8PQZV7T"
JST = timezone(timedelta(hours=9))

CHANNEL_TITLE = "インディーズゲームの隠れ家"
CHANNEL_DESC = "個人開発ゲームの紹介メディア"  # 14字
CHANNEL_LINK = SITE + "/"
COPYRIGHT = "© オカピ研究所"


def rfc822(dt_date):
    """YYYY-MM-DD -> RFC822 (JST +0900, 12:00 JST)。未来日は使わない。"""
    d = datetime.strptime(dt_date, "%Y-%m-%d").replace(
        hour=12, minute=0, second=0, tzinfo=JST)
    return d.strftime("%a, %d %b %Y %H:%M:%S +0900")


def strip_tags_keep_text(fragment):
    return re.sub(r"<[^>]+>", "", fragment)


def clean_body(article_html, slug):
    """<article class="prose">...</article> からフィード用本文 HTML を作る。"""
    m = re.search(r'<article class="prose">(.*?)</article>', article_html, re.S)
    if not m:
        raise ValueError(f"{slug}: <article class=\"prose\"> が見つかりません")
    body = m.group(1)
    # HTMLコメント除去
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    # h1・日付パラグラフ除去
    body = re.sub(r"<h1>.*?</h1>", "", body, flags=re.S)
    body = re.sub(r'<p class="article-date">.*?</p>', "", body, flags=re.S)
    # 記事末尾の定型フッター (自社サービスへの誘導) 除去
    body = re.sub(r'<div class="article-cta">.*?</div>', "", body, flags=re.S)
    # 「関連記事」セクション除去 (h2 + 直後の ul)
    body = re.sub(r"<h2>関連記事</h2>\s*<ul>.*?</ul>", "", body, flags=re.S)
    # 「出典」セクション: 最初の3リンクだけ残し、残りの <a> はテキスト化
    def trim_sources(sec):
        links = list(re.finditer(r"<a\s[^>]*>.*?</a>", sec, flags=re.S))
        if len(links) <= 3:
            return sec
        out = sec
        # 後ろから置き換え (位置ずれ防止)
        for lm in reversed(links[3:]):
            text = strip_tags_keep_text(lm.group(0))
            out = out[:lm.start()] + escape(text) + out[lm.end():]
        return out
    m2 = re.search(r"<h2>出典</h2>(.*?)(?=<h2>|$)", body, flags=re.S)
    if m2:
        body = body[:m2.start()] + "<h2>出典</h2>" + trim_sources(m2.group(1)) + body[m2.end():]
    # 残りの自サイト内リンク (href="/...") はリンクを外してテキストだけ残す
    def unwrap_internal(mo):
        inner = mo.group(2)
        return strip_tags_keep_text(inner)
    body = re.sub(r'<a\s[^>]*href="/[^"]*"[^>]*>(.*?)</a>',
                  lambda mo: strip_tags_keep_text(mo.group(1)), body, flags=re.S)
    # href/src を絶対 URL 化
    body = re.sub(r'(href|src)="/([^"]*)"',
                  lambda mo: f'{mo.group(1)}="{SITE}/{mo.group(2)}"', body)
    # 残る相対パスがあれば警告 (絶対化できなかったもの)
    rel = re.findall(r'(?:href|src)="(?!https?://|#|mailto:)([^"]*)"', body)
    if rel:
        print(f"  WARNING {slug}: 相対パスのリンクが残っています: {rel}", file=sys.stderr)
    # 空白行の整理
    body = re.sub(r"\n\s*\n+", "\n", body).strip()
    return body


def parse_article(path):
    s = open(path, encoding="utf-8").read()
    slug = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r'<link rel="canonical" href="([^"]+)"', s)
    link = m.group(1) if m else f"{SITE}/articles/{slug}"
    m = re.search(r"<title>(.*?)</title>", s)
    title = strip_tags_keep_text(m.group(1)) if m else slug
    title = re.sub(r"｜インディーズゲームの隠れ家.*$", "", title).strip()
    m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})">', s)
    if not m:
        raise ValueError(f"{slug}: 公開日 <time datetime> が見つかりません")
    date = m.group(1)
    m = re.search(r'<meta property="og:image" content="([^"]+)"', s)
    thumb = m.group(1) if m else ""
    if not thumb:
        print(f"  WARNING {slug}: og:image がありません (サムネイルなし)", file=sys.stderr)
    body = clean_body(s, slug)
    # 先頭にアイキャッチ画像
    if thumb:
        body = (f'<p><img src="{thumb}" alt="{escape(title)}" '
                f'width="1200" height="630" /></p>\n' + body)
    # 本文中のリンク数を数えてガイドライン自己点検
    n_links = len(re.findall(r"<a\s", body))
    text_len = len(strip_tags_keep_text(body))
    return {"slug": slug, "link": link, "title": title, "date": date,
            "thumb": thumb, "body": body, "n_links": n_links,
            "text_len": text_len}


def analytics_snippet(path):
    """snf:analytics 用 GA4 サンプルコード (仕様書の形式)。"""
    return (
        '<script async src="https://www.googletagmanager.com/gtag/js?id='
        + GA4_ID + '"></script>\n'
        '<script>\n'
        "window.dataLayer = window.dataLayer || [];\n"
        "function gtag(){dataLayer.push(arguments);}\n"
        "gtag('js', new Date());\n"
        f"gtag('config', '{GA4_ID}', {{'page_path': '{path}', "
        "'page_referrer': 'http://www.smartnews.com/', "
        "'campaign_source': 'SmartNews', 'campaign_medium': 'app'});\n"
        "</script>"
    )


def build_feed(items):
    now = datetime.now(JST).strftime("%a, %d %b %Y %H:%M:%S +0900")
    out = []
    out.append('<?xml version="1.0" encoding="UTF-8"?>')
    out.append('<rss version="2.0" '
               'xmlns:content="http://purl.org/rss/1.0/modules/content/" '
               'xmlns:dc="http://purl.org/dc/elements/1.1/" '
               'xmlns:media="http://search.yahoo.com/mrss/" '
               'xmlns:snf="http://www.smartnews.be/snf">')
    out.append("<channel>")
    out.append(f"<title>{escape(CHANNEL_TITLE)}</title>")
    out.append(f"<link>{CHANNEL_LINK}</link>")
    out.append(f"<description>{escape(CHANNEL_DESC)}</description>")
    out.append(f"<language>ja</language>")
    out.append(f"<copyright>{escape(COPYRIGHT)}</copyright>")
    out.append(f"<pubDate>{items[0]['pubdate']}</pubDate>")
    out.append(f"<lastBuildDate>{now}</lastBuildDate>")
    out.append("<ttl>60</ttl>")
    out.append(f"<snf:logo>{SITE}/assets/snf-logo.png</snf:logo>")
    out.append(f"<snf:darkModeLogo>{SITE}/assets/snf-logo-dark.png</snf:darkModeLogo>")
    for it in items:
        out.append("<item>")
        out.append(f"<title>{escape(it['title'])}</title>")
        out.append(f"<link>{it['link']}</link>")
        out.append(f"<guid isPermaLink=\"true\">{it['link']}</guid>")
        out.append(f"<pubDate>{it['pubdate']}</pubDate>")
        out.append(f"<dc:creator>{escape('オカピ研究所')}</dc:creator>")
        if it["thumb"]:
            out.append(f"<media:thumbnail url=\"{it['thumb']}\" />")
        out.append(f"<content:encoded><![CDATA[{it['body']}]]></content:encoded>")
        out.append(f"<snf:analytics><![CDATA[{analytics_snippet(it['path'])}]]></snf:analytics>")
        out.append("</item>")
    out.append("</channel>")
    out.append("</rss>")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--out", default=os.path.join(BASE, "smartformat.xml"))
    args = ap.parse_args()

    today = datetime.now(JST).date().isoformat()
    candidates = []
    for fname in os.listdir(ARTICLES_DIR):
        if not fname.endswith(".html") or fname in ("index.html", "template-article.html"):
            continue
        candidates.append(os.path.join(ARTICLES_DIR, fname))
    items = []
    for path in candidates:
        try:
            it = parse_article(path)
        except ValueError as e:
            print(f"  SKIP: {e}", file=sys.stderr)
            continue
        if it["date"] > today:
            print(f"  SKIP {it['slug']}: 未来の日付 {it['date']}", file=sys.stderr)
            continue
        it["pubdate"] = rfc822(it["date"])
        # analytics 用のパス (カノニカル URL のパス部分)
        it["path"] = re.sub(r"^https?://[^/]+", "", it["link"])
        items.append(it)
    items.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    # 2週間より古い記事はクロールされない場合があるため警告だけ出す
    cutoff = (datetime.now(JST).date() - timedelta(days=14)).isoformat()
    fresh = [i for i in items if i["date"] >= cutoff]
    if len(fresh) < args.count:
        print(f"  NOTE: 2週間以内の記事は {len(fresh)} 本のみ "
              f"(残りは {cutoff} より古い記事で補完)", file=sys.stderr)
    sel = items[:args.count]
    xml = build_feed(sel)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(xml)
    print(f"生成: {args.out} ({len(sel)} 本)")
    for it in sel:
        print(f"  {it['date']} {it['slug']} "
              f"本文{it['text_len']}字 リンク{it['n_links']}本 "
              f"サムネイル={'あり' if it['thumb'] else 'なし'}")
    # 2週間超えの記事が含まれていたら明示
    old = [i for i in sel if i["date"] < cutoff]
    if old:
        print(f"  NOTE: 2週間より古い記事 {len(old)} 本を含む: "
              + ", ".join(i["slug"] for i in old), file=sys.stderr)


if __name__ == "__main__":
    main()
