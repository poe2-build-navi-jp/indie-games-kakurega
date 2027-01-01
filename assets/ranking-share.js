// Weekly ranking share image: drawn locally on canvas. Nothing is sent to a server.
(function(){
 var box=document.getElementById('ranking-share'); if(!box) return;
 var lang=box.getAttribute('data-lang')||'ja';
 var L=lang==='en'?{title:'Weekly Ranking',site:'Indie Games Kakurega',plays:'plays started',dl:'Download image',share:'Post on X',note:'The image is made in your browser. Download it, then attach it to your post.',text:'This week\'s Indie Games Kakurega weekly ranking'}
  :{title:'週間ランキング',site:'インディーズゲームの隠れ家',plays:'回プレイ開始',dl:'画像をダウンロード',share:'Xに投稿',note:'画像はブラウザの中で作られます。ダウンロードして、投稿に添付してください。',text:'インディーズゲームの隠れ家、今週の週間ランキング'};
 var rows=[].slice.call(document.querySelectorAll('.rank-list .rank-row')).slice(0,8).map(function(r){
  var t=r.querySelector('.rank-title'); var title='';
  if(t){for(var i=0;i<t.childNodes.length;i++){if(t.childNodes[i].nodeType===3)title+=t.childNodes[i].textContent;}}
  var c=r.querySelector('.rank-count strong');
  return {no:(r.querySelector('.rank-no')||{}).textContent||'',title:title.trim(),count:c?c.textContent.trim():''};
 });
 if(!rows.length) return;
 var periodEl=document.querySelector('.rank-period');
 var period=periodEl?periodEl.textContent.trim():'';
 var canvas=document.createElement('canvas');canvas.width=1200;canvas.height=675;canvas.className='ranking-share-canvas';
 var x=canvas.getContext('2d');
 x.fillStyle='#171a21';x.fillRect(0,0,1200,675);
 x.fillStyle='#f5c542';x.fillRect(0,0,1200,10);
 x.fillStyle='#ffffff';x.font='bold 52px sans-serif';x.fillText(L.title,60,92);
 x.font='26px sans-serif';x.fillStyle='#c9d1d9';x.fillText(L.site,60,134);
 if(period){x.font='22px sans-serif';x.fillStyle='#9aa4b2';x.fillText(period.slice(0,64),60,168);}
 var y=224;
 rows.forEach(function(r){
  x.fillStyle='#f5c542';x.font='bold 34px sans-serif';x.fillText(r.no,60,y);
  x.fillStyle='#ffffff';x.font='bold 32px sans-serif';
  var title=r.title; while(x.measureText(title).width>680&&title.length>4)title=title.slice(0,-2);
  if(title!==r.title)title+='…';
  x.fillText(title,140,y);
  x.fillStyle='#c9d1d9';x.font='26px sans-serif';x.textAlign='right';
  x.fillText(r.count+(lang==='en'?' ':'')+L.plays,1140,y);x.textAlign='left';
  y+=54;
 });
 x.fillStyle='#9aa4b2';x.font='22px sans-serif';
 x.fillText('indie-games-kakurega.pages.dev/ranking/',60,640);
 var dl=document.createElement('a');dl.className='link-button';dl.textContent=L.dl;dl.download='kakurega-weekly-ranking.png';
 dl.href=canvas.toDataURL('image/png');
 var url='https://indie-games-kakurega.pages.dev'+(lang==='en'?'/en/ranking/':'/ranking/');
 var sh=document.createElement('a');sh.className='x-share-btn';sh.target='_blank';sh.rel='noopener';
 sh.href='https://x.com/intent/post?text='+encodeURIComponent(L.text)+'&url='+encodeURIComponent(url)+'&hashtags='+encodeURIComponent(lang==='en'?'indiegame':'インディーゲーム');
 sh.innerHTML='<span class="x-mark">𝕏</span>';sh.appendChild(document.createTextNode(L.share));
 var note=document.createElement('p');note.className='ranking-share-note';note.textContent=L.note;
 var row=document.createElement('div');row.className='x-share-row';row.appendChild(dl);row.appendChild(sh);
 box.appendChild(canvas);box.appendChild(note);box.appendChild(row);box.hidden=false;
})();
