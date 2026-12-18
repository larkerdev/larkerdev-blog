// 运行时关于页：标题与正文来自 data/about.json，统计数字与状态表来自 data/projects.json
(function () {
  var B = window.Blog;
  var table = document.getElementById('statusTable');
  var order = { full: 0, partial: 1, missing: 2 };

  function fillTable(projects) {
    var rows = projects.slice().sort(function (a, b) {
      return (order[a.docStatus] - order[b.docStatus]) || a.id.localeCompare(b.id);
    }).map(function (p) {
      return '<tr><td><a href="project.html?id=' + encodeURIComponent(p.id) + '">' + B.esc(p.name) + '</a></td>' +
        '<td>' + (p.docCount || '—') + '</td>' +
        '<td>' + B.label(p.docStatus) + '</td>' +
        '<td class="muted">' + B.esc(p.docNote) + '</td></tr>';
    }).join('');
    table.innerHTML = rows;
    document.getElementById('tableLoading').hidden = true;
  }

  function tokens(about, stats, site) {
    var src = site || {};
    var label = src.mode === 'url'
      ? (src.ownerLabel || '指定的仓库')
      : ('账户 ' + (src.owner || src.brand || '') + ' 下的仓库');
    return function (text) {
      return String(text || '')
        .replace(/\{\{source\}\}/g, label)
        .replace(/\{\{stats\.(\w+)\}\}/g, function (m, k) { return stats[k] == null ? '—' : stats[k]; });
    };
  }

  Promise.all([
    B.getJSON('../data/about.json').catch(function () { return null; }),
    B.getJSON('../data/projects.json'),
    B.getJSON('../data/site.json').catch(function () { return null; })
  ]).then(function (res) {
    var about = res[0], listing = res[1], site = res[2];
    var stats = listing.stats || {};
    var fill = tokens(about || {}, stats, site);
    if (about) {
      document.getElementById('aboutTitle').textContent = fill(about.title || '关于');
      document.getElementById('aboutLead').textContent = fill(about.lead || '');
      document.getElementById('aboutProse').innerHTML = fill(about.html || '');
      if (site && site.title) document.title = '关于 · ' + site.title + '（实时版）';
    } else {
      document.getElementById('proseLoading').textContent = '正文没读出来。';
    }
    fillTable(listing.projects || []);
  }).catch(function () {
    document.getElementById('tableLoading').hidden = true;
    B.fail(document.getElementById('errorBox'), '数据没读出来', 'load');
  });
})();
