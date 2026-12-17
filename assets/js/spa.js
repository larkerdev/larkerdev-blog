// 运行时版本：读取 data/projects.json，在浏览器里生成统计、筛选与卡片。
// 与静态版本 index.html 共用同一份数据源，只是渲染时机不同。
(function () {
  var grid = document.getElementById('grid');
  if (!grid) return;

  var chipsBox = document.getElementById('chips');
  var input = document.getElementById('q');
  var empty = document.getElementById('empty');
  var loading = document.getElementById('loading');
  var error = document.getElementById('error');
  var note = document.getElementById('filterNote');
  var statsBox = document.getElementById('stats');
  var STATUS = {
    full: { label: '记录完整', tip: '有创作过程记录' },
    partial: { label: '有文档', tip: '有 README 或设计文档，缺创作过程' },
    missing: { label: '缺记录', tip: '没有 docs，也没有创作过程留下' }
  };
  var data = null;
  var cat = '全部';
  var status = '';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function renderStats(s, count) {
    var items = [
      [String(count), '个项目', ''],
      [String(s.full), '记录完整', '#full'],
      [String(s.partial), '仅有文档', '#partial'],
      [String(s.missing), '待补记录', '#missing'],
      [String(s.commits), '次提交', '']
    ];
    statsBox.innerHTML = items.map(function (it) {
      var inner = '<strong>' + it[0] + '</strong><span>' + it[1] + '</span>';
      return it[2] ? '<a href="' + it[2] + '">' + inner + '</a>' : '<div>' + inner + '</div>';
    }).join('');
  }

  function renderChips(cats) {
    chipsBox.innerHTML = cats.map(function (c, i) {
      return '<button class="chip' + (i === 0 ? ' is-on' : '') + '" data-cat="' + esc(c) + '">' + esc(c) + '</button>';
    }).join('');
    chipsBox.querySelectorAll('.chip').forEach(function (c) {
      c.addEventListener('click', function () {
        chipsBox.querySelectorAll('.chip').forEach(function (x) { x.classList.remove('is-on'); });
        c.classList.add('is-on');
        cat = c.dataset.cat;
        apply();
      });
    });
  }

  function card(p, idx) {
    var tags = (p.stack || '').split('/').map(function (t) { return t.trim(); }).filter(Boolean)
      .map(function (t) { return '<span>' + esc(t) + '</span>'; }).join('');
    var st = STATUS[p.docStatus] || STATUS.missing;
    return '<a class="card" href="' + esc(p.href || ('p/' + p.id + '.html')) + '"' +
      ' data-cat="' + esc(p.category) + '" data-status="' + esc(p.docStatus) + '"' +
      ' data-key="' + esc(((p.name || '') + (p.tagline || '') + p.id + (p.stack || '')).toLowerCase()) + '">' +
      '<div class="card-top"><span class="card-no">' + String(idx + 1).padStart(2, '0') + '</span>' +
      '<span class="badge badge-' + esc(p.docStatus) + '" title="' + esc(st.tip) + '">' + st.label + '</span></div>' +
      '<h3>' + esc(p.name || p.id) + '</h3>' +
      '<p class="card-tag">' + esc(p.tagline) + '</p>' +
      '<div class="card-tags">' + tags + '</div>' +
      '<div class="card-meta"><span>' + esc(p.category) + '</span>' +
      '<span>' + (p.commits || 0) + ' 次提交</span>' +
      '<span>更新 ' + esc(p.last || '—') + '</span></div></a>';
  }

  function apply() {
    if (!data) return;
    var kw = (input && input.value || '').trim().toLowerCase();
    var shown = 0;
    var cards = grid.querySelectorAll('.card');
    Array.prototype.forEach.call(cards, function (el) {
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
      note.innerHTML = '只看「' + STATUS[status].label + '」的项目 · <a href="#" id="clearFilter">显示全部</a>';
      var link = document.getElementById('clearFilter');
      if (link) link.onclick = function (e) {
        e.preventDefault();
        status = '';
        history.replaceState(null, '', location.pathname);
        apply();
      };
    } else {
      note.hidden = true;
    }
  }

  function boot(payload) {
    data = payload.projects || [];
    loading.hidden = true;
    renderStats(payload.stats || {}, data.length);
    renderChips(payload.categories || ['全部']);
    grid.innerHTML = data.map(card).join('');
    var hash = (location.hash || '').replace('#', '');
    if (STATUS[hash]) status = hash;
    apply();
  }

  function fail() {
    loading.hidden = true;
    error.hidden = false;
    grid.innerHTML = '';
  }

  fetch('data/projects.json', { cache: 'no-store' })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(boot)
    .catch(fail);

  if (input) {
    input.addEventListener('input', apply);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { input.value = ''; apply(); }
    });
  }
})();
