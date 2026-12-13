#!/usr/bin/env python3
"""2026-12-13追加の1作品（asaichi-ikura-de-kau）の後処理。
postedit-20261213.py と同じ型で、以下を行う。
- 紹介文（JSONのreview）を「作品の紹介（作者の申請内容より）」へ移す
- 「掲載にあたって確認したこと」を追加する（1日目まで実際に遊んで確認済み）
- 「運営の実プレイ感想」は追記予定の文言にする
- プレイボタンの注記を直す（ボタン文言は既定のまま）
"""
import pathlib, re

ROOT = pathlib.Path('/home/hatch/workspace/indie-kakurega/site')

EDITS = {
    ('asaichi-ikura-de-kau', 'ja'): {
        'note': 'リンク先は作者のサイトです。ブラウザですぐに遊べます。無料で、ダウンロードや会員登録は不要です。',
        'intro_h': '作品の紹介', 'intro_sub': '作者の申請内容より',
        'check_h': '掲載にあたって確認したこと', 'check_sub': '作者のページを開いて確認',
        'checks': [
            '作者のサイト（asaichi-don-7days.bbbbz-16030316.chatgpt.site）が開き、ブラウザですぐに遊べることを確認しました。タイトル画面はなく、開くと直接「1日目/7」の朝市の画面から始まります。',
            '朝は魚を仕入れます。「少し待つ」で競り値が下がり、「今すぐ買う」で購入して、昼は丼の値段を決めて売ります。7日間で元手2万円を4万円にするのが目標で、注文の条件を達成するとボーナスがもらえます（2026年12月13日に実際に1日目まで遊んで確認）。',
            '基本プレイ無料で、ダウンロードや会員登録は不要です。広告は7日間の結果表示の下に1枠のみで、許可しなければ表示されません。ランキングへの登録は希望者のみログインが必要です。',
            '対応言語は日本語のみです。スマホのブラウザでも遊べます（2026年12月13日にiPhoneのブラウザで確認。横にはみ出しや文字の重なりはありませんでした）。',
            '実況・配信は可で、収益化もできます。スクリーンショットの使用も許可されています（申請内容とゲーム内の記載で確認）。',
            '申請文の内容と公開中のゲームの内容に大きな違いはありませんでした。申請文どおり、朝市で値段交渉をして材料を買うドタバタ相場ゲームです（2026年12月13日に確認）。',
        ],
        'placeholder': '運営の実プレイ感想は、じっくり遊んでから追記します。',
    },
    ('asaichi-ikura-de-kau', 'en'): {
        'note': 'The link goes to the developer\'s site. It runs right in the browser, free, with no download or sign-up needed.',
        'intro_h': 'About this game', 'intro_sub': "From the developer's application",
        'check_h': 'What we checked before listing', 'check_sub': "Checked on the developer's page",
        'checks': [
            'We confirmed the developer\'s site (asaichi-don-7days.bbbbz-16030316.chatgpt.site) opens and the game is playable in the browser right away. There is no title screen — it starts directly on the morning market of Day 1 of 7.',
            'In the morning you buy fish: waiting a little lowers the auction price, and buying now secures the fish. At lunch you set the price of your rice bowls and sell them. The goal is to turn ¥20,000 into ¥40,000 in 7 days, with bonuses for meeting order conditions (checked by playing through Day 1 on December 13, 2026).',
            'Free to play, with no download or sign-up needed. There is a single ad under the 7-day results screen, shown only with permission. Signing in is only needed to register a score on the ranking.',
            'Japanese only. It also works in a smartphone browser (checked in the iPhone browser on December 13, 2026, with no overflow or overlapping text).',
            'Streaming is allowed, including monetized content, and using game screenshots is permitted (confirmed in the submission and on the game page).',
            'The submission and the live game match: a lively haggling game at the morning market (checked on December 13, 2026).',
        ],
        'placeholder': "We will add the editor's impressions after spending proper time with the game.",
    },
}

REVIEW_H = {'ja': '運営の実プレイ感想', 'en': "Editor's hands-on impressions"}


def fix(slug, lang):
    e = EDITS[(slug, lang)]
    p = ROOT / ('en/games/%s.html' % slug if lang == 'en' else 'games/%s.html' % slug)
    s = p.read_text(encoding='utf-8')

    s2 = re.sub(r'(<p class="play-note">)[^<]*(</p>)',
                lambda m: m[1] + e['note'] + m[2], s, count=1)
    assert s2 != s, 'play note not found: %s' % p
    s = s2

    m = re.search(r'<section class="block">\n<h2>%s</h2>\n<div class="review-box">\n(.*?)</div>\n</section>'
                  % re.escape(REVIEW_H[lang]), s, re.S)
    assert m, 'review section not found: %s' % p
    paras = m[1]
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


for slug in ('asaichi-ikura-de-kau',):
    for lang in ('ja', 'en'):
        fix(slug, lang)
print('done')
