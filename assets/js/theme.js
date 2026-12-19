// 页面风格切换：一套 HTML，四套主题（颜色 + 布局微调都在 assets/css/style.css 里）。
// 顺序：地址栏 ?theme= 预览 > 本地记忆 > 构建时的默认主题 > paper。
(function () {
  var THEMES = [
    { k: 'paper', n: '纸墨', d: '暖纸底色、宋体标题，默认风格', c: '#f6f2ea' },
    { k: 'minimal', n: '素白', d: '无阴影、细线分格，信息更密', c: '#ffffff' },
    { k: 'magazine', n: '杂志', d: '大字标题、双栏、首条放大', c: '#faf6ee' },
    { k: 'night', n: '暗夜', d: '深色底、青色高亮，夜间阅读', c: '#12141a' }
  ];
  var KEY = 'site-theme';
  var html = document.documentElement;
  var known = {};
  THEMES.forEach(function (t) { known[t.k] = t; });

  function stored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  function previewKey() {
    var q = (location.search || '').replace(/^\?/, '');
    var m = /(?:^|&)theme=([a-z]+)/.exec(q);
    return m && known[m[1]] ? m[1] : '';
  }

  var current = 'paper';

  function paint(k) {
    current = k;
    html.setAttribute('data-theme', k);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta && known[k]) meta.setAttribute('content', known[k].c);
  }

  function apply(k, remember) {
    if (!known[k]) k = 'paper';
    paint(k);
    if (remember) { try { localStorage.setItem(KEY, k); } catch (e) {} }
    var menu = document.getElementById('themeMenu');
    if (menu) {
      Array.prototype.forEach.call(menu.querySelectorAll('[data-theme-k]'), function (b) {
        var on = b.getAttribute('data-theme-k') === k;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-checked', on ? 'true' : 'false');
      });
    }
    document.dispatchEvent(new CustomEvent('site:theme', { detail: { theme: k } }));
  }

  // 首屏先按记忆/默认刷一次，避免闪一下默认色
  var early = previewKey() || (known[stored()] ? stored() : '') || html.getAttribute('data-theme') || 'paper';
  paint(known[early] ? early : 'paper');

  function buildSwitcher() {
    var host = document.querySelector('.site-head .site-nav') || document.querySelector('.site-head');
    if (!host) return;
    var wrap = document.createElement('div');
    wrap.className = 'theme-switch';
    wrap.innerHTML =
      '<button class="theme-btn" type="button" aria-haspopup="true" aria-expanded="false" aria-label="切换页面风格">' +
      '<span class="theme-dots"><i style="background:#f6f2ea"></i><i style="background:#b0402a"></i><i style="background:#201d19"></i></span>' +
      '<span class="t">风格</span></button>' +
      '<div class="theme-menu" id="themeMenu" role="menu" aria-label="页面风格" hidden>' +
      '<p>页面风格</p>' +
      THEMES.map(function (t) {
        return '<button type="button" role="menuitemradio" aria-checked="false" class="theme-opt" data-theme-k="' + t.k + '">' +
          '<span class="theme-swatch" data-k="' + t.k + '"><i></i></span>' +
          '<span><strong>' + t.n + '</strong><em>' + t.d + '</em></span></button>';
      }).join('') +
      '</div>';
    host.insertBefore(wrap, host.firstChild);

    var btn = wrap.querySelector('.theme-btn');
    var menu = wrap.querySelector('.theme-menu');

    function open(on) {
      menu.hidden = !on;
      btn.setAttribute('aria-expanded', on ? 'true' : 'false');
    }

    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      open(menu.hidden);
    });
    menu.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('[data-theme-k]');
      if (!b) return;
      apply(b.getAttribute('data-theme-k'), true);
      var t = known[b.getAttribute('data-theme-k')];
      open(false);
      var menuLabel = document.querySelector('.theme-btn .t');
      if (menuLabel && t) menuLabel.textContent = t.n;
    });
    document.addEventListener('click', function (e) {
      if (!menu.hidden && !wrap.contains(e.target)) open(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !menu.hidden) { open(false); btn.focus(); }
    });
    apply(current, false);
  }

  // 多标签同步：另一个标签换了风格，这边跟着换
  window.addEventListener('storage', function (e) {
    if (e.key === KEY && known[e.newValue]) apply(e.newValue, false);
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', buildSwitcher);
  } else {
    buildSwitcher();
  }

  window.SiteTheme = { apply: function (k) { apply(k, true); }, list: THEMES.slice(), current: function () { return current; } };
})();
