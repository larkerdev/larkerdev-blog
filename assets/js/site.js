// 首页筛选与搜索：纯原生，无依赖。
(function () {
  var grid = document.getElementById('grid');
  if (!grid) return;
  var cards = Array.prototype.slice.call(grid.querySelectorAll('.card'));
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip'));
  var input = document.getElementById('q');
  var empty = document.getElementById('empty');
  var cat = '全部';
  var status = '';
  var STATUS_NAME = { full: '记录完整', partial: '仅有文档', missing: '缺记录' };

  // 状态筛选提示条（静态页面里已内置 #filterNote，没有就新建一个）
  var note = document.getElementById('filterNote');
  if (!note) {
    note = document.createElement('p');
    note.className = 'filter-note';
    note.hidden = true;
    grid.parentNode.insertBefore(note, grid);
  }

  function apply() {
    var kw = (input && input.value || '').trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (el) {
      var okCat = cat === '全部' || el.dataset.cat === cat;
      var okStatus = !status || el.dataset.status === status;
      var okKw = !kw || (el.dataset.key || '').indexOf(kw) > -1;
      var ok = okCat && okStatus && okKw;
      el.hidden = !ok;
      if (ok) shown++;
    });
    if (empty) empty.hidden = shown > 0;
    if (status) {
      note.hidden = false;
      note.innerHTML = '只看「' + STATUS_NAME[status] + '」的项目 · <a href="#" id="clearFilter">显示全部</a>';
      var link = document.getElementById('clearFilter');
      if (link) link.onclick = function (e) {
        e.preventDefault();
        status = '';
        history.replaceState(null, '', location.pathname);
        apply();
      };
    } else {
      note.hidden = true;
    }
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      chips.forEach(function (x) { x.classList.remove('is-on'); });
      c.classList.add('is-on');
      cat = c.dataset.cat;
      apply();
    });
  });

  if (input) {
    input.addEventListener('input', apply);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { input.value = ''; apply(); }
    });
  }

  // 支持 index.html#missing / #partial / #full 直达筛选
  var hash = (location.hash || '').replace('#', '');
  if (STATUS_NAME[hash]) status = hash;
  apply();
})();
