// 运行时详情页：project.html?id=<id> → data/projects/<id>.json
(function () {
  var B = window.Blog;
  var root = document.getElementById('detail');
  var id = B.param('id');

  function factsHTML(d) {
    var rows = [
      ['分类', d.category],
      ['首次提交', d.first || '—'],
      ['最近更新', d.last || '—'],
      ['提交次数', d.commits + ' 次'],
      ['文件数', d.files + ' 个'],
      ['docs 文档', d.docCount ? d.docCount + ' 份' : '无']
    ];
    return rows.map(function (r) {
      return '<div><dt>' + B.esc(r[0]) + '</dt><dd>' + B.esc(r[1]) + '</dd></div>';
    }).join('');
  }

  function docsHTML(d) {
    if (!d.docs || !d.docs.length) {
      return '<p class="muted">该仓库没有 <code>docs/</code> 目录，也没有可引用的说明文档。</p>';
    }
    var items = d.docs.slice(0, 14).map(function (x) {
      return '<li><code>' + B.esc(x.path) + '</code><span>' + B.esc(x.sizeText) + '</span></li>';
    }).join('');
    var more = d.docs.length > 14 ? '<p class="muted">另有 ' + (d.docs.length - 14) + ' 份文档，见仓库 docs/ 目录。</p>' : '';
    return '<ul class="doclist">' + items + '</ul>' + more;
  }

  function commitsHTML(d) {
    if (!d.commitsList || !d.commitsList.length) return '<li class="muted">暂无提交记录。</li>';
    return d.commitsList.map(function (c) {
      return '<li><time>' + B.esc(c.date) + '</time><span>' + B.esc(c.subject) + '</span></li>';
    }).join('');
  }

  function pagerHTML(d) {
    var n = d.neighbors || {};
    if (!n.prev && !n.next) return '';
    var html = '<nav class="pager">';
    if (n.prev) {
      html += '<a href="project.html?id=' + encodeURIComponent(n.prev.id) + '"><small>上一个</small><strong>' + B.esc(n.prev.name) + '</strong></a>';
    }
    if (n.next) {
      html += '<a class="next" href="project.html?id=' + encodeURIComponent(n.next.id) + '"><small>下一个</small><strong>' + B.esc(n.next.name) + '</strong></a>';
    }
    return html + '</nav>';
  }

  // 站点身份也走数据：标题里的品牌名从 data/site.json 取，骨架里不留个人账户占位
  var siteInfo = { title: '创作志' };
  window.Blog.getJSON('../data/site.json').then(function (site) {
    siteInfo = site || siteInfo;
    if (document.title.indexOf(' · ') > 0 && !root.dataset.loaded) {
      // 还没渲染出项目时，只把后缀补上
      var cur = document.title.split(' · ')[0];
      document.title = cur + ' · ' + (site.title || siteInfo.title);
    }
  }).catch(function () {});

  function brandTitle(head) {
    return head + ' · ' + (siteInfo.title || '创作志');
  }

  function render(d) {
    root.dataset.loaded = '1';
    document.title = brandTitle(d.name);
    var meta = document.querySelector('meta[name="description"]');
    if (meta) meta.setAttribute('content', d.tagline || '');

    var links = '<a class="btn" href="' + B.esc(d.repo) + '" target="_blank" rel="noopener">仓库</a>';
    if (d.site) links += '<a class="btn btn-ghost" href="' + B.esc(d.site) + '" target="_blank" rel="noopener">访问站点</a>';

    root.innerHTML =
      '<p class="crumb"><a href="index.html">项目</a> / ' + B.esc(d.category) + '</p>' +
      '<header class="article-head"><h1>' + B.esc(d.name) + '</h1>' +
      '<p class="lead">' + B.esc(d.tagline) + '</p>' +
      '<div class="head-row">' + B.badge(d.docStatus) +
      (d.contentKind === 'readme' ? '<span class="kind">项目介绍 · 来自 README</span>' :
        d.contentKind === 'facts' ? '<span class="kind">仅事实 · 无介绍</span>' : '') +
      '<span class="repo">' + B.esc(d.repo.replace('https://github.com/', '')) + '</span></div></header>' +
      '<div class="article-body"><div class="prose">' + d.story.html + '</div>' +
      '<aside class="side">' +
        '<div class="side-box"><h4>项目档案</h4><dl class="facts">' + factsHTML(d) + '</dl>' +
        '<div class="fact-links">' + links + '</div></div>' +
        '<div class="side-box"><h4>资料状态 · ' + B.label(d.docStatus) + '</h4>' +
        '<p class="muted">' + B.esc(d.docNote) + '</p>' + docsHTML(d) + '</div>' +
        '<div class="side-box"><h4>本页目录</h4>' +
        ((d.story.toc || []).map(function (t) {
          return '<a class="toc-link" href="#' + B.esc(t.id) + '">' + B.esc(t.text) + '</a>';
        }).join('') || '<p class="muted">—</p>') + '</div>' +
      '</aside></div>' +
      '<section class="sect"><h2>提交轨迹</h2>' +
      '<p class="muted">最近 ' + (d.commitsList || []).length + ' 次提交，来自 <code>git log</code>。</p>' +
      '<ol class="commits">' + commitsHTML(d) + '</ol></section>' +
      pagerHTML(d);
    root.hidden = false;
    document.getElementById('loading').hidden = true;
  }

  function missing(what, kind) {
    document.getElementById('loading').hidden = true;
    document.title = brandTitle('没有找到这个项目');
    B.fail(document.getElementById('errorBox'), what, kind);
  }

  if (!id) { missing('地址里少了项目编号', 'missing'); return; }
  B.getJSON('../data/projects/' + encodeURIComponent(id) + '.json')
    .then(render)
    .catch(function (e) { missing('没有找到这个项目', /404/.test(e.message) ? 'missing' : 'load'); });
})();
