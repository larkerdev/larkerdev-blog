// 数据源：两种抓取方式（按账户 / 按仓库链接）、试抓、按资料情况回填
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };
  var mode = 'account';     // account | url
  var scope = 'list';       // account 模式下的范围：all | list
  var merge = 'replace';    // 写入方式：replace | update | append
  var probe = null;
  var probeId = null;        // 正在跑的试抓任务
  var probeCancelled = false;
  var probeTick = null;
  var accountRows = null;      // 「刷新清单」拉到的该账户仓库
  var showTab = null;      // A.tabs 返回的切换函数
  var MERGE_HINT = {
    replace: '只保留这次抓到的仓库：没抓到的会从站点消失，适合「这个站就这些项目」。',
    update: '这次抓到的覆盖同名记录，没抓到的保持原样；日常增量用这个。',
    append: '只补还没有的仓库，已收录的不再重新 clone，适合「又新开了几个仓库」。'
  };

  function paint() {
    Array.prototype.forEach.call($('modeSeg').children, function (b) {
      b.classList.toggle('is-on', b.dataset.mode === mode);
    });
    Array.prototype.forEach.call($('scopeSeg').children, function (b) {
      b.classList.toggle('is-on', b.dataset.scope === scope);
    });
    Array.prototype.forEach.call($('mergeSeg').children, function (b) {
      b.classList.toggle('is-on', b.dataset.merge === merge);
    });
    $('mergeHint').textContent = MERGE_HINT[merge] || '';
    $('accountBox').hidden = mode !== 'account';
    $('urlBox').hidden = mode !== 'url';
    $('listBox').hidden = mode !== 'account';

    var all = scope === 'all';
    $('repoPick').hidden = all || !(accountRows && accountRows.length);
    $('pickAll').hidden = all;
    $('pickNone').hidden = all;
    $('showMeta').parentNode.hidden = all;
    $('toList').hidden = !all;
    $('repos').readOnly = all;
    $('listHint').textContent = all
      ? '全部模式：下面是该账户的仓库预览，只读；要挑就用「转为指定清单」'
      : '勾选要抓的，留空表示不抓';
    renderPicked();
  }

  // 待抓取的名字：全部模式取账户清单，指定清单模式取勾选结果
  function pickedNames() {
    if (scope === 'all' && accountRows) return accountRows.map(function (r) { return r.name; });
    return lines('repos');
  }

  function ensureAccount(done) {
    var owner = $('owner').value.trim();
    if (accountRows || !owner) { if (done) done(); return; }
    A.api('/api/account?owner=' + encodeURIComponent(owner))
      .then(function (d) { if (!d.error) renderPick(d); })
      .catch(function () {})
      .then(function () { if (done) done(); });
  }

  function fill(cfg) {
    var src = cfg.source || {};
    $('owner').value = src.owner || '';
    $('limit').value = src.limit || 50;
    $('includeForks').checked = !!src.includeForks;
    $('archive').checked = !!src.archive;
    merge = ['replace', 'update', 'append'].indexOf(src.merge) >= 0 ? src.merge : 'replace';
    $('repos').value = (src.repos || []).join('\n');
    $('urls').value = (src.urls || []).join('\n');
    mode = src.mode === 'url' ? 'url' : 'account';
    scope = src.scope === 'all' ? 'all' : 'list';
    paint();
    if (accountRows) syncPick();
    renderPicked();
  }

  function syncPick() {
    var box = $('repoPick');
    if (!accountRows || !accountRows.length) return;
    var sel = lines('repos');
    Array.prototype.forEach.call(box.querySelectorAll('input[type=checkbox]'), function (cb) {
      cb.checked = sel.indexOf(cb.value) >= 0;
    });
    var n = box.querySelectorAll('input:checked').length;
    $('pickNote').textContent = accountRows.length + ' 个仓库，已选 ' + n + ' 个' +
      (box.dataset.fetchedAt ? ' · 取于 ' + box.dataset.fetchedAt : '');
  }

  function renderPick(payload) {
    accountRows = (payload && payload.repos) || [];
    var box = $('repoPick');
    box.dataset.fetchedAt = (payload && payload.fetchedAt) || '';
    if (!accountRows.length) {
      box.hidden = true;
      box.innerHTML = '';
      $('pickNote').textContent = '还没拉过清单，点「刷新清单」按账户取一次';
      return;
    }
    var sel = lines('repos');
    box.innerHTML = accountRows.map(function (r) {
      var on = sel.indexOf(r.name) >= 0 ? ' checked' : '';
      var size = r.size >= 1024 ? (r.size / 1024).toFixed(1) + ' MB' : (r.size || 0) + ' KB';
      return '<label><input type="checkbox" value="' + A.esc(r.name) + '"' + on + '>' +
        '<span class="n">' + A.esc(r.name) + '</span>' +
        '<span class="meta"><span>' + A.esc(r.pushed || '') + '</span><span>' + size + '</span>' +
        (r.fork ? '<span>fork</span>' : '') +
        (r.desc ? '<span class="d">' + A.esc(r.desc) + '</span>' : '') +
        '</span></label>';
    }).join('');
    box.hidden = scope === 'all';
    syncPick();
    renderPicked();
  }

  function renderPicked() {
    var box = $('pickedList');
    if (!box) return;
    var sel = pickedNames();
    box.innerHTML = sel.map(function (n) {
      // 全部模式下清单是预览，不能单个删除
      var drop = scope === 'all' ? '' :
        '<button type="button" data-drop="' + A.esc(n) + '" title="从待抓取清单移除">×</button>';
      return '<span class="chip">' + A.esc(n) + drop + '</span>';
    }).join('');
    $('pickedNote').textContent = sel.length + ' 个' +
      (scope === 'all' ? '（该账户全部）' : '');
  }

  function refreshList() {
    var owner = $('owner').value.trim();
    if (!owner) { A.toast('先填 GitHub 账户'); return; }
    var btn = $('refreshList');
    btn.disabled = true;
    $('pickNote').textContent = '正在拉 ' + owner + ' 的仓库清单…';
    A.api('/api/account?owner=' + encodeURIComponent(owner) + '&refresh=1&forks=' +
      ($('includeForks').checked ? 1 : 0) + '&limit=' + (parseInt($('limit').value, 10) || 50))
      .then(function (d) {
        if (d.error) { $('pickNote').textContent = d.error; return; }
        // 保留已经勾好、且清单里仍存在的项
        var keep = lines('repos').filter(function (n) {
          return d.repos.some(function (r) { return r.name === n; });
        });
        $('repos').value = keep.join('\n');
        renderPick(d);
        A.toast('已拉取 ' + d.repos.length + ' 个仓库，已保留原先勾选的 ' + keep.length + ' 个');
      })
      .catch(function (e) { $('pickNote').textContent = '拉取失败：' + e.message; })
      .then(function () { btn.disabled = false; });
  }

  function lines(id) {
    return $(id).value.split('\n').map(function (s) { return s.trim(); }).filter(Boolean);
  }

  function uniq(list) {
    var out = [];
    list.forEach(function (x) { if (x && out.indexOf(x) < 0) out.push(x); });
    return out;
  }

  function collect() {
    var src = {
      mode: mode,
      scope: scope,
      owner: $('owner').value.trim(),
      limit: parseInt($('limit').value, 10) || 50,
      includeForks: $('includeForks').checked,
      archive: $('archive').checked,
      merge: merge,
      repos: uniq(lines('repos')),
      urls: (function () {
        var out = [], seen = [];
        lines('urls').forEach(function (u) {
          var k = canonUrl(u);
          if (seen.indexOf(k) < 0) { seen.push(k); out.push(u); }
        });
        return out;
      })()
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

  // 与后端 probe_sig 对应的指纹
  // 与后端 parse_spec 对齐：带不带 .git、末尾斜杠、重复粘贴都归一成 owner/name
  function canonUrl(x) {
    var s = String(x || '').trim().replace(/\/+$/, '').replace(/\.git$/, '');
    var m = /github\.com[:/]+([^/]+)\/([^/]+)/.exec(s);
    if (m) return m[1] + '/' + m[2];
    if (s.indexOf('://') >= 0 || s.indexOf('github.com') >= 0) return '';
    var parts = s.split('/');
    if (parts.length >= 2 && parts[0] && parts[1]) return parts[0] + '/' + parts[1];
    return '';
  }

  function sigOf(src) {
    src = src || {};
    if (src.mode === 'url') {
      var keys = [];
      (src.urls || []).forEach(function (x) {
        var k = canonUrl(x);
        if (k && keys.indexOf(k) < 0) keys.push(k);
      });
      return 'url:' + keys.sort().join(',');
    }
    if (src.scope === 'all') return 'account:' + (src.owner || '') + ':all';
    return 'account:' + (src.owner || '') + ':list:' + (src.repos || []).slice().sort().join(',');
  }

  function cell(v) {
    if (v === true) return '<span class="yes">有</span>';
    if (v === false) return '<span class="no">无</span>';
    return '<span class="muted">?</span>';
  }

  function renderProbe(p) {
    probe = p;
    var table = $('probeTable');
    var actions = $('fillActions');
    var tabCount = $('probeTabCount');
    if (!p) {
      table.hidden = true;
      actions.hidden = true;
      $('probeRows').innerHTML = '';
      $('probeNote').textContent = '还没试抓过：回到「来源」点一次「试抓」，这里会列出每个仓库有没有 docs/、README。';
      if (tabCount) tabCount.textContent = '';
      return;
    }
    if (!p.repos || !p.repos.length) {
      table.hidden = true;
      actions.hidden = true;
      $('probeRows').innerHTML = '';
      $('probeNote').textContent = '没探测到任何仓库：检查链接是否写对、仓库是否为私有，或者令牌被限流（看「运行」页日志）。';
      if (tabCount) tabCount.textContent = '';
      return;
    }
    table.hidden = false;
    actions.hidden = false;
    if (tabCount) tabCount.textContent = ' · ' + p.repos.length;
    if (actions) actions.hidden = false;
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
        A.esc(r.error ? ('探测失败：' + r.error) : (r.desc || '')) + '</td><td><button class="btn btn-mini" data-only="' +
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
    syncPick();
    renderPicked();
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
    if (scope === 'all') ensureAccount();
  });

  $('mergeSeg').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    merge = b.dataset.merge;
    paint();
  });

  $('refreshList').addEventListener('click', refreshList);
  $('repoPick').addEventListener('change', function () {
    var names = [];
    Array.prototype.forEach.call($('repoPick').querySelectorAll('input:checked'), function (cb) {
      names.push(cb.value);
    });
    // 清单里没有、但手动加过（比如还没刷新的旧项）继续保留
    var extra = lines('repos').filter(function (n) {
      return !accountRows.some(function (r) { return r.name === n; }) && names.indexOf(n) < 0;
    });
    $('repos').value = names.concat(extra).join('\n');
    syncPick();
    renderPicked();
  });
  $('pickAll').addEventListener('click', function () {
    if (!accountRows) { A.toast('先点「刷新清单」'); return; }
    $('repos').value = accountRows.map(function (r) { return r.name; }).join('\n');
    syncPick();
    renderPicked();
  });
  $('pickNone').addEventListener('click', function () {
    $('repos').value = '';
    syncPick();
    renderPicked();
  });
  $('toList').addEventListener('click', function () {
    if (!accountRows || !accountRows.length) { A.toast('先点「刷新清单」拿到账户仓库'); return; }
    $('repos').value = accountRows.map(function (r) { return r.name; }).join('\n');
    scope = 'list';
    paint();
    syncPick();
    A.toast('已把 ' + accountRows.length + ' 个仓库转成指定清单，可再逐项去掉');
  });
  $('showMeta').addEventListener('change', function () {
    $('repoPick').classList.toggle('show-meta', $('showMeta').checked);
  });
  $('pickedList').addEventListener('click', function (e) {
    var name = e.target.getAttribute && e.target.getAttribute('data-drop');
    if (!name) return;
    $('repos').value = lines('repos').filter(function (n) { return n !== name; }).join('\n');
    syncPick();
    renderPicked();
  });
  $('repos').addEventListener('input', function () {
    syncPick();
    renderPicked();
  });
  $('owner').addEventListener('change', function () {
    $('pickNote').textContent = '账户改了，点「刷新清单」重新取这个账户的仓库';
  });

  $('saveBtn').addEventListener('click', function () { save(false); });
  $('saveBtnWrite').addEventListener('click', function () { save(false); });
  function setProbeBusy(on) {
    $('probeBtn').disabled = on;
    $('probeBtn').textContent = on ? '试抓中…' : '试抓（只探测，不下载）';
    $('probeCancelBtn').hidden = !on;
    if (probeTick) { clearInterval(probeTick); probeTick = null; }
  }

  function noteElapsed(since) {
    if (probeTick) clearInterval(probeTick);
    var paint = function () {
      var sec = Math.max(1, Math.round((Date.now() - since) / 1000));
      $('srcStatus').textContent = '探测中…已跑 ' + sec + ' 秒（可点「取消试抓」停下）';
    };
    paint();
    probeTick = setInterval(paint, 1000);
  }

  $('probeBtn').addEventListener('click', function () {
    if (probeId) return;               // 已经在跑，别重复起
    renderProbe(null);                 // 旧结果先清掉，等这次跑完再显示
    probeCancelled = false;
    if (showTab) showTab('probe');
    save(true).then(function () {
      return A.api('/api/run', { action: 'probe' });
    }).then(function (d) {
      probeId = d.job.id;
      setProbeBusy(true);
      noteElapsed(Date.now());
      waitProbe(d.job.id);
    })
      .catch(function (e) { setProbeBusy(false); $('srcStatus').textContent = '启动失败：' + e.message; });
  });

  $('probeCancelBtn').addEventListener('click', function () {
    if (!probeId) return;
    probeCancelled = true;
    $('probeCancelBtn').disabled = true;
    $('srcStatus').textContent = '正在停下…';
    A.api('/api/job/cancel', {}).catch(function () {}).then(function () { waitProbe(probeId); });
  });

  function endProbe(job) {
    probeId = null;
    $('probeCancelBtn').disabled = false;
    setProbeBusy(false);
    if (job.status === 'cancelled' || probeCancelled) {
      // 取消了就当没抓过：清掉半截结果，别让人误以为这就是这个账户的全部仓库
      renderProbe(null);
      $('probeNote').textContent = '';
      $('srcStatus').textContent = '已取消试抓，结果已清空（可以再点一次「试抓」）';
      return;
    }
    $('srcStatus').textContent = job.status === 'done' ? '' : '探测' + (job.status === 'failed' ? '失败' : '结束') + '，看「运行」页日志';
    A.api('/api/probe').then(function (p) {
      if (probeCancelled) return;
      if (p && p.sig && p.sig !== sigOf(collect().source)) {
        renderProbe(null);
        $('srcStatus').textContent = '拿到了结果，但和当前配置不一致（可能刚改过），再点一次「试抓」';
        return;
      }
      renderProbe(p);
      if (showTab) showTab('probe');
    });
  }

  // 探测任务结束后再取结果，避免读到上一次的 probe.json
  function waitProbe(id) {
    if (!id) return;
    A.api('/api/job?id=' + id + '&since=0').then(function (j) {
      if (j.status === 'running') { setTimeout(function () { waitProbe(id); }, 800); return; }
      endProbe(j);
    }).catch(function (e) { setProbeBusy(false); $('srcStatus').textContent = '读取结果失败：' + e.message; });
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

  showTab = A.tabs('sourceTabs', { fallback: 'source' });

  A.loadState().then(function (s) {
    fill(s.config);
    // 配置改过（模式/账户/仓库集合变了）就不再显示上一轮的探测结果
    if (s.probe && s.probe.sig && s.probe.sig !== sigOf(s.config.source)) renderProbe(null);
    else renderProbe(s.probe);
    // 上次离开页面时试抓还在跑：接着盯它，并给出「取消试抓」
    if (s.job && s.job.name === 'probe' && s.job.status === 'running') {
      probeId = s.job.id;
      setProbeBusy(true);
      noteElapsed(Date.now() - (s.job.elapsed || 0) * 1000);
      waitProbe(probeId);
    }
    var owner = $('owner').value.trim();
    if (owner && scope === 'all' && !accountRows) ensureAccount();
    if (owner) {
      // 有缓存就直接显示，不额外消耗 API
      A.api('/api/account?owner=' + encodeURIComponent(owner))
        .then(function (d) { if (!d.error) renderPick(d); })
        .catch(function () {});
    }
  });
})();
