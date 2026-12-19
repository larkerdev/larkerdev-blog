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
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siteconfig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CONTENT = os.path.join(ROOT, "content")
SITE = siteconfig.load()["site"]

MANIFEST = os.path.join(ROOT, ".cache", "static-manifest.json")

STATUS_LABEL = {
    "full": ("记录完整", "有创作过程记录"),
    "partial": ("有文档", "有 README 或设计文档，缺创作过程"),
    "missing": ("缺记录", "没有 docs，也没有创作过程留下"),
}


def jload(name):
    return json.load(open(os.path.join(DATA, name), encoding="utf-8"))


def hero_eyebrow():
    return html.escape((SITE.get("eyebrow") or "").strip())


def hero_title():
    """标题里的换行当分行的 <br>，其余按纯文本转义。"""
    lines = [l.strip() for l in (SITE.get("heroTitle") or "").splitlines() if l.strip()]
    return "<br>".join(html.escape(l) for l in lines)


def hero_lead():
    """摘要按纯文本转义，只保留 {brand} 这一个占位，替换成指向仓库的链接。"""
    brand = SITE.get("brand") or ""
    link = f'<a href="{html.escape(SITE.get("repo") or "#")}" target="_blank" rel="noopener">{html.escape(brand)}</a>'
    return html.escape((SITE.get("heroLead") or "").strip()).replace("{brand}", link).replace("\n", "<br>")


def source_label():
    """关于页里描述「抓的是谁」：账户模式给账户名，链接模式说明是逐个仓库。"""
    src = siteconfig.load()["source"]
    if src.get("mode") == "url":
        n = len(src.get("urls") or [])
        return f"<code>{n}</code> 个指定仓库" if n else "指定的仓库"
    owner = src.get("owner") or SITE.get("brand") or ""
    return f"<code>{html.escape(owner)}</code> 下的仓库"


def site_payload():
    """给 live/ 运行时用：骨架里不留个人账户信息，全从这里填。"""
    src = siteconfig.load()["source"]
    owner = src.get("owner") or ""
    return {
        "title": SITE.get("title") or "",
        "brand": SITE.get("brand") or "",
        "suffix": SITE.get("suffix") or "",
        "mark": SITE.get("mark") or "",
        "description": SITE.get("description") or "",
        "repo": SITE.get("repo") or "",
        "eyebrow": SITE.get("eyebrow") or "",
        "heroTitle": SITE.get("heroTitle") or "",
        "heroLead": SITE.get("heroLead") or "",
        "theme": theme_key(),
        "mode": src.get("mode") or "account",
        "owner": owner,
        "ownerLabel": owner if src.get("mode") != "url" else f"{len(src.get('urls') or [])} 个仓库",
    }


def site_base():
    """把仓库地址推成 Pages 地址：https://github.com/o/r → https://o.github.io/r/"""
    candidates = [(SITE.get("repo") or "").strip().rstrip("/")]
    # site.repo 常常填的是账户主页，推不出 Pages 地址；这时用本仓库的远端兜底
    try:
        candidates.append(subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT,
                                         capture_output=True, text=True, timeout=5).stdout.strip())
    except Exception:
        pass
    repo = ""
    for c in candidates:
        if re.search(r"github\.com[:/][^/]+/[^/]+", c or ""):
            repo = c
            break
    repo = re.sub(r"^git@github\.com:", "https://github.com/", repo)
    m = re.match(r"https?://(?:[^@/]+@)?github\.com/([^/]+)/([^/]+?)(?:\.git)?$", repo)
    if not m:
        return ""
    owner, name = m.group(1), m.group(2)
    if name.lower() == f"{owner.lower()}.github.io":
        return f"https://{owner}.github.io/"
    return f"https://{owner}.github.io/{name}/"


OG_COVER = os.path.join(ROOT, "assets", "img", "og-cover.png")
OG_STAMP = os.path.join(ROOT, ".cache", "og-cover.json")


def make_og_cover():
    """分享卡封面：1200×630，品牌名 + 主标题 + 一句摘要。

    内容没变就不重画，避免每次构建都改这张图。
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    title = (SITE.get("heroTitle") or SITE.get("title") or "").replace("\n", " ").strip()
    want = {"title": SITE.get("title"), "brand": SITE.get("brand"), "hero": title}
    try:
        if json.load(open(OG_STAMP, encoding="utf-8")) == want and os.path.exists(OG_COVER):
            return "assets/img/og-cover.png"
    except (OSError, ValueError):
        pass

    serif = None
    for fp in ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
               "/System/Library/Fonts/Supplemental/Songti.ttc"):
        if os.path.exists(fp):
            serif = fp
            break
    if not serif:
        return None

    W, H = 1200, 630
    img = Image.new("RGB", (W, H), "#f6f2ea")
    d = ImageDraw.Draw(img)
    # 左侧竖条 + 方章
    d.rectangle([0, 0, 12, H], fill="#8c2f27")
    d.rectangle([80, 84, 152, 156], fill="#8c2f27")
    f_mark = ImageFont.truetype(serif, 40)
    mark = (SITE.get("mark") or "记")[:1]
    d.text((116, 120), mark, font=f_mark, fill="#f6f2ea", anchor="mm")

    f_brand = ImageFont.truetype(serif, 30)
    brand = f"{SITE.get('brand') or ''} {SITE.get('suffix') or ''}".strip()
    d.text((180, 100), brand, font=f_brand, fill="#3c332c")

    size = 62
    while size > 34:
        f_title = ImageFont.truetype(serif, size)
        # 按标点切段再贪心拼行，避免把「一」「起」这类断在行尾
        segs, buf = [], ""
        for ch in title:
            buf += ch
            if ch in "，。；：、！？":
                segs.append(buf)
                buf = ""
        if buf:
            segs.append(buf)
        lines, cur = [], ""
        for seg in segs:
            if cur and d.textlength(cur + seg, font=f_title) > W - 220:
                lines.append(cur)
                cur = seg
            else:
                cur += seg
        if cur:
            lines.append(cur)
        if len(lines) <= 3:
            break
        size -= 6
    y = 250
    for line in lines:
        d.text((80, y), line, font=f_title, fill="#241d18")
        y += int(size * 1.35)

    f_desc = ImageFont.truetype(serif, 26)
    desc = (SITE.get("description") or "").strip()
    if desc:
        cut = desc if d.textlength(desc, font=f_desc) <= W - 160 else desc[:24].rstrip("，。、 ") + "…"
        d.text((80, H - 120), cut, font=f_desc, fill="#6b6055")
    d.rectangle([80, H - 60, 200, H - 56], fill="#8c2f27")

    os.makedirs(os.path.dirname(OG_COVER), exist_ok=True)
    img.save(OG_COVER, "PNG", optimize=True)
    os.makedirs(os.path.dirname(OG_STAMP), exist_ok=True)
    json.dump(want, open(OG_STAMP, "w", encoding="utf-8"), ensure_ascii=False)
    return "assets/img/og-cover.png"


THEME_KEYS = ("paper", "minimal", "magazine", "night")
THEME_COLOR = {"paper": "#f6f2ea", "minimal": "#ffffff", "magazine": "#faf6ee", "night": "#12141a"}


def theme_key():
    """站点默认主题：配置里写什么用什么，写错了退回纸墨。"""
    t = (SITE.get("theme") or "").strip()
    return t if t in THEME_KEYS else "paper"


def head(title, desc, prefix=""):
    t = theme_key()
    return f"""<!doctype html>
<html lang="zh-CN" data-theme="{t}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="theme-color" content="{THEME_COLOR[t]}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{html.escape(SITE.get('title') or '')}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:image" content="{html.escape(site_base() + 'assets/img/og-cover.png') if site_base() else prefix + 'assets/img/og-cover.png'}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{html.escape(desc)}">
<meta name="twitter:image" content="{html.escape(site_base() + 'assets/img/og-cover.png') if site_base() else prefix + 'assets/img/og-cover.png'}">
<link rel="icon" href="{prefix}assets/img/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{prefix}assets/css/style.css">
<script src="{prefix}assets/js/theme.js"></script>
</head>
<body>"""


def header(prefix="", home="index.html", about="about.html"):
    return f"""<header class="site-head">
  <a class="brand" href="{prefix}{home}">
    <span class="brand-mark">{html.escape(SITE.get('mark') or '·')}</span>
    <span class="brand-text"><strong>{html.escape(SITE['brand'])}</strong><em>{html.escape(SITE.get('suffix') or '')}</em></span>
  </a>
  <nav class="site-nav">
    <a href="{prefix}{home}">项目</a>
    <a href="{prefix}{about}">关于</a>
    <a href="{html.escape(SITE.get('repo') or '#')}" target="_blank" rel="noopener">GitHub</a>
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
    <p class="eyebrow" data-cfg="hero.eyebrow">{hero_eyebrow()}</p>
    <h1 data-cfg="hero.title">{hero_title()}</h1>
    <p class="lead" data-cfg="hero.lead">{hero_lead()}</p>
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


def about_source():
    """关于页的正文与标题：正文是 content/about.html 片段，两版共用一份。"""
    meta = {}
    try:
        with open(os.path.join(CONTENT, "about.json"), encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        pass
    try:
        with open(os.path.join(CONTENT, "about.html"), encoding="utf-8") as f:
            body = f.read()
    except OSError:
        body = "<p>还没有写关于页。</p>"
    return {
        "title": meta.get("title") or "关于",
        "lead": meta.get("lead") or "",
        "html": body.strip() + "\n",
    }


def fill_tokens(text, values):
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def build_about(meta, listing):
    order = {"full": 0, "partial": 1, "missing": 2}
    rows = "".join(
        f'<tr><td><a href="p/{p["id"]}.html">{html.escape(p["name"])}</a></td>'
        f'<td>{p["docCount"] or "—"}</td><td>{STATUS_LABEL[p["docStatus"]][0]}</td>'
        f'<td class="muted">{html.escape(p["docNote"])}</td></tr>'
        for p in sorted(listing["projects"], key=lambda x: (order[x["docStatus"]], x["id"]))
    )
    s = meta["stats"]
    about = about_source()
    body = fill_tokens(about["html"], {
        "source": source_label(),
        "stats.projects": s["projects"], "stats.full": s["full"],
        "stats.partial": s["partial"], "stats.missing": s["missing"],
        "stats.commits": s["commits"],
    })
    body = "\n".join("    " + line for line in body.rstrip().splitlines())
    return head(f"关于 · {SITE['title']}", "这个博客怎么来的、数据从哪儿取、怎么更新。") + header() + f"""
<main class="wrap article">
  <p class="crumb"><a href="index.html">项目</a> / 关于</p>
  <header class="article-head">
    <h1>{about['title']}</h1>
    <p class="lead">{about['lead']}</p>
  </header>

  <div class="prose">
{body}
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


LIVE_DIR = os.path.join(ROOT, "live")
HERO_BLOCK = re.compile(r'(<(?P<tag>\w+)[^>]*data-cfg="hero\.(?P<key>\w+)"[^>]*>)(?P<body>.*?)(</(?P=tag)>)', re.S)
SITE_TEXT = re.compile(r'<(?P<tag>\w+)(?P<a1>[^>]*?)\sdata-site="(?P<key>brand|suffix|mark)"(?P<a2>[^>]*)>(?P<body>.*?)</(?P=tag)>', re.S)
SITE_HREF = re.compile(r'<a(?P<attrs>[^>]*data-site-href="repo"[^>]*)>', re.S)
SITE_TITLE = re.compile(r'<title(?P<attrs>[^>]*data-site-title="(?P<pat>[^"]*)"[^>]*)>(?P<body>.*?)</title>', re.S)


def build_404(listing):
    """404 页：GitHub Pages 会自动用根目录的 404.html。"""
    title = "没有这个页面 · " + (SITE.get("title") or "")
    count = listing.get("count") or len(listing.get("projects") or [])
    generated = listing.get("generatedAt") or ""
    body = f"""  <section class="sect">
    <p class="crumb"><a href="index.html">项目</a> / 404</p>
    <h1>没有这个页面</h1>
    <p>链接可能写错了，或者这个项目已经下线、改了名字。</p>
    <div class="actions" style="margin-top:18px">
      <a class="btn" href="index.html">回项目列表</a>
      <a class="btn btn-ghost" href="about.html">看关于页</a>
    </div>
  </section>"""
    return (head(title, "页面不存在", "") + header()
            + '<main class="wrap">' + body + '</main>'
            + footer(count, generated, '<a href="live/index.html">看实时版</a>')
            + "</body></html>")


def write_seo(listing):
    """robots.txt 与 sitemap.xml：只放静态版的页面，live/ 和 spa/ 是重复渲染，不进索引。"""
    base = site_base()
    wrote = []
    robots = ("User-agent: *\nAllow: /\n"
              "Disallow: /live/\nDisallow: /spa/\n"
              + (f"\nSitemap: {base}sitemap.xml\n" if base else ""))
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(robots)
    wrote.append("robots.txt")

    if base:
        urls = [(base, "index.html")]
        urls.append((base + "about.html", "about.html"))
        for p in listing["projects"]:
            urls.append((base + f"p/{p['id']}.html", f"p/{p['id']}.html"))
        items = []
        for loc, rel in urls:
            fp = os.path.join(ROOT, rel)
            try:
                last = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(fp)))
            except OSError:
                last = time.strftime("%Y-%m-%d")
            items.append(f"  <url><loc>{html.escape(loc)}</loc><lastmod>{last}</lastmod></url>")
        xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "\n".join(items) + "\n</urlset>\n")
        with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
            f.write(xml)
        wrote.append("sitemap.xml")
    return wrote


def sync_live_pages():
    """把配置里的站点身份写进 live/ 骨架。

    live/ 是手工维护的运行时版本，页面骨架不写死账户名：品牌、后缀、方章字、
    GitHub 链接、页面标题都带 data-site 标记，构建时按 site.config 填一次当兜底；
    首页首屏与关于页正文由浏览器读 data/site.json、data/about.json 渲染。
    """
    if not os.path.isdir(LIVE_DIR):
        return []
    site = siteconfig.load()["site"]
    dflt = siteconfig.DEFAULTS["site"]
    texts = {"brand": site.get("brand") or "", "suffix": site.get("suffix") or "",
             "mark": site.get("mark") or ""}
    repo = site.get("repo") or ""
    touched = []

    for name in sorted(f for f in os.listdir(LIVE_DIR) if f.endswith(".html")):
        path = os.path.join(LIVE_DIR, name)
        src = open(path, encoding="utf-8").read()
        # 品牌/后缀/方章字/标题不在构建时写进骨架：这些是数据，浏览器读
        # data/site.json 渲染。骨架里留空，换账户或换站名都不用改 live/ 文件。
        out = src

        def fix_href(m):
            attrs = re.sub(r'\shref="[^"]*"', "", m.group("attrs"))
            return '<a href="' + html.escape(repo) + '"' + attrs + ">"

        # GitHub 链接也留给运行时按 data/site.json 填，骨架里不放账户地址

        # 默认主题写进 html 标签，并补上切换脚本：不写死任何颜色
        t = theme_key()

        def set_theme(m):
            attrs = re.sub(r'\sdata-theme="[^"]*"', "", m.group(1))
            return f'<html{attrs} data-theme="{t}">'

        out = re.sub(r"<html([^>]*)>", set_theme, out, count=1)
        if "assets/js/theme.js" not in out and "</head>" in out:
            out = out.replace("</head>", '  <script src="../assets/js/theme.js"></script>\n</head>', 1)

        if out != src:
            with open(path, "w", encoding="utf-8") as f:
                f.write(out)
            touched.append("live/" + name)
    return touched


def write_about_json():
    about = about_source()
    path = os.path.join(DATA, "about.json")
    payload = json.dumps(about, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if old == payload:
        return []
    with open(path, "w", encoding="utf-8") as f:
        f.write(payload)
    return ["data/about.json"]


def write_site_json():
    """data/site.json：live/ 与外部使用者按需读的站点身份。"""
    path = os.path.join(DATA, "site.json")
    payload = json.dumps(site_payload(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if old == payload:
        return []
    with open(path, "w", encoding="utf-8") as f:
        f.write(payload)
    return ["data/site.json"]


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

    # 首屏三行来自配置，关于页正文来自 content/，都要进指纹，否则改文案不会重建
    hero_cfg = {k: SITE.get(k) for k in ("eyebrow", "heroTitle", "heroLead", "brand", "suffix", "mark", "repo", "theme")}
    make_og_cover()
    emit("index.html", build_index(meta, listing), fingerprint([meta, listing, hero_cfg]))
    emit("404.html", build_404(listing), fingerprint([SITE, listing.get("count")]))
    emit("about.html", build_about(meta, listing), fingerprint([meta, listing, about_source()]))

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

    extra = write_site_json() + write_about_json() + sync_live_pages() + write_seo(listing)
    built.extend(extra)

    verb = "全量重建" if force else "增量构建"
    print(f"static: {verb} — 重建 {len(built)} 页，跳过 {len(skipped)} 页")
    for rel in built:
        print("  + " + rel)
    if removed:
        print("  已删除 " + "、".join(removed))


if __name__ == "__main__":
    main()
