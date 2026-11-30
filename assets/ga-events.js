// 「遊ぶ」クリック計測: 配信プラットフォームへの外部リンクのクリックで
// GA4 イベント play_click を送る（週間ランキング集計の土台）。
(function () {
  var PLATFORM_HOSTS = ['itch.io', 'unityroom.com', 'novelgame.jp'];

  function isPlatformHost(host) {
    return PLATFORM_HOSTS.some(function (h) {
      return host === h || host.slice(-(h.length + 1)) === '.' + h;
    });
  }

  // 作品スラッグはページのパス（/games/<slug>...）から取る。
  function pageGameSlug() {
    var m = location.pathname.match(/\/games\/([^\/.]+)/);
    return m ? m[1] : '';
  }

  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a) return;
    var url;
    try {
      url = new URL(a.href, location.href);
    } catch (err) {
      return;
    }
    if (!isPlatformHost(url.hostname)) return;
    if (typeof window.gtag !== 'function') return;
    window.gtag('event', 'play_click', {
      link_url: url.href,
      link_domain: url.hostname,
      game_slug: pageGameSlug(),
      page_path: location.pathname
    });
  }, true);
})();
