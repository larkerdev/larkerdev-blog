// 数据源：两种抓取方式（按账户 / 按仓库链接）、试抓、按资料情况回填
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };
  var mode = 'account';     // account | url
  var scope = 'list';       // account 模式下的范围：all | list
  var probe = null;

  function paint() {
    Array.prototype.forEach.call($('modeSeg').children, function (b) {
      b.classList.toggle('is-on', b.dataset.mode === mode);
    });
    Array.prototype.forEach.call($('scopeSeg').children, function (b) {
      b.classList.toggle('is-on', b.dataset.scope === scope);
    });
    $('accountBox').hidden = mode !== 'account';
    $('urlBox').hidden = mode !== 'url';
    $('listBox').hidden = scope !== 'list';
  }

  function fill(cfg) {
    var src = cfg.source || {};
    $('owner').value = src.owner || '';
    $('limit').value = src.limit || 50;
    $('includeForks').checked = !!src.includeForks;
    $('archive').checked = !!src.archive;
    $('repos').value = (src.repos || []).join('\n');
    $('urls').value = (src.urls || []).join('\n');
    mode = src.mode === 'url' ? 'url' : 'account';
    scope = src.scope === 'all' ? 'all' : 'list';
    paint();
  }

  function lines(id) {
    return $(id).value.split('\n').map(function (s) { return s.trim(); }).filter(Boolean);
  }

  function collect() {
    var src = {
      mode: mode,
      scope: scope,
      owner: $('owner').value.trim(),
      limit: parseInt($('limit').value, 10) || 50,
      includeForks: $('includeForks').checked,
      archive: $('archive').checked,
      repos: lines('repos'),
      urls: lines('urls')
    };
    return { source: src };
  }

  function save(silent) {
    return A.saveConfig(collect()).then(function (cfg) {
      fill(cfg);
      if (!silent) A.toast('已保存');
      return cfg;
    }).catch(function (e) { A.toast('保存失败：' + e.message); });
  }

  function cell(v) {
    if (v === true) return '<span class="yes">有</span>';
    if (v === false) return '<span class="no">无</span>';
    return '<span class="muted">?</span>';
  }

  function renderProbe(p) {
    probe = p;
    var panel = $('probePanel');
    if (!p || !p.repos || !p.repos.length) { panel.hidden = true; return; }
    panel.hidden = false;
    var docs = p.repos.filter(function (r) { return r.hasDocs; }).length;
    var onlyReadme = p.repos.filter(function (r) { return r.hasDocs === false && r.hasReadme; }).length;
    var none = p.repos.filter(function (r) { return r.hasDocs === false && !r.hasReadme; }).length;
    $('probeNote').textContent = '共 ' + p.repos.length + ' 个仓库：有 docs/ ' + docs +
      ' 个，只有 README ' + onlyReadme + ' 个，两者都没有 ' + none +
      ' 个。只有 README 的按「项目介绍」处理，不当创作记录。';
    $('probeRows').innerHTML = p.repos.map(function (r) {
      var full = r.full || ((p.owner ? p.owner + '/' : '') + r.name);
      return '<tr><td><code>' + A.esc(full) + '</code></td><td>' + cell(r.hasDocs) + '</td><td>' +
        cell(r.hasReadme) + '</td><td class="muted">' + A.esc(r.pushed) + '</td><td class="muted">' +
        (r.size >= 1024 ? (r.size / 1024).toFixed(1) + ' MB' : r.size + ' KB') + '</td><td class="muted">' +
        A.esc(r.desc || '') + '</td><td><button class="btn btn-mini" data-only="' +
        A.esc(full) + '">只抓这个</button></td></tr>';
    }).join('');
  }

  // 回填：账户模式写仓库名；链接模式写完整地址（跨账户也不会串）
  function fillFromProbe(pick) {
    if (!probe || !probe.repos) return;
    var hit = probe.repos.filter(pick);
    if (!hit.length) { A.toast('没有符合条件的仓库'); return; }
    if (mode === 'url') {
      $('urls').value = hit.map(function (r) {
        return r.full || ((probe.owner ? probe.owner + '/' : '') + r.name);
      }).join('\n');
    } else {
      $('repos').value = hit.map(function (r) { return r.name; }).join('\n');
      if (probe.owner) $('owner').value = probe.owner;
    }
    A.toast('已填入 ' + hit.length + ' 个仓库，记得保存');
  }

  $('modeSeg').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    mode = b.dataset.mode;
    paint();
  });
  $('scopeSeg').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    scope = b.dataset.scope;
    paint();
  });

  $('saveBtn').addEventListener('click', function () { save(false); });
  $('probeBtn').addEventListener('click', function () {
    $('cfgNote').textContent = '探测中…';
    save(true).then(function () {
      return A.api('/api/run', { action: 'probe' });
    }).then(function (d) { waitProbe(d.job.id); })
      .catch(function (e) { $('cfgNote').textContent = '启动失败：' + e.message; });
  });

  // 探测任务结束后再取结果，避免读到上一次的 probe.json
  function waitProbe(id) {
    A.api('/api/job?id=' + id + '&since=0').then(function (j) {
      if (j.status === 'running') { setTimeout(function () { waitProbe(id); }, 800); return; }
      $('cfgNote').textContent = j.status === 'done' ? '' : '探测' + (j.status === 'failed' ? '失败' : '结束') + '，看「运行」页日志';
      A.api('/api/probe').then(renderProbe);
    }).catch(function (e) { $('cfgNote').textContent = '读取结果失败：' + e.message; });
  }

  $('probeRows').addEventListener('click', function (e) {
    var full = e.target.getAttribute && e.target.getAttribute('data-only');
    if (!full) return;
    mode = 'url';
    $('urls').value = full;
    paint();
    A.toast('已切到链接模式并填入 ' + full + '，记得保存');
  });

  $('fillAll').addEventListener('click', function () { fillFromProbe(function () { return true; }); });
  $('fillDocs').addEventListener('click', function () { fillFromProbe(function (r) { return r.hasDocs; }); });
  $('fillReadme').addEventListener('click', function () {
    fillFromProbe(function (r) { return r.hasDocs || r.hasReadme; });
  });

  A.loadState().then(function (s) {
    fill(s.config);
    renderProbe(s.probe);
  });
})();
