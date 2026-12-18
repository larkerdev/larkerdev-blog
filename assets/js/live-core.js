// 实时版共用工具：取数据、转义、状态徽章、错误提示。
window.Blog = (function () {
  var STATUS = {
    full: { label: '记录完整', tip: '有创作过程记录' },
    partial: { label: '有文档', tip: '有 README 或设计文档，缺创作过程' },
    missing: { label: '缺记录', tip: '没有 docs，也没有创作过程留下' }
  };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function badge(status) {
    var s = STATUS[status] || STATUS.missing;
    return '<span class="badge badge-' + esc(status) + '" title="' + esc(s.tip) + '">' + s.label + '</span>';
  }

  function label(status) {
    return (STATUS[status] || STATUS.missing).label;
  }

  var STATUS_NAME = {
    full: STATUS.full.label,
    partial: STATUS.partial.label,
    missing: STATUS.missing.label
  };

  function getJSON(url) {
    return fetch(url, { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error(url + ' → HTTP ' + r.status);
      return r.json();
    });
  }

  // 读不到数据时统一的兜底：区分「取数失败」与「查无此页」，只在 file:// 下才提本地服务器
  function fail(el, what, kind) {
    var tip;
    if (location.protocol === 'file:') {
      tip = '<p>浏览器在 <code>file://</code> 下不允许读取本地 JSON（同源策略）。用本地服务器打开即可：</p>' +
        '<pre class="code">python3 -m http.server 8899\n# 打开 http://127.0.0.1:8899/live/index.html</pre>' +
        '<p>或者直接看已经渲染好的 <a href="../index.html">静态版本</a>。</p>';
    } else if (kind === 'load') {
      tip = '<p>请求没有成功，可能是路径不对或网络中断。刷新一次，或直接看已经渲染好的 <a href="../index.html">静态版本</a>。</p>';
    } else {
      tip = '<p><a href="index.html">回到项目列表</a>，从那里挑一个。</p>';
    }
    el.classList.add('spa-error');
    el.innerHTML = '<strong>' + esc(what || '数据没读出来') + '。</strong>' + tip;
    el.hidden = false;
  }

  function loading(el, text) {
    el.textContent = text || '正在读取数据…';
    el.hidden = false;
  }

  function param(name) {
    return new URLSearchParams(location.search).get(name) || '';
  }

  // 站点身份：骨架里只留 data-site / data-site-href / data-site-title 标记，
  // 品牌名、后缀、方章字、GitHub 链接、页面标题一律按 data/site.json 填，
  // 换账户或换站名只改配置，不动 live/ 里的 HTML。
  var siteCache = null;
  function site() {
    if (!siteCache) {
      siteCache = getJSON('../data/site.json').catch(function () { return {}; });
    }
    return siteCache;
  }

  function fillSite() {
    return site().then(function (s) {
      if (!s) return s;
      document.querySelectorAll('[data-site]').forEach(function (el) {
        var v = s[el.getAttribute('data-site')];
        if (v) el.textContent = v;
      });
      document.querySelectorAll('[data-site-href]').forEach(function (el) {
        var v = s[el.getAttribute('data-site-href')];
        if (v) el.setAttribute('href', v);
      });
      var t = document.querySelector('title');
      if (t && t.dataset && t.dataset.siteTitle && s.title) {
        t.textContent = t.dataset.siteTitle.replace('%s', s.title);
      }
      return s;
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { fillSite(); });
  } else {
    fillSite();
  }

  return { STATUS: STATUS, STATUS_NAME: STATUS_NAME, esc: esc, badge: badge, label: label,
    getJSON: getJSON, fail: fail, loading: loading, param: param, site: site, fillSite: fillSite };
})();
