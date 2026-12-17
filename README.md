# larkerdev 创作志

一个只做两件事的博客：**列出 GitHub 账户 `larkerdev` 下的项目**，**记录每个项目是怎么做出来的**。

- 项目列表：由 `scripts/sync_github.py` 从 GitHub 自动同步（提交数、首末提交、文件数、docs 清单、自定义域名）。
- 创作过程：整理自各项目自己的 `docs/`，写成 `docs/projects/<id>.md`，构建时渲染成详情页。
- 资料完整度：每个项目都标了「记录完整 / 有文档 / 缺记录」，缺什么写在页面上，不替它编过程。

站点是纯静态产物：无后端、无数据库、无框架，直接托管在 GitHub Pages 或任意静态空间。

同一份数据有两种渲染方式：

| 版本 | 页面 | 数据在哪 | 适合 |
| --- | --- | --- | --- |
| 静态版本（默认） | `index.html` | 构建时写进 HTML | 双击打开、弱网、SEO |
| 运行时版本 | `index-spa.html` | 浏览器读 `data/projects.json` | 改 JSON 刷新即生效、演示数据分离 |

两个页面共用 `data/projects.json`，卡片、统计、筛选逻辑一致；详情页仍走静态的 `p/<id>.html`。

## 目录

```
.
├── index.html              首页：项目卡片、分类筛选、搜索（构建产物，静态渲染）
├── index-spa.html          首页的运行时版本：只含骨架，由浏览器读 JSON 渲染
├── about.html              关于：数据来源、完整度口径、更新方式（构建产物）
├── p/<id>.html             项目详情：创作过程、项目档案、资料清单、提交轨迹（构建产物）
├── assets/
│   ├── css/style.css       全站样式（暖纸编辑风，含深色模式与移动端适配）
│   ├── js/site.js          静态首页的筛选与搜索（原生 JS）
│   ├── js/spa.js           运行时版本的渲染脚本（读取 data/projects.json）
│   └── img/favicon.svg
├── data/
│   ├── github.json         各仓库事实数据（同步脚本产出）
│   └── projects.json       合并后的项目数据，可供外部复用（构建脚本产出）
├── docs/
│   ├── 设计说明.md          这套博客怎么设计的、为什么这么选
│   ├── 数据规范.md          front matter 字段、资料状态口径
│   ├── 更新维护.md          同步、构建、发布的完整流程
│   ├── 资料完整度清单.md     缺文档 / 缺创作记录的项目清单（自动生成）
│   ├── projects/<id>.md    每个项目的创作记录整理稿（人工维护，站点内容源）
│   └── raw/<id>/*.txt      从各仓库 docs 抽取的原文归档（便于检索与离线查阅）
└── scripts/
    ├── sync_github.py      同步 GitHub：仓库事实 + docs 原文归档
    └── build_site.py       渲染站点 + 生成资料完整度清单
```

## 本地使用

```bash
# 1. 同步项目事实与 docs（首次会克隆 17 个仓库到 .cache/repos）
python3 scripts/sync_github.py --archive

# 2. 生成站点
python3 scripts/build_site.py

# 3. 预览
python3 -m http.server 8899
# 打开 http://127.0.0.1:8899/           静态版本
# 打开 http://127.0.0.1:8899/index-spa.html  运行时版本
```

依赖：Python 3.9+、git。无第三方包（docx 解析用标准库 zipfile）。

## 增删项目

1. 在 `docs/projects/` 新建 `<repo 名>.md`，填 front matter（见 `docs/数据规范.md`）；
2. 把仓库名加进 `scripts/sync_github.py` 的 `PROJECTS` 列表；
3. 跑一遍同步与构建。

fork 的仓库（`chinese-poetry`、`cn-math-taxonomy`）与空仓库（`tools-team-assignment`）不收录，原因写在 `docs/资料完整度清单.md`。

## 部署

推到 GitHub 后在仓库 Settings → Pages 选择 `main` 分支根目录即可。站点没有任何服务端依赖，`file://` 直接打开也能看（首页与详情页都是静态 HTML）。

## 更新节奏

`sync_github.py` 只做只读操作（clone / fetch / ls-tree / log），可以放进 GitHub Actions 定时跑；数据有变化再提交，站点跟着重建。
