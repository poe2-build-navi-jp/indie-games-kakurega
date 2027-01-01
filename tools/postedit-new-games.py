#!/usr/bin/env python3
"""生成直後の作品ページをスナホリ型に手直しする。
- 紹介文（JSONのreview）を「作品の紹介（作者の申請内容より）」へ移す
- 「掲載にあたって確認したこと」を追加する
- 「運営の実プレイ感想」は追記予定の文言にする
- プレイボタンの文言をアプリ向けに直す
"""
import pathlib, re, sys

ROOT = pathlib.Path('/home/hatch/workspace/indie-kakurega/site')

EDITS = {
    ('pushup-rpg', 'ja'): {
        'button': '▶ App Store / Google Playで入手',
        'note': 'リンク先は作者の公式サイト（pushup.quest/get）で、App StoreとGoogle Playの両方へ行けます。基本プレイ無料です。',
        'intro_h': '作品の紹介', 'intro_sub': '作者の申請内容より',
        'check_h': '掲載にあたって確認したこと', 'check_sub': '作者のページを開いて確認',
        'checks': [
            '公式サイト（pushup.quest/get）が開き、App StoreとGoogle Playの両方のボタンがあることを確認しました。両ストアとも基本プレイ無料です。',
            'App Storeの表示では、iPhoneのみ対応でiOS 17.0以降が必要、バージョン2.7.6、評価4.8（4,176件）です。',
            '対応言語は日本語を含む14言語で、App Storeの表示と一致します。',
            'カメラが数える6種目（腕立て伏せ・スクワット・腹筋・懸垂・ディップス・プランク）と全48体のモンスターのキャンペーンは、公式のプレスキットで確認しました。',
        ],
        'placeholder': '運営の実プレイ感想は、じっくり遊んでから追記します。',
    },
    ('pushup-rpg', 'en'): {
        'button': '▶ Get it on the App Store / Google Play',
        'note': "The link goes to the developer's official site (pushup.quest/get), with buttons for both the App Store and Google Play. Free to play.",
        'intro_h': 'About this game', 'intro_sub': "From the developer's application",
        'check_h': 'What we checked before listing', 'check_sub': "Checked on the developer's page",
        'checks': [
            'We confirmed the official site (pushup.quest/get) opens, with buttons for both the App Store and Google Play. The app is free on both stores.',
            'The App Store listing shows iPhone only, iOS 17.0 or later, version 2.7.6, and a 4.8 rating (4,176 ratings).',
            'Languages: 14 on iPhone, including Japanese, matching the App Store listing.',
            "The six movements tracked by the camera and the 48-monster campaign are confirmed in the developer's official press kit.",
        ],
        'placeholder': "We will add the editor's impressions after spending proper time with the game.",
    },
    ('pocket-auto-quest', 'ja'): {
        'button': '▶ 公式サイトで体験版・事前登録',
        'note': 'リンク先は作者の公式サイトです。ブラウザ体験版を今すぐ遊べます。Android版は2026年12月16日にGoogle Playで配信予定で、事前登録を受け付けています。',
        'intro_h': '作品の紹介', 'intro_sub': '作者の申請内容より',
        'check_h': '掲載にあたって確認したこと', 'check_sub': '作者のページを開いて確認',
        'checks': [
            '公式サイト（taq.kamekura-solutions.com）が開くことを確認しました。ブラウザ体験版を今すぐ遊べます。',
            'Android版は2026年12月16日にGoogle Playで配信予定で、現在は事前登録を受け付けています（開発者のプレスリリースで確認）。',
            '基本プレイ無料で、日本語・英語に対応しています。勝敗に影響する課金はなく、販売されているのは広告除去と4倍速のみです（Game Joltの公式ページで確認）。',
            'Google Playのページでは、3×2の盤面にモンスターを並べて戦うオートバトラーで、短いランを繰り返すゲームと紹介されています。',
        ],
        'placeholder': '運営の実プレイ感想は、じっくり遊んでから追記します。',
    },
    ('pocket-auto-quest', 'en'): {
        'button': '▶ Play the demo / pre-register on the official site',
        'note': "The link goes to the developer's official site. A free browser demo is playable now. The Android version launches on Google Play on December 16, 2026, and pre-registration is open.",
        'intro_h': 'About this game', 'intro_sub': "From the developer's application",
        'check_h': 'What we checked before listing', 'check_sub': "Checked on the developer's page",
        'checks': [
            'We confirmed the official site (taq.kamekura-solutions.com) opens, with a free browser demo playable now.',
            "The Android version launches on Google Play on December 16, 2026, and pre-registration is open (confirmed in the developer's press release).",
            'Free to play, in Japanese and English. Nothing that affects winning is for sale — only ad removal and 4x speed (confirmed on the official Game Jolt page).',
            'The Google Play page describes it as an auto-battler where you place monsters on a 3x2 board and repeat short runs.',
        ],
        'placeholder': "We will add the editor's impressions after spending proper time with the game.",
    },
}

REVIEW_H = {'ja': '運営の実プレイ感想', 'en': "Editor's hands-on impressions"}


def fix(slug, lang):
    e = EDITS[(slug, lang)]
    p = ROOT / ('en/games/%s.html' % slug if lang == 'en' else 'games/%s.html' % slug)
    s = p.read_text(encoding='utf-8')

    # 1. プレイボタンと注記
    s2 = re.sub(r'(<a class="play-button"[^>]*>)[^<]*(</a>)',
                lambda m: m[1] + e['button'] + m[2], s, count=1)
    assert s2 != s, 'play button not found: %s' % p
    s = s2
    s2 = re.sub(r'(<p class="play-note">)[^<]*(</p>)',
                lambda m: m[1] + e['note'] + m[2], s, count=1)
    assert s2 != s, 'play note not found: %s' % p
    s = s2

    # 2. 感想セクションを抜き出し、紹介＋確認セクションを差し込む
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


for slug in ('pushup-rpg', 'pocket-auto-quest'):
    for lang in ('ja', 'en'):
        fix(slug, lang)
print('done')
