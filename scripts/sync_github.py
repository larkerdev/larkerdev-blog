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
import urllib.error
import urllib.request
import zipfile
import html as htmllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siteconfig  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "repos")
OUT = os.path.join(ROOT, "data", "github.json")
RAW = os.path.join(ROOT, "docs", "raw")
def cache_dir(owner, name):
    """缓存按 owner__name 分目录，避免不同账户的同名仓库互相覆盖。"""
    return os.path.join(CACHE, f"{owner}__{name}")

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


def clone(owner, name):
    d = cache_dir(owner, name)
    if not os.path.isdir(d):
        # 兼容旧缓存：把裸仓库名目录迁移成 owner__name
        legacy = os.path.join(CACHE, name)
        if os.path.isdir(legacy):
            os.rename(legacy, d)
    if os.path.isdir(os.path.join(d, ".git")):
        sh(["git", "fetch", "-q", "--filter=blob:none", "origin"], d)
        sh(["git", "reset", "-q", "--hard", "origin/HEAD"], d)
        return d
    os.makedirs(CACHE, exist_ok=True)
    r = sh(["git", "clone", "--filter=blob:none", "-q",
            f"https://github.com/{owner}/{name}.git", d])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:200])
    return d


def collect(owner, name):
    d = clone(owner, name)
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

    low = {f.lower() for f in files}
    signals = {
        k: any(f == k or f.endswith("/" + k) for f in low)
        for k in ("package.json", "requirements.txt", "pyproject.toml", "index.html",
                  "cname", "dockerfile", "makefile", "gemfile")
    }

    return {
        "repo": f"{owner}/{name}",
        "signals": signals,
        "url": f"https://github.com/{owner}/{name}",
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


def gh_token():
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok
    path = os.path.expanduser("~/.git-credentials")
    if os.path.exists(path):
        m = re.search(r"https://[^:]+:([^@]+)@github\.com", open(path, encoding="utf-8").read())
        if m:
            return m.group(1)
    return ""


def gh(url):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "larkerdev-blog-sync",
        **({"Authorization": f"Bearer {gh_token()}"} if gh_token() else {}),
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def probe(owner, include_forks=False, limit=50):
    """只问 API，不 clone：列出仓库并判断有没有 docs/ 与 README。"""
    rows, page = [], 1
    while len(rows) < limit:
        batch = gh(f"https://api.github.com/users/{owner}/repos?per_page=100&page={page}&sort=pushed&type=owner")
        if not batch:
            break
        for r in batch:
            if r.get("fork") and not include_forks:
                continue
            rows.append({
                "name": r["name"],
                "archived": bool(r.get("archived")),
                "fork": bool(r.get("fork")),
                "size": r.get("size", 0),
                "pushed": (r.get("pushed_at") or "")[:10],
                "lang": r.get("language") or "",
                "desc": r.get("description") or "",
                "stars": r.get("stargazers_count", 0),
                "hasDocs": None,
                "hasReadme": None,
            })
            if len(rows) >= limit:
                break
        if len(batch) < 100:
            break
        page += 1

    from concurrent.futures import ThreadPoolExecutor

    def check(row):
        full = f"{owner}/{row['name']}"
        try:
            gh(f"https://api.github.com/repos/{full}/contents/docs")
            row["hasDocs"] = True
        except urllib.error.HTTPError as e:
            row["hasDocs"] = False if e.code == 404 else None
        except Exception:
            row["hasDocs"] = None
        try:
            gh(f"https://api.github.com/repos/{full}/readme")
            row["hasReadme"] = True
        except urllib.error.HTTPError as e:
            row["hasReadme"] = False if e.code == 404 else None
        except Exception:
            row["hasReadme"] = None

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(check, rows))
    return rows


def parse_args(argv):
    """极简参数解析：--owner、--repo、--all、--list、--limit、--probe…"""
    cfg = siteconfig.load()
    opts = {
        "owner": cfg["source"]["owner"],
        "mode": cfg["source"]["mode"],
        "repos": list(cfg["source"]["repos"]),
        "include_forks": cfg["source"]["includeForks"],
        "limit": cfg["source"]["limit"],
        "archive": bool(cfg["source"].get("archive")),
        "fresh": False,
        "probe": False,
        "repo": "",
    }
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--fresh":
            opts["fresh"] = True
        elif a == "--archive":
            opts["archive"] = True
        elif a == "--probe":
            opts["probe"] = True
        elif a == "--all":
            opts["mode"] = "all"
        elif a == "--list":
            opts["mode"] = "list"
        elif a == "--include-forks":
            opts["include_forks"] = True
        elif a in ("--owner", "--repo", "--limit"):
            i += 1
            if i >= len(argv):
                sys.exit(f"{a} 需要参数")
            if a == "--owner":
                opts["owner"] = argv[i]
            elif a == "--limit":
                opts["limit"] = int(argv[i])
            else:
                opts["repo"] = argv[i]
                opts["mode"] = "repo"
        elif a.startswith("--"):
            sys.exit(f"未知参数 {a}")
        else:
            opts["repos"].append(a)
        i += 1
    return opts


def probe_main(opts):
    rows = probe(opts["owner"], opts["include_forks"], opts["limit"])
    print(f"{'仓库':<28}{'docs':<6}{'README':<8}{'提交日':<12}{'KB':>7}")
    for r in rows:
        docs = "有" if r["hasDocs"] else ("无" if r["hasDocs"] is False else "?")
        readme = "有" if r["hasReadme"] else ("无" if r["hasReadme"] is False else "?")
        print(f"{r['name']:<28}{docs:<6}{readme:<8}{r['pushed']:<12}{r['size']:>7}")
    only_readme = [r["name"] for r in rows if r["hasDocs"] is False and r["hasReadme"]]
    no_doc = [r["name"] for r in rows if r["hasDocs"] is False and not r["hasReadme"]]
    print(f"\n共 {len(rows)} 个仓库；有 docs/ {sum(1 for r in rows if r['hasDocs'])} 个"
          f"；只有 README {len(only_readme)} 个；都没有 {len(no_doc)} 个")
    if only_readme:
        print("只有 README：" + "、".join(only_readme))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(os.path.join(ROOT, ".cache", "probe.json"), "w") as f:
        json.dump({"owner": opts["owner"], "repos": rows}, f, ensure_ascii=False, indent=1)


def main():
    opts = parse_args(sys.argv[1:])
    if opts["probe"]:
        probe_main(opts)
        return

    if opts["fresh"] and os.path.isdir(CACHE):
        shutil.rmtree(CACHE)

    owner = opts["owner"]
    if opts["mode"] == "repo":
        if "/" not in opts["repo"]:
            sys.exit("--repo 需要 owner/name 形式")
        owner, name = opts["repo"].split("/", 1)
        targets = [name]
    elif opts["mode"] == "all":
        targets = [r["name"] for r in probe(owner, opts["include_forks"], opts["limit"])
                   if not r["archived"]]
    else:
        targets = opts["repos"]

    if not targets:
        sys.exit("没有要同步的仓库：检查 site.config.json 里的 source.mode / repos")

    print(f"同步 {owner} 的 {len(targets)} 个仓库，模式 {opts['mode']}")
    data = {}
    for name in targets:
        try:
            d = clone(owner, name)
            data[name] = collect(owner, name)
            if opts["archive"]:
                n = archive(name, d)
                print(f"  archive {name}: {n} files")
            s = data[name]
            print(f"{name:<24} commits={s['commits']:>4} docs={s['docCount']:>3} {s['first']} → {s['last']}")
        except Exception as e:
            print(f"!! {name}: {e}")
            data[name] = {"repo": f"{owner}/{name}", "error": str(e)}

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"owner": owner, "generatedAt": subprocess.run(
        ["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip(),
        "projects": data}, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(f"\n→ {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
