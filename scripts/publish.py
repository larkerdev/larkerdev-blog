#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把当前（admin 分支的）构建产物单向发布到 main 分支。

main 分支只放产物：根目录就是站点根，GitHub Pages 直接从这里发布。
admin 分支只放源码与内容。两边不做 merge，发布 = 覆盖。

用法：
    python3 scripts/publish.py --dry-run     # 只报告会新增/修改/删除什么
    python3 scripts/publish.py               # 提交并推送 main
    python3 scripts/publish.py --no-push     # 提交到本地 main，不推送
    python3 scripts/publish.py --yes         # 跳过确认
"""
import datetime
import fnmatch
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 白名单：只有这些会进 main（目录结尾带 /，表示整棵子树）
INCLUDE = [
    "index.html",
    "about.html",
    "404.html",
    "robots.txt",
    "sitemap.xml",
    ".nojekyll",
    "p/",
    "live/",
    "spa/",
    "data/",
    "assets/",
]

# 这些虽然落在白名单目录里，但不该发布
EXCLUDE = [
    "*.pyc",
    "__pycache__/",
    ".DS_Store",
    ".cache/",
]

MAIN_README = """# {repo}

这个分支只放**发布产物**：根目录就是站点根，GitHub Pages 直接从这里发布。

源码、内容整理稿、抓取与构建脚本都在 [`admin`](../tree/admin) 分支，日常改动请去那边，本站不手改。

- 站点：<https://{pages}>
- 最近发布：{stamp}
"""


def sh(args, cwd=None, check=True, capture=True):
    r = subprocess.run(args, cwd=cwd, capture_output=capture, text=True)
    if check and r.returncode != 0:
        sys.exit(f"命令失败：{' '.join(args)}\n{r.stdout}\n{r.stderr}")
    return r


def git(*args, cwd=ROOT, **kw):
    return sh(["git", *args], cwd=cwd, **kw)


def included(rel):
    """rel 相对仓库根，返回是否该发布。"""
    top = rel.split("/")[0] + ("/" if "/" in rel else "")
    ok = any(rel == inc or rel.startswith(inc) or top == inc for inc in INCLUDE)
    if not ok:
        return False
    for pat in EXCLUDE:
        if pat.endswith("/"):
            if pat in rel or rel.startswith(pat):
                return False
        elif fnmatch.fnmatch(os.path.basename(rel), pat):
            return False
    return True


def collect_files():
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT)
        if rel_dir == ".":
            rel_dir = ""
        # 跳过不该进产物的顶层目录，省得白遍历
        dirnames[:] = [d for d in dirnames if not d.startswith(".git") and d not in (".cache", "__pycache__")]
        for name in filenames:
            rel = os.path.join(rel_dir, name) if rel_dir else name
            if ".git" in rel.split("/"):
                continue
            if included(rel):
                out.append(rel)
    return sorted(out)


def main():
    dry = "--dry-run" in sys.argv
    no_push = "--no-push" in sys.argv
    assume_yes = "--yes" in sys.argv
    branch = "main"

    # 产物齐了才发布，否则 main 会出现半套页面
    for must in ("index.html", "about.html", "live/index.html", "data/projects.json"):
        if not os.path.exists(os.path.join(ROOT, must)):
            sys.exit(f"缺少 {must}，先跑 build_data.py / build_static.py / mirror_live.py")

    # 发布前的两道门禁：数据自洽 + live/spa 一致
    if "--skip-checks" not in sys.argv:
        for name, args in (("数据校验", ["scripts/build_data.py", "--check"]),
                           ("镜像一致性", ["scripts/mirror_live.py", "--check"])):
            r = subprocess.run(["python3", *args], cwd=ROOT, capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit(f"{name}失败，已中止发布：\n{(r.stdout + r.stderr).strip()}\n"
                         "确认无误可加 --skip-checks 跳过")

    files = collect_files()
    if not files:
        sys.exit("没有可发布的文件")

    remote = git("remote", "get-url", "origin", check=False).stdout.strip()
    pages = "（未识别远端）"
    m = remote.split("github.com")[-1].lstrip(":/").removesuffix(".git")
    if "/" in m:
        owner, repo = m.split("/", 1)
        pages = f"{owner}.github.io/{repo}"

    # main 只有远端有（或本地从没建过）时，先拉下来再发布，别直接报「无法检出 main」
    if git("rev-parse", "--verify", "--quiet", branch, check=False).returncode != 0:
        git("fetch", "origin", f"{branch}:refs/remotes/origin/{branch}", check=False)
        git("branch", branch, f"origin/{branch}", check=False)

    tmp = tempfile.mkdtemp(prefix="publish-")
    worktree = os.path.join(tmp, "site")
    added_worktree = False
    try:
        r = git("worktree", "add", worktree, branch, check=False)
        if r.returncode != 0:
            sys.exit(f"无法检出 {branch}：{r.stderr.strip()}")
        added_worktree = True

        # 清空工作区（保留 .git），保证删除的页面也会从 main 消失
        for name in os.listdir(worktree):
            if name == ".git":
                continue
            path = os.path.join(worktree, name)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)

        for rel in files:
            dst = os.path.join(worktree, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(ROOT, rel), dst)

        with open(os.path.join(worktree, "README.md"), "w", encoding="utf-8") as f:
            f.write(MAIN_README.format(
                repo=m, pages=pages,
                stamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))

        git("add", "-A", cwd=worktree)
        stat = git("diff", "--cached", "--stat", cwd=worktree).stdout.strip()
        changes = git("diff", "--cached", "--name-status", cwd=worktree).stdout.strip()

        if not stat:
            print("没有变化，main 已是最新。")
            return
        if dry:
            print(f"[dry-run] 将发布 {len(files)} 个文件到 {branch}：\n")
            print(changes)
            print()
            print(stat)
            print("\n加 --dry-run 之外不传参即真正发布。")
            return

        if not assume_yes:
            print(changes)
            print()
            print(stat)
            if input("\n确认发布到 main？[y/N] ").strip().lower() not in ("y", "yes"):
                print("已取消。")
                return

        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        git("commit", "-q", "-m", f"publish: {stamp}", cwd=worktree)
        print(f"已提交：{git('log', '--oneline', '-1', cwd=worktree).stdout.strip()}")
        if no_push:
            print("按 --no-push 未推送。")
        else:
            git("push", "origin", branch, cwd=worktree)
            print(f"已推送 origin/{branch}")
    finally:
        if added_worktree:
            git("worktree", "remove", "--force", worktree, check=False)
        shutil.rmtree(tmp, ignore_errors=True)
        git("worktree", "prune", check=False)


if __name__ == "__main__":
    main()
