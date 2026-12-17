#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「创作记录」骨架：给有资料但还没写整理稿的仓库起个草。

    python3 scripts/scaffold.py --list                 # 看谁还没有整理稿
    python3 scripts/scaffold.py --id xiaozhao2027      # 生成一份骨架
    python3 scripts/scaffold.py --all                  # 所有缺整理稿的都生成
    python3 scripts/scaffold.py --all --force           # 覆盖已有文件（危险）

只填空位，不编内容：骨架里的「待补」全部保留，等人来写。
已经存在 docs/projects/<id>.md 的默认跳过。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

FACTS = os.path.join(ROOT, "data", "github.json")
PROJ_DIR = os.path.join(ROOT, "docs", "projects")
RAW_DIR = os.path.join(ROOT, "docs", "raw")
CATEGORY_ORDER = ["信息聚合", "教育成长", "家庭生活", "班级工具", "效率工具", "内容站点", "设计与实验", "站点与归档"]
FALLBACK_CATEGORY = "其他"


def read_text(path, limit=None):
    try:
        text = open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return ""
    return text[:limit] if limit else text


def raw_files(pid):
    d = os.path.join(RAW_DIR, pid)
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, fn) for fn in sorted(os.listdir(d)) if fn.endswith(".txt")]


def read_readme(pid):
    for path in raw_files(pid):
        if re.match(r"(?i)readme", os.path.basename(path)):
            return read_text(path)
    return ""


def guess_stack(f):
    sig = f.get("signals") or {}
    stack = []
    if sig.get("package.json"):
        stack.append("Node")
    if sig.get("requirements.txt") or sig.get("pyproject.toml"):
        stack.append("Python")
    if sig.get("dockerfile"):
        stack.append("Docker")
    if sig.get("index.html"):
        stack.append("原生 JS / HTML")
    return " / ".join(stack) or "未标注"


def first_heading(path):
    """从原始文档里取第一个像标题的行，作为「可参考」线索。"""
    text = read_text(path, 4000)
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("!["):
            continue
        line = re.sub(r"^[#>*\-\s]+", "", line)
        if 4 <= len(line) <= 60:
            return line
    return ""


def plan():
    facts = json.load(open(FACTS, encoding="utf-8"))["projects"] if os.path.exists(FACTS) else {}
    have = {fn[:-3] for fn in os.listdir(PROJ_DIR) if fn.endswith(".md")}
    out = []
    for pid, f in sorted(facts.items()):
        docs = f.get("docs") or []
        readme = read_readme(pid)
        out.append({
            "id": pid,
            "hasStory": pid in have,
            "docCount": f.get("docCount", len(docs)),
            "hasReadme": bool(readme),
            "readmeChars": len(readme),
            "commits": f.get("commits", 0),
            "files": f.get("files", 0),
            "first": f.get("first") or "",
            "last": f.get("last") or "",
            "stack": guess_stack(f),
            "_docs": docs,
        })
    return out


def render(pid, item):
    docs = item.get("_docs") or []
    doc_lines = "\n".join(f"- `{d['path']}`" for d in docs[:12]) or "- （无）"
    hints = []
    for path in raw_files(pid):
        title = first_heading(path)
        if title:
            hints.append(f"- `{os.path.basename(path)}`：{title}")
    hint_block = "\n".join(hints[:12]) or "- （没有归档的原始文档）"

    if item["hasReadme"]:
        status, note = "partial", "只有 README 和 docs/ 原文，整理稿还没写"
    else:
        status, note = "missing", "仓库里没有 README，创作过程只能从提交历史还原"
    tagline = ""
    readme = read_readme(pid)
    for line in readme.splitlines():
        line = re.sub(r"^[#>*\-\s]+", "", line).strip()
        if len(line) >= 6:
            tagline = line[:40]
            break

    return f"""---
id: {pid}
name: {pid}
tagline: {tagline or '（待补：一句话说清它是什么）'}
category: {FALLBACK_CATEGORY}
stack: {item['stack']}
docStatus: {status}
docNote: {note}
---

> 待补：一句话说明这个项目是什么、给谁用、解决什么问题。

## 缘起

（待补：为什么做这个，起因是什么，当时的处境）

## 过程

（待补：按时间写——先做了什么版本，遇到什么问题，后来怎么改）

## 取舍

（待补：哪些没做，为什么不做）

## 资料现状

- 提交 {item['commits']} 次，文件 {item['files']} 个，{item['first'] or '—'} 至 {item['last'] or '—'}
- docs/ 文档 {item['docCount']} 份：

{doc_lines}

- README：{'有，' + str(item['readmeChars']) + ' 字' if item['hasReadme'] else '无'}

## 可参考的原始文档

{hint_block}

## 待补

- [ ] 缘起
- [ ] 过程（至少三个时间点）
- [ ] 取舍
- [ ] 把 `category` 改成正式分类（当前是「{FALLBACK_CATEGORY}」）
"""


def write(ids=None, force=False):
    items = plan()
    picked = [i for i in items if (ids is None or i["id"] in ids)]
    created, skipped = [], []
    os.makedirs(PROJ_DIR, exist_ok=True)
    for item in picked:
        target = os.path.join(PROJ_DIR, item["id"] + ".md")
        if os.path.exists(target) and not force:
            skipped.append({"id": item["id"], "reason": "已有整理稿"})
            continue
        if not item["docCount"] and not item["hasReadme"] and not force:
            skipped.append({"id": item["id"], "reason": "没有 README 也没有 docs/，先补资料"})
            continue
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(render(item["id"], item))
        created.append(item["id"])
    return {"created": created, "skipped": skipped}


def main():
    args = sys.argv[1:]
    force = "--force" in args
    if "--list" in args or not args:
        items = plan()
        todo = [i for i in items if not i["hasStory"]]
        print(f"共 {len(items)} 个仓库，已有整理稿 {len(items) - len(todo)} 个，缺 {len(todo)} 个：")
        for i in todo:
            print(f"  {i['id']:<28} docs {i['docCount']:>2} 份  README {'有' if i['hasReadme'] else '无':<1}"
                  f"  提交 {i['commits']}")
        return
    ids = [args[i + 1] for i, a in enumerate(args) if a == "--id" and i + 1 < len(args)]
    if "--all" in args:
        ids = None
    res = write(ids, force=force)
    print("已生成：" + (", ".join(res["created"]) or "无"))
    for s in res["skipped"]:
        print(f"  跳过 {s['id']}：{s['reason']}")
    if res["created"]:
        print("下一步：写正文 → python3 scripts/build_data.py → python3 scripts/build_static.py")


if __name__ == "__main__":
    main()
