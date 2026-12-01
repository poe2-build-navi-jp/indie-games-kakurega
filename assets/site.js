// ストア風UIの小さな拡張。すべての内容はHTMLに書かれていて、
// このスクリプトが無くても読める・リンクをたどれる（クローラー向け）。
(function () {
  // GA4 へのイベント送信（GAが読み込まれていなければ何もしない）
  function track(name, params) {
    if (typeof window.gtag === 'function') window.gtag('event', name, params);
  }
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- 注目カルーセル ----
  document.querySelectorAll('[data-carousel]').forEach(function (root) {
    var slides = Array.prototype.slice.call(root.querySelectorAll('.main-cap'));
    if (slides.length < 2) return;
    var dots = root.querySelector('.carousel-dots');
    var i = 0, timer = null;
    slides.forEach(function (s, n) {
      var b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('aria-label', s.getAttribute('aria-label') || String(n + 1));
      b.addEventListener('click', function () { show(n); restart(); });
      dots.appendChild(b);
      // 右側の小さなスクショにマウスを乗せると大きな画像を差し替える
      var art = s.querySelector('.main-cap-art img');
      var original = art.getAttribute('src');
      s.querySelectorAll('.main-cap-shots img').forEach(function (img) {
        // 小さいスクショは縮小版なので、大きく見せるときは元の画像を使う
        img.addEventListener('mouseenter', function () { art.src = img.src.replace('/thumb/', '/'); });
        img.addEventListener('mouseleave', function () { art.src = original; });
      });
    });
    function show(n) {
      i = (n + slides.length) % slides.length;
      // 次のスライドの大きな画像だけ先に読み込んでおく（全部を一度に読み込まない）
      var nextArt = slides[(i + 1) % slides.length].querySelector('.main-cap-art img');
      if (nextArt) nextArt.loading = 'eager';
      slides.forEach(function (s, k) { s.classList.toggle('is-active', k === i); });
      Array.prototype.forEach.call(dots.children, function (d, k) {
        d.setAttribute('aria-current', k === i ? 'true' : 'false');
      });
    }
    function restart() {
      if (reduceMotion) return;
      clearInterval(timer);
      timer = setInterval(function () { show(i + 1); }, 7000);
    }
    root.querySelector('.prev').addEventListener('click', function () { show(i - 1); restart(); });
    root.querySelector('.next').addEventListener('click', function () { show(i + 1); restart(); });
    // スマホ：左右のスワイプで切り替え
    var x0 = null, y0 = null;
    root.addEventListener('touchstart', function (e) {
      x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; clearInterval(timer);
    }, { passive: true });
    root.addEventListener('touchend', function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0;
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) show(i + (dx < 0 ? 1 : -1));
      x0 = null;
      restart();
    }, { passive: true });
    root.addEventListener('mouseenter', function () { clearInterval(timer); });
    root.addEventListener('mouseleave', restart);
    root.classList.add('is-ready');
    show(0);
    restart();
  });

  // ---- 作品ページ：スクショのサムネイルで大画像を切り替える ----
  var mainImg = document.querySelector('.media-main-img');
  if (mainImg) {
    document.querySelectorAll('.media-thumb').forEach(function (a) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        var img = a.querySelector('img');
        mainImg.src = a.getAttribute('href');
        mainImg.alt = img.alt || mainImg.alt;
        document.querySelectorAll('.media-thumb').forEach(function (t) { t.classList.toggle('is-active', t === a); });
      });
    });
  }

  // ---- 一覧：行にマウスを乗せると右側にスクショのプレビュー ----
  document.querySelectorAll('.list-preview').forEach(function (wrap) {
    var panel = wrap.querySelector('.hover-preview');
    var rows = wrap.querySelectorAll('.game-row[data-shots]');
    if (!panel || rows.length < 2) return;  // 1作品だけの一覧では、プレビュー欄を出さない
    wrap.classList.add('has-preview');
    function fill(row) {
      rows.forEach(function (r) { r.classList.toggle('is-hover', r === row); });
      panel.innerHTML = '';
      var h = document.createElement('h3');
      h.textContent = row.querySelector('h3 a').textContent;
      panel.appendChild(h);
      var tags = row.querySelector('.tag-row');
      if (tags) panel.appendChild(tags.cloneNode(true));
      row.getAttribute('data-shots').split(',').forEach(function (src) {
        var img = document.createElement('img');
        img.src = src; img.alt = ''; img.loading = 'lazy';
        panel.appendChild(img);
      });
    }
    rows.forEach(function (r) { r.addEventListener('mouseenter', function () { fill(r); }); });
    fill(rows[0]);
  });

  // ---- 一覧：タグで絞り込み（3作品以上ある一覧だけ）。選んだタグをすべて持つ作品を残す ----
  document.querySelectorAll('.list-preview').forEach(function (wrap) {
    var rows = Array.prototype.slice.call(wrap.querySelectorAll('.game-row'));
    if (rows.length < 3) return;
    var en = document.documentElement.lang === 'en';
    var count = {};
    var rowTags = rows.map(function (r) {
      var tags = Array.prototype.map.call(r.querySelectorAll('.tag-chip'), function (t) { return t.textContent.trim(); });
      tags.forEach(function (t) { count[t] = (count[t] || 0) + 1; });
      return tags;
    });
    // 1作品にしか付いていない・全作品に付いているタグは絞り込みに使えないので出さない
    var tags = Object.keys(count).filter(function (t) { return count[t] > 1 && count[t] < rows.length; })
      .sort(function (a, b) { return count[b] - count[a]; });
    if (!tags.length) return;
    var bar = document.createElement('div');
    bar.className = 'tag-filter';
    var label = document.createElement('span');
    label.className = 'tag-filter-label';
    label.textContent = en ? 'Narrow by tag' : 'タグで絞り込む';
    bar.appendChild(label);
    var result = document.createElement('span');
    result.className = 'tag-filter-result';
    result.setAttribute('aria-live', 'polite');
    var picked = {};
    tags.forEach(function (t) {
      var b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('aria-pressed', 'false');
      b.textContent = t + ' (' + count[t] + ')';
      b.addEventListener('click', function () {
        picked[t] = !picked[t];
        if (picked[t]) track('select_content', { content_type: 'tag_filter', item_id: t });
        b.setAttribute('aria-pressed', picked[t] ? 'true' : 'false');
        apply();
      });
      bar.appendChild(b);
    });
    bar.appendChild(result);
    wrap.parentNode.insertBefore(bar, wrap);
    function apply() {
      var need = Object.keys(picked).filter(function (t) { return picked[t]; });
      var shown = 0;
      rows.forEach(function (r, k) {
        var ok = need.every(function (t) { return rowTags[k].indexOf(t) !== -1; });
        r.hidden = !ok;
        if (ok) shown++;
      });
      result.textContent = need.length ? (en ? shown + ' of ' + rows.length + ' games' : rows.length + '作品中 ' + shown + '作品') : '';
    }
  });

  // ---- サイト内検索（候補表示）。JSが無いときはGoogleのサイト内検索へ送る ----
  var form = document.querySelector('.site-search');
  if (form) {
    var input = form.querySelector('input[name="q"]');
    var lang = document.documentElement.lang === 'en' ? 'en' : 'ja';
    var index = null, box = null, active = -1;
    function load() {
      if (index) return Promise.resolve(index);
      return fetch('/assets/search-index.json').then(function (r) { return r.json(); })
        .then(function (d) { index = d[lang] || []; return index; })
        .catch(function () { index = []; return index; });
    }
    function norm(s) { return (s || '').toLowerCase().normalize('NFKC'); }
    function render(items) {
      if (!box) { box = document.createElement('div'); box.className = 'search-results'; form.appendChild(box); }
      box.innerHTML = '';
      active = -1;
      items.slice(0, 6).forEach(function (it) {
        var a = document.createElement('a');
        a.href = it.u;
        if (it.i) { var img = document.createElement('img'); img.src = it.i; img.alt = ''; a.appendChild(img); }
        else { var ph = document.createElement('span'); ph.className = 'no-img'; ph.textContent = lang === 'en' ? 'Article' : '記事'; a.appendChild(ph); }
        var t = document.createElement('span'); t.textContent = it.t; a.appendChild(t);
        box.appendChild(a);
      });
      box.hidden = !items.length;
    }
    input.addEventListener('focus', load);
    var searchTimer = null, lastSent = '';
    input.addEventListener('input', function () {
      var raw = input.value.trim();
      clearTimeout(searchTimer);
      if (raw.length >= 2) {
        searchTimer = setTimeout(function () {
          if (raw !== lastSent) { lastSent = raw; track('search', { search_term: raw }); }
        }, 1500);
      }
      var q = norm(input.value.trim());
      if (!q) { if (box) box.hidden = true; return; }
      load().then(function (idx) {
        render(idx.filter(function (it) { return norm(it.t + ' ' + it.k).indexOf(q) !== -1; }));
      });
    });
    input.addEventListener('keydown', function (e) {
      if (!box || box.hidden) return;
      var links = box.querySelectorAll('a');
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        active = (active + (e.key === 'ArrowDown' ? 1 : -1) + links.length) % links.length;
        links.forEach(function (l, k) { l.classList.toggle('is-active', k === active); });
      } else if (e.key === 'Escape') {
        box.hidden = true;
      }
    });
    form.addEventListener('submit', function (e) {
      if (!box || box.hidden) return;
      var links = box.querySelectorAll('a');
      if (!links.length) return;
      e.preventDefault();
      location.href = links[Math.max(active, 0)].href;
    });
    document.addEventListener('click', function (e) {
      if (box && !form.contains(e.target)) box.hidden = true;
    });
  }

  // ---- どの入口から作品や記事へ進んだかを記録する（GA4 の select_content） ----
  var CONTEXTS = [
    ['.main-cap', 'carousel'], ['.cat-tile', 'category_tile'], ['.game-card', 'article_card'],
    ['.rel-item', 'related_game'], ['.rank-row', 'ranking'], ['.search-results', 'search_suggestion'],
    ['.game-row', 'game_list']
  ];
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a) return;
    for (var k = 0; k < CONTEXTS.length; k++) {
      if (a.closest(CONTEXTS[k][0])) {
        track('select_content', { content_type: CONTEXTS[k][1], item_id: a.getAttribute('href') });
        return;
      }
    }
  }, true);
})();
