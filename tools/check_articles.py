#!/usr/bin/env python3
"""トップページ等の article タグ崩れを防ぐ検査（2026-12-10 追加）。

2026-12-10 にトップページで `<article class="main-cap">` / `<article class="game-row">`
の先頭の `<` が抜け落ち、タグではなく文字として表示される崩れが起きた。
原因は特定できていないため、書き込み系スクリプトとデプロイ前にこの検査を通す。

検査内容（site/ 配下の全 HTML）:
  1. 行頭に `<` なしで始まるタグ（例: `article class="..."`）がないこと
  2. `<article` の数と `</article>` の数がファイルごとに一致すること

使い方:
    python3 tools/check_articles.py            # 検査だけ（失敗時は終了コード 1）
    python3 tools/check_articles.py --quiet    # 失敗時のみ表示

add_game.py は書き込み後にこの検査を自動で実行し、失敗したら終了コード 1 で止まる。
デプロイ前にも実行すること。
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# 行頭に < なしで始まるタグ（よくあるタグ名 + 属性の形）。HTML の文章では現れない形。
BARE_TAG = re.compile(
    r'(?m)^[ \t]*(article|div|section|span|a|img|ul|ol|li|h[1-6]|p|aside|nav|header|footer|main|figure|figcaption|button|input|label|table|tr|td|th)\s+(class|id|href|src|alt|aria-|data-|role|tabindex|width|height)='
)


def check_file(path):
    """1ファイル検査。問題のリスト [(行番号, 内容)] を返す。"""
    text = path.read_text(encoding='utf-8', errors='replace')
    problems = []
    for m in BARE_TAG.finditer(text):
        line_no = text[:m.start()].count('\n') + 1
        problems.append((line_no, text.splitlines()[line_no - 1].strip()[:100]))
    opens = len(re.findall(r'<article[\s>]', text))
    closes = text.count('</article>')
    if opens != closes:
        problems.append((0, '<article %d 個に対して </article> %d 個（数が合いません）' % (opens, closes)))
    return problems


def main():
    quiet = '--quiet' in sys.argv
    bad = {}
    for path in sorted(ROOT.rglob('*.html')):
        problems = check_file(path)
        if problems:
            bad[str(path.relative_to(ROOT))] = problems
    if bad:
        print('■ article タグ検査：問題があります（デプロイしないでください）')
        for rel, problems in bad.items():
            for line_no, snippet in problems:
                where = ('%s:%d' % (rel, line_no)) if line_no else rel
                print('  %s: %s' % (where, snippet))
        return 1
    if not quiet:
        print('■ article タグ検査：問題なし')
    return 0


if __name__ == '__main__':
    sys.exit(main())
