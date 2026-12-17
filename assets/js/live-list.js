// 运行时列表页：data/projects.json → 统计、分类、卡片、筛选
(function () {
  var B = window.Blog;
  var grid = document.getElementById('grid');
  var chipsBox = document.getElementById('chips');
  var statsBox = document.getElementById('stats');
  var input = document.getElementById('q');
  var empty = document.getElementById('empty');
  var loading = document.getElementById('loading');
  var note = document.getElementById('filterNote');
  var data = null, cat = '全部', status = '';

  function renderStats(meta) {
    var s = meta.stats || {};
    var items = [
      ['div', String(s.projects || 0), '个项目', ''],
      ['a', String(s.full || 0), '记录完整', '#full'],
      ['a', String(s.partial || 0), '仅有文档', '#partial'],
      ['a', String(s.missing || 0), '待补记录', '#missing'],
      ['div', String(s.commits || 0), '次提交', '']
    ];
    statsBox.innerHTML = items.map(function (it) {
      var inner = '<strong>' + it[1] + '</strong><span>' + it[2] + '</span>';
      if (it[0] === 'a') return '<a href="' + it[3] + '">' + inner + '</a>';
      return '<div>' + inner + '</div>';
    }).join('');
  }

  function renderChips(cats) {
    chipsBox.innerHTML = cats.map(function (c, i) {
      return '<button class="chip' + (i === 0 ? ' is-on' : '') + '" data-cat="' + B.esc(c) + '">' + B.esc(c) + '</button>';
    }).join('');
    Array.prototype.forEach.call(chipsBox.querySelectorAll('.chip'), function (c) {
      c.addEventListener('click', function () {
        Array.prototype.forEach.call(chipsBox.querySelectorAll('.chip'), function (x) { x.classList.remove('is-on'); });
        c.classList.add('is-on');
        cat = c.dataset.cat;
        apply();
      });
    });
  }

  function card(p, idx) {
    var tags = (p.stack || []).map(function (t) { return '<span>' + B.esc(t) + '</span>'; }).join('');
    var key = ((p.name || '') + (p.tagline || '') + p.id + (p.stack || []).join(' ')).toLowerCase();
    return '<a class="card" href="project.html?id=' + encodeURIComponent(p.id) + '"' +
      ' data-cat="' + B.esc(p.category) + '" data-status="' + B.esc(p.docStatus) + '"' +
      ' data-key="' + B.esc(key) + '">' +
      '<div class="card-top"><span class="card-no">' + String(idx + 1).padStart(2, '0') + '</span>' + B.badge(p.docStatus) + '</div>' +
      '<h3>' + B.esc(p.name) + '</h3>' +
      '<p class="card-tag">' + B.esc(p.tagline) + '</p>' +
      '<div class="card-tags">' + tags + '</div>' +
      '<div class="card-meta"><span>' + B.esc(p.category) + '</span>' +
      '<span>' + (p.commits || 0) + ' 次提交</span>' +
      '<span>更新 ' + B.esc(p.last || '—') + '</span></div></a>';
  }

  function apply() {
    if (!data) return;
    var kw = (input && input.value || '').trim().toLowerCase();
    var shown = 0;
    Array.prototype.forEach.call(grid.querySelectorAll('.card'), function (el) {
      var okCat = cat === '全部' || el.dataset.cat === cat;
      var okStatus = !status || el.dataset.status === status;
      var okKw = !kw || (el.dataset.key || '').indexOf(kw) > -1;
      var ok = okCat && okStatus && okKw;
      el.hidden = !ok;
      if (ok) shown++;
    });
    empty.hidden = shown > 0;
    if (status) {
      note.hidden = false;
      note.innerHTML = '只看「' + B.label(status) + '」的项目 · <a href="#" id="clearFilter">显示全部</a>';
      document.getElementById('clearFilter').onclick = function (e) {
        e.preventDefault();
        status = '';
        history.replaceState(null, '', location.pathname + location.search);
        apply();
      };
    } else {
      note.hidden = true;
    }
  }

  function boot(payload) {
    data = payload.projects || [];
    loading.hidden = true;
    renderStats(payload);
    renderChips(payload.categories || ['全部']);
    grid.innerHTML = data.map(card).join('');
    var hash = (location.hash || '').replace('#', '');
    if (B.STATUS[hash]) status = hash;
    apply();
  }

  input.addEventListener('input', apply);
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { input.value = ''; apply(); }
  });

  B.loading(loading);
  B.getJSON('../data/projects.json').then(boot).catch(function () {
    loading.hidden = true;
    B.fail(document.getElementById('errorBox'), '项目数据没读出来', 'load');
    grid.innerHTML = '';
  });
})();
