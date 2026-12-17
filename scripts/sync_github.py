#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 GitHub（larkerdev）同步项目事实 + 各仓库 docs 创作记录。

用法：
    python3 scripts/sync_github.py            # 增量同步，跳过已克隆仓库
    python3 scripts/sync_github.py --fresh    # 删除缓存重新克隆
    python3 scripts/sync_github.py --archive  # 额外把 docs 正文抽取到 docs/raw/

产出：
    data/github.json        项目事实（提交数、首末提交、文件数、docs 清单、站点域名）
    docs/raw/<repo>__*.txt  docs 原文抽取（--archive 时）
"""
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
import html as htmllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "repos")
OUT = os.path.join(ROOT, "data", "github.json")
RAW = os.path.join(ROOT, "docs", "raw")
OWNER = "larkerdev"

# 博客收录的项目（fork 仓库、空仓库不收录，说明见 docs/资料完整度清单.md）
PROJECTS = [
    "xiaozhao2027", "gongwuyuan2027", "K12Ace", "k12-family-study-nav", "diandian-games",
    "baby-food-calendar", "art-class-wall", "tools-banpei", "tools-class-star", "tools-clock",
    "tools-resource-collect", "poetry-of-china", "poetry-of-china-preview",
    "design.ai-web", "design.qifuyizhan", "demo_sjz2025", "larkerdev.github.io",
]

TEXT_EXT = (".md", ".txt", ".docx", ".html")


def sh(args, cwd=None, timeout=300):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    xml = xml.replace("</w:p>", "\n").replace("</w:tr>", "\n")
    return htmllib.unescape(re.sub(r"<[^>]+>", "", xml))


def html_text(path):
    raw = open(path, encoding="utf-8", errors="ignore").read()
    raw = re.sub(r"<(script|style|svg|head)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    return htmllib.unescape(re.sub(r"<[^>]+>", "\n", raw))


def clone(name):
    d = os.path.join(CACHE, name)
    if os.path.isdir(os.path.join(d, ".git")):
        sh(["git", "fetch", "-q", "--filter=blob:none", "origin"], d)
        sh(["git", "reset", "-q", "--hard", "origin/HEAD"], d)
        return d
    os.makedirs(CACHE, exist_ok=True)
    r = sh(["git", "clone", "--filter=blob:none", "-q",
            f"https://github.com/{OWNER}/{name}.git", d])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:200])
    return d


def collect(name):
    d = clone(name)
    files = [f for f in sh(["git", "-c", "core.quotepath=false", "ls-tree", "-r", "HEAD", "--name-only"], d).stdout.splitlines() if f]
    log = sh(["git", "log", "--format=%ad|%s", "--date=short", "--no-merges"], d).stdout.strip().splitlines()

    docs = []
    for f in files:
        low = f.lower()
        if not low.endswith(TEXT_EXT):
            continue
        in_docs = bool(re.search(r"(^|/)docs?/", low))
        base = os.path.basename(low)
        is_doc_name = bool(re.search(r"readme|changelog|change|update|说明|规范|记录|过程|设计|方案|评审|计划|部署", base))
        # 只认真正的文档：docs/ 下的 md/txt/docx，或 docs/ 下带文档语义的 html，或根目录的 README / CHANGELOG / 说明类文件
        if in_docs:
            is_doc = low.endswith((".md", ".txt", ".docx")) or (low.endswith(".html") and is_doc_name)
        else:
            is_doc = "/" not in f and low.endswith((".md", ".txt", ".docx")) and is_doc_name
        if not is_doc:
            continue
        p = os.path.join(d, f)
        docs.append({"path": f, "size": os.path.getsize(p) if os.path.exists(p) else 0})

    cname = ""
    cp = os.path.join(d, "CNAME")
    if os.path.exists(cp):
        cname = open(cp, encoding="utf-8", errors="ignore").read().strip()

    return {
        "repo": f"{OWNER}/{name}",
        "url": f"https://github.com/{OWNER}/{name}",
        "files": len(files),
        "commits": len(log),
        "first": log[-1].split("|")[0] if log else None,
        "last": log[0].split("|")[0] if log else None,
        "recent": [{"date": l.split("|")[0], "subject": l.split("|", 1)[1] if "|" in l else ""} for l in log[:8]],
        "hasDocsDir": any(f.lower().startswith("docs/") for f in files),
        "docs": docs[:40],
        "docCount": len(docs),
        "site": f"https://{cname}" if cname and "." in cname else "",
        "hasReadme": any(f.lower().startswith("readme") and "/" not in f for f in files),
    }


def archive(name, d):
    """把仓库里的 docs 正文抽成纯文本，按项目归档到 docs/raw/<repo>/。"""
    outdir = os.path.join(RAW, name)
    os.makedirs(outdir, exist_ok=True)
    count = 0
    for root, _, fs in os.walk(d):
        if "/.git" in root:
            continue
        for fn in fs:
            ext = fn.rsplit(".", 1)[-1].lower()
            if ext not in ("md", "docx", "html", "txt"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, d)
            in_docs = re.search(r"(^|/)docs?/", rel)
            is_root_doc = "/" not in rel and re.match(r"(?i)(readme|changelog|change|update)", fn)
            if not (in_docs or is_root_doc):
                continue
            if os.path.getsize(p) > 4_000_000:
                continue
            try:
                txt = docx_text(p) if ext == "docx" else html_text(p) if ext == "html" else open(p, encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            txt = re.sub(r"[ \t]+\n", "\n", txt).strip()
            if len(txt) < 60:
                continue
            safe = rel.replace("/", "__").rsplit(".", 1)[0] + ".txt"
            open(os.path.join(outdir, safe), "w").write(txt)
            count += 1
    return count


def main():
    fresh = "--fresh" in sys.argv
    do_archive = "--archive" in sys.argv
    if fresh and os.path.isdir(CACHE):
        shutil.rmtree(CACHE)

    data = {}
    for name in PROJECTS:
        try:
            d = clone(name)
            data[name] = collect(name)
            if do_archive:
                n = archive(name, d)
                print(f"  archive {name}: {n} files")
            s = data[name]
            print(f"{name:<24} commits={s['commits']:>4} docs={s['docCount']:>3} {s['first']} → {s['last']}")
        except Exception as e:
            print(f"!! {name}: {e}")
            data[name] = {"repo": f"{OWNER}/{name}", "error": str(e)}

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"owner": OWNER, "generatedAt": subprocess.run(
        ["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip(),
        "projects": data}, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(f"\n→ {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
