# larkerdev 创作志

一个只做两件事的博客：**列出 GitHub 账户 `larkerdev` 下的项目**，**记录每个项目是怎么做出来的**。

- 项目列表：由 `scripts/sync_github.py` 从 GitHub 自动同步（提交数、首末提交、文件数、docs 清单、自定义域名）。
- 创作过程：整理自各项目自己的 `docs/`，写成 `docs/projects/<id>.md`。
- 资料完整度：每个项目都标了「记录完整 / 有文档 / 缺记录」，缺什么写在页面上，不替它编过程。
- 没有整理稿的仓库自动降级：有 `README` 就按「项目介绍」展示（明确声明不含创作过程），连 `README` 都没有就只列 git 事实，并用 `contentKind` 标出正文来源。

站点是纯静态产物：无后端、无数据库、无框架，直接托管在 GitHub Pages 或任意静态空间。

## 数据与页面是分开的

生成过程拆成两步，页面怎么渲染是第二步的事：

```
GitHub 仓库 ──sync_github.py──▶ data/github.json（事实 + docs 原文归档）
docs/projects/*.md（人工叙事）──┐
                                ├─build_data.py──▶ data/meta.json
                                │                  data/projects.json        列表用（轻）
                                │                  data/projects/<id>.json   详情用（每个项目一份）
                                │
                                ├─build_static.py─▶ index.html / about.html / p/<id>.html（构建时渲染）
                                └─（无）──────────▶ live/*.html（浏览器运行时读 JSON 渲染）
```

`build_data.py` 只产出 JSON，不碰 HTML；`build_static.py` 只读 JSON 写 HTML。所以「只更新数据」时不必重建静态页（实时版刷新即生效），而静态版本多一步构建。

## 两个版本（同时存在）

| 版本 | 入口 | 页面怎么来 | 数据怎么来 | 适合 |
| --- | --- | --- | --- | --- |
| 静态版本 | `/`（`index.html`） | 构建时把数据写进 HTML | `build_static.py` 读 JSON 渲染 | `file://` 双击可看、无请求、SEO 友好、弱网不白屏 |
| 实时版 | `/live/`（`live/index.html`） | 只有骨架，浏览器现场渲染 | 浏览器 `fetch` 读 `data/projects.json` 与 `data/projects/<id>.json` | 改 JSON 刷新即生效、页面与数据彻底分离 |

两版是「同一套页面、同一个文件名，只差一层路径」：

| 页面 | 静态版 | 实时版 |
| --- | --- | --- |
| 列表 | `/index.html` | `/live/index.html` |
| 关于 | `/about.html` | `/live/about.html` |
| 详情 | `/p/<id>.html` | `/live/project.html?id=<id>` |

三行里只有详情不一样：实时版只有一个模板文件，靠 `?id=` 区分项目（这正是它不必为每个项目生成文件的原因）；静态版则是一个项目一个 HTML。列表与关于连文件名都一样，只差 `/live/` 这层路径。

两边共用同一份 JSON、同一套 CSS、同样的类名与筛选逻辑；互有「静态版 / 实时版」互链，方便对照。

实时版需要 HTTP 环境（`file://` 下浏览器禁止读本地 JSON），页面对此有兜底提示；静态版本没有这个限制。

## 分支模型：源码与产物分开

| 分支 | 内容 | 谁在用 |
| --- | --- | --- |
| `main` | 只有发布产物：`index.html`、`about.html`、`p/`、`live/`、`spa/`、`data/`、`assets/`、`.nojekyll` | GitHub Pages 直接从这里发布 |
| `admin` | 源码与内容：`scripts/`、`docs/`、`assets/` 源文件、`live/` 页面源、`data/github.json` | 日常开发都在这里 |

两条分支**不做 merge**，发布是单向覆盖：

```bash
python3 scripts/build_data.py
python3 scripts/build_static.py
python3 scripts/mirror_live.py
python3 scripts/publish.py --dry-run   # 先看会新增/修改/删除什么
python3 scripts/publish.py             # 提交并推送 main
```

`publish.py` 用一个临时 worktree 检出 `main`，清空后按白名单拷入产物，再提交推送——所以 `p/` 里已删除的项目页会同步消失，`docs/`、`scripts/` 永远不会被带上。`main` 上不要手改任何文件，下次发布会覆盖掉。

## 目录

```
.
├── index.html              静态首页：卡片 / 列表 / 时间轴三视图、分类筛选、搜索（构建产物，不进 admin 分支）
├── about.html              静态关于页：数据来源、完整度口径、状态表（构建产物）
├── p/<id>.html             静态详情页：创作过程、项目档案、资料清单、提交轨迹（构建产物）
├── live/
│   ├── index.html          运行时首页：骨架 + 读列表 JSON 渲染
│   ├── project.html        运行时详情页：?id=<id>，按需读单项目 JSON
│   └── about.html          运行时关于页：统计与状态表由 JSON 填
├── assets/
│   ├── css/style.css       全站样式（暖纸编辑风，含深色模式与移动端适配）
│   ├── js/site.js          静态首页的筛选与搜索
│   ├── js/live-core.js      运行时共用：取数、转义、状态徽章、错误兜底
│   ├── js/live-list.js      运行时列表页
│   ├── js/live-detail.js    运行时详情页
│   ├── js/live-about.js     运行时关于页
│   └── img/favicon.svg
├── data/
│   ├── github.json         各仓库事实数据（同步脚本产出）
│   ├── meta.json           站点级元数据：项目数、状态统计、生成时间
│   ├── projects.json       列表数据：每项目一条轻量记录（含 href）
│   └── projects/<id>.json  单项目详情：档案、正文 HTML、目录、docs 清单、提交轨迹
├── docs/
│   ├── 设计说明.md          这套博客怎么设计的、为什么这么选
│   ├── 数据规范.md          数据字段、front matter、资料状态口径
│   ├── 更新维护.md          同步、生成数据、构建、发布的完整流程
│   ├── 资料完整度清单.md     缺文档 / 缺创作记录的项目清单（自动生成）
│   ├── projects/<id>.md    每个项目的创作记录整理稿（人工维护，站点内容源）
│   └── raw/<id>/*.txt      从各仓库 docs 抽取的原文归档（便于检索与离线查阅）
└── scripts/
    ├── sync_github.py      同步 GitHub：仓库事实 + docs 原文归档
    ├── markdown_lite.py    极简 Markdown 渲染（标题锚点 + 目录），零依赖
    ├── scaffold.py         给缺整理稿的仓库生成骨架草稿
    ├── build_data.py       合成 meta / 列表 / 每项目详情 JSON + 完整度清单
    └── build_static.py     读 JSON 渲染静态版三件套（首页、关于、详情）
```

## 管理端（本地工具）

不想记命令就用它，只在本机跑，不上线：

```bash
python3 admin/server.py            # http://127.0.0.1:8800/admin/
```

管理端可以安装成独立窗口的网页应用：双击 `admin/管理端.command` 起服务，浏览器打开 `http://127.0.0.1:8800/admin/` 后点安装；生命周期用 `python3 scripts/appctl.py start|stop|status|open` 管；`bash scripts/make_app.sh` 可再包成双击即用的 macOS 应用。

界面分五个页面：概览 `/admin/`（汇总与入口）、数据源 `/admin/source`（填 owner、选全部/清单/单个、试抓后一键填入）、站点设置 `/admin/site`、整理稿 `/admin/stories`（缺的项目一键起骨架）、运行 `/admin/run`（同步 → 生成数据 → 构建 → 镜像 → 发布，日志实时回显）。详见 `docs/管理端.md`。

按钮背后就是 `scripts/` 里的命令，所以关掉界面直接敲命令，结果一致。配置只有一份：`site.config.json`。

## 本地使用

```bash
# 1. 同步项目事实与 docs（首次会克隆 17 个仓库到 .cache/repos）
python3 scripts/sync_github.py --archive

# 2. 生成数据（只出 JSON，不碰页面）
python3 scripts/build_data.py

# 3. 生成静态版页面（实时版不需要这一步；默认增量，只重建变了的页）
python3 scripts/build_static.py            # 加 --force 强制全量

# 4. 预览
python3 -m http.server 8899
# 静态版：   http://127.0.0.1:8899/index.html
# 实时版： http://127.0.0.1:8899/live/index.html
```

依赖：Python 3.9+、git。无第三方包（docx 解析用标准库 zipfile）。

## 只更新内容时

| 改了什么 | 要跑的命令 |
| --- | --- |
| 某个项目的创作记录 `docs/projects/<id>.md` | `build_data.py`（实时版刷新即生效）；需要静态版同步再跑 `build_static.py` |
| 仓库有提交、想更新提交数与轨迹 | `sync_github.py` → `build_data.py` → [`build_static.py`] |
| 只改样式 `assets/css/style.css` | 什么都不用跑，两版都直接生效 |

静态版是增量的：每页指纹 = 脚本内容 + 该页数据，存在 `.cache/static-manifest.json`。改一个项目只重建它自己那一页；新增项目只建新页（首页/关于因统计变化跟着重写）；模板改了才全量。`--force` 可强制全量。

## 增删项目

1. 在 `docs/projects/` 新建 `<repo 名>.md`，填 front matter（见 `docs/数据规范.md`）；
2. 把仓库名加进 `scripts/sync_github.py` 的 `PROJECTS` 列表；
3. 跑一遍 `sync_github.py --archive` → `build_data.py` → `build_static.py`。

fork 的仓库（`chinese-poetry`、`cn-math-taxonomy`）与空仓库（`tools-team-assignment`）不收录，原因写在 `docs/资料完整度清单.md`。

## 部署

推到 GitHub 后在仓库 Settings → Pages 选择 `main` 分支根目录即可。静态版无需任何服务端依赖；实时版在 Pages 上正常读取 `data/*.json`（同源、路径为 `../data/`）。

## 更新节奏

`sync_github.py` 只做只读操作（clone / fetch / ls-tree / log），可以放进 GitHub Actions 定时跑；`build_data.py` 有 `--check` 模式（只校验不写盘），适合放在提交前当门禁。数据有变化再提交，静态版跟着重建。
