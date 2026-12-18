// 站点设置：标题、品牌、简介、链接
(function () {
  var A = window.Admin;
  var $ = function (id) { return document.getElementById(id); };

  function fill(cfg) {
    var s = cfg.site || {};
    $('title').value = s.title || '';
    $('brand').value = s.brand || '';
    $('suffix').value = s.suffix || '';
    $('mark').value = s.mark || '';
    $('description').value = s.description || '';
    $('repoUrl').value = s.repo || '';
    $('eyebrow').value = s.eyebrow || '';
    $('heroTitle').value = s.heroTitle || '';
    $('heroLead').value = s.heroLead || '';
    $('cfgJson').textContent = JSON.stringify(cfg, null, 2);
  }

  function collect() {
    return {
      site: {
        title: $('title').value.trim(),
        brand: $('brand').value.trim(),
        suffix: $('suffix').value.trim(),
        mark: $('mark').value.trim(),
        description: $('description').value.trim(),
        repo: $('repoUrl').value.trim(),
        eyebrow: $('eyebrow').value.trim(),
        heroTitle: $('heroTitle').value.replace(/\s+$/, ''),
        heroLead: $('heroLead').value.trim()
      }
    };
  }

  // 两块面板各有一个保存按钮，改哪块都能就地保存，不用滚回顶部
  function save() {
    A.saveConfig(collect()).then(function (cfg) {
      fill(cfg);
      dirty(false);
      A.toast('已保存，构建后生效');
      $('cfgNote').textContent = '已保存 ' + new Date().toLocaleTimeString();
      $('heroNote').textContent = '已保存 ' + new Date().toLocaleTimeString() + '，三块首屏文案已写进 site.config';
      setTimeout(function () {
        $('cfgNote').textContent = '';
        $('heroNote').textContent = '这三段写进 site.config，重建一次首页就变；改过任意一项时 live/ 首页也一起同步';
      }, 4000);
    }).catch(function (e) { A.toast('保存失败：' + e.message); });
  }

  function dirty(on) {
    var tag = $('dirtyTag');
    if (tag) tag.hidden = !on;
  }

  ['saveBtn', 'saveBtnHero'].forEach(function (id) {
    var b = $(id);
    if (b) b.addEventListener('click', save);
  });

  Array.prototype.forEach.call(document.querySelectorAll('input, textarea'), function (el) {
    el.addEventListener('input', function () { dirty(true); });
  });

  $('previewBtn').addEventListener('click', function () {
    window.open('/', '_blank');
  });

  A.loadState().then(function (s) { fill(s.config); });
})();
