// 概览：统计、模块入口、任务状态、未提交改动、常用动作
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };

  function renderStats(state) {
    var s = state.stats || {};
    var items = [
      ['项目', s.projects || 0], ['记录完整', s.full || 0], ['仅有文档', s.partial || 0],
      ['缺记录', s.missing || 0], ['提交', s.commits || 0]
    ];
    if (s.kinds) {
      items.push(['创作记录', s.kinds.story || 0]);
      items.push(['项目介绍', s.kinds.readme || 0]);
      items.push(['仅事实', s.kinds.facts || 0]);
    }
    var html = items.map(function (x) {
      return '<div class="card"><strong>' + x[1] + '</strong><span>' + x[0] + '</span></div>';
    }).join('');
    if (state.generatedAt) {
      var p2 = String(state.generatedAt).split(' ');
      var when = (p2[0] || '').slice(5) + ' ' + (p2[1] || '');
      html += '<div class="card"><strong class="sm">' + A.esc(when.trim()) +
        '</strong><span>数据生成</span></div>';
    }
    $('statCards').innerHTML = html;
  }

  function renderModules(state) {
    var src = state.config.source || {};
    var modeName = { all: '全部仓库', list: '指定清单', repo: '单个仓库' }[src.mode] || src.mode;
    var n = (src.repos || []).length;
    $('modSource').textContent = (src.owner || '未设置') + ' · ' + modeName +
      (src.mode === 'list' ? ' · ' + n + ' 个' : '');

    var site = state.config.site || {};
    $('modSite').textContent = site.title || '未设置标题';

    var sc = Object.keys(state.scaffold || {}).map(function (k) { return state.scaffold[k]; });
    var missing = sc.filter(function (r) { return !r.hasStory; }).length;
    $('modStory').textContent = sc.length
      ? (missing ? '缺 ' + missing + ' 份 / 共 ' + sc.length + ' 个项目' : '全部 ' + sc.length + ' 个项目都有稿')
      : '还没有项目数据';

    $('modRun').textContent = state.job
      ? (state.job.status === 'running' ? '正在运行 · ' + state.job.name : '上次 ' + state.job.name + ' · ' + state.job.status)
      : '空闲';
  }

  function renderJob(job) {
    var map = { running: '运行中', done: '完成', failed: '失败', cancelled: '已取消' };
    var el = $('jobState');
    el.className = 'state ' + (job ? job.status : '');
    el.textContent = !job ? '空闲' :
      (map[job.status] || job.status) + ' · ' + job.name + ' · ' + job.elapsed + 's';
    $('jobMeta').textContent = job && job.code != null && job.status !== 'running'
      ? '退出码 ' + job.code : '';
    $('jobLink').textContent = job && job.status === 'running' ? '看日志' : '去运行';
    document.querySelectorAll('[data-act]').forEach(function (b) {
      b.disabled = !!(job && job.status === 'running');
    });
  }

  function renderDiff(state) {
    var panel = $('diffPanel');
    if (!state.git || !state.git.dirty) { panel.hidden = true; return; }
    A.api('/api/diff').then(function (d) {
      var txt = (d.cached || '') + (d.stat || '');
      if (!txt.trim()) { panel.hidden = true; return; }
      $('diffBox').textContent = txt.trim();
      panel.hidden = false;
    }).catch(function () {});
  }

  function paint(state) {
    renderStats(state);
    renderModules(state);
    renderJob(state.job);
    renderDiff(state);
  }

  // 概览页的快捷动作和「运行」页做同样的把关：会清空数据的、会推送 main 的先问一句
  function confirmFor(act) {
    var cfg = (A.state() && A.state().config) || {};
    var merge = (cfg.source || {}).merge || 'update';
    if (act === 'sync' && merge === 'replace') {
      return A.confirm({
        title: '同步会覆盖现有数据',
        html: '当前写入方式是<b>覆盖</b>：同步完成后 <code>data/github.json</code> 会被这轮结果整体替换，' +
              '原来收录的仓库不再保留（旧文件会备份到 <code>.cache/github.bak.json</code>）。<br>想保留已有记录，先去「数据源」把写入方式改成「更新」。',
        danger: true, confirm: '仍然覆盖'
      });
    }
    if (act === 'publish') {
      return A.confirm({
        title: '发布到 main',
        message: '会把构建产物提交到 main（' + (cfg.build && cfg.build.autoPush ? '并推送到远端' : '只做本地提交') + '）。',
        confirm: '发布'
      });
    }
    return Promise.resolve(true);
  }

  document.querySelectorAll('[data-act]').forEach(function (b) {
    b.addEventListener('click', function () {
      confirmFor(b.dataset.act).then(function (ok) {
        if (!ok) return;
        run(b.dataset.act);
      });
    });
  });

  function run(act) {
      $('quickNote').textContent = '已启动…';
      A.api('/api/run', { action: act }).then(function () {
        A.toast('已启动，日志见「运行」页');
        $('quickNote').textContent = '';
        setTimeout(function () { A.loadState().then(paint); }, 600);
      }).catch(function (e) {
        $('quickNote').textContent = '启动失败：' + e.message;
      });
  }

  A.loadState().then(paint);
})();
