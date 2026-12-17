---
id: demo_sjz2025
name: 干细胞学院网站 Demo
tagline: 一个科普机构的整站 Demo，含三套风格试验
category: 设计与实验
stack: HTML / CSS / 原生 JS
docStatus: partial
docNote: 有 README（站点结构与页面清单），无创作过程记录
---

## 这是什么

「人民干细胞学院」网站的静态 Demo：首页、发起人介绍、学术委员会、干细胞应用、科普内容等页面，配 header/footer 组件复用。除主站外还有 `demo/`、`demo2/`、`demo3/` 三套风格试验，是同一份内容的不同视觉方案。

## 能确认的过程

**2026-11-19 一天完成三套方案并上线**（`sjz2025.demo.ximyan.com`）。3 次提交：`first commit`、Create CNAME、Update CNAME。三套 demo 并存说明当时是在做视觉方向对比，而不是逐版迭代。

## 结构上的决定

- **组件复用**：`components/header.html`、`components/footer.html` 单独抽出来，页面用 JS 注入，改导航只改一处。
- **素材集中**：`assets/` 下按用途命名（轮播、Logo、发起人、学术委员会、应用示意图），换图不用翻页面。
- **多方案并行**：`demo/`、`demo2/`、`demo3/` 各自独立，互不引用，方便整体对比后二选一。

## 资料现状

**只有 README，缺创作记录。** 三套 demo 为什么这么设计、客户（或需求方）反馈了什么、最后选了哪套，都没有写下来——这类「方案对比」恰恰是最值得留档的过程。
