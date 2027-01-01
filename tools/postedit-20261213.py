#!/usr/bin/env python3
"""2026-12-13追加の2作品（internet4 / krillion-auf-deutsch）の後処理。
postedit-new-games.py と同じ型で、以下を行う。
- 紹介文（JSONのreview）を「作品の紹介（公式サイトで確認した内容より）」へ移す
- 「掲載にあたって確認したこと」を追加する
- 「運営の実プレイ感想」は追記予定の文言にする
- プレイボタンの文言を直す
- internet4（有料・Steam）のみ：価格バッジを ¥420 / $2.99 にし、JSON-LDの価格・
  プラットフォーム・OSを直す（add_game.py は無料・Webブラウザ前提で作るため）
"""
import pathlib, re, sys

ROOT = pathlib.Path('/home/hatch/workspace/indie-kakurega/site')

EDITS = {
    ('internet4', 'ja'): {
        'button': '▶ Steamで遊ぶ',
        'note': 'リンク先はSteamのストアページです。Windows版を購入して遊べます（¥420）。',
        'intro_h': '作品の紹介', 'intro_sub': '公式サイトで確認した内容より',
        'check_h': '掲載にあたって確認したこと', 'check_sub': '作者のページを開いて確認',
        'checks': [
            'Steamのストアページ（store.steampowered.com/app/5132020）が開くことを確認しました。2026年12月4日に早期アクセスが始まった有料作品（¥420）です。',
            '最大8人でひとつのブラウザを共有・同時操作し、開いたウェブサイトが釣り場になるゲームです。Wikipediaチャレンジ、リサーチバトル、釣りが遊べます（Steamストアで確認）。',
            '対応言語は日本語を含む16言語で、Windows専用です。スマホには対応していません（Steamストアで確認）。',
            '動画投稿・ライブ配信は個人・法人を問わず自由で、収益化もできます（Steamストアで確認）。',
            '申請文の内容と公開中のゲームの内容に大きな違いはありませんでした。申請文どおり、みんなでブラウザを共有して釣りやWikipediaチャレンジで遊ぶマルチプレイゲームです（2026年12月13日にSteamストアで確認）。',
        ],
        'placeholder': '運営はまだプレイしていません。じっくり遊んでから追記します。',
    },
    ('internet4', 'en'): {
        'button': '▶ Play on Steam',
        'note': 'The link goes to the Steam store page. Buy and play on Windows (¥420).',
        'intro_h': 'About this game', 'intro_sub': 'Based on the live game, checked on the official site',
        'check_h': 'What we checked before listing', 'check_sub': "Checked on the developer's page",
        'checks': [
            'We confirmed the Steam store page (store.steampowered.com/app/5132020) opens. Early Access began on December 4, 2026, and the game costs ¥420.',
            'Up to 8 players share and control a single browser, and the websites you open become fishing spots. Wikipedia challenges, research battles and fishing are included (confirmed on Steam).',
            'Languages: 16, including Japanese. Windows only, with no smartphone support (confirmed on Steam).',
            'Uploading videos and livestreaming are freely allowed for individuals and companies, including monetized content (confirmed on Steam).',
            'The submission and the live game match: a multiplayer game about sharing a browser to fish and play Wikipedia challenges together (checked on Steam, December 13, 2026).',
        ],
        'placeholder': "The editor has not played this game yet. Impressions will be added after spending proper time with it.",
    },
    ('krillion-auf-deutsch', 'ja'): {
        'button': '▶ 公式サイトで遊ぶ',
        'note': 'リンク先は公式サイト（krillion.de）です。登録やダウンロードは不要で、ブラウザですぐに遊べます。',
        'intro_h': '作品の紹介', 'intro_sub': '公式サイトで確認した内容より',
        'check_h': '掲載にあたって確認したこと', 'check_sub': '作者のページを開いて確認',
        'checks': [
            '公式サイト（krillion.de）が開き、デイリークイズがブラウザですぐに遊べることを確認しました。登録やダウンロードは不要です。',
            '毎日7問のオリジナル問題があり、1問の制限時間は25秒。思いつく人が少ない正解ほど高得点になります（公式サイトで確認）。',
            '国と首都を時間制限なしで練習できる Länderquiz があります（公式サイトで確認）。',
            '対応言語はドイツ語のみです。日本語・英語の表示はありません。スマホのブラウザでも遊べます（公式サイトで確認。申請ではスマホ対応が不明でしたが、公式サイトで対応を確認しました）。',
            '申請文の内容と公開中のゲームの内容に大きな違いはありませんでした。申請文どおり、ドイツ語の無料デイリークイズです（2026年12月13日に公式サイトで確認）。',
        ],
        'placeholder': '運営はまだプレイしていません。じっくり遊んでから追記します。',
    },
    ('krillion-auf-deutsch', 'en'): {
        'button': '▶ Play on the official site',
        'note': 'The link goes to the official site (krillion.de). No sign-up or download needed — it runs right in the browser.',
        'intro_h': 'About this game', 'intro_sub': 'Based on the live game, checked on the official site',
        'check_h': 'What we checked before listing', 'check_sub': "Checked on the developer's page",
        'checks': [
            'We confirmed the official site (krillion.de) opens and the daily quiz is playable in the browser right away, with no sign-up or download.',
            'Seven original questions a day, 25 seconds per question. The rarer your correct answer, the higher your score (confirmed on the official site).',
            'There is a Länderquiz for practicing countries and capitals with no time limit (confirmed on the official site).',
            'German only, with no Japanese or English text. It also works in a smartphone browser (confirmed on the official site; the submission left smartphone support unanswered).',
            'The submission and the live game match: a free German daily quiz (checked on the official site, December 13, 2026).',
        ],
        'placeholder': "The editor has not played this game yet. Impressions will be added after spending proper time with it.",
    },
}

REVIEW_H = {'ja': '運営の実プレイ感想', 'en': "Editor's hands-on impressions"}


def fix(slug, lang):
    e = EDITS[(slug, lang)]
    p = ROOT / ('en/games/%s.html' % slug if lang == 'en' else 'games/%s.html' % slug)
    s = p.read_text(encoding='utf-8')

    s2 = re.sub(r'(<a class="play-button"[^>]*>)[^<]*(</a>)',
                lambda m: m[1] + e['button'] + m[2], s, count=1)
    assert s2 != s, 'play button not found: %s' % p
    s = s2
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


def fix_internet4_price():
    """internet4 の価格表示を全ページで ¥420 / $2.99 に直す。"""
    changed = 0
    for p in list(ROOT.glob('**/*.html')):
        s = p.read_text(encoding='utf-8')
        orig = s

        def badge_block(m):
            block = m.group(0)
            if 'internet4' not in block:
                return block
            return block.replace('<span class="price-badge">無料</span>',
                                 '<span class="price-badge">¥420</span>').replace(
                '<span class="price-badge">Free</span>',
                '<span class="price-badge">$2.99</span>')

        # game-row / main-cap / rel-item の各ブロック内でだけ置き換える
        s = re.sub(r'<article class="game-row".*?</article>', badge_block, s, flags=re.S)
        s = re.sub(r'<article class="main-cap".*?</article>', badge_block, s, flags=re.S)
        s = re.sub(r'<a class="rel-item"[^>]*>.*?</a>', badge_block, s, flags=re.S)
        # 作品ページ本体のプレイボックス（rel-list には触らないこと）
        if '/games/internet4' in str(p) or p.name == 'internet4.html':
            s = re.sub(r'(<div class="play-box-action">.*?)(<span class="price-badge">)(?:無料|Free)(</span>)',
                       lambda m: m.group(1) + m.group(2) + ('¥420' if '無料' in m.group(0) or 'ja' in str(p) else '$2.99') + m.group(3),
                       s, count=1, flags=re.S)
            s = s.replace('"gamePlatform": "Web browser"', '"gamePlatform": "Steam"')
            s = s.replace('"operatingSystem": "Any"', '"operatingSystem": "Windows"')
            s = s.replace('"price": "0",\n    "priceCurrency": "JPY"', '"price": "420",\n    "priceCurrency": "JPY"')
            s = s.replace('"price": "0",\n    "priceCurrency": "USD"', '"price": "2.99",\n    "priceCurrency": "USD"')
        if s != orig:
            p.write_text(s, encoding='utf-8')
            changed += 1
            print('price fixed', p.relative_to(ROOT))
    return changed


for slug in ('internet4', 'krillion-auf-deutsch'):
    for lang in ('ja', 'en'):
        fix(slug, lang)
print('price fixes:', fix_internet4_price(), 'files')
print('done')
