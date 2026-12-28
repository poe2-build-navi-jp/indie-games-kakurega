// 「遊ぶ」クリック計測: 作品ページの「遊ぶ」ボタン（.play-button）のクリックで
// GA4 イベント play_click を送る（週間ランキング集計の土台）。
// 配信先は Steam / App Store / Google Play / 作者サイト等さまざまなので、
// ホスト名の許可リストではなくボタン自体で判定する。
(function () {
  // 作品スラッグはページのパス（/games/<slug>...）から取る。
  function pageGameSlug() {
    var m = location.pathname.match(/\/games\/([^\/.]+)/);
    return m ? m[1] : '';
  }

  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a.play-button[href]') : null;
    if (!a) return;
    var url;
    try {
      url = new URL(a.href, location.href);
    } catch (err) {
      return;
    }
    // 作品ページ以外（掲載申請ページ等）のボタンはプレイ開始ではないので数えない
    if (!pageGameSlug()) return;
    if (typeof window.gtag !== 'function') return;
    window.gtag('event', 'play_click', {
      link_url: url.href,
      link_domain: url.hostname,
      game_slug: pageGameSlug(),
      page_path: location.pathname
    });
  }, true);
})();
