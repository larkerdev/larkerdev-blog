// 管理端共用：接口、转义、顶栏与导航、配置读写、提示条。
// 每个页面只引 admin.css + core.js + 自己的脚本。
(function () {
  var NAV = [
    ['', '概览'],
    ['source', '数据源'],
    ['site', '站点'],
    ['stories', '整理稿'],
    ['run', '运行']
  ];

  function api(path, body) {
    return fetch(path, body ? {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    } : {}).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
        return d;
      });
    });
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function currentPage() {
    var m = /\/admin\/([a-z]*)\.?(?:html)?$/.exec(location.pathname);
    return m ? m[1] : '';
  }

  function renderTopbar() {
    var box = document.getElementById('topbar');
    if (!box) return;
    var page = currentPage();
    box.className = 'bar';
    box.innerHTML =
      '<div class="bar-l"><a class="mark" href="/admin/">记</a>' +
      '<strong>创作志 · 管理端</strong>' +
      '<span class="tag" id="branch">—</span>' +
      '<span class="tag tag-quiet" id="dirty">—</span></div>' +
      '<div class="bar-r"><span class="muted" id="lastCommit"></span>' +
      '<button class="link" id="installBtn" hidden>安装</button>' +
      '<a class="link" href="/index.html" target="_blank">看静态站</a></div>';
    var nav = document.createElement('nav');
    nav.className = 'tabs';
    nav.innerHTML = NAV.map(function (n) {
      var on = n[0] === page ? ' class="is-on"' : '';
      var href = n[0] ? '/admin/' + n[0] : '/admin/';
      return '<a' + on + ' href="' + href + '">' + n[1] + '<i class="dot" hidden></i></a>';
    }).join('');
    box.parentNode.insertBefore(nav, box.nextSibling);
  }

  function renderGit(git) {
    if (!git) return;
    var b = document.getElementById('branch');
    var d = document.getElementById('dirty');
    if (b) b.textContent = git.branch || '—';
    if (d) {
      d.textContent = git.dirty ? '未提交 ' + git.dirty + ' 项' : '工作区干净';
      d.className = 'tag ' + (git.dirty ? 'tag-quiet' : '');
    }
    var l = document.getElementById('lastCommit');
    if (l) l.textContent = git.last || '';
  }

  var toastTimer = null;
  function toast(msg) {
    var el = document.getElementById('toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'toast';
      el.className = 'toast';
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('is-on'); }, 3200);
  }

  // 任务运行中，在「运行」导航上加个点，切页也能看到
  function markRunning(job) {
    var link = document.querySelector('.tabs a[href="/admin/run"]');
    if (!link) return;
    var dot = link.querySelector('.dot');
    if (dot) dot.hidden = !(job && job.status === 'running');
  }

  var cached = null;
  function loadState() {
    return api('/api/state').then(function (s) {
      cached = s;
      renderGit(s.git);
      markRunning(s.job);
      return s;
    });
  }

  function saveConfig(config) {
    return api('/api/config', config).then(function (d) {
      cached.config = d.config;
      return d.config;
    });
  }

  function bindInstall() {
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/admin/sw.js', { scope: '/admin/' }).catch(function () {});
    }
    var deferred = null;
    window.addEventListener('beforeinstallprompt', function (e) {
      e.preventDefault();
      deferred = e;
      var btn = document.getElementById('installBtn');
      if (btn) btn.hidden = false;
    });
    document.addEventListener('click', function (e) {
      if (e.target && e.target.id === 'installBtn' && deferred) {
        deferred.prompt();
        deferred = null;
        e.target.hidden = true;
      }
    });
  }

  renderTopbar();

  window.Admin = {
    api: api,
    esc: esc,
    toast: toast,
    loadState: loadState,
    saveConfig: saveConfig,
    state: function () { return cached; },
    page: currentPage,
    markRunning: markRunning
  };

  document.addEventListener('DOMContentLoaded', function () {
    if (!document.getElementById('branch')) renderTopbar();
    bindInstall();
    loadState().catch(function (e) {
      var l = document.getElementById('lastCommit');
      if (l) l.textContent = '连接失败：' + e.message;
    });
  });
})();
