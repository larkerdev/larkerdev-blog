#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""静态版本：把 data/*.json 渲染成静态 HTML（构建时渲染，双击可看）。

用法：
    python3 scripts/build_static.py

产出：
    index.html            项目列表
    p/<id>.html           项目详情
    about.html            关于页

实时版在 live/ 目录，读同一份 data/*.json；两者用页脚互相链接。
"""
import hashlib
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siteconfig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = siteconfig.load()["site"]

MANIFEST = os.path.join(ROOT, ".cache", "static-manifest.json")

STATUS_LABEL = {
    "full": ("记录完整", "有创作过程记录"),
    "partial": ("有文档", "有 README 或设计文档，缺创作过程"),
    "missing": ("缺记录", "没有 docs，也没有创作过程留下"),
}


def jload(name):
    return json.load(open(os.path.join(DATA, name), encoding="utf-8"))


def head(title, desc, prefix=""):
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="theme-color" content="#f6f2ea">
<link rel="icon" href="{prefix}assets/img/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{prefix}assets/css/style.css">
</head>
<body>"""


def header(prefix="", home="index.html", about="about.html"):
    return f"""<header class="site-head">
  <a class="brand" href="{prefix}{home}">
    <span class="brand-mark">记</span>
    <span class="brand-text"><strong>{SITE['brand']}</strong><em>创作志</em></span>
  </a>
  <nav class="site-nav">
    <a href="{prefix}{home}">项目</a>
    <a href="{prefix}{about}">关于</a>
    <a href="https://github.com/larkerdev" target="_blank" rel="noopener">GitHub</a>
  </nav>
</header>"""


def footer(count, generated, switch):
    lead = (f"收录 {count} 个项目 · 资料与原文归档在仓库 <code>docs/</code> 目录"
            if count else "项目索引 · 资料与原文归档在仓库 <code>docs/</code> 目录")
    dated = (f'  <p class="muted">数据来自 GitHub {generated} 自动同步，创作过程整理自各项目 docs。</p>\n'
             if generated else '')
    return f"""<footer class="site-foot">
  <p>{lead}</p>
{dated}  <p class="muted">{switch}</p>
</footer>
</body>
</html>"""


def badge(status):
    label, tip = STATUS_LABEL.get(status, STATUS_LABEL["missing"])
    return f'<span class="badge badge-{status}" title="{html.escape(tip)}">{label}</span>'


LISTING_KEYS = ("id", "name", "tagline", "category", "stack", "commits",
                "first", "last", "docStatus", "contentKind")


def listing_json(listing):
    """给前端三种视图用的最小数据集：嵌在页面里，避免运行时多一次请求。"""
    slim = [{k: p.get(k) for k in LISTING_KEYS} for p in listing["projects"]]
    body = json.dumps({"projects": slim}, ensure_ascii=False, separators=(",", ":"))
    # 防止数据里出现 </script> 提前闭合脚本块
    return body.replace("<", "\\u003c")


def card(p, idx):
    tags = "".join(f"<span>{html.escape(t)}</span>" for t in p.get("stack", []))
    key = (p["name"] + p["tagline"] + p["id"] + " ".join(p.get("stack", []))).lower()
    return f"""<a class="card" href="p/{p['id']}.html" data-cat="{html.escape(p['category'])}" data-status="{p['docStatus']}" data-key="{html.escape(key)}">
  <div class="card-top">
    <span class="card-no">{idx:02d}</span>
    {badge(p['docStatus'])}
  </div>
  <h3>{html.escape(p['name'])}</h3>
  <p class="card-tag">{html.escape(p['tagline'])}</p>
  <div class="card-tags">{tags}</div>
  <div class="card-meta">
    <span>{html.escape(p['category'])}</span>
    <span>{p['commits']} 次提交</span>
    <span>更新 {p['last'] or '—'}</span>
  </div>
</a>"""


def build_index(meta, listing):
    s = meta["stats"]
    chips = "".join(
        f'<button class="chip{" is-on" if i == 0 else ""}" data-cat="{html.escape(c)}">{html.escape(c)}</button>'
        for i, c in enumerate(meta["categories"])
    )
    cards = "\n".join(card(p, i + 1) for i, p in enumerate(listing["projects"]))
    return head(f"{SITE['title']} · 项目与创作过程", SITE["description"]) + header() + f"""
<main class="wrap">
  <section class="hero">
    <p class="eyebrow">2024 — 2026 · 项目手记</p>
    <h1>把做过的东西，<br>连同怎么做的，一起留下来。</h1>
    <p class="lead">这里收录 GitHub 账户 <a href="{SITE['repo']}" target="_blank" rel="noopener">{SITE['brand']}</a> 下的项目。
      每个项目除了「是什么」，还整理了一份「怎么做」——来自项目自己的 <code>docs/</code>，没有文档的也如实标注。</p>
    <div class="stats">
      <div><strong>{s['projects']}</strong><span>个项目</span></div>
      <a href="#full"><strong>{s['full']}</strong><span>记录完整</span></a>
      <a href="#partial"><strong>{s['partial']}</strong><span>仅有文档</span></a>
      <a href="#missing"><strong>{s['missing']}</strong><span>待补记录</span></a>
      <div><strong>{s['commits']}</strong><span>次提交</span></div>
    </div>
  </section>

  <section class="toolbar">
    <div class="chips">{chips}</div>
    <div class="toolbar-end">
      <div class="view-switch" id="viewSwitch" role="tablist" aria-label="展示方式"></div>
      <label class="search">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="9" cy="9" r="6"></circle><path d="M13.5 13.5 18 18"></path></svg>
        <input id="q" type="search" placeholder="搜索项目、技术栈" autocomplete="off">
      </label>
    </div>
  </section>

  <p class="filter-note" id="filterNote" hidden></p>
  <section class="grid" id="grid">
{cards}
  </section>
  <p class="empty" id="empty" hidden>没有匹配的项目，换个关键词试试。</p>
</main>
<script type="application/json" id="siteData">{listing_json(listing)}</script>
<script src="assets/js/views.js"></script>
<script src="assets/js/site.js"></script>
""" + footer(listing["count"], listing["generatedAt"],
             '这是构建时渲染的静态版本，卡片已经写进 HTML；开 JS 可切换卡片 / 列表 / 时间轴 · <a href="live/index.html">看实时版</a>')


def build_detail(d):
    # 上下篇用 build_data.py 预计算的 neighbors，详情页因此与项目列表完全解耦：
    # 新增一个项目只影响它自己那一页（以及首页/关于的统计）
    nb = d.get("neighbors") or {}
    prevp, nextp = nb.get("prev"), nb.get("next")
    label, tip = STATUS_LABEL.get(d["docStatus"], STATUS_LABEL["missing"])
    kind = d.get("contentKind", "story")
    kind_tag = {"story": "", "readme": "项目介绍 · 来自 README",
                "facts": "仅事实 · 无介绍"}.get(kind, "")
    kind_html = f'<span class="kind">{kind_tag}</span>' if kind_tag else ""
    rows = [
        ("分类", d["category"]),
        ("首次提交", d["first"] or "—"),
        ("最近更新", d["last"] or "—"),
        ("提交次数", f"{d['commits']} 次"),
        ("文件数", f"{d['files']} 个"),
        ("docs 文档", f"{d['docCount']} 份" if d["docCount"] else "无"),
    ]
    facts = "".join(f"<div><dt>{k}</dt><dd>{html.escape(str(v))}</dd></div>" for k, v in rows)
    links = f'<a class="btn" href="{d["repo"]}" target="_blank" rel="noopener">仓库</a>'
    if d.get("site"):
        links += f'<a class="btn btn-ghost" href="{d["site"]}" target="_blank" rel="noopener">访问站点</a>'

    if d["docs"]:
        docs_html = ('<ul class="doclist">' + "".join(
            f'<li><code>{html.escape(x["path"])}</code><span>{x["sizeText"]}</span></li>' for x in d["docs"][:14]
        ) + "</ul>")
        if len(d["docs"]) > 14:
            docs_html += f'<p class="muted">另有 {len(d["docs"]) - 14} 份文档，见仓库 docs/ 目录。</p>'
    else:
        docs_html = '<p class="muted">该仓库没有 <code>docs/</code> 目录，也没有可引用的说明文档。</p>'

    commits = "".join(
        f'<li><time>{c["date"]}</time><span>{html.escape(c["subject"])}</span></li>' for c in d["commitsList"]
    ) or '<li class="muted">暂无提交记录。</li>'

    pager = ""
    if prevp or nextp:
        pager = '<nav class="pager">'
        if prevp:
            pager += f'<a href="{prevp["id"]}.html"><small>上一个</small><strong>{html.escape(prevp["name"])}</strong></a>'
        if nextp:
            pager += f'<a class="next" href="{nextp["id"]}.html"><small>下一个</small><strong>{html.escape(nextp["name"])}</strong></a>'
        pager += "</nav>"

    return head(f'{d["name"]} · {SITE["title"]}', d["tagline"], "../") + header("../", "../index.html", "../about.html") + f"""
<main class="wrap article">
  <p class="crumb"><a href="../index.html">项目</a> / {html.escape(d['category'])}</p>
  <header class="article-head">
    <h1>{html.escape(d['name'])}</h1>
    <p class="lead">{html.escape(d['tagline'])}</p>
    <div class="head-row">
      {badge(d['docStatus'])}
      {kind_html}
      <span class="repo">{d['repo'].replace('https://github.com/', '')}</span>
    </div>
  </header>

  <div class="article-body">
    <div class="prose">
      {d['story']['html']}
    </div>
    <aside class="side">
      <div class="side-box">
        <h4>项目档案</h4>
        <dl class="facts">{facts}</dl>
        <div class="fact-links">{links}</div>
      </div>
      <div class="side-box">
        <h4>资料状态 · {label}</h4>
        <p class="muted">{html.escape(d['docNote'] or tip)}</p>
        {docs_html}
      </div>
    </aside>
  </div>

  <section class="sect">
    <h2>提交轨迹</h2>
    <p class="muted">最近 {len(d['commitsList'])} 次提交，来自 <code>git log</code>。</p>
    <ol class="commits">{commits}</ol>
  </section>
  {pager}
</main>
""" + footer(None, None,
             '返回 <a href="../index.html">静态列表</a> 或 <a href="../live/index.html">运行时列表</a>')


def build_about(meta, listing):
    order = {"full": 0, "partial": 1, "missing": 2}
    rows = "".join(
        f'<tr><td><a href="p/{p["id"]}.html">{html.escape(p["name"])}</a></td>'
        f'<td>{p["docCount"] or "—"}</td><td>{STATUS_LABEL[p["docStatus"]][0]}</td>'
        f'<td class="muted">{html.escape(p["docNote"])}</td></tr>'
        for p in sorted(listing["projects"], key=lambda x: (order[x["docStatus"]], x["id"]))
    )
    s = meta["stats"]
    return head(f"关于 · {SITE['title']}", "这个博客怎么来的、数据从哪儿取、怎么更新。") + header() + f"""
<main class="wrap article">
  <p class="crumb"><a href="index.html">项目</a> / 关于</p>
  <header class="article-head">
    <h1>关于这本创作志</h1>
    <p class="lead">一个只做两件事的博客：列出项目，记录做法。</p>
  </header>

  <div class="prose">
    <h2>为什么做</h2>
    <p>项目多了以后，仓库列表只能回答「有哪些」，回答不了「当时为什么这么设计」。而恰恰是后一件事，在半年后重看时最有用——踩过的坑、否掉的方案、临时妥协的地方，都藏在提交记录和零散文档里，翻一次要半小时。</p>
    <p>所以把两件事合到一个站点：<strong>项目列表从 GitHub 自动同步</strong>，<strong>创作过程从各项目自己的 docs 整理</strong>。缺文档的项目也照实写「缺记录」，而不是替它编一段过程。</p>

    <h2>数据从哪儿来</h2>
    <ul>
      <li><strong>仓库事实</strong>：<code>scripts/sync_github.py</code> 克隆 <code>larkerdev</code> 下的仓库，读 <code>git log</code> 与文件树，得到提交数、首末提交、文件数、docs 清单、自定义域名。</li>
      <li><strong>创作过程</strong>：人工整理自各仓库 <code>docs/</code>，写成 <code>docs/projects/&lt;id&gt;.md</code>。</li>
      <li><strong>数据文件</strong>：<code>scripts/build_data.py</code> 合成 <code>data/meta.json</code>、<code>data/projects.json</code> 和每个项目一份的 <code>data/projects/&lt;id&gt;.json</code>。</li>
      <li><strong>两个版本</strong>：根目录是构建时渲染的静态页面，<code>live/</code> 是浏览器读 JSON 的实时版，两者数据同源。</li>
    </ul>

    <h2>资料完整度</h2>
    <p>三个状态，如实标注，不做美化：</p>
    <ul>
      <li><strong>记录完整</strong>：<code>docs/</code> 里有创作过程或设计决策记录。</li>
      <li><strong>有文档</strong>：有 README 或设计文档，但没有过程记录。</li>
      <li><strong>缺记录</strong>：没有 docs，也没有 README，过程只能从提交历史反推。</li>
    </ul>
    <p>目前 {s['projects']} 个项目中，{s['missing']} 个缺记录、{s['partial']} 个只有文档。完整清单见仓库 <code>docs/资料完整度清单.md</code>。</p>

    <h2>怎么更新</h2>
    <pre class="code">python3 scripts/sync_github.py --archive   # 拉仓库事实 + 归档 docs
python3 scripts/build_data.py             # 合成数据 JSON（不碰页面）
python3 scripts/build_static.py           # 仅当要刷新静态版时才跑</pre>
    <p>只改某个项目的创作记录时：改 <code>docs/projects/&lt;id&gt;.md</code> → 跑 <code>build_data.py</code> → 推送，实时版立刻生效；静态版再跑一次 <code>build_static.py</code>。</p>
  </div>

  <section class="sect">
    <h2>全部项目与资料状态</h2>
    <table class="table">
      <thead><tr><th>项目</th><th>docs 份数</th><th>状态</th><th>说明</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>
</main>
""" + footer(listing["count"], listing["generatedAt"],
             '这是静态版本 · <a href="live/about.html">看实时版</a>')


def load_manifest():
    try:
        return json.load(open(MANIFEST, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def script_fp():
    """脚本自身的指纹：模板一改，所有页面重build一次，避免忘记全量重建。"""
    return hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16]


def fingerprint(parts):
    h = hashlib.sha256(script_fp().encode())
    for x in parts:
        h.update(json.dumps(x, ensure_ascii=False, sort_keys=True).encode())
    return h.hexdigest()


def main():
    force = "--force" in sys.argv
    meta = jload("meta.json")
    listing = jload("projects.json")
    ids = [p["id"] for p in listing["projects"]]
    os.makedirs(os.path.join(ROOT, "p"), exist_ok=True)
    manifest = load_manifest()
    built, skipped = [], []

    def emit(rel, content, fp_value):
        path = os.path.join(ROOT, rel)
        if not force and manifest.get(rel) == fp_value and os.path.exists(path):
            skipped.append(rel)
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        manifest[rel] = fp_value
        built.append(rel)

    emit("index.html", build_index(meta, listing), fingerprint([meta, listing]))
    emit("about.html", build_about(meta, listing), fingerprint([meta, listing]))

    for pid in ids:
        with open(os.path.join(DATA, "projects", pid + ".json"), encoding="utf-8") as f:
            d = json.load(f)
        # generatedAt 每次生成都会变，不参与指纹，否则每次同步都会全量重建详情页
        stable = {k: v for k, v in d.items() if k != "generatedAt"}
        emit("p/" + pid + ".html", build_detail(d), fingerprint([stable]))

    # 已下线 / 改名的项目：删掉残留页面，避免死链
    current = {"p/" + pid + ".html" for pid in ids}
    removed = []
    for rel in [r for r in manifest if r.startswith("p/") and r not in current]:
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            os.remove(path)
        manifest.pop(rel, None)
        removed.append(rel)

    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1, sort_keys=True)

    verb = "全量重建" if force else "增量构建"
    print(f"static: {verb} — 重建 {len(built)} 页，跳过 {len(skipped)} 页")
    for rel in built:
        print("  + " + rel)
    if removed:
        print("  已删除 " + "、".join(removed))


if __name__ == "__main__":
    main()
