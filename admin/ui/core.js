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

  // 通用 Tab：按钮 [data-tab] + 面板 .tab-pane[data-pane]，状态记在地址栏与本地
  function initTabs(rootId, opts) {
    opts = opts || {};
    var root = document.getElementById(rootId);
    if (!root) return function () {};
    var key = 'tabs.' + rootId;
    var panel = root.closest('.panel') || document;
    var buttons = Array.prototype.slice.call(root.querySelectorAll('button[data-tab]'));
    var panes = Array.prototype.slice.call(panel.querySelectorAll('.tab-pane[data-pane]'));
    function show(name, silent) {
      if (!buttons.some(function (b) { return b.dataset.tab === name; })) {
        name = buttons.length ? buttons[0].dataset.tab : name;
      }
      buttons.forEach(function (b) {
        var on = b.dataset.tab === name;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      panes.forEach(function (p) { p.hidden = p.dataset.pane !== name; });
      try { localStorage.setItem(key, name); } catch (e) {}
      if (!silent && location.hash !== '#' + name) history.replaceState(null, '', '#' + name);
      if (opts.onChange) opts.onChange(name);
      return name;
    }
    root.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('button[data-tab]');
      if (b) show(b.dataset.tab);
    });
    var start = (location.hash || '').slice(1);
    if (!start) { try { start = localStorage.getItem(key) || ''; } catch (e) {} }
    show(start || opts.fallback || (buttons[0] && buttons[0].dataset.tab), true);
    return show;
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
      '<span class="tag tag-quiet" id="dirty">—</span>' +
      '<span class="tag tag-quiet" id="served" title="本页由哪个进程、哪份前端代码提供">—</span></div>' +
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

  // 服务指纹：改完 admin/ui 不重启，ui 哈希会变，用来判断「看到的是不是最新页面」
  function renderServer(sv) {
    var el = document.getElementById('served');
    if (!el) return;
    if (!sv || !sv.startedAt) { el.textContent = '—'; return; }
    el.textContent = 'pid ' + sv.pid + ' · ' + sv.startedAt.slice(11, 16) + ' 起 · ui ' + (sv.uiHash || '—');
    el.title = '服务启动于 ' + sv.startedAt + '，前端代码指纹 ' + (sv.uiHash || '?') +
      '。指纹变了说明 admin/ui 有更新，需要 appctl restart。';
  }

  var offlineTimer = null;
  function offline(on, msg) {
    var bar = document.getElementById('offline');
    if (!bar) {
      if (!on) return;
      bar = document.createElement('div');
      bar.id = 'offline';
      bar.className = 'offline';
      bar.innerHTML = '<strong>连不上本地服务</strong>：页面上的操作不会生效。' +
        '在项目目录跑 <code>python3 scripts/appctl.py start</code>，或双击「创作志管理端」。' +
        ' <span class="muted" id="offlineWhy"></span>';
      var top = document.getElementById('topbar');
      if (top && top.parentNode) top.parentNode.insertBefore(bar, top.nextSibling);
      else document.body.insertBefore(bar, document.body.firstChild);
    }
    bar.hidden = !on;
    if (on) {
      var why = document.getElementById('offlineWhy');
      if (why) why.textContent = msg ? '（' + msg + '）' : '';
    }
    clearTimeout(offlineTimer);
    offlineTimer = null;
    if (on) {
      offlineTimer = setTimeout(function () {
        offlineTimer = null;
        api('/api/state').then(function () { location.reload(); }).catch(function () { offline(true, msg); });
      }, 3000);
    }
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

  // 危险动作的二次确认：返回 Promise，确认 true / 取消 false
  function confirmBox(opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var wrap = document.createElement('div');
      wrap.className = 'modal';
      wrap.innerHTML =
        '<div class="modal-panel" role="dialog" aria-modal="true">' +
        '<h3>' + esc(opts.title || '确认') + '</h3>' +
        '<div class="modal-body">' + (opts.html || esc(opts.message || '')) + '</div>' +
        '<div class="modal-actions">' +
        '<button class="btn btn-ghost" data-no>' + esc(opts.cancel || '取消') + '</button>' +
        '<button class="btn ' + (opts.danger ? 'btn-warn' : '') + '" data-yes>' +
        esc(opts.ok || '确定') + '</button>' +
        '</div></div>';
      function close(v) {
        wrap.remove();
        document.removeEventListener('keydown', onKey);
        resolve(v);
      }
      function onKey(e) {
        if (e.key === 'Escape') close(false);
        if (e.key === 'Enter') close(true);
      }
      wrap.addEventListener('click', function (e) {
        if (e.target === wrap) return close(false);
        if (e.target.closest('[data-no]')) return close(false);
        if (e.target.closest('[data-yes]')) return close(true);
      });
      document.addEventListener('keydown', onKey);
      document.body.appendChild(wrap);
      var yes = wrap.querySelector('[data-yes]');
      if (yes) yes.focus();
    });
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
      renderServer(s.server);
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
      navigator.serviceWorker.register('/admin/sw.js', { scope: '/admin/', updateViaCache: 'none' })
        .then(function (r) { if (r) r.update(); }).catch(function () {});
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
    offline: offline,
    toast: toast,
    confirm: confirmBox,
    loadState: loadState,
    tabs: initTabs,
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
      offline(true, e.message);
    });
  });
})();
