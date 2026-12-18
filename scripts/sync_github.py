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
import time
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
    # macOS：git 把令牌存在钥匙串里，不在环境变量也不在 ~/.git-credentials
    if sys.platform == "darwin":
        try:
            r = subprocess.run(
                ["git", "credential-osxkeychain", "get"],
                input="protocol=https\nhost=github.com\n\n",
                capture_output=True, text=True, timeout=8,
            )
            m = re.search(r"^password=(.+)$", r.stdout or "", re.M)
            if m and m.group(1).strip():
                return m.group(1).strip()
        except Exception:
            pass
    # 也可能是分账户存的（git credential-store --file=~/.git-credentials-xxx）
    import glob
    for path in sorted(glob.glob(os.path.expanduser("~/.git-credentials*"))):
        try:
            m = re.search(r"https://[^:]+:([^@]+)@github\.com", open(path, encoding="utf-8").read())
        except OSError:
            continue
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


def parse_spec(spec, default_owner=""):
    """把各种写法归一成 (owner, name)。

    支持：https://github.com/o/n、https://github.com/o/n.git、.../o/n/tree/main、
          git@github.com:o/n.git、o/n、裸仓库名（需 default_owner）。
    """
    s = (spec or "").strip()
    if not s or s.startswith("#"):
        return None
    s = s.rstrip("/")
    if s.endswith(".git"):
        s = s[:-4]
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+)", s)
    if m:
        return m.group(1), m.group(2)
    # 只有「o/n」这种裸写法才走到这里；带协议或 git@ 却匹配不上的，说明链接本身写残了
    if "/" in s and "://" not in s and not s.startswith("git@") and "github.com" not in s:
        o, n = s.split("/", 1)
        if o and n:
            return o, n.split("/")[0]
    return (default_owner, s) if default_owner else None


def list_names(owner, include_forks=False, limit=200):
    """只要清单，不做 docs/README 检查：一次分页请求就够，用于「刷新清单」。"""
    out, page = [], 1
    while len(out) < limit:
        batch = gh(f"https://api.github.com/users/{owner}/repos?per_page=100&page={page}"
                   f"&sort=pushed&type=owner")
        if not batch:
            break
        for r in batch:
            if r.get("fork") and not include_forks:
                continue
            out.append({
                "name": r["name"],
                "full": f"{owner}/{r['name']}",
                "fork": bool(r.get("fork")),
                "archived": bool(r.get("archived")),
                "size": r.get("size", 0),
                "pushed": (r.get("pushed_at") or "")[:10],
                "desc": r.get("description") or "",
                "lang": r.get("language") or "",
            })
            if len(out) >= limit:
                break
        if len(batch) < 100:
            break
        page += 1
    return out


def probe_repos(specs, include_forks=False):
    """按仓库清单探测（不 clone）：支持跨账户。"""
    from concurrent.futures import ThreadPoolExecutor

    rows, seen = [], set()
    for spec in specs:
        got = parse_spec(spec)
        if not got or got in seen:
            continue
        seen.add(got)
        owner, name = got
        try:
            r = gh(f"https://api.github.com/repos/{owner}/{name}")
        except Exception as e:
            rows.append({"name": name, "full": f"{owner}/{name}", "error": str(e),
                         "hasDocs": None, "hasReadme": None, "size": 0, "pushed": "", "desc": ""})
            continue
        rows.append({
            "name": r.get("name") or name,
            "full": f"{r.get('owner', {}).get('login', owner)}/{r.get('name', name)}",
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

    def check(row):
        full = row["full"]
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
                "full": f"{owner}/{r['name']}",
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
    """极简参数解析：--owner / --url / --repo / --all / --list / --limit / --probe…"""
    cfg = siteconfig.load()
    src = cfg["source"]
    opts = {
        "owner": src["owner"],
        "mode": src["mode"],                    # account | url
        "scope": src["scope"],                  # all | list（account 模式）
        "repos": list(src["repos"]),
        "urls": list(src.get("urls") or []),
        "include_forks": src["includeForks"],
        "limit": src["limit"],
        "archive": bool(src.get("archive")),
        "fresh": False,
        "merge": src.get("merge") or "replace",   # replace | update | append
        "probe": False,
        "names": False,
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
        elif a == "--merge":
            i += 1
            if i >= len(argv):
                sys.exit("--merge 需要参数：replace / update / append")
            opts["merge"] = argv[i]
        elif a == "--names":
            opts["names"] = True
        elif a == "--all":
            opts["mode"], opts["scope"] = "account", "all"
        elif a == "--list":
            opts["mode"], opts["scope"] = "account", "list"
        elif a == "--include-forks":
            opts["include_forks"] = True
        elif a in ("--owner", "--repo", "--url", "--limit"):
            i += 1
            if i >= len(argv):
                sys.exit(f"{a} 需要参数")
            if a == "--owner":
                opts["owner"] = argv[i]
            elif a == "--limit":
                opts["limit"] = int(argv[i])
            elif a == "--url":
                opts["urls"].append(argv[i])
                opts["mode"] = "url"
            else:
                opts["repo"] = argv[i]
                opts["urls"] = [argv[i]]
                opts["mode"] = "url"
        elif a.startswith("--"):
            sys.exit(f"未知参数 {a}")
        elif "github.com" in a or a.count("/") == 1:
            opts["urls"].append(a)
            opts["mode"] = "url"
        else:
            opts["repos"].append(a)
        i += 1
    return opts


def probe_sig(opts):
    """给这轮探测打个指纹：模式或仓库集合一变，旧的探测结果就不该再显示。

    一律按解析后的 owner/name 归一：带不带 .git、末尾斜杠、重复粘贴同一个地址，
    都算同一套仓库——否则前端和后端算出来的指纹对不上，结果就被误判成过期藏起来。
    """
    if opts["mode"] == "url":
        items = [x.strip() for x in (opts["urls"] or opts["repos"]) if x.strip()]
        keys = sorted({"%s/%s" % t for t in (parse_spec(x) for x in items) if t})
        return "url:" + ",".join(keys)
    if opts["scope"] == "all":
        return f"account:{opts['owner']}:all"
    return f"account:{opts['owner']}:list:" + ",".join(sorted(opts["repos"]))


def probe_main(opts):
    if opts["mode"] == "url":
        rows = probe_repos(opts["urls"] or opts["repos"])
    else:
        rows = probe(opts["owner"], opts["include_forks"], opts["limit"])
    print(f"{'仓库':<28}{'docs':<6}{'README':<8}{'提交日':<12}{'KB':>7}")
    for r in rows:
        docs = "有" if r["hasDocs"] else ("无" if r["hasDocs"] is False else "?")
        readme = "有" if r["hasReadme"] else ("无" if r["hasReadme"] is False else "?")
        label = r.get("full") or r["name"]
        print(f"{label:<40}{docs:<6}{readme:<8}{r['pushed']:<12}{r['size']:>7}")
    only_readme = [r["name"] for r in rows if r["hasDocs"] is False and r["hasReadme"]]
    no_doc = [r["name"] for r in rows if r["hasDocs"] is False and not r["hasReadme"]]
    print(f"\n共 {len(rows)} 个仓库；有 docs/ {sum(1 for r in rows if r['hasDocs'])} 个"
          f"；只有 README {len(only_readme)} 个；都没有 {len(no_doc)} 个")
    if only_readme:
        print("只有 README：" + "、".join(only_readme))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(os.path.join(ROOT, ".cache", "probe.json"), "w") as f:
        json.dump({"owner": opts["owner"], "mode": opts["mode"], "sig": probe_sig(opts),
                   "repos": rows}, f, ensure_ascii=False, indent=1)


def names_main(opts):
    rows = list_names(opts["owner"], opts["include_forks"], max(opts["limit"], 200))
    payload = {"owner": opts["owner"], "fetchedAt": time.strftime("%Y-%m-%d %H:%M"),
               "repos": rows}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(os.path.join(ROOT, ".cache", "account.json"), "w") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(f"{opts['owner']}：{len(rows)} 个仓库（不含 fork 时已过滤）")


def merge_projects(old, data, mode, now_sources):
    """把这次抓到的结果并进旧数据。

    replace：只留这次的；update：同名覆盖、其余保留；append：只补旧的里面没有的
    （append 的过滤已在 main 里做，这里同样只做「不覆盖已有」）。
    """
    old = old or {}
    if mode == "replace":
        projects, sources = dict(data), list(now_sources)
    else:
        projects = dict(old.get("projects") or {})
        if mode == "append":
            for k, v in data.items():
                projects.setdefault(k, v)
        else:
            projects.update(data)
        sources = sorted(set(old.get("sources") or []) | set(now_sources))
    owners = sorted({s.split("/")[0] for s in sources if "/" in s})
    return {"owner": owners[0] if len(owners) == 1 else "", "sources": sources, "projects": projects}


def main():
    opts = parse_args(sys.argv[1:])
    if opts["names"]:
        names_main(opts)
        return
    if opts["probe"]:
        probe_main(opts)
        return

    if opts["fresh"] and os.path.isdir(CACHE):
        shutil.rmtree(CACHE)

    owner = opts["owner"]
    targets = []                                # [(owner, name)]
    if opts["mode"] == "url":
        for spec in opts["urls"]:
            got = parse_spec(spec, owner)
            if got:
                targets.append(got)
    elif opts["scope"] == "all":
        targets = [(owner, r["name"]) for r in probe(owner, opts["include_forks"], opts["limit"])
                   if not r["archived"]]
    else:
        targets = [(owner, n) for n in opts["repos"]]

    # 去重，保持粘贴顺序
    seen, uniq = set(), []
    for o, n in targets:
        if (o, n) not in seen:
            seen.add((o, n))
            uniq.append((o, n))
    targets = uniq

    if not targets:
        sys.exit("没有要同步的仓库：检查 site.config.json 里的 source.mode / repos / urls")

    owners = sorted({o for o, _ in targets})
    merge = opts["merge"] if opts["merge"] in siteconfig.VALID_MERGES else "replace"
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding="utf-8"))
        except ValueError:
            old = {}
    old_projects = old.get("projects") or {}
    old_sources = old.get("sources") or []

    # 先按「完整清单」定 key，再做追加过滤——过滤会改变重名判断，顺序不能反
    keys = {}
    for o, name in targets:
        keys[(o, name)] = name if sum(1 for _, n in targets if n == name) == 1 else f"{o}__{name}"

    if merge == "append":
        skipped = [t for t in targets if keys[t] in old_projects]
        targets = [t for t in targets if keys[t] not in old_projects]
        if skipped:
            print(f"追加模式：跳过已收录的 {len(skipped)} 个仓库（"
                  + "、".join(f"{o}/{n}" for o, n in skipped[:5])
                  + ("…" if len(skipped) > 5 else "") + "）")
        if not targets:
            print("没有新仓库要追加，data/github.json 保持原样")
            return

    print(f"同步 {len(targets)} 个仓库，模式 {opts['mode']}，写入方式 "
          f"{siteconfig.MERGE_LABEL.get(merge, merge)}"
          + (f"，账户 {'、'.join(owners)}" if len(owners) <= 3 else f"，{len(owners)} 个账户"))
    data = {}
    for o, name in targets:
        key = keys[(o, name)]
        try:
            d = clone(o, name)
            data[key] = collect(o, name)
            if opts["archive"]:
                n = archive(name, d)
                print(f"  archive {o}/{name}: {n} files")
            s = data[key]
            print(f"{o + '/' + name:<34} commits={s['commits']:>4} docs={s['docCount']:>3} {s['first']} → {s['last']}")
        except Exception as e:
            print(f"!! {o}/{name}: {e}")
            data[key] = {"repo": f"{o}/{name}", "error": str(e)}

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    # 覆盖是破坏性写入：先留一份旧的，误操作还能捡回来
    if merge == "replace" and old_projects and os.path.exists(OUT):
        bak = os.path.join(ROOT, ".cache", "github.bak.json")
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        shutil.copy2(OUT, bak)
        print(f"覆盖前已备份现有 {len(old_projects)} 个仓库 → {os.path.relpath(bak, ROOT)}")

    now_sources = ["%s/%s" % t for t in targets]
    merged = merge_projects(old, data, merge, now_sources)
    merged["generatedAt"] = subprocess.run(["date", "+%Y-%m-%d %H:%M"],
                                           capture_output=True, text=True).stdout.strip()
    json.dump(merged, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(f"\n→ {os.path.relpath(OUT, ROOT)}（共 {len(merged['projects'])} 个仓库）")


if __name__ == "__main__":
    main()
