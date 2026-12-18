// 整理稿：左边选项目，右边直接改 docs/projects/<id>.md，可存可预览
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };
  var items = [];
  var names = {};        // id → 项目名，取自 data/projects.json（对外产物，管理端也能读）
  var current = null;      // 当前项目 id
  var original = '';        // 载入时的正文，用来判断有没有改过

  function esc(s) { return A.esc(s); }

  function paintList() {
    var kw = ($('storyQ').value || '').trim().toLowerCase();
    var list = items.filter(function (i) {
      if (!kw) return true;
      return (i.id + ' ' + (names[i.id] || '')).toLowerCase().indexOf(kw) >= 0;
    });
    $('storyList').innerHTML = list.map(function (i) {
      var cls = 'story-item' + (i.id === current ? ' is-on' : '');
      var dot = i.hasStory
        ? '<i class="dot-ok" title="有整理稿"></i>'
        : '<i class="dot-no" title="还没有整理稿"></i>';
      var sub = i.hasStory
        ? ((i.docCount || 0) + ' 份原始 docs · ' + (i.commits || 0) + ' 次提交')
        : ('缺稿 · ' + (i.commits || 0) + ' 次提交');
      return '<button type="button" class="' + cls + '" data-id="' + esc(i.id) + '">' +
        dot + '<span class="story-name">' + esc(i.name || i.id) + '</span>' +
        '<span class="story-sub">' + esc(sub) + '</span></button>';
    }).join('') || '<div class="muted story-loading">没有匹配的项目</div>';
    $('storyCount').textContent = '共 ' + items.length + ' 个，' +
      items.filter(function (i) { return i.hasStory; }).length + ' 个有稿';
  }

  function dirty(on) {
    $('storyDirty').hidden = !on;
  }

  function open(id) {
    current = id;
    paintList();
    $('storyMsg').textContent = '';
    A.api('/api/story?id=' + encodeURIComponent(id)).then(function (d) {
      original = d.markdown || '';
      $('storyTitle').textContent = names[id] || id;
      $('storyPath').textContent = d.path || '';
      $('storyEmpty').hidden = true;
      dirty(false);
      $('storyMd').hidden = false;
      $('storyMd').value = original;
      $('storyPreviewBox').hidden = true;
      $('storyPreviewBox').open = false;

      $('storySave').hidden = false;
      $('storyOpen').hidden = !d.exists;
      $('storyOpen').href = '/p/' + encodeURIComponent(id) + '.html';
      $('storyPreview').hidden = !d.exists;
      $('storyScaffold').hidden = d.exists;
      $('storyMsg').textContent = d.exists
        ? '' : '这个项目还没有整理稿：可以先「起骨架」，也可以直接写一篇。';
    }).catch(function (e) {
      $('storyMsg').textContent = '读取失败：' + e.message;
    });
  }

  function save(thenPreview) {
    if (!current) return;
    var md = $('storyMd').value;
    A.api('/api/story', { id: current, markdown: md }).then(function (d) {
      original = md;
      dirty(false);
      var it = items.find(function (i) { return i.id === current; });
      if (it) { it.hasStory = true; paintList(); }
      $('storyPreview').hidden = false;
      $('storyScaffold').hidden = true;
      $('storyOpen').hidden = false;
      $('storyMsg').textContent = '已保存 ' + (d.bytes || 0) + ' 字节 → ' + d.path;
      A.toast('已保存，跑一次「生成数据 + 构建」才会上线');
      if (thenPreview) preview();
    }).catch(function (e) {
      $('storyMsg').textContent = '保存失败：' + e.message;
    });
  }

  function preview() {
    if (!current) return;
    A.api('/api/story/preview?id=' + encodeURIComponent(current)).then(function (d) {
      $('storyPreviewBox').hidden = false;
      $('storyPreviewBox').open = true;
      $('storyHtml').innerHTML = d.html || '';
    }).catch(function (e) {
      $('storyMsg').textContent = '预览失败：' + e.message;
    });
  }

  $('storyList').addEventListener('click', function (e) {
    var b = e.target.closest('.story-item');
    if (b) open(b.dataset.id);
  });

  $('storyQ').addEventListener('input', paintList);

  $('storyMd').addEventListener('input', function () {
    dirty($('storyMd').value !== original);
  });

  $('storySave').addEventListener('click', function () { save(false); });
  $('storyPreview').addEventListener('click', function () { save(true); });

  $('storyScaffold').addEventListener('click', function () {
    if (!current) return;
    A.api('/api/scaffold', { ids: [current] }).then(function (d) {
      A.toast('骨架已生成');
      open(current);
    }).catch(function (e) { A.toast('起骨架失败：' + e.message); });
  });

  window.addEventListener('beforeunload', function (e) {
    if (!$('storyDirty').hidden) {
      e.preventDefault();
      e.returnValue = '';
    }
  });

  fetch('/data/projects.json', { cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(function (d) {
      (d.projects || []).forEach(function (p) { names[p.id] = p.name; });
      paintList();
    })
    .catch(function () {});

  A.api('/api/scaffold').then(function (d) {
    items = (d.repos || []).slice().sort(function (a, b) {
      if (!!a.hasStory !== !!b.hasStory) return a.hasStory ? -1 : 1;
      return (b.commits || 0) - (a.commits || 0);
    });
    var missing = d.missing || 0;
    $('storyNote').textContent = items.length + ' 个项目，' +
      (missing ? missing + ' 个还没有整理稿（左边灰点）' : '全部都有整理稿');
    paintList();
    if (items.length) open(items[0].id);
  }).catch(function (e) {
    $('storyNote').textContent = '读取失败：' + e.message;
    $('storyList').innerHTML = '<div class="muted story-loading">读取失败，检查服务是否在跑</div>';
  });
})();
