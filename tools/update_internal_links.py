#!/usr/bin/env python3
"""隠れ家: 内部リンク最適化（トップ新着＋個別記事の関連・導線）。

使い方: python3 site/tools/update_internal_links.py
- トップ (index.html / en/index.html) の latest-articles ブロックを
  最新24記事のカードで再生成する。
- 個別記事末尾の「関連記事」をテーマの近い記事5本で再生成する
  (slug・タイトル類似度。本文でリンク済みは避け、被リンクの偏りをならす。
   手書きの「あわせて読みたい」は残す)。
- 関連記事の下に「あわせて探す」導線を付ける: テーマに合うジャンル棚 /
  本文で名前が出ている掲載ゲーム(最大3) / 週間ランキング / ゲームメディア一覧。
- 定型フッター(article-cta)が無い記事には補う。
何度実行しても同じ結果になる。記事追加時は build_feed.py とあわせて再実行。
"""
import collections, html as htmlmod, math, os, re, sys
from datetime import datetime

SITE = "https://indie-games-kakurega.pages.dev"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST_COUNT, RELATED_COUNT = 24, 5
STOP = {"indie","game","games","recommendations","best","free","how","to",
        "guide","for","the","a","an","and","with","your","you","on","in",
        "of","2026","2027","5","top"}
SHELVES = [
    ("horror", ("horror","ホラー")),
    ("escape", ("escape","mystery","detective","nazotoki","脱出","謎解き","推理")),
    ("puzzle", ("puzzle","パズル")),
    ("card", ("card","mahjong","カード","麻雀")),
    ("roguelike", ("roguelike","roguelite","ローグライク")),
    ("rpg", ("rpg",)),
    ("shooting", ("shooting","shooter","シューティング")),
    ("simulation", ("simulation","management","farming","tycoon","シミュレーション","経営","農場")),
    ("action", ("action","アクション")),
]

def clean_title(raw):
    t = htmlmod.unescape(re.sub(r"<[^>]+>", "", raw))
    t = re.sub(r"｜インディーズゲームの隠れ家.*$", "", t).strip()
    return re.sub(r"\s*[|—–-]\s*Indie Games Kakurega.*$", "", t).strip()

def parse_article(path, lang):
    s = open(path, encoding="utf-8").read()
    slug = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    title = clean_title(m.group(1)) if m else slug
    m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})">', s) or \
        re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})"', s)
    date = m.group(1) if m else "2000-01-01"
    m = re.search(r'<meta property="og:image" content="([^"]+)"', s)
    thumb = re.sub(r"^https?://[^/]+", "", m.group(1)) if m else "/assets/og-default-small.jpg"
    prefix = "/en" if lang == "en" else ""
    body = re.split(r"<!-- internal-links:start -->|<h2>(?:関連記事|Related [Aa]rticles)</h2>", s)[0]
    linked = set(re.findall(r'href="[^"]*/articles/([a-z0-9-]+?)(?:\.html)?["#]', body))
    linked.discard(slug)
    text = htmlmod.unescape(re.sub(r"<[^>]+>", " ", body))
    return {"slug":slug,"title":title,"date":date,"path":path,
            "href":f"{prefix}/articles/{slug}","thumb":thumb,
            "linked":linked,"text":text,"body":body}

def collect(lang):
    sub = os.path.join("en","articles") if lang=="en" else "articles"
    items = [parse_article(os.path.join(BASE,sub,f), lang)
             for f in sorted(os.listdir(os.path.join(BASE,sub)))
             if f.endswith(".html") and f not in ("index.html","template-article.html")]
    items.sort(key=lambda x:(x["date"],x["slug"]), reverse=True)
    return items

def features(it):
    f = collections.Counter()
    for tok in it["slug"].split("-"):
        if tok and tok not in STOP: f["s:"+tok] += 3.0
    title = it["title"].lower()
    for w in re.findall(r"[a-z0-9]+", title):
        if w not in STOP and len(w)>2: f["w:"+w] += 1.0
    jp = re.sub(r"[^ぁ-んァ-ヶ一-龠ー]", "", title)
    for i in range(len(jp)-1): f["j:"+jp[i:i+2]] += 0.7
    return f

def related_map(items):
    feats = {it["slug"]:features(it) for it in items}
    df = collections.Counter()
    for f in feats.values():
        for k in f: df[k]+=1
    n=len(items); vec={}
    for slug,f in feats.items():
        v={k:c*math.log((n+1)/(df[k]+1)) for k,c in f.items()}
        norm=math.sqrt(sum(x*x for x in v.values())) or 1.0
        vec[slug]={k:x/norm for k,x in v.items()}
    def sim(a,b):
        va,vb=vec[a],vec[b]
        if len(va)>len(vb): va,vb=vb,va
        return sum(x*vb.get(k,0.0) for k,x in va.items())
    scores={}
    for it in items:
        cand=[]
        for o in items:
            if o["slug"]==it["slug"]: continue
            sc=sim(it["slug"],o["slug"]) - (0.25 if o["slug"] in it["linked"] else 0)
            if pick_shelf(it) and pick_shelf(it)==pick_shelf(o): sc+=0.12
            cand.append((sc,o["date"],o["slug"]))
        cand.sort(reverse=True); scores[it["slug"]]=cand
    picks={it["slug"]:[c[2] for c in scores[it["slug"]][:RELATED_COUNT]] for it in items}
    for _ in range(4):
        inbound=collections.Counter()
        for lst in picks.values(): inbound.update(lst)
        new={}
        for it in items:
            ranked=sorted(scores[it["slug"]],
                key=lambda c:c[0]+(0.30 if inbound[c[2]]==0 else
                                   0.12 if inbound[c[2]]==1 else
                                   -0.03*max(0,inbound[c[2]]-6)), reverse=True)
            new[it["slug"]]=[c[2] for c in ranked[:RELATED_COUNT]]
        if new==picks: break
        picks=new
    # 被リンク0の記事を、最も近い記事の末尾枠へ差し込んで孤立をなくす
    score_of={a:{c[2]:c[0] for c in cand} for a,cand in scores.items()}
    for _ in range(len(items)):
        inbound=collections.Counter()
        for lst in picks.values(): inbound.update(lst)
        orphans=[it["slug"] for it in items if inbound[it["slug"]]==0]
        if not orphans: break
        orphan=orphans[0]
        hosts=sorted((score_of[it["slug"]].get(orphan,-9),it["slug"])
                     for it in items if it["slug"]!=orphan and orphan not in picks[it["slug"]])
        placed=False
        for _,host in reversed(hosts):
            lst=picks[host]
            # 被リンクが2以上ある末尾側の枠と入れ替える
            for i in range(len(lst)-1,-1,-1):
                if inbound[lst[i]]>=2:
                    lst[i]=orphan; placed=True; break
            if placed: break
        if not placed: break
    return picks

def shelf_h1(lang,shelf):
    path=os.path.join(BASE,"en" if lang=="en" else "",shelf,"index.html")
    if not os.path.exists(path): return None
    m=re.search(r"<h1[^>]*>(.*?)</h1>",open(path,encoding="utf-8").read(),re.S)
    return clean_title(m.group(1)) if m else shelf

def pick_shelf(it):
    hay=(it["slug"]+" "+it["title"]).lower()
    for shelf,keys in SHELVES:
        if any(k in hay for k in keys): return shelf
    return None

def collect_games(lang):
    sub=os.path.join("en","games") if lang=="en" else "games"
    gdir=os.path.join(BASE,sub); games=[]
    if not os.path.isdir(gdir): return games
    for fname in sorted(os.listdir(gdir)):
        if not fname.endswith(".html") or fname=="index.html": continue
        s=open(os.path.join(gdir,fname),encoding="utf-8").read()
        m=re.search(r"<title>(.*?)</title>",s,re.S)
        title=clean_title(m.group(1)) if m else fname[:-5]
        core=re.split(r"[（(]",title)[0].strip().strip("『』")
        prefix="/en" if lang=="en" else ""
        games.append({"slug":fname[:-5],"title":title,"core":core,
                      "href":f"{prefix}/games/{fname[:-5]}"})
    return games

def mentioned_games(it,games):
    out=[]
    for g in games:
        if len(g["core"])<3: continue
        if f"/games/{g['slug']}" in it["body"]: continue
        if g["core"] in it["text"]: out.append(g)
        if len(out)>=3: break
    return out

def shelf_game_slugs(lang,shelf):
    path=os.path.join(BASE,"en" if lang=="en" else "",shelf or "","index.html")
    if not os.path.exists(path): return []
    s=open(path,encoding="utf-8").read()
    prefix="/en" if lang=="en" else ""
    return list(dict.fromkeys(re.findall(rf'href="{prefix}/games/([a-z0-9-]+)"',s)))

def recommended_games(lang,it,games):
    """本文で名前が出た掲載ゲームを優先し、足りなければジャンル棚の
    掲載ゲームから記事ごとにずらして選ぶ（送客と被リンク分散）。"""
    out=mentioned_games(it,games)
    if len(out)>=3: return out[:3]
    by_slug={g["slug"]:g for g in games}
    pool=[by_slug[x] for x in shelf_game_slugs(lang,pick_shelf(it)) if x in by_slug]
    if not pool: pool=games
    if pool:
        start=sum(it["slug"].encode())%len(pool)
        for i in range(len(pool)):
            g=pool[(start+i)%len(pool)]
            if g not in out and f"/games/{g['slug']}" not in it["body"]:
                out.append(g)
            if len(out)>=3: break
    return out

def date_label(date,lang):
    d=datetime.strptime(date,"%Y-%m-%d")
    return d.strftime("%B %-d, %Y") if lang=="en" else f"{d.year}年{d.month}月{d.day}日"

def card(it,lang):
    return ('<div class="card">\n'
      f'<a class="card-thumb" href="{it["href"]}" tabindex="-1" aria-hidden="true">'
      f'<img src="{it["thumb"]}" alt="" width="920" height="430" loading="lazy"></a>\n'
      f'<h3><a href="{it["href"]}">{htmlmod.escape(it["title"])}</a></h3>\n'
      f'<p class="date">{date_label(it["date"],lang)}</p>\n</div>')

def update_top(lang,items):
    path=os.path.join(BASE,"en","index.html") if lang=="en" else os.path.join(BASE,"index.html")
    s=open(path,encoding="utf-8").read()
    block='<div class="cards">\n'+"\n".join(card(it,lang) for it in items[:LATEST_COUNT])+"\n</div>"
    new,n=re.subn(r"(<!-- latest-articles:start -->).*?(<!-- latest-articles:end -->)",
                  lambda m:m.group(1)+"\n"+block+"\n"+m.group(2),s,flags=re.S)
    if n==0:
        print(f"WARNING: {path} に latest-articles マーカーがありません",file=sys.stderr); return 0
    if new!=s: open(path,"w",encoding="utf-8").write(new)
    return min(LATEST_COUNT,len(items))

def link_block(lang,it,rel_items,games):
    prefix="/en" if lang=="en" else ""
    if lang=="en":
        rel_h,hub_h="Related articles","Keep exploring"
        ranking_label,media_label="Weekly Ranking","Game Media"
        cta=('    <div class="article-cta">\n'
             '      <p><a href="/en/">Find a game (top page) →</a></p>\n'
             '      <p><a href="/en/submit">Made a game? Submit it here →</a></p>\n    </div>\n')
    else:
        rel_h,hub_h="関連記事","あわせて探す"
        ranking_label,media_label="週間ランキング","ゲームメディア"
        cta=('    <div class="article-cta">\n'
             '      <p><a href="/">ゲームを探す（トップページ）→</a></p>\n'
             '      <p><a href="/submit">ゲームを作った方へ：掲載申請はこちら →</a></p>\n    </div>\n')
    lis="\n".join(f'      <li><a href="{r["href"]}">{htmlmod.escape(r["title"])}</a></li>' for r in rel_items)
    hub=[]; shelf=pick_shelf(it)
    if shelf:
        label=shelf_h1(lang,shelf)
        if label: hub.append(f'      <li><a href="{prefix}/{shelf}/">{htmlmod.escape(label)}</a></li>')
    mg=recommended_games(lang,it,games)
    for g in mg:
        hub.append(f'      <li><a href="{g["href"]}">{htmlmod.escape(g["title"])}</a></li>')
    hub.append(f'      <li><a href="{prefix}/ranking/">{ranking_label}</a></li>')
    hub.append(f'      <li><a href="{prefix}/articles/">{media_label}</a></li>')
    block=("    <!-- internal-links:start -->\n"
           f"    <h2>{rel_h}</h2>\n    <ul>\n{lis}\n    </ul>\n"
           f"    <h2>{hub_h}</h2>\n    <ul>\n"+"\n".join(hub)+"\n    </ul>\n"
           "    <!-- internal-links:end -->\n\n    ")
    return block,cta,len(mg)

def update_articles(lang,items):
    by_slug={it["slug"]:it for it in items}
    picks=related_map(items); games=collect_games(lang)
    changed=game_links=0
    for it in items:
        s=open(it["path"],encoding="utf-8").read()
        block,cta,ng=link_block(lang,it,[by_slug[x] for x in picks[it["slug"]]],games)
        game_links+=ng
        if "<!-- internal-links:start -->" in s:
            new,n=re.subn(r"    <!-- internal-links:start -->.*?<!-- internal-links:end -->\n\n    ",
                          lambda m:block,s,flags=re.S)
        else:
            new,n=re.subn(r"    <h2>(?:関連記事|Related [Aa]rticles)</h2>\s*<ul>.*?</ul>\s*",
                          lambda m:block,s,flags=re.S)
            if n==0 and '<div class="article-cta">' in s:
                new=s.replace('<div class="article-cta">',block+'<div class="article-cta">',1); n=1
            elif n==0 and "</article>" in s:
                new=s.replace("</article>",block+"</article>",1); n=1
        if n==0:
            print(f"WARNING: {it['path']} に挿入位置がありません",file=sys.stderr); continue
        if 'class="article-cta"' not in new:
            new=new.replace("</article>",cta+"  </article>",1)
        if new!=s:
            open(it["path"],"w",encoding="utf-8").write(new); changed+=1
    inbound=collections.Counter()
    for lst in picks.values(): inbound.update(lst)
    orphans=[it["slug"] for it in items if inbound[it["slug"]]==0]
    return changed,game_links,orphans

def main():
    for lang in ("ja","en"):
        items=collect(lang)
        n_top=update_top(lang,items)
        changed,game_links,orphans=update_articles(lang,items)
        print(f"{lang}: 記事 {len(items)} 本、トップ新着 {n_top} 件、"
              f"内部リンク更新 {changed} 本、掲載ゲーム導線 {game_links} 件、"
              f"関連記事からの被リンクなし {len(orphans)} 本 {orphans[:10]}")

if __name__=="__main__":
    main()
