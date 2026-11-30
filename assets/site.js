// ストア風UIの小さな拡張。すべての内容はHTMLに書かれていて、
// このスクリプトが無くても読める・リンクをたどれる（クローラー向け）。
(function () {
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
        img.addEventListener('mouseenter', function () { art.src = img.src; });
        img.addEventListener('mouseleave', function () { art.src = original; });
      });
      s.querySelectorAll('img[loading="lazy"]').forEach(function (img) { img.loading = 'eager'; });
    });
    function show(n) {
      i = (n + slides.length) % slides.length;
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
    if (!panel || !rows.length) return;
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
    input.addEventListener('input', function () {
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
})();
