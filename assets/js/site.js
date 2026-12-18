// 首页：读构建时嵌入的项目数据，交给 BlogViews 渲染三种展示方式。
// 没开 JS 时页面里仍有构建期写好的卡片，只是不能切换视图与筛选。
(function () {
  var box = document.getElementById('siteData');
  var grid = document.getElementById('grid');
  if (!box || !grid || !window.BlogViews) return;
  var data;
  try { data = JSON.parse(box.textContent); } catch (e) { return; }
  window.BlogViews.init({
    projects: data.projects || [],
    grid: grid,
    switchBox: document.getElementById('viewSwitch'),
    input: document.getElementById('q'),
    empty: document.getElementById('empty'),
    note: document.getElementById('filterNote'),
    hrefFor: function (p) { return 'p/' + p.id + '.html'; }
  });
})();
