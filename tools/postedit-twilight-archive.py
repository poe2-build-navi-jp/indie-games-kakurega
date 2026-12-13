#!/usr/bin/env python3
"""2026-12-13追加の twilight-archive の後処理。
postedit-20261213.py と同じ型。
- 紹介文（JSONのreview）を「作品の紹介（公式サイトで確認した内容より）」へ移す
- 「掲載にあたって確認したこと」を追加する
- 「運営の実プレイ感想」は追記予定の文言にする
- プレイボタンの文言を直す
- 原作小説のカクヨムリンクを紹介セクション末尾に追加する
"""
import pathlib, re

ROOT = pathlib.Path('/home/hatch/workspace/indie-kakurega/site')

EDITS = {
('twilight-archive', 'ja'): {
'button': '▶ 公式サイトで遊ぶ',
'note': 'リンク先は公式サイトです。ブラウザですぐに遊べます。無料です。',
'intro_h': '作品の紹介', 'intro_sub': '公式サイトで確認した内容より',
'check_h': '掲載にあたって確認したこと', 'check_sub': '作者のページを開いて確認',
'checks': [
'公式サイトが開き、ブラウザですぐに遊べることを確認しました。無料で、ダウンロードや登録は不要です。',
'ひとりで撮ったはずの証明写真に写る見知らぬ男の手、行方不明の夫、写ってはいけない「何か」をめぐるホラーミステリーで、プレイヤーは探偵の助手として証拠写真やSNS、証言から謎に迫ります（公式サイトで確認）。',
'カクヨムで連載中の小説『TWILIGHT ARCHIVE ―久世探偵事務所怪異録―』の世界を舞台にしたゲームオリジナルの物語で、全4事件・24の結末です（公式サイトで確認）。',
'対応言語は日本語のみです。実況・配信は条件付きで、無料・非営利の実況や動画投稿は可、商用利用・収益化は原則禁止、最終シナリオと記念写真は配信・掲載不可、配信時はタイトルに【ネタバレあり】の明記が必要です（公式サイトで確認）。',
'申請文の内容と公開中のゲームの内容に大きな違いはありませんでした（2026年12月13日に公式サイトで確認）。',
],
'placeholder': '運営はまだプレイしていません。じっくり遊んでから追記します。',
'kakuyomu': '<p>原作小説『TWILIGHT ARCHIVE ―久世探偵事務所怪異録―』は<a href="https://kakuyomu.jp/works/11054822668350392876" target="_blank" rel="noopener">カクヨムで連載中</a>です。</p>',
},
('twilight-archive', 'en'): {
'button': '▶ Play on the official site',
'note': 'The link goes to the official site. Play right away in your browser, free.',
'intro_h': 'About this game', 'intro_sub': 'Based on the live game, checked on the official site',
'check_h': 'What we checked before listing', 'check_sub': "Checked on the developer's page",
'checks': [
'We confirmed the official site opens and the game is playable in the browser right away, free with no download or sign-up.',
"A horror mystery about a stranger's hand appearing in a proof photo taken alone, a missing husband, and something that must never be photographed. You play the detective's assistant, following evidence photos, social media and testimonies (confirmed on the official site).",
"Set in the world of the novel 'TWILIGHT ARCHIVE: Kuze Detective Agency Strange Records,' serialized on Kakuyomu, with 4 original cases and 24 endings (confirmed on the official site).",
'Japanese only. Streaming is allowed with conditions: free, non-commercial streams and videos are fine, commercial use and monetization are generally prohibited, the final scenario and the commemorative photo must not be streamed or posted, and streams must be marked (contains spoilers) in the title (confirmed on the official site).',
'The submission and the live game match (checked on the official site, December 13, 2026).',
],
'placeholder': "The editor has not played this game yet. Impressions will be added after spending proper time with it.",
'kakuyomu': '<p>The original novel, \'TWILIGHT ARCHIVE: Kuze Detective Agency Strange Records,\' is <a href="https://kakuyomu.jp/works/11054822668350392876" target="_blank" rel="noopener">serialized on Kakuyomu</a>.</p>',
},
}

REVIEW_H = {'ja': '運営の実プレイ感想', 'en': "Editor's hands-on impressions"}


def fix(slug, lang):
    e = EDITS[(slug, lang)]
    p = ROOT / ('en/games/%s.html' % slug if lang == 'en' else 'games/%s.html' % slug)
    s = p.read_text(encoding='utf-8')

    s2 = re.sub(r'(<a class="play-button"[^>]*>)[^<]*(</a>)',
        lambda m: m[1] + e['button'] + m[2], s, count=1)
    assert s2!= s, 'play button not found: %s' % p
    s = s2
    s2 = re.sub(r'(<p class="play-note">)[^<]*(</p>)',
        lambda m: m[1] + e['note'] + m[2], s, count=1)
    assert s2!= s, 'play note not found: %s' % p
    s = s2

    m = re.search(r'<section class="block">\n<h2>%s</h2>\n<div class="review-box">\n(.*?)</div>\n</section>'
        % re.escape(REVIEW_H[lang]), s, re.S)
    assert m, 'review section not found: %s' % p
    paras = m[1] + e['kakuyomu'] + '\n'
    new_sections = (
        '<section class="block">\n<h2>%s<span class="sub">%s</span></h2>\n<div class="review-box">\n%s</div>\n</section>\n\n'
        '<section class="block">\n<h2>%s<span class="sub">%s</span></h2>\n<ul>\n%s\n</ul>\n</section>\n\n'
        '<section class="block">\n<h2>%s</h2>\n<p class="lead">%s</p>\n</section>'
    ) % (e['intro_h'], e['intro_sub'], paras,
    e['check_h'], e['check_sub'],
        '\n'.join('<li>%s</li>' % c for c in e['checks']),
    REVIEW_H[lang], e['placeholder'])
    s = s[:m.start()] + new_sections + s[m.end():]
    p.write_text(s, encoding='utf-8')
    print('fixed', p)


for lang in ('ja', 'en'):
    fix('twilight-archive', lang)
print('done')
