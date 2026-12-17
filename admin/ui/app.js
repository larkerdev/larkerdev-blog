// 管理端前端：只跟本机 127.0.0.1 的 /api 通信，无框架。
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var state = null;
  var mode = 'list';
  var pollTimer = null;
  var jobId = null;
  var since = 0;

  function api(path, body) {
    return fetch(path, body ? {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    } : {}).then(function (r) {
      return r.json().then(function (d) {
        if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
        return d;
      });
    });
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function renderStats() {
    var s = (state && state.stats) || {};
    var items = [
      ['项目', s.projects || 0], ['记录完整', s.full || 0], ['仅有文档', s.partial || 0],
      ['缺记录', s.missing || 0], ['提交', s.commits || 0]
    ];
    if (s.kinds) {
      items.push(['创作记录', s.kinds.story || 0]);
      items.push(['项目介绍', s.kinds.readme || 0]);
      items.push(['仅事实', s.kinds.facts || 0]);
    }
    $('statCards').innerHTML = items.map(function (x) {
      return '<div class="card"><strong>' + x[1] + '</strong><span>' + x[0] + '</span></div>';
    }).join('');
    if (state && state.generatedAt) {
      $('statCards').innerHTML += '<div class="card"><strong>' + esc(state.generatedAt.split(' ')[1] || '—') +
        '</strong><span>数据生成于 ' + esc(state.generatedAt.split(' ')[0] || '') + '</span></div>';
    }
  }

  function renderDiff() {
    var panel = $('diffPanel');
    if (!state || !state.git || !state.git.dirty) { panel.hidden = true; return; }
    api('/api/diff').then(function (d) {
      var txt = (d.cached || '') + (d.stat || '');
      if (!txt.trim()) { panel.hidden = true; return; }
      $('diffBox').textContent = txt.trim();
      panel.hidden = false;
    }).catch(function () {});
  }

  function renderStory() {
    api("/api/scaffold").then(function (d) {
      var todo = (d.repos || []).filter(function (r) { return !r.hasStory; });
      $("storyNote").textContent = todo.length
        ? "还有 " + todo.length + " 个项目没有整理稿，正文会按 README / 事实降级展示。"
        : "全部 " + (d.repos || []).length + " 个项目都有整理稿。";
      var table = $("storyTable");
      var body = table.querySelector("tbody");
      body.innerHTML = todo.map(function (r) {
        return "<tr><td>" + esc(r.id) + "</td>" +
          "<td>" + r.docCount + " 份</td>" +
          "<td>" + (r.hasReadme ? "有 " + r.readmeChars + " 字" : "无") + "</td>" +
          "<td>" + r.commits + "</td>" +
          "<td>" + (r.hasReadme ? "介绍型" : "仅事实") + "</td>" +
          '<td><button class="btn btn-mini" data-scaffold="' + esc(r.id) + '">起骨架</button></td></tr>';
      }).join("");
      table.hidden = !todo.length;
      $("scaffoldAll").hidden = !todo.length;
      $("scaffoldAll").textContent = "给这 " + todo.length + " 个起骨架";
    }).catch(function (e) { $("storyNote").textContent = "读取失败：" + e.message; });
  }

  function scaffold(ids) {
    note("生成骨架…");
    fetch("/api/scaffold", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids: ids })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d.error) { note(d.error); return; }
      note("已生成 " + (d.created.length || 0) + " 份骨架" +
        (d.skipped.length ? "，跳过 " + d.skipped.length + " 个（" + d.skipped.map(function (s) { return s.id + ":" + s.reason; }).join("，") + "）" : "") +
        "。写正文后点「生成数据 → 构建静态版」。");
      renderStory();
    }).catch(function (e) { note("失败：" + e.message); });
  }

  function renderGit() {
    if (!state || !state.git) return;
    $('branch').textContent = state.git.branch || '—';
    $('dirty').textContent = state.git.dirty ? ('未提交 ' + state.git.dirty + ' 项') : '工作区干净';
    $('lastCommit').textContent = state.git.last || '';
    renderDiff();
  }

  function fillConfig() {
    var c = state.config;
    $('owner').value = c.source.owner || '';
    $('limit').value = c.source.limit || 50;
    $('includeForks').checked = !!c.source.includeForks;
    $('repos').value = (c.source.repos || []).join('\n');
    $('title').value = c.site.title || '';
    $('brand').value = c.site.brand || '';
    $('description').value = c.site.description || '';
    $('repoUrl').value = c.site.repo || '';
    $('archive').checked = !!c.source.archive;
    $('autoPush').checked = !!c.build.autoPush;
    setMode(c.source.mode || 'list');
  }

  function setMode(next) {
    mode = next;
    Array.prototype.forEach.call($('modeSeg').children, function (b) {
      b.classList.toggle('is-on', b.dataset.mode === mode);
    });
    $('listBox').hidden = mode !== 'list';
    $('repoBox').hidden = mode !== 'repo';
  }

  function collect() {
    var src = {
      owner: $('owner').value.trim(),
      limit: parseInt($('limit').value, 10) || 50,
      includeForks: $('includeForks').checked,
      archive: $('archive').checked,
      repos: $('repos').value.split('\n').map(function (s) { return s.trim(); }).filter(Boolean)
    };
    src.mode = mode;
    if (mode === 'repo') {
      var r = $('repo').value.trim();
      src.repos = r ? [r.split('/').pop()] : src.repos;
    }
    return {
      site: {
        title: $('title').value.trim(),
        brand: $('brand').value.trim(),
        description: $('description').value.trim(),
        repo: $('repoUrl').value.trim()
      },
      source: src,
      build: { autoPush: $('autoPush').checked }
    };
  }

  function save(silent) {
    return api('/api/config', collect()).then(function (d) {
      state.config = d.config;
      if (!silent) note('已保存 ' + new Date().toLocaleTimeString());
      return d;
    }).catch(function (e) { note('保存失败：' + e.message); });
  }

  var noteTimer = null;
  function note(msg) {
    $('cfgNote').textContent = msg;
    clearTimeout(noteTimer);
    noteTimer = setTimeout(function () { $('cfgNote').textContent = ''; }, 4000);
  }

  function renderProbe(p) {
    if (!p || !p.repos || !p.repos.length) { $('probeWrap').hidden = true; return; }
    $('probeWrap').hidden = false;
    var onlyReadme = p.repos.filter(function (r) { return r.hasDocs === false && r.hasReadme; });
    var none = p.repos.filter(function (r) { return r.hasDocs === false && !r.hasReadme; });
    $('probeNote').textContent = '共 ' + p.repos.length + ' 个仓库：有 docs/ ' +
      p.repos.filter(function (r) { return r.hasDocs; }).length + ' 个，只有 README ' +
      onlyReadme.length + ' 个，两者都没有 ' + none.length + ' 个。只有 README 的按「项目介绍」处理。';
    $('probeRows').innerHTML = p.repos.map(function (r) {
      function cell(v) {
        if (v === true) return '<span class="yes">有</span>';
        if (v === false) return '<span class="no">无</span>';
        return '<span class="muted">?</span>';
      }
      return '<tr><td><code>' + esc(r.name) + '</code></td><td>' + cell(r.hasDocs) + '</td><td>' +
        cell(r.hasReadme) + '</td><td class="muted">' + esc(r.pushed) + '</td><td class="muted">' +
        (r.size >= 1024 ? (r.size / 1024).toFixed(1) + ' MB' : r.size + ' KB') + '</td><td class="muted">' +
        esc(r.desc || '') + '</td><td><button class="btn btn-mini" data-only="' +
        esc(r.name) + '">只抓这个</button></td></tr>';
    }).join('');
  }

  function setJobState(s) {
    var el = $('jobState');
    var map = { running: '运行中', done: '完成', failed: '失败', cancelled: '已取消' };
    el.className = 'state ' + (s.status || '');
    el.textContent = s.status === 'running'
      ? '运行中 · ' + s.name + ' · ' + s.elapsed + 's'
      : (map[s.status] || '空闲') + (s.name ? ' · ' + s.name : '') + ' · ' + s.elapsed + 's';
    $('cancelBtn').hidden = s.status !== 'running';
    var link = $('logLink');
    if (link && s.id) { link.href = '/api/log?id=' + s.id; link.hidden = false; }
    document.querySelectorAll('[data-act]').forEach(function (b) { b.disabled = s.status === 'running'; });
  }

  function poll() {
    if (!jobId) return;
    api('/api/job?id=' + jobId + '&since=' + since).then(function (j) {
      if (j.lines && j.lines.length) {
        var log = $('log');
        if (log.textContent === '（等待运行）') log.textContent = '';
        log.textContent += j.lines.join('\n') + '\n';
        log.scrollTop = log.scrollHeight;
        since = j.total;
      }
      setJobState(j);
      if (j.status === 'running') {
        pollTimer = setTimeout(poll, 700);
      } else {
        jobId = null;
        refresh();
      }
    }).catch(function () {
      jobId = null;
    });
  }

  function run(action) {
    return save(true).then(function () {
      return api('/api/run', { action: action });
    }).then(function (d) {
      jobId = d.job.id;
      since = 0;
      $('log').textContent = '';
      setJobState(d.job);
      poll();
    }).catch(function (e) {
      $('log').textContent = '启动失败：' + e.message;
    });
  }

  function refresh() {
    return api('/api/state').then(function (s) {
      state = s;
      if (!$('owner').value) fillConfig();
      renderStats();
      renderGit();
      renderProbe(s.probe);
      if (s.job) {
        setJobState(s.job);
        if (s.job.status === 'running' && !jobId) {
          jobId = s.job.id;
          since = s.job.total;
          $('log').textContent = s.job.lines.join('\n');
          poll();
        }
      }
    }).catch(function (e) {
      $('lastCommit').textContent = '连接失败：' + e.message;
    });
  }

  // ── 事件 ───────────────────────────────────────────────
  $('modeSeg').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (b) setMode(b.dataset.mode);
  });
  $('saveBtn').addEventListener('click', function () { save(false); });
  $('probeBtn').addEventListener('click', function () {
    $('probeWrap').hidden = true;
    run('probe');
  });
  function fillFromProbe(pick) {
    if (!state || !state.probe || !state.probe.repos) return;
    var names = state.probe.repos.filter(pick).map(function (r) { return r.name; });
    if (!names.length) { note('没有符合条件的仓库'); return; }
    setMode('list');
    $('repos').value = names.join('\n');
    $('owner').value = state.probe.owner || $('owner').value;
    note('已填入 ' + names.length + ' 个仓库，记得保存');
  }
  if ($('storyTable')) {
    $('storyTable').addEventListener('click', function (e) {
      var id = e.target.getAttribute && e.target.getAttribute('data-scaffold');
      if (id) scaffold([id]);
    });
    $('scaffoldAll').addEventListener('click', function () { scaffold(null); });
    renderStory();
  }

  if ($('probeRows')) {
    $('probeRows').addEventListener('click', function (e) {
      var name = e.target.getAttribute && e.target.getAttribute('data-only');
      if (!name) return;
      setMode('repo');
      $('repo').value = (state && state.probe && state.probe.owner ? state.probe.owner : $('owner').value) + '/' + name;
      note('已切到单个仓库：' + $('repo').value + '，记得保存');
    });
  }

  $('fillAll').addEventListener('click', function () {
    fillFromProbe(function () { return true; });
  });
  $('fillDocs').addEventListener('click', function () {
    fillFromProbe(function (r) { return r.hasDocs; });
  });
  $('fillReadme').addEventListener('click', function () {
    fillFromProbe(function (r) { return r.hasDocs || r.hasReadme; });
  });
  $('cancelBtn').addEventListener('click', function () {
    api('/api/job/cancel', {}).catch(function () {});
  });
  document.querySelectorAll('[data-act]').forEach(function (b) {
    b.addEventListener('click', function () { run(b.dataset.act); });
  });

  api('/api/state').then(function (s) {
    state = s;
    fillConfig();
    renderStats();
    renderGit();
    renderProbe(s.probe);
    if (s.job) setJobState(s.job);
  });
})();
