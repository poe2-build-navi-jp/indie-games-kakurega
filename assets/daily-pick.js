// Today's pick: deterministic by JST date. No server send.
(function(){
 var el=document.getElementById('daily-pick'); if(!el) return;
 var lang=el.getAttribute('data-lang')||'ja';
 var L=lang==='en'?{kicker:"Today's pick",play:'View this game',share:'Share on X',text:function(t){return "Today's pick at Indie Games Kakurega: "+t;}}
   :{kicker:'今日のおすすめ',play:'この作品を見る',share:'Xでシェア',text:function(t){return '今日のおすすめは「'+t+'」｜インディーズゲームの隠れ家';}};
 fetch('/assets/daily-pick.json').then(function(r){return r.json();}).then(function(data){
  var list=data[lang]; if(!list||!list.length) return;
  var now=new Date(), jst=new Date(now.getTime()+(9*60+now.getTimezoneOffset())*60000);
  var key=jst.getFullYear()+'-'+(jst.getMonth()+1)+'-'+jst.getDate();
  var h=2166136261; for(var i=0;i<key.length;i++){h^=key.charCodeAt(i);h=Math.imul(h,16777619);}
  var g=list[Math.abs(h)%list.length];
  var url='https://indie-games-kakurega.pages.dev'+g.u;
  var share='https://x.com/intent/post?text='+encodeURIComponent(L.text(g.t))+'&url='+encodeURIComponent(url)+'&hashtags='+encodeURIComponent(lang==='en'?'indiegame':'インディーゲーム');
  el.innerHTML='';
  var a=document.createElement('a');a.className='daily-pick-thumb';a.href=g.u;
  var img=document.createElement('img');img.src=g.i;img.alt=g.t;img.width=920;img.height=430;a.appendChild(img);
  var body=document.createElement('div');body.className='daily-pick-body';
  var k=document.createElement('p');k.className='daily-pick-kicker';k.textContent=L.kicker+' · '+key;
  var h3=document.createElement('h3');var ha=document.createElement('a');ha.href=g.u;ha.textContent=g.t;h3.appendChild(ha);
  var p=document.createElement('p');p.className='daily-pick-desc';p.textContent=g.d;
  var row=document.createElement('div');row.className='x-share-row';
  var play=document.createElement('a');play.className='link-button';play.href=g.u;play.textContent=L.play;
  var sh=document.createElement('a');sh.className='x-share-btn';sh.href=share;sh.target='_blank';sh.rel='noopener';
  sh.innerHTML='<span class="x-mark">𝕏</span>';sh.appendChild(document.createTextNode(L.share));
  row.appendChild(play);row.appendChild(sh);
  body.appendChild(k);body.appendChild(h3);body.appendChild(p);body.appendChild(row);
  el.appendChild(a);el.appendChild(body);el.hidden=false;
 }).catch(function(){});
})();
