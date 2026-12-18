// 首页展示方式：卡片 / 列表 / 时间轴。
// 静态版（构建时已写死卡片）与实时版（浏览器渲染）共用这一份逻辑。
(function () {
  var VIEW_KEY = 'blog:view';
  var SORT_KEY = 'blog:timeline-sort';
  var VIEWS = [
    { id: 'card', name: '卡片' },
    { id: 'list', name: '列表' },
    { id: 'timeline', name: '时间轴' }
  ];
  var STATUS_NAME = { full: '记录完整', partial: '仅有文档', missing: '缺记录' };
  var STATUS_TIP = {
    full: '有创作过程记录',
    partial: '有 README 或设计文档，缺创作过程',
    missing: '没有 docs，也没有创作过程留下'
  };

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }
  function store(key, val) { try { localStorage.setItem(key, val); } catch (e) {} }
  function load(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
  function badge(status) {
    var s = STATUS_NAME[status] ? status : 'missing';
    return '<span class="badge badge-' + s + '" title="' + esc(STATUS_TIP[s]) + '">' + STATUS_NAME[s] + '</span>';
  }
  function yearOf(date) {
    var m = /^(\d{4})/.exec(date || '');
    return m ? m[1] : '未标注';
  }

  function init(opts) {
    var projects = opts.projects || [];
    var grid = opts.grid;
    if (!grid || !projects.length) return;
    var switchBox = opts.switchBox;
    var input = opts.input;
    var empty = opts.empty;
    var note = opts.note;
    var hrefFor = opts.hrefFor || function (p) { return p.id + '.html'; };
    var statusName = opts.statusNames || STATUS_NAME;

    // 地址栏 ?view=list / ?sort=last 优先，其次读上次选择
    var qs = new URLSearchParams(location.search);
    var qView = qs.get('view');
    var qSort = qs.get('sort');
    var mode = qView || load(VIEW_KEY);
    if (mode !== 'card' && mode !== 'list' && mode !== 'timeline') mode = 'card';
    if (qView) store(VIEW_KEY, mode);
    var sortKey = (qSort || load(SORT_KEY)) === 'last' ? 'last' : 'first';
    if (qSort) store(SORT_KEY, sortKey);
    var cat = '全部';
    var status = '';
    var firstPaint = true;

    // ---------- 顶部切换 ----------
    function renderSwitch() {
      if (!switchBox) return;
      switchBox.innerHTML = VIEWS.map(function (v) {
        return '<button type="button" class="view-btn' + (v.id === mode ? ' is-on' : '') +
          '" data-view="' + v.id + '" role="tab" aria-selected="' + (v.id === mode) + '">' +
          v.name + '</button>';
      }).join('');
      Array.prototype.forEach.call(switchBox.querySelectorAll('.view-btn'), function (btn) {
        btn.addEventListener('click', function () {
          if (btn.dataset.view === mode) return;
          mode = btn.dataset.view;
          store(VIEW_KEY, mode);
          renderSwitch();
          paint(true);
        });
      });
    }

    // ---------- 过滤 ----------
    function visible() {
      var kw = (input && input.value || '').trim().toLowerCase();
      return projects.filter(function (p) {
        var okCat = cat === '全部' || p.category === cat;
        var okStatus = !status || p.docStatus === status;
        var okKw = !kw || ((p.name || '') + (p.tagline || '') + p.id + ' ' + (p.stack || []).join(' '))
          .toLowerCase().indexOf(kw) > -1;
        return okCat && okStatus && okKw;
      });
    }

    // ---------- 三种视图 ----------
    function cardHtml(p, i) {
      var tags = (p.stack || []).map(function (t) { return '<span>' + esc(t) + '</span>'; }).join('');
      return '<a class="card" href="' + esc(hrefFor(p)) + '">' +
        '<div class="card-top"><span class="card-no">' + String(i + 1).padStart(2, '0') + '</span>' +
        badge(p.docStatus) + '</div>' +
        '<h3>' + esc(p.name) + '</h3>' +
        '<p class="card-tag">' + esc(p.tagline) + '</p>' +
        '<div class="card-tags">' + tags + '</div>' +
        '<div class="card-meta"><span>' + esc(p.category) + '</span>' +
        '<span>' + (p.commits || 0) + ' 次提交</span>' +
        '<span>更新 ' + esc(p.last || '—') + '</span></div></a>';
    }

    function listHtml(p, i) {
      var stack = (p.stack || []).map(function (t) { return '<span>' + esc(t) + '</span>'; }).join('');
      return '<a class="row" href="' + esc(hrefFor(p)) + '" data-status="' + esc(p.docStatus) + '">' +
        '<span class="row-tile"><em>' + String(i + 1).padStart(2, '0') + '</em>' +
        '<i>' + esc(p.category) + '</i></span>' +
        '<span class="row-main">' +
        '<span class="row-head"><strong>' + esc(p.name) + '</strong>' + badge(p.docStatus) + '</span>' +
        '<span class="row-tag">' + esc(p.tagline) + '</span>' +
        '<span class="row-foot"><span class="row-stack">' + stack + '</span>' +
        '<span class="row-nums">' + (p.commits || 0) + ' 次提交 · 更新 ' + esc(p.last || '—') + '</span></span>' +
        '</span></a>';
    }

    function timelineHtml(list) {
      var field = sortKey;
      var sorted = list.slice().sort(function (a, b) {
        return String(b[field] || '').localeCompare(String(a[field] || ''));
      });
      var html = '<div class="tl-bar">' +
        '<span class="tl-hint">共 ' + sorted.length + ' 个项目，按' +
        (field === 'first' ? '起点' : '最近更新') + '排列</span>' +
        '<span class="tl-sort">' +
        '<button type="button" class="tl-sort-btn' + (field === 'first' ? ' is-on' : '') + '" data-sort="first">按起点</button>' +
        '<button type="button" class="tl-sort-btn' + (field === 'last' ? ' is-on' : '') + '" data-sort="last">按最近更新</button>' +
        '</span></div>';
      var lastYear = null;
      html += '<ol class="tl-list">';
      sorted.forEach(function (p) {
        var y = yearOf(p[field]);
        if (y !== lastYear) {
          html += '</ol><h4 class="tl-year"><span>' + esc(y) + '</span></h4><ol class="tl-list">';
          lastYear = y;
        }
        html += '<li class="tl-item">' +
          '<time datetime="' + esc(p[field] || '') + '">' + esc(p[field] || '未标注') + '</time>' +
          '<div class="tl-body">' +
          '<a class="tl-link" href="' + esc(hrefFor(p)) + '">' + esc(p.name) + '</a>' +
          '<p class="tl-tag">' + esc(p.tagline) + '</p>' +
          '<p class="tl-meta">' + badge(p.docStatus) +
          '<span>起 ' + esc(p.first || '—') + '</span>' +
          '<span>更 ' + esc(p.last || '—') + '</span>' +
          '<span>' + (p.commits || 0) + ' 次提交</span></div>' +
          '</li>';
      });
      html += '</ol>';
      return html;
    }

    // ---------- 渲染 ----------
    function paint(animate) {
      var list = visible();
      grid.className = mode === 'card' ? 'grid' : (mode === 'list' ? 'rows' : 'timeline');
      if (mode === 'card') {
        grid.innerHTML = list.map(cardHtml).join('');
      } else if (mode === 'list') {
        grid.innerHTML = list.map(listHtml).join('');
      } else {
        grid.innerHTML = timelineHtml(list);
        Array.prototype.forEach.call(grid.querySelectorAll('.tl-sort-btn'), function (btn) {
          btn.addEventListener('click', function () {
            if (btn.dataset.sort === sortKey) return;
            sortKey = btn.dataset.sort;
            store(SORT_KEY, sortKey);
            paint(true);
          });
        });
      }
      if (empty) empty.hidden = list.length > 0;
      if (note) updateNote();
      if (animate && !firstPaint) {
        grid.classList.remove('view-enter');
        void grid.offsetWidth;
        grid.classList.add('view-enter');
      }
      firstPaint = false;
    }

    function updateNote() {
      if (!note) return;
      if (!status) { note.hidden = true; return; }
      note.hidden = false;
      note.innerHTML = '只看「' + (statusName[status] || status) + '」的项目 · <a href="#" id="clearFilter">显示全部</a>';
      var link = document.getElementById('clearFilter');
      if (link) link.onclick = function (e) {
        e.preventDefault();
        status = '';
        history.replaceState(null, '', location.pathname + location.search);
        paint(false);
      };
    }

    // ---------- 事件 ----------
    var chips = Array.prototype.slice.call(document.querySelectorAll('.chip'));
    chips.forEach(function (c) {
      c.addEventListener('click', function () {
        chips.forEach(function (x) { x.classList.remove('is-on'); });
        c.classList.add('is-on');
        cat = c.dataset.cat;
        paint(false);
      });
    });
    if (input) {
      input.addEventListener('input', function () { paint(false); });
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') { input.value = ''; paint(false); }
      });
    }

    var hash = (location.hash || '').replace('#', '');
    if (STATUS_NAME[hash]) status = hash;

    // 首屏那三个统计数字是页内锚点（#full / #partial / #missing）：
    // 点它们只改 hash、不会重载页面，所以要在这里跟着变，否则点了没反应
    window.addEventListener('hashchange', function () {
      var h = (location.hash || '').replace('#', '');
      status = STATUS_NAME[h] ? h : '';
      paint(false);
      var target = document.getElementById('grid');
      if (target && STATUS_NAME[h]) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    renderSwitch();
    paint(false);
  }

  window.BlogViews = { init: init };
})();
