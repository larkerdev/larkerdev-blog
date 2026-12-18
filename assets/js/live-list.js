// 运行时列表页：data/projects.json → 统计、分类，再交给 BlogViews 渲染三种展示方式
(function () {
  var B = window.Blog;
  var grid = document.getElementById('grid');
  var chipsBox = document.getElementById('chips');
  var statsBox = document.getElementById('stats');
  var input = document.getElementById('q');
  var empty = document.getElementById('empty');
  var loading = document.getElementById('loading');
  var note = document.getElementById('filterNote');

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
  }

  function boot(payload) {
    loading.hidden = true;
    renderStats(payload);
    renderChips(payload.categories || ['全部']);
    window.BlogViews.init({
      projects: payload.projects || [],
      grid: grid,
      switchBox: document.getElementById('viewSwitch'),
      input: input,
      empty: empty,
      note: note,
      statusNames: B.STATUS_NAME,
      hrefFor: function (p) { return 'project.html?id=' + encodeURIComponent(p.id); }
    });
  }

  B.loading(loading);
  B.getJSON('../data/projects.json').then(boot).catch(function () {
    loading.hidden = true;
    B.fail(document.getElementById('errorBox'), '项目数据没读出来', 'load');
    grid.innerHTML = '';
  });
})();
