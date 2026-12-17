// 运行时关于页：统计数字与资料状态表来自 data/projects.json
(function () {
  var B = window.Blog;
  var table = document.getElementById('statusTable');
  var order = { full: 0, partial: 1, missing: 2 };

  function fillStats(s) {
    document.getElementById('sProjects').textContent = s.projects || 0;
    document.getElementById('sFull').textContent = s.full || 0;
    document.getElementById('sPartial').textContent = s.partial || 0;
    document.getElementById('sMissing').textContent = s.missing || 0;
    document.getElementById('sCommits').textContent = s.commits || 0;
  }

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

  B.getJSON('../data/projects.json').then(function (d) {
    fillStats(d.stats || {});
    fillTable(d.projects || []);
  }).catch(function () {
    document.getElementById('tableLoading').hidden = true;
    B.fail(document.getElementById('errorBox'), '数据没读出来', 'load');
  });
})();
