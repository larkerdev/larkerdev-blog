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

  $('saveBtn').addEventListener('click', function () {
    A.saveConfig(collect()).then(function (cfg) {
      fill(cfg);
      A.toast('已保存，构建后生效');
      $('cfgNote').textContent = '已保存 ' + new Date().toLocaleTimeString();
      setTimeout(function () { $('cfgNote').textContent = ''; }, 3000);
    }).catch(function (e) { A.toast('保存失败：' + e.message); });
  });

  $('previewBtn').addEventListener('click', function () {
    window.open('/', '_blank');
  });

  A.loadState().then(function (s) { fill(s.config); });
})();
