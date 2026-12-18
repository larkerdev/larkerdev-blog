// 运行：动作按钮、任务轮询、日志、发布选项
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };
  var jobId = null, since = 0, timer = null;
  var showTab = null;      // A.tabs 返回的切换函数

  function setState(s) {
    var el = $('jobState');
    var map = { running: '运行中', done: '完成', failed: '失败', cancelled: '已取消' };
    el.className = 'state ' + (s.status || '');
    el.textContent = s.status === 'running'
      ? '运行中 · ' + s.name + ' · ' + s.elapsed + 's'
      : (map[s.status] || '空闲') + (s.name ? ' · ' + s.name : '') + ' · ' + s.elapsed + 's' +
        (s.code != null && s.status !== 'running' ? '（退出码 ' + s.code + '）' : '');
    $('cancelBtn').hidden = s.status !== 'running';
    var link = $('logLink');
    if (s.id) { link.href = '/api/log?id=' + s.id; link.hidden = false; }
    document.querySelectorAll('[data-act]').forEach(function (b) {
      b.disabled = s.status === 'running';
    });
    A.markRunning(s);
  }

  // 每步上次跑成什么样：结果记在 .cache/jobs.json，刷新页面也还在
  function paintSteps(jobs) {
    jobs = jobs || {};
    document.querySelectorAll('.step-when').forEach(function (el) {
      var key = el.dataset.step;
      var rec = jobs[key];
      // 镜像没有单独记录时，用构建那次的结果兜底说明
      if (!rec && key === 'static') rec = jobs['static'];
      if (!rec) { el.textContent = '未跑过'; el.className = 'step-when'; return; }
      var ok = rec.status === 'done';
      var when = (rec.at || '').slice(11, 16);
      el.textContent = (ok ? '上次成功 ' : '上次失败 ') + when + ' · ' + rec.elapsed + 's';
      el.className = 'step-when ' + (ok ? 'is-ok' : 'is-bad');
      el.title = (rec.at || '') + ' · ' + rec.status + (rec.code != null ? ' · 退出码 ' + rec.code : '');
    });
    var p = jobs.pipeline;
    var note = $('pipelineNote');
    if (note && p) {
      note.textContent = '上次全流程：' + (p.status === 'done' ? '成功' : '失败') +
        ' · ' + (p.at || '').slice(11, 16) + ' · ' + p.elapsed + 's';
    }
  }

  function poll() {
    if (!jobId) return;
    A.api('/api/job?id=' + jobId + '&since=' + since).then(function (j) {
      if (j.lines && j.lines.length) {
        var log = $('log');
        if (log.textContent === '（等待运行）') log.textContent = '';
        log.textContent += j.lines.join('\n') + '\n';
        log.scrollTop = log.scrollHeight;
        since = j.total;
      }
      setState(j);
      if (j.status === 'running') {
        timer = setTimeout(poll, 700);
      } else {
        jobId = null;
        A.loadState();
        refreshSteps();
      }
    }).catch(function () { jobId = null; });
  }

  function run(action) {
    clearTimeout(timer);
    document.querySelectorAll('[data-act]').forEach(function (b) { b.disabled = true; });
    A.api('/api/run', { action: action }).then(function (d) {
      jobId = d.job.id;
      since = 0;
      $('log').textContent = '';
      setState(d.job);
      if (showTab) showTab('log');     // 跑起来就切到日志，别让人在「步骤」页干等
      poll();
    }).catch(function (e) {
      $('log').textContent = '启动失败：' + e.message;
      document.querySelectorAll('[data-act]').forEach(function (b) { b.disabled = false; });
    });
  }

  function refreshSteps() {
    A.api('/api/state').then(function (s) { paintSteps(s.jobs); }).catch(function () {});
  }

  // 危险动作先确认：覆盖式同步会清掉现有仓库记录，发布是对外可见的
  function confirmFor(action) {
    var cfg = (A.state() && A.state().config) || {};
    var merge = (cfg.source && cfg.source.merge) || 'replace';
    if ((action === 'sync' || action === 'sync-fresh') && merge === 'replace') {
      return A.confirm({
        title: '按「覆盖」方式同步？',
        html: '覆盖会把 <code>data/github.json</code> 里现有的仓库记录<b>全部清掉</b>，只保留这次抓到的仓库。' +
          '<br>手写的创作记录（<code>docs/projects/*.md</code>）不受影响。' +
          '<br>原数据会先备份到 <code>.cache/github.bak.json</code>，需要时可以还原。' +
          '<br><br>想改成增量的话，去「数据源」把写入方式换成「更新」或「追加」。',
        ok: '覆盖并同步',
        danger: true
      });
    }
    if (action === 'pipeline') {
      return A.confirm({
        title: '跑一遍全流程？',
        html: '依次执行：<b>同步仓库 → 生成数据 → 构建静态版 → 镜像 spa → 发布到 main</b>。' +
          '<br>任一步失败会停在那里，后面的不动。' +
          '<br>如果写入方式是「覆盖」，同步这一步会清空现有仓库记录（有备份）。',
        ok: '开始全流程',
        danger: true
      });
    }
    if (action === 'publish') {
      var auto = !!(cfg.build && cfg.build.autoPush);
      return A.confirm({
        title: '发布到 main？',
        html: '会把当前产物推到 <code>main</code> 分支，GitHub Pages 随后对外更新，访客立刻能打开。' +
          (auto ? '' : '<br>当前 <code>build.autoPush</code> 关闭：只提交到本地 main，不推送远端。') +
          '<br><br>确定要发布吗？',
        ok: '发布',
        danger: true
      });
    }
    return Promise.resolve(true);
  }

  document.querySelectorAll('[data-act]').forEach(function (b) {
    b.addEventListener('click', function () {
      var act = b.dataset.act;
      confirmFor(act).then(function (ok) { if (ok) run(act); });
    });
  });
  $('cancelBtn').addEventListener('click', function () {
    A.api('/api/job/cancel', {}).catch(function () {});
  });
  $('saveOpt').addEventListener('click', function () {
    A.saveConfig({ build: { autoPush: $('autoPush').checked } }).then(function (cfg) {
      A.toast('已保存');
      $('optNote').textContent = cfg.build.autoPush ? '发布会推远端' : '发布只提交本地';
    }).catch(function (e) { A.toast('保存失败：' + e.message); });
  });

  showTab = A.tabs('runTabs', { fallback: 'steps' });

  A.loadState().then(function (s) {
    $('autoPush').checked = !!(s.config.build || {}).autoPush;
    if (s.job) {
      setState(s.job);
      if (s.job.status === 'running' && showTab) showTab('log');
      if (s.job.status === 'running') {
        jobId = s.job.id;
        since = s.job.total;
        $('log').textContent = (s.job.lines || []).join('\n');
        poll();
      } else if (s.job.lines) {
        $('log').textContent = s.job.lines.join('\n');
      }
    }
    paintSteps(s.jobs);
  });
})();
