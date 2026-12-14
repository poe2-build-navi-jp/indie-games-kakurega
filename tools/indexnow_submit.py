#!/usr/bin/env python3
"""隠れ家: IndexNow 送信（Bing 等へ URL 更新を通知。Google は IndexNow 非対応）。

使い方: python3 site/tools/indexnow_submit.py [URL ...]
- URL を指定しない場合は site/sitemap.xml の全 URL を送信する。
- 記事追加・更新のデプロイ後に実行する。キーファイル
  site/<KEY>.txt が公開されていることが前提。
"""
import json
import os
import re
import sys
import urllib.request
import urllib.error

SITE = "https://indie-games-kakurega.pages.dev"
HOST = "indie-games-kakurega.pages.dev"
KEY = "ffeeb95e9aa84b2e867aa526c9c06e6d"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # site/
ENDPOINT = "https://api.indexnow.org/indexnow"


def sitemap_urls():
    s = open(os.path.join(BASE, "sitemap.xml"), encoding="utf-8").read()
    return re.findall(r"<loc>([^<]+)</loc>", s)


def submit(urls):
    payload = {
        "host": HOST,
        "key": KEY,
        "keyLocation": f"{SITE}/{KEY}.txt",
        "urlList": urls,
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def main():
    urls = sys.argv[1:] or sitemap_urls()
    print(f"送信 {len(urls)} 件 -> {ENDPOINT}")
    # IndexNow の上限は 1 回 10,000 件
    for i in range(0, len(urls), 10000):
        batch = urls[i:i + 10000]
        status, body = submit(batch)
        print(f"  batch {i // 10000 + 1}: {len(batch)} 件, HTTP {status} {body[:200]}")
        if status not in (200, 202):
            sys.exit(1)


if __name__ == "__main__":
    main()
