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
    pickTheme(s.theme || 'paper');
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
        heroLead: $('heroLead').value.trim(),
        theme: pickedTheme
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
      $('themeNote').textContent = '已保存 ' + new Date().toLocaleTimeString() + '，重建静态页后默认风格生效';
      setTimeout(function () {
        $('cfgNote').textContent = '';
        $('heroNote').textContent = '这三段写进 site.config，重建一次首页就变；改过任意一项时 live/ 首页也一起同步';
        $('themeNote').textContent = '保存后重建一次静态页，线上默认就是这套；访客的选择记在自己浏览器里';
      }, 4000);
    }).catch(function (e) { A.toast('保存失败：' + e.message); });
  }

  function dirty(on) {
    var tag = $('dirtyTag');
    if (tag) tag.hidden = !on;
  }

  ['saveBtn', 'saveBtnHero', 'saveBtnTheme'].forEach(function (id) {
    var b = $(id);
    if (b) b.addEventListener('click', save);
  });

  Array.prototype.forEach.call(document.querySelectorAll('input, textarea'), function (el) {
    el.addEventListener('input', function () { dirty(true); });
  });

  $('previewBtn').addEventListener('click', function () {
    window.open('/index.html', '_blank');
  });

  $('copyCfg').addEventListener('click', function () {
    var text = $('cfgJson').textContent || '';
    var done = function () {
      $('copyNote').textContent = '已复制';
      setTimeout(function () { $('copyNote').textContent = ''; }, 2000);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { $('copyNote').textContent = '复制失败，手动选中吧'; });
    } else {
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); done(); } catch (e) { $('copyNote').textContent = '复制失败，手动选中吧'; }
      document.body.removeChild(ta);
    }
  });


  // 主题：四张卡选一张，选中即高亮；预览会带上 ?theme= 打开静态首页
  var pickedTheme = 'paper';
  var THEME_KEYS = ['paper', 'minimal', 'magazine', 'night'];

  function pickTheme(k) {
    pickedTheme = THEME_KEYS.indexOf(k) >= 0 ? k : 'paper';
    Array.prototype.forEach.call(document.querySelectorAll('#themePicks .theme-pick'), function (b) {
      var on = b.getAttribute('data-theme-k') === pickedTheme;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  document.getElementById('themePicks').addEventListener('click', function (e) {
    var b = e.target.closest('[data-theme-k]');
    if (!b) return;
    pickTheme(b.getAttribute('data-theme-k'));
    dirty(true);
  });

  document.getElementById('themePreview').addEventListener('click', function () {
    window.open('/index.html?theme=' + encodeURIComponent(pickedTheme), '_blank');
  });

  // Tab：站点信息 / 首页首屏 / 主题风格 / 当前配置。地址栏带 #hero 这类锚点，刷新不会跳回第一页
  var TAB_KEY = 'site.tab';
  function showTab(name) {
    if (!document.querySelector('.tab-pane[data-pane="' + name + '"]')) name = 'brand';
    Array.prototype.forEach.call(document.querySelectorAll('#siteTabs button'), function (b) {
      b.classList.toggle('is-on', b.getAttribute('data-tab') === name);
    });
    Array.prototype.forEach.call(document.querySelectorAll('.tab-pane'), function (p) {
      p.hidden = p.getAttribute('data-pane') !== name;
    });
    try { localStorage.setItem(TAB_KEY, name); } catch (e) {}
    if (location.hash !== '#' + name) history.replaceState(null, '', '#' + name);
  }

  document.getElementById('siteTabs').addEventListener('click', function (e) {
    var b = e.target.closest('button[data-tab]');
    if (b) showTab(b.getAttribute('data-tab'));
  });

  var startTab = (location.hash || '').slice(1);
  if (!startTab) { try { startTab = localStorage.getItem(TAB_KEY) || ''; } catch (e) {} }
  showTab(startTab || 'brand');

  A.loadState().then(function (s) { fill(s.config); });
})();
