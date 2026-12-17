# K12Ace 小程序风格网站模块

中小学竞赛信息展示网站（小程序风格），品牌名 **K12Ace**。与「信息采集」模块完全独立，数据通过发布脚本单向同步。

品牌相关位置：`index.html` 的 `<title>` / `navTitle`、`js/app.js` 的首页品牌条与导航标题映射、`assets/logo.svg`（站内图标与 favicon）、`assets/logo.png`（1024×1024 圆角图标，iOS 桌面图标与外部投放用）。

## 目录结构（数据与页面样式分离）

```
小程序网站/
├── index.html            # 页面结构（单页应用，hash 路由）
├── css/
│   └── app.css           # 样式层：改版只动这里，不碰数据
├── js/
│   ├── data-loader.js    # 数据读取（fetch 优先，file:// 回退 inline）
│   └── app.js            # 逻辑层：渲染 / 筛选 / 收藏
├── data/
│   ├── contests.json     # 竞赛数据（唯一数据源，由采集模块发布生成）
│   ├── contests.inline.js # file:// 直接打开时的兜底数据（内容与 contests.json 一致）
│   └── schema.json       # 数据结构定义
└── assets/               # 静态资源
```

## 运行方式

**方式一（推荐，本地服务器）**：在项目根目录执行

```bash
cd 小程序网站 && python3 -m http.server 8000
# 浏览器打开 http://localhost:8000
```

**方式二（直接双击）**：双击 `index.html` 也可打开。此时浏览器禁止 fetch，页面自动读取
`data/contests.inline.js` 中的兜底数据（由发布脚本同步生成，内容与 `contests.json` 一致）。

## 更新规则（核心约束）

1. **更新页面样式 / 布局 / 换主题** → 只修改 `css/app.css`（必要时 `index.html` 结构），
   **不更新 `data/` 下任何数据文件**。
2. **数据结构变化（增删字段、层级调整）** → 唯一需要"数据与页面同步更新"的场景：
   - 采集模块按新结构重新生成月度 JSON；
   - 发布脚本同步到 `data/contests.json` 与 `data/contests.inline.js`；
   - `js/data-loader.js` 与 `js/app.js` 渲染逻辑同步适配；
   - `data/schema.json` 更新版本号。
3. 数据内容只由采集模块决定，展示层不得反向修改数据。

## 数据更新（来自采集模块）

```bash
# 在 信息采集/ 目录执行（见该模块 README）
python3 src/main.py --mode demo --publish   # 演示数据跑通并发布
bash scripts/publish.sh [YYYY-MM]           # 发布指定月份（默认最新）
```

## 页面功能

- **首页**：本月竞赛统计、学科分类入口、最新发布列表
- **分类页**：省份筛选、学科筛选、关键词搜索、排序（报名截止 / 发布时间 / 名称）
- **详情页**：竞赛全字段 + 专业分析板块（标注"AI 专家分析"徽标）+ 收藏
- **收藏页**：本地收藏（localStorage，无需账号）
- **设置页**：数据版本 / 更新时间 / 来源说明

## 说明

- 当前 `data/contests.json` 为**示例数据（非真实采集结果）**，用于演示完整数据流；接入真实采集源后由发布脚本自动替换。
- 不提供跨月/跨年合并浏览，仅展示发布脚本推送的当前单月数据。