#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把本地内容 + 仓库事实组装成前端可直接消费的数据，并做一致性校验。

数据分两级，页面按需取：
    data/meta.json           站点汇总（统计、分类顺序、生成时间）
    data/projects.json       列表页数据（每项一行，不含正文）
    data/projects/<id>.json  详情页数据（正文 HTML、目录、docs 清单、提交、上下篇）

用法：
    python3 scripts/build_data.py           # 组装 + 校验
    python3 scripts/build_data.py --check   # 只校验，不写文件

输入：
    data/github.json         sync_github.py 产出的仓库事实
    docs/projects/<id>.md    人工维护的创作记录（唯一内容源）
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from markdown_lite import parse_front_matter, to_html  # noqa: E402
import siteconfig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ_DIR = os.path.join(ROOT, "docs", "projects")
FACTS = os.path.join(ROOT, "data", "github.json")
OUT_LIST = os.path.join(ROOT, "data", "projects.json")
OUT_META = os.path.join(ROOT, "data", "meta.json")
OUT_DETAIL = os.path.join(ROOT, "data", "projects")

CATEGORY_ORDER = ["信息聚合", "教育成长", "家庭生活", "班级工具", "效率工具", "内容站点", "设计与实验", "站点与归档"]
VALID_STATUS = ("full", "partial", "missing")
REQUIRED = ("id", "name", "tagline", "category", "stack", "docStatus", "docNote")


def load_facts():
    if not os.path.exists(FACTS):
        sys.exit("缺少 data/github.json，先跑 python3 scripts/sync_github.py")
    return json.load(open(FACTS, encoding="utf-8"))


def load_projects():
    projects = []
    for fn in sorted(os.listdir(PROJ_DIR)):
        if not fn.endswith(".md"):
            continue
        raw = open(os.path.join(PROJ_DIR, fn), encoding="utf-8").read()
        meta, body = parse_front_matter(raw)
        html_body, toc = to_html(body)
        meta["id"] = meta.get("id") or fn[:-3]
        meta["body"] = body
        meta["storyHtml"] = html_body
        meta["toc"] = toc
        projects.append(meta)
    return projects


def split_stack(s):
    return [x.strip() for x in re.split(r"[/、]", s or "") if x.strip()]


def human_size(n):
    if not n:
        return "—"
    return f"{n / 1024:.0f} KB" if n >= 1024 else f"{n} B"


def build(facts, projects):
    errors, warnings = [], []
    known = facts.get("projects", {})
    rows = []

    for p in projects:
        pid = p["id"]
        for field in REQUIRED:
            if not p.get(field):
                errors.append(f"{pid}: 缺少 front matter 字段 `{field}`")
        if p.get("docStatus") not in VALID_STATUS:
            errors.append(f"{pid}: docStatus 只能是 {'/'.join(VALID_STATUS)}，当前是 {p.get('docStatus')!r}")
        if p.get("category") not in CATEGORY_ORDER:
            errors.append(f"{pid}: category {p.get('category')!r} 不在分类表里")
        if pid not in known:
            errors.append(f"{pid}: data/github.json 里没有这个仓库，检查 PROJECTS 列表")
        if pid in known and known[pid].get("error"):
            warnings.append(f"{pid}: 同步时出错（{known[pid]['error']}），事实字段会是空的")

        f = known.get(pid, {})
        if p.get("docStatus") == "full" and not f.get("docCount"):
            warnings.append(f"{pid}: 标了「记录完整」但仓库里没扫到 docs 文档")
        if p.get("docStatus") == "missing" and f.get("docCount"):
            warnings.append(f"{pid}: 标了「缺记录」但仓库里扫到 {f['docCount']} 份文档")

        rows.append({"p": p, "f": f, "order_key": (f.get("last") or "", f.get("commits") or 0)})

    rows.sort(key=lambda r: r["order_key"], reverse=True)

    list_items, details = [], {}
    for idx, row in enumerate(rows):
        p, f = row["p"], row["f"]
        pid = p["id"]
        prev_row = rows[idx - 1] if idx > 0 else None
        next_row = rows[idx + 1] if idx + 1 < len(rows) else None
        docs = [{"path": d["path"], "size": d.get("size", 0), "sizeText": human_size(d.get("size", 0))}
                for d in f.get("docs", [])]
        item = {
            "id": pid,
            "name": p["name"],
            "tagline": p.get("tagline", ""),
            "category": p["category"],
            "stack": split_stack(p.get("stack")),
            "repo": f.get("url", f"https://github.com/larkerdev/{pid}"),
            "site": f.get("site", ""),
            "commits": f.get("commits", 0),
            "files": f.get("files", 0),
            "first": f.get("first") or "",
            "last": f.get("last") or "",
            "docStatus": p["docStatus"],
            "docNote": p.get("docNote", ""),
            "docCount": f.get("docCount", 0),
            "detail": f"data/projects/{pid}.json",
        }
        list_items.append(item)
        details[pid] = {
            **{k: item[k] for k in ("id", "name", "tagline", "category", "stack", "repo", "site",
                                    "commits", "files", "first", "last", "docStatus", "docNote", "docCount")},
            "facts": {
                "first": item["first"], "last": item["last"], "commits": item["commits"],
                "files": item["files"], "docCount": item["docCount"],
                "docStatus": item["docStatus"], "docNote": item["docNote"],
            },
            "story": {
                "html": p["storyHtml"],
                "toc": [{"id": hid, "text": text} for hid, text in p["toc"]],
                "chars": len(re.sub(r"\s+", "", p["body"])),
            },
            "docs": docs,
            "commitsList": f.get("recent", []),
            "neighbors": {
                "prev": {"id": prev_row["p"]["id"], "name": prev_row["p"]["name"]} if prev_row else None,
                "next": {"id": next_row["p"]["id"], "name": next_row["p"]["name"]} if next_row else None,
            },
        }

    used_cats = [c for c in CATEGORY_ORDER if any(i["category"] == c for i in list_items)]
    stats = {
        "projects": len(list_items),
        "full": sum(1 for i in list_items if i["docStatus"] == "full"),
        "partial": sum(1 for i in list_items if i["docStatus"] == "partial"),
        "missing": sum(1 for i in list_items if i["docStatus"] == "missing"),
        "commits": sum(i["commits"] for i in list_items),
        "files": sum(i["files"] for i in list_items),
        "docs": sum(i["docCount"] for i in list_items),
    }
    generated = facts.get("generatedAt", "")

    meta = {
        "owner": facts.get("owner", siteconfig.get("source.owner")),
        "site": siteconfig.get("site"),
        "generatedAt": generated,
        "stats": stats,
        "categories": ["全部"] + used_cats,
    }
    listing = {
        "generatedAt": generated,
        "count": len(list_items),
        "stats": stats,
        "categories": ["全部"] + used_cats,
        "projects": list_items,
    }
    for pid, d in details.items():
        d["generatedAt"] = generated
    return meta, listing, details, errors, warnings


def write(meta, listing, details):
    json.dump(meta, open(OUT_META, "w"), ensure_ascii=False, indent=1)
    json.dump(listing, open(OUT_LIST, "w"), ensure_ascii=False, indent=1)
    os.makedirs(OUT_DETAIL, exist_ok=True)
    for fn in os.listdir(OUT_DETAIL):
        if fn.endswith(".json") and fn[:-5] not in details:
            os.remove(os.path.join(OUT_DETAIL, fn))
    for pid, d in details.items():
        json.dump(d, open(os.path.join(OUT_DETAIL, pid + ".json"), "w"), ensure_ascii=False, indent=1)


def write_ledger(listing):
    rows = listing["projects"]
    by = {k: [i for i in rows if i["docStatus"] == k] for k in VALID_STATUS}
    lines = ["# 资料完整度清单", "",
             f"> 自动生成于 {listing['generatedAt']}，请勿手改；改 `docs/projects/*.md` 的 `docStatus` 后重新跑 `build_data.py`。", "",
             f"共 {listing['count']} 个项目：记录完整 {len(by['full'])}、有文档 {len(by['partial'])}、缺记录 {len(by['missing'])}。", "",
             "## 一、缺创作记录（无 docs、无 README，过程只能从提交历史反推）", ""]
    if by["missing"]:
        lines += ["| 项目 | 提交数 | 最近更新 | 建议补充 |", "| --- | --- | --- | --- |"]
        for i in by["missing"]:
            lines.append(f"| {i['name']}（`{i['id']}`） | {i['commits']} | {i['last'] or '—'} | {i['docNote']} |")
    else:
        lines.append("无。")

    lines += ["", "## 二、有文档但缺创作过程", ""]
    if by["partial"]:
        lines += ["| 项目 | docs 份数 | 缺什么 |", "| --- | --- | --- |"]
        for i in by["partial"]:
            lines.append(f"| {i['name']}（`{i['id']}`） | {i['docCount']} | {i['docNote']} |")
    else:
        lines.append("无。")

    lines += ["", "## 三、创作记录完整", ""]
    for i in by["full"]:
        lines.append(f"- {i['name']}（`{i['id']}`）：{i['docCount']} 份文档，{i['docNote']}")

    lines += ["", "## 四、未收录的仓库", "",
              "- `tools-team-assignment`：空仓库（0 文件、0 提交），暂不收录。",
              "- `chinese-poetry`：fork 的上游中华古诗词数据库，不进列表。",
              "- `cn-math-taxonomy`：fork 的数学知识图谱数据集，同上。", ""]
    open(os.path.join(ROOT, "docs", "资料完整度清单.md"), "w").write("\n".join(lines))


def main():
    only_check = "--check" in sys.argv
    facts = load_facts()
    projects = load_projects()
    meta, listing, details, errors, warnings = build(facts, projects)

    for w in warnings:
        print("warn:", w)
    if errors:
        print("\n校验失败：")
        for e in errors:
            print("  ✗", e)
        sys.exit(1)

    if only_check:
        print(f"校验通过：{listing['count']} 个项目，{len(details)} 份详情 JSON")
        return

    write(meta, listing, details)
    write_ledger(listing)
    print(f"data: meta.json + projects.json + {len(details)} 份详情 JSON")
    print("统计：" + "、".join(f"{k} {v}" for k, v in listing["stats"].items()))
    print("缺记录：" + (", ".join(i["id"] for i in listing["projects"] if i["docStatus"] == "missing") or "无"))


if __name__ == "__main__":
    main()
