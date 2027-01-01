(()=>{const K={fav:'kakurega_fav',later:'kakurega_later',played:'kakurega_played',cleared:'kakurega_cleared'};
const get=k=>{try{return JSON.parse(localStorage.getItem(K[k])||'[]')}catch(e){return[]}};
const set=(k,v)=>localStorage.setItem(K[k],JSON.stringify(v));
document.querySelectorAll('.my-actions').forEach(box=>{const slug=box.dataset.slug;
box.querySelectorAll('button[data-k]').forEach(b=>{const k=b.dataset.k;const upd=()=>b.setAttribute('aria-pressed',get(k).includes(slug));upd();
b.addEventListener('click',()=>{let v=get(k);v=v.includes(slug)?v.filter(x=>x!==slug):[...v,slug];set(k,v);upd();});});});
const root=document.getElementById('my-list-root');if(!root)return;const en=root.dataset.lang==='en';
fetch('/assets/games-data.json').then(r=>r.json()).then(games=>{const by={};games.forEach(g=>by[g.slug]=g);
const sec=(title,key)=>{const items=get(key).map(s=>by[s]).filter(Boolean);
return `<h2>${title}（${items.length}）</h2>`+(items.length?`<div class="my-grid">`+items.map(g=>`<div class="my-card"><a href="${en?'/en':''}/games/${g.slug}"><img src="${g.img}" alt="" loading="lazy"><br>${en?g.entitle:g.title}</a></div>`).join('')+`</div>`:`<p>${en?'Nothing saved yet.':'まだありません。作品ページのボタンから追加できます。'}</p>`);};
root.innerHTML=`<p>${en?'Played':'遊んだ記録'}: <strong>${get('played').length} / ${games.length}</strong>　${en?'Cleared':'クリア'}: <strong>${get('cleared').length} / ${games.length}</strong></p>`
+sec(en?'Favorites':'お気に入り','fav')+sec(en?'Play later':'あとで遊ぶ','later')+sec(en?'Played':'遊んだ作品','played')+sec(en?'Cleared':'クリアした作品','cleared');});})();
