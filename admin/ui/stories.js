// 整理稿：缺稿清单、一键骨架
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };

  function render(d) {
    var repos = d.repos || [];
    var todo = repos.filter(function (r) { return !r.hasStory; });
    var done = repos.filter(function (r) { return r.hasStory; });

    $('storyNote').textContent = repos.length === 0
      ? '还没有项目：先到「数据源」同步仓库。'
      : (todo.length
        ? '还有 ' + todo.length + ' 个项目没有整理稿，详情页会按 README / 事实降级展示。'
        : '全部 ' + repos.length + ' 个项目都有整理稿。');

    var body = $('storyTable').querySelector('tbody');
    body.innerHTML = todo.map(function (r) {
      return '<tr><td><code>' + A.esc(r.id) + '</code></td>' +
        '<td>' + r.docCount + ' 份</td>' +
        '<td>' + (r.hasReadme ? '有 ' + r.readmeChars + ' 字' : '无') + '</td>' +
        '<td>' + r.commits + '</td>' +
        '<td>' + (r.hasReadme ? '项目介绍（README）' : '仅事实') + '</td>' +
        '<td><button class="btn btn-mini" data-scaffold="' + A.esc(r.id) + '">起骨架</button></td></tr>';
    }).join('');
    $('storyTable').hidden = !todo.length;
    $('scaffoldAll').hidden = !todo.length;
    $('scaffoldAll').textContent = '给这 ' + todo.length + ' 个起骨架';

    $('doneList').innerHTML = done.length
      ? done.map(function (r) {
        var src = r.docCount ? r.docCount + ' 份原始 docs' : '无原始 docs · 仅整理稿';
        return '<li><code>' + A.esc(r.id) + '</code><span>' + src + ' · ' +
          r.commits + ' 次提交</span></li>';
      }).join('')
      : '<li class="muted">暂无</li>';
  }

  function load() {
    return A.api('/api/scaffold').then(render)
      .catch(function (e) { $('storyNote').textContent = '读取失败：' + e.message; });
  }

  function scaffold(ids) {
    A.api('/api/scaffold', { ids: ids }).then(function (d) {
      A.toast('已生成 ' + (d.created.length || 0) + ' 份骨架' +
        (d.skipped.length ? '，跳过 ' + d.skipped.length + ' 个' : '') +
        '。写正文后到「运行」页生成数据并构建。');
      load();
    }).catch(function (e) { A.toast('失败：' + e.message); });
  }

  $('storyTable').addEventListener('click', function (e) {
    var id = e.target.getAttribute && e.target.getAttribute('data-scaffold');
    if (id) scaffold([id]);
  });
  $('scaffoldAll').addEventListener('click', function () { scaffold(null); });

  load();
})();
