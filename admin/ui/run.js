// 运行：动作按钮、任务轮询、日志、发布选项
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };
  var jobId = null, since = 0, timer = null;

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
      poll();
    }).catch(function (e) {
      $('log').textContent = '启动失败：' + e.message;
      document.querySelectorAll('[data-act]').forEach(function (b) { b.disabled = false; });
    });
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

  A.loadState().then(function (s) {
    $('autoPush').checked = !!(s.config.build || {}).autoPush;
    if (s.job) {
      setState(s.job);
      if (s.job.status === 'running') {
        jobId = s.job.id;
        since = s.job.total;
        $('log').textContent = (s.job.lines || []).join('\n');
        poll();
      } else if (s.job.lines) {
        $('log').textContent = s.job.lines.join('\n');
      }
    }
  });
})();
