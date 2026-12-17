#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 docs/projects/*.md + data/github.json 渲染成静态站点。

用法：
    python3 scripts/build_site.py

产出：
    index.html            项目列表（含筛选与搜索）
    p/<id>.html           项目详情（创作过程 + 提交轨迹 + 资料清单）
    about.html            关于本博客
    data/projects.json    合并后的项目数据（供外部复用）
    docs/资料完整度清单.md 缺文档 / 缺创作记录的项目清单
"""
import html
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ_DIR = os.path.join(ROOT, "docs", "projects")
FACTS = os.path.join(ROOT, "data", "github.json")

CATEGORY_ORDER = ["信息聚合", "教育成长", "家庭生活", "班级工具", "效率工具", "内容站点", "设计与实验", "站点与归档"]
STATUS_LABEL = {
    "full": ("记录完整", "有创作过程记录"),
    "partial": ("有文档", "有 README 或设计文档，缺创作过程"),
    "missing": ("缺记录", "没有 docs，也没有创作过程留下"),
}


# ---------- markdown ----------

def inline(t):
    t = html.escape(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def md_to_html(md):
    out, i = [], 0
    lines = md.split("\n")
    n = len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("### "):
            out.append(f"<h3>{inline(s[4:])}</h3>")
            i += 1
        elif s.startswith("## "):
            out.append(f"<h2>{inline(s[3:])}</h2>")
            i += 1
        elif s.startswith("> "):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip("> ").strip())
                i += 1
            out.append("<blockquote><p>" + inline(" ".join(buf)) + "</p></blockquote>")
        elif re.match(r"^[-*] ", s):
            items = []
            while i < n and re.match(r"^[-*] ", lines[i].strip()):
                items.append(f"<li>{inline(lines[i].strip()[2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
        elif re.match(r"^\d+\. ", s):
            items = []
            while i < n and re.match(r"^\d+\. ", lines[i].strip()):
                txt = re.sub(r"^\d+\. ", "", lines[i].strip())
                items.append(f"<li>{inline(txt)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
        elif re.match(r"^---+$", s):
            out.append("<hr>")
            i += 1
        else:
            buf = []
            while i < n and lines[i].strip() and not re.match(r"^(#{2,3} |[-*] |\d+\. |> )", lines[i].strip()):
                buf.append(lines[i].strip())
                i += 1
            out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def parse_md(path):
    raw = open(path, encoding="utf-8").read()
    meta, body = {}, raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].strip().split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = parts[2].strip()
    meta["body"] = md_to_html(body)
    meta["plain"] = re.sub(r"\s+", "", re.sub(r"[#>*_`-]", "", body))
    return meta


# ---------- data ----------

def load_projects():
    facts = json.load(open(FACTS, encoding="utf-8"))["projects"]
    projects = []
    for fn in sorted(os.listdir(PROJ_DIR)):
        if not fn.endswith(".md"):
            continue
        p = parse_md(os.path.join(PROJ_DIR, fn))
        pid = p.get("id") or fn[:-3]
        f = facts.get(pid, {})
        p["id"] = pid
        p["facts"] = f
        p["files"] = f.get("files", 0)
        p["commits"] = f.get("commits", 0)
        p["first"] = f.get("first") or ""
        p["last"] = f.get("last") or ""
        p["docCount"] = f.get("docCount", 0)
        p["repoUrl"] = f.get("url", f"https://github.com/larkerdev/{pid}")
        p["site"] = f.get("site", "")
        p["recent"] = f.get("recent", [])
        p["category"] = p.get("category", "其他")
        p["docStatus"] = p.get("docStatus", "missing")
        projects.append(p)
    projects.sort(key=lambda x: (x["last"] or "", x["commits"]), reverse=True)
    return projects


# ---------- templates ----------

def head(title, desc, extra="", prefix=""):
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="icon" href="{prefix}assets/img/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{prefix}assets/css/style.css">
{extra}
</head>
<body>"""


def header(prefix=""):
    return f"""<header class="site-head">
  <a class="brand" href="{prefix}index.html">
    <span class="brand-mark">记</span>
    <span class="brand-text"><strong>larkerdev</strong><em>创作志</em></span>
  </a>
  <nav class="site-nav">
    <a href="{prefix}index.html">项目</a>
    <a href="{prefix}about.html">关于</a>
    <a href="https://github.com/larkerdev" target="_blank" rel="noopener">GitHub</a>
  </nav>
</header>"""


def footer(total, archive, switch=""):
    line = f'<p class="muted">{switch}</p>' if switch else ""
    return f"""<footer class="site-foot">
  <p>收录 {total} 个项目 · 资料与原文归档在仓库 <code>docs/</code> 目录</p>
  <p class="muted">数据来自 GitHub {archive} 自动同步，创作过程整理自各项目 docs。</p>
  {line}
</footer>
</body>
</html>"""


def status_badge(key):
    label, desc = STATUS_LABEL.get(key, STATUS_LABEL["missing"])
    return f'<span class="badge badge-{key}" title="{html.escape(desc)}">{label}</span>'


def card(p, idx):
    tags = "".join(f"<span>{html.escape(t.strip())}</span>" for t in (p.get("stack") or "").split("/") if t.strip())
    return f"""<a class="card" href="p/{p['id']}.html" data-cat="{html.escape(p['category'])}" data-status="{p['docStatus']}" data-key="{html.escape((p.get('name','')+p.get('tagline','')+p['id']+p.get('stack','')).lower())}">
  <div class="card-top">
    <span class="card-no">{idx:02d}</span>
    {status_badge(p['docStatus'])}
  </div>
  <h3>{html.escape(p.get('name', p['id']))}</h3>
  <p class="card-tag">{html.escape(p.get('tagline', ''))}</p>
  <div class="card-tags">{tags}</div>
  <div class="card-meta">
    <span>{html.escape(p['category'])}</span>
    <span>{p['commits']} 次提交</span>
    <span>更新 {p['last'] or '—'}</span>
  </div>
</a>"""


def detail_facts(p):
    rows = [
        ("分类", p["category"]),
        ("首次提交", p["first"] or "—"),
        ("最近更新", p["last"] or "—"),
        ("提交次数", f"{p['commits']} 次"),
        ("文件数", f"{p['files']} 个"),
        ("docs 文档", f"{p['docCount']} 份" if p["docCount"] else "无"),
    ]
    lis = "".join(f"<div><dt>{k}</dt><dd>{html.escape(str(v))}</dd></div>" for k, v in rows)
    links = f'<a class="btn" href="{p["repoUrl"]}" target="_blank" rel="noopener">仓库</a>'
    if p.get("site"):
        links += f'<a class="btn btn-ghost" href="{p["site"]}" target="_blank" rel="noopener">访问站点</a>'
    return f'<dl class="facts">{lis}</dl><div class="fact-links">{links}</div>'


def commit_list(p):
    if not p["recent"]:
        return '<p class="muted">暂无提交记录。</p>'
    return "<ol class=\"commits\">" + "".join(
        f"<li><time>{c['date']}</time><span>{html.escape(c['subject'])}</span></li>" for c in p["recent"]
    ) + "</ol>"


def docs_list(p):
    facts = p["facts"]
    docs = facts.get("docs", [])
    if not docs:
        return ('<p class="muted">该仓库没有 <code>docs/</code> 目录，也没有可引用的说明文档。</p>')
    items = "".join(
        f'<li><code>{html.escape(d["path"])}</code><span>{d["size"] // 1024 or 1} KB</span></li>' for d in docs[:14]
    )
    more = f'<p class="muted">另有 {len(docs) - 14} 份文档，见仓库 docs/ 目录。</p>' if len(docs) > 14 else ""
    return f'<ul class="doclist">{items}</ul>{more}'


# ---------- pages ----------

def build_index(projects, archive):
    cats = ["全部"] + [c for c in CATEGORY_ORDER if any(p["category"] == c for p in projects)]
    chips = "".join(
        f'<button class="chip{" is-on" if i == 0 else ""}" data-cat="{c}">{c}</button>' for i, c in enumerate(cats)
    )
    full = sum(1 for p in projects if p["docStatus"] == "full")
    partial = sum(1 for p in projects if p["docStatus"] == "partial")
    missing = sum(1 for p in projects if p["docStatus"] == "missing")
    total_commits = sum(p["commits"] for p in projects)
    cards = "\n".join(card(p, i + 1) for i, p in enumerate(projects))

    return head("larkerdev 创作志 · 项目与创作过程", "larkerdev GitHub 账户下的项目索引，以及每个项目的创作过程记录。") + header() + f"""
<main class="wrap">
  <section class="hero">
    <p class="eyebrow">2024 — 2026 · 项目手记</p>
    <h1>把做过的东西，<br>连同怎么做的，一起留下来。</h1>
    <p class="lead">这里收录 GitHub 账户 <a href="https://github.com/larkerdev" target="_blank" rel="noopener">larkerdev</a> 下的项目。
      每个项目除了「是什么」，还整理了一份「怎么做」——来自项目自己的 <code>docs/</code>，没有文档的也如实标注。</p>
    <div class="stats">
      <div><strong>{len(projects)}</strong><span>个项目</span></div>
      <a href="#full"><strong>{full}</strong><span>记录完整</span></a>
      <a href="#partial"><strong>{partial}</strong><span>仅有文档</span></a>
      <a href="#missing"><strong>{missing}</strong><span>待补记录</span></a>
      <div><strong>{total_commits}</strong><span>次提交</span></div>
    </div>
  </section>

  <section class="toolbar">
    <div class="chips">{chips}</div>
    <label class="search">
      <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="9" cy="9" r="6"></circle><path d="M13.5 13.5 18 18"></path></svg>
      <input id="q" type="search" placeholder="搜索项目、技术栈" autocomplete="off">
    </label>
  </section>

  <section class="grid" id="grid">
{cards}
  </section>
  <p class="empty" id="empty" hidden>没有匹配的项目，换个关键词试试。</p>
</main>
<script src="assets/js/site.js"></script>
""" + footer(len(projects), archive, '这是构建时渲染的静态版本，页面数据已写进 HTML · <a href="index-spa.html">看运行时版本</a>')


def build_detail(p, prev_p, next_p, total):
    label, desc = STATUS_LABEL.get(p["docStatus"], STATUS_LABEL["missing"])
    nav = ""
    if prev_p or next_p:
        nav = '<nav class="pager">'
        if prev_p:
            nav += f'<a href="{prev_p["id"]}.html"><small>上一个</small><strong>{html.escape(prev_p["name"])}</strong></a>'
        if next_p:
            nav += f'<a class="next" href="{next_p["id"]}.html"><small>下一个</small><strong>{html.escape(next_p["name"])}</strong></a>'
        nav += "</nav>"

    return head(f'{p["name"]} · larkerdev 创作志', p.get("tagline", ""), prefix="../") + header("../") + f"""
<main class="wrap article">
  <p class="crumb"><a href="../index.html">项目</a> / {html.escape(p['category'])}</p>
  <header class="article-head">
    <h1>{html.escape(p['name'])}</h1>
    <p class="lead">{html.escape(p.get('tagline',''))}</p>
    <div class="head-row">
      {status_badge(p['docStatus'])}
      <span class="repo">{p['repoUrl'].replace('https://github.com/','')}</span>
    </div>
  </header>

  <div class="article-body">
    <div class="prose">
      {p['body']}
    </div>
    <aside class="side">
      <div class="side-box">
        <h4>项目档案</h4>
        {detail_facts(p)}
      </div>
      <div class="side-box">
        <h4>资料状态 · {label}</h4>
        <p class="muted">{html.escape(p.get('docNote') or desc)}</p>
        {docs_list(p)}
      </div>
    </aside>
  </div>

  <section class="sect">
    <h2>提交轨迹</h2>
    <p class="muted">最近 {len(p['recent'])} 次提交，来自 <code>git log</code>。</p>
    {commit_list(p)}
  </section>
  {nav}
</main>
""" + footer(total, "", '返回 <a href="../index.html">静态列表</a> 或 <a href="../index-spa.html">运行时列表</a>')


def build_about(projects, archive):
    missing = [p for p in projects if p["docStatus"] == "missing"]
    partial = [p for p in projects if p["docStatus"] == "partial"]
    rows = "".join(
        f'<tr><td><a href="p/{p["id"]}.html">{html.escape(p["name"])}</a></td><td>{p["docCount"] or "—"}</td><td>{STATUS_LABEL[p["docStatus"]][0]}</td><td class="muted">{html.escape(p.get("docNote", ""))}</td></tr>'
        for p in sorted(projects, key=lambda x: ({"full": 0, "partial": 1, "missing": 2}[x["docStatus"]], x["id"]))
    )
    return head("关于 · larkerdev 创作志", "这个博客怎么来的、数据从哪儿取、怎么更新。") + header() + f"""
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
      <li><strong>项目事实</strong>：<code>scripts/sync_github.py</code> 克隆 <code>larkerdev</code> 下的仓库，读 <code>git log</code> 与文件树，得到提交数、首末提交、文件数、docs 清单、自定义域名。</li>
      <li><strong>创作过程</strong>：人工整理自各仓库 <code>docs/</code>，写成 <code>docs/projects/&lt;id&gt;.md</code>，构建时渲染进详情页。</li>
      <li><strong>原文归档</strong>：<code>docs/raw/</code> 保存从各仓库 docs 抽取的纯文本，便于检索与离线查阅。</li>
    </ul>

    <h2>资料完整度</h2>
    <p>三个状态，如实标注，不做美化：</p>
    <ul>
      <li><strong>记录完整</strong>：<code>docs/</code> 里有创作过程或设计决策记录。</li>
      <li><strong>有文档</strong>：有 README 或设计文档，但没有过程记录。</li>
      <li><strong>缺记录</strong>：没有 docs，也没有 README，过程只能从提交历史反推。</li>
    </ul>
    <p>目前 {len(projects)} 个项目中，{len(missing)} 个缺记录、{len(partial)} 个只有文档。完整清单见仓库 <code>docs/资料完整度清单.md</code>。</p>

    <h2>怎么更新</h2>
    <pre class="code">python3 scripts/sync_github.py   # 拉取仓库事实与 docs
python3 scripts/build_site.py    # 重新生成页面</pre>
    <p>同步脚本可以在 GitHub Actions 里定时跑；站点是纯静态产物，直接托管在 Pages 上，没有后端、没有数据库。</p>
  </div>

  <section class="sect">
    <h2>全部项目与资料状态</h2>
    <table class="table">
      <thead><tr><th>项目</th><th>docs 份数</th><th>状态</th><th>说明</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>
</main>
""" + footer(len(projects), archive)


def build_spa(projects, archive):
    """运行时版本：页面只有骨架，卡片与统计由浏览器读取 data/projects.json 渲染。"""
    return head("larkerdev 创作志 · 运行时版本", "同一份数据的运行时渲染版本：浏览器读取 data/projects.json 生成列表。") + header() + f"""
<main class="wrap">
  <section class="hero">
    <p class="eyebrow">运行时版本 · 数据与页面分离</p>
    <h1>同一份数据，<br>换一种渲染方式。</h1>
    <p class="lead">这个页面不含任何项目 HTML：打开后由浏览器读取 <code>data/projects.json</code>，再生成卡片、统计与筛选。
      静态版本 <a href="index.html">index.html</a> 则是构建时把同样的数据写进页面。两者共用一份数据源。</p>
    <div class="stats" id="stats"></div>
  </section>

  <section class="toolbar">
    <div class="chips" id="chips"></div>
    <label class="search">
      <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="9" cy="9" r="6"></circle><path d="M13.5 13.5 18 18"></path></svg>
      <input id="q" type="search" placeholder="搜索项目、技术栈" autocomplete="off">
    </label>
  </section>

  <p class="filter-note" id="filterNote" hidden></p>
  <p class="spa-state" id="loading">正在读取 data/projects.json…</p>
  <div id="error" class="spa-error" hidden>
    <strong>数据没读出来。</strong>
    <p>浏览器在 <code>file://</code> 下不允许读取本地 JSON（同源策略）。用本地服务器打开即可：</p>
    <pre class="code">python3 -m http.server 8899
# 打开 http://127.0.0.1:8899/index-spa.html</pre>
    <p>或者直接看已经渲染好的 <a href="index.html">静态版本</a>。</p>
  </div>
  <section class="grid" id="grid"></section>
  <p class="empty" id="empty" hidden>没有匹配的项目，换个关键词试试。</p>
</main>
<script src="assets/js/spa.js"></script>
""" + footer(len(projects), archive, '这是运行时版本，数据不在 HTML 里 · <a href="index.html">看静态版本</a>')


def build_status_doc(projects, archive):
    lines = ["# 资料完整度清单", "",
             f"> 自动生成于 {archive}，请勿手改；改 `docs/projects/*.md` 的 `docStatus` 后重新构建。", "",
             "## 一、缺创作记录（无 docs、无 README，过程只能从提交历史反推）", ""]
    missing = [p for p in projects if p["docStatus"] == "missing"]
    if missing:
        lines += ["| 项目 | 提交数 | 最近更新 | 建议补充 |", "| --- | --- | --- | --- |"]
        for p in missing:
            lines.append(f"| {p['name']}（`{p['id']}`） | {p['commits']} | {p['last'] or '—'} | {p.get('docNote','补一份 docs/创作过程.md')} |")
    else:
        lines.append("无。")

    lines += ["", "## 二、有文档但缺创作过程", ""]
    partial = [p for p in projects if p["docStatus"] == "partial"]
    if partial:
        lines += ["| 项目 | docs 份数 | 现有文档 | 缺什么 |", "| --- | --- | --- | --- |"]
        for p in partial:
            existing = "、".join(f"`{d['path']}`" for d in p["facts"].get("docs", [])[:3]) or "无结构化文档（仅有说明页）"
            lines.append(f"| {p['name']}（`{p['id']}`） | {p['docCount']} | {existing} | {p.get('docNote','缺创作过程记录')} |")
    else:
        lines.append("无。")

    lines += ["", "## 三、创作记录完整", ""]
    for p in [x for x in projects if x["docStatus"] == "full"]:
        lines.append(f"- {p['name']}（`{p['id']}`）：{p['docCount']} 份文档，{p.get('docNote','')}")

    lines += ["", "## 四、未收录的仓库", "",
              "- `tools-team-assignment`：空仓库（0 文件、0 提交），暂不收录，作为占位保留。",
              "- `chinese-poetry`：fork 的上游中华古诗词数据库，收录的是他人项目，不进列表。",
              "- `cn-math-taxonomy`：fork 的数学知识图谱数据集，同上。", ""]
    open(os.path.join(ROOT, "docs", "资料完整度清单.md"), "w").write("\n".join(lines))


def main():
    projects = load_projects()
    archive = json.load(open(FACTS, encoding="utf-8")).get("generatedAt", "")
    os.makedirs(os.path.join(ROOT, "p"), exist_ok=True)

    open(os.path.join(ROOT, "index.html"), "w").write(build_index(projects, archive))
    for i, p in enumerate(projects):
        prev_p = projects[i - 1] if i > 0 else None
        next_p = projects[i + 1] if i + 1 < len(projects) else None
        open(os.path.join(ROOT, "p", p["id"] + ".html"), "w").write(build_detail(p, prev_p, next_p, len(projects)))
    open(os.path.join(ROOT, "about.html"), "w").write(build_about(projects, archive))
    open(os.path.join(ROOT, "index-spa.html"), "w").write(build_spa(projects, archive))

    payload = [{
        "id": p["id"], "name": p.get("name"), "tagline": p.get("tagline"), "category": p["category"],
        "repo": p["repoUrl"], "site": p.get("site", ""), "stack": p.get("stack", ""),
        "commits": p["commits"], "files": p["files"], "first": p["first"], "last": p["last"],
        "docStatus": p["docStatus"], "docNote": p.get("docNote", ""), "docCount": p["docCount"],
        "href": f"p/{p['id']}.html",
    } for p in projects]
    stats = {
        "projects": len(projects),
        "full": sum(1 for p in projects if p["docStatus"] == "full"),
        "partial": sum(1 for p in projects if p["docStatus"] == "partial"),
        "missing": sum(1 for p in projects if p["docStatus"] == "missing"),
        "commits": sum(p["commits"] for p in projects),
    }
    cats = ["全部"] + [c for c in CATEGORY_ORDER if any(p["category"] == c for p in projects)]
    json.dump({"generatedAt": archive, "count": len(projects), "stats": stats,
               "categories": cats, "projects": payload},
              open(os.path.join(ROOT, "data", "projects.json"), "w"), ensure_ascii=False, indent=1)

    build_status_doc(projects, archive)
    print(f"built {len(projects)} projects → index.html, index-spa.html, p/*.html, about.html")
    print("缺记录：" + ", ".join(p["id"] for p in projects if p["docStatus"] == "missing"))


if __name__ == "__main__":
    main()
