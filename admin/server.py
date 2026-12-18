#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地管理端：只监听 127.0.0.1，不上线、不做登录。

启动：
    python3 admin/server.py            # http://127.0.0.1:8800/admin/
    python3 admin/server.py --port 8899

能力：
    读/写 site.config.json；试抓（只探测不 clone）；跑同步 / 生成数据 / 构建 / 镜像 / 发布；
    实时回显命令输出；查看 git 与数据状态。
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "admin", "ui")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "admin"))

import siteconfig  # noqa: E402
import sync_github  # noqa: E402
import scaffold  # noqa: E402
from jobs import MANAGER, load_history  # noqa: E402

PORT = 8800
STARTED_AT = time.strftime("%Y-%m-%d %H:%M:%S")


def load_jobs():
    """按动作名取最近一次结果，给「运行」页标注每步上次跑成什么样。"""
    latest = {}
    for item in load_history():
        latest[item.get("name") or "?"] = item
    return latest


def story_path(pid):
    """整理稿只认 docs/projects/<id>.md，id 先过白名单。"""
    if not pid or "/" in pid or "\\" in pid or pid.startswith("."):
        return None
    known = {i["id"] for i in scaffold.plan()}
    if pid not in known:
        return None
    return os.path.join(ROOT, "docs", "projects", pid + ".md")


def ui_hash():
    h = hashlib.sha1()
    try:
        for name in sorted(os.listdir(UI)):
            fp = os.path.join(UI, name)
            if os.path.isfile(fp):
                st = os.stat(fp)
                h.update(f"{name}:{st.st_size}:{int(st.st_mtime)}".encode())
    except OSError:
        return ""
    return h.hexdigest()[:8]


PUBLIC_PREFIXES = ("/assets/", "/data/", "/p/", "/live/", "/spa/")
PUBLIC_FILES = ("/index.html", "/about.html")

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
}

# 动作 → 命令。参数不从这里散出去，统一由 site.config.json 决定。
ACTIONS = {
    "sync": ["scripts/sync_github.py"],
    "sync-fresh": ["scripts/sync_github.py", "--fresh"],
    "probe": ["scripts/sync_github.py", "--probe"],
    "data": ["scripts/build_data.py"],
    "data-check": ["scripts/build_data.py", "--check"],
    "static": ["scripts/build_static.py"],
    "mirror": ["scripts/mirror_live.py"],
    "publish-dry": ["scripts/publish.py", "--dry-run"],
    "publish": ["scripts/publish.py", "--yes"],
}


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def state():
    cfg = siteconfig.load()
    branch = git("branch", "--show-current")
    dirty = git("status", "--porcelain")
    meta_path = os.path.join(ROOT, "data", "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        try:
            meta = json.load(open(meta_path, encoding="utf-8"))
        except ValueError:
            meta = {}
    probe_path = os.path.join(ROOT, ".cache", "probe.json")
    probe = None
    if os.path.exists(probe_path):
        try:
            probe = json.load(open(probe_path, encoding="utf-8"))
        except ValueError:
            probe = None
    return {
        "config": cfg,
        "git": {
            "branch": branch,
            "dirty": len(dirty.splitlines()) if dirty else 0,
            "last": git("log", "--oneline", "-1"),
        },
        "stats": meta.get("stats") or {},
        "generatedAt": meta.get("generatedAt") or "",
        "probe": probe,
        "scaffold": {i["id"]: {k: v for k, v in i.items() if not k.startswith("_")}
                     for i in scaffold.plan()} if os.path.exists(os.path.join(ROOT, "data", "github.json")) else {},
        "job": MANAGER.current.snapshot(0) if MANAGER.current else None,
        "jobs": load_jobs(),
        "server": {"startedAt": STARTED_AT, "pid": os.getpid(), "uiHash": ui_hash(), "port": PORT},
    }


def build_cmd(action):
    """把一个动作翻译成命令行；返回 (cmd, 错误信息)。全流程也会用它。"""
    if action not in ACTIONS:
        return None, f"未知动作 {action}"
    cfg = siteconfig.load()
    cmd = list(ACTIONS[action])
    if action == "probe":
        # 先清掉上一次的探测结果：宁可空着，也不要让人看到过期数据
        try:
            os.remove(os.path.join(ROOT, ".cache", "probe.json"))
        except OSError:
            pass

    if action in ("sync", "sync-fresh", "probe"):
        src = cfg["source"]
        cmd += ["--limit", str(src["limit"])]
        if src.get("includeForks"):
            cmd.append("--include-forks")
        if src.get("mode") == "url":
            urls = [u for u in (src.get("urls") or []) if u.strip()]
            if not urls:
                return None, "还没有仓库链接：在「按仓库链接」里填 github 地址（可多行）"
            for u in urls:
                cmd += ["--url", u]
        else:
            if not (src.get("owner") or "").strip():
                return None, "还没有 GitHub 账户：在「按账户」里填用户名"
            cmd += ["--owner", src["owner"]]
            if src.get("scope") == "all":
                cmd.append("--all")
        if action == "sync":
            cmd += ["--merge", src.get("merge") or "replace"]
            if src.get("archive"):
                cmd.append("--archive")
    if action == "publish" and not cfg["build"].get("autoPush", False):
        cmd.append("--no-push")
    return cmd, None


def run_action(action):
    if action == "pipeline":
        steps = []
        order = [("sync", "同步仓库"), ("data", "生成数据"),
                 ("static", "构建静态版"), ("mirror", "镜像 spa"), ("publish", "发布到 main")]
        for act, label in order:
            cmd, err = build_cmd(act)
            if err:
                return None, err
            steps.append((label, cmd))
        return MANAGER.start_pipeline("pipeline", steps)
    cmd, err = build_cmd(action)
    if err:
        return None, err
    return MANAGER.start(action, cmd)


class Handler(BaseHTTPRequestHandler):
    server_version = "blogadmin/1.0"

    def log_message(self, fmt, *args):
        pass

    # ── 基础输出 ──────────────────────────────────────────
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        if not os.path.isfile(path):
            self.send_error(404)
            return
        ext = os.path.splitext(path)[1]
        body = open(path, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except ValueError:
            return {}

    # ── 路由 ─────────────────────────────────────────────
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        path = u.path

        if path in ("/", "/admin", "/admin/"):
            self.send_file(os.path.join(UI, "index.html"))
            return
        if path.startswith("/admin/"):
            name = os.path.basename(path)          # 不允许 ../ 穿越
            target = os.path.join(UI, name)
            # 分页用无扩展名地址：/admin/source → source.html
            if name and "." not in name:
                target += ".html"
            self.send_file(target)
            return
        # 顺手把构建好的站点也挂出来，方便点开预览（只放公开产物）
        if path in PUBLIC_FILES or path.startswith(PUBLIC_PREFIXES):
            rel = path.lstrip("/")
            target = os.path.normpath(os.path.join(ROOT, rel))
            if target.startswith(ROOT) and os.path.isfile(target):
                self.send_file(target)
                return
            self.send_error(404)
            return
        if path == "/api/state":
            self.send_json(state())
            return
        if path == "/api/account":
            # 拉某账户的仓库清单：只查列表（1 次分页请求），不做 docs/README 检查
            owner = (q.get("owner") or [""])[0].strip()
            if not owner:
                self.send_json({"error": "缺少 owner"}, 400)
                return
            refresh = (q.get("refresh") or ["0"])[0] == "1"
            forks = (q.get("forks") or ["0"])[0] == "1"
            limit = int((q.get("limit") or ["200"])[0] or 200)
            cached_path = os.path.join(ROOT, ".cache", "account.json")
            if not refresh and os.path.exists(cached_path):
                try:
                    cached = json.load(open(cached_path, encoding="utf-8"))
                    if cached.get("owner") == owner:
                        cached["cached"] = True
                        self.send_json(cached)
                        return
                except ValueError:
                    pass
            cmd = [sys.executable, os.path.join(ROOT, "scripts", "sync_github.py"),
                   "--names", "--owner", owner, "--limit", str(max(limit, 200))]
            if forks:
                cmd.append("--include-forks")
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=40)
            if r.returncode != 0 or not os.path.exists(cached_path):
                tail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
                self.send_json({"error": "拉取清单失败：" + " / ".join(tail)}, 502)
                return
            data = json.load(open(cached_path, encoding="utf-8"))
            data["cached"] = False
            self.send_json(data)
            return
        if path == "/api/probe":
            p = os.path.join(ROOT, ".cache", "probe.json")
            if os.path.exists(p):
                self.send_json(json.load(open(p, encoding="utf-8")))
            else:
                self.send_json({"owner": "", "repos": []})
            return
        if path == "/api/job":
            job = MANAGER.get((q.get("id") or [""])[0])
            if not job:
                self.send_json({"error": "任务不存在"}, 404)
                return
            since = int((q.get("since") or ["0"])[0])
            self.send_json(job.snapshot(since))
            return
        if path == "/api/story":
            pid = (q.get("id") or [""])[0]
            fp = story_path(pid)
            if not fp:
                self.send_json({"error": "没有这个项目"}, 404)
                return
            exists = os.path.isfile(fp)
            md = open(fp, encoding="utf-8").read() if exists else ""
            self.send_json({"id": pid, "exists": exists, "markdown": md,
                            "path": os.path.relpath(fp, ROOT)})
            return
        if path == "/api/story/preview":
            pid = (q.get("id") or [""])[0]
            fp = story_path(pid)
            if not fp or not os.path.isfile(fp):
                self.send_json({"error": "还没有这篇整理稿"}, 404)
                return
            import markdown_lite
            meta, body = markdown_lite.parse_front_matter(open(fp, encoding="utf-8").read())
            html, toc = markdown_lite.to_html(body)
            self.send_json({"html": html, "toc": toc})
            return
        if path == "/api/scaffold":
            items = scaffold.plan()
            self.send_json({
                "repos": [{k: v for k, v in i.items() if not k.startswith("_")} for i in items],
                "missing": sum(1 for i in items if not i["hasStory"]),
            })
            return
        if path == "/api/log":
            job = MANAGER.get((q.get("id") or [""])[0])
            if not job:
                self.send_error(404)
                return
            body = "\n".join(job.lines).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="job-{job.id}.log"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/diff":
            self.send_json({"stat": git("diff", "--stat"), "cached": git("diff", "--cached", "--stat")})
            return
        self.send_error(404)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        body = self.read_body()

        if u.path == "/api/config":
            cfg = siteconfig.load()
            for section in ("site", "source", "build"):
                if isinstance(body.get(section), dict):
                    cfg[section].update(body[section])
            mode = cfg["source"].get("mode")
            if mode not in siteconfig.VALID_MODES:
                self.send_json({"error": f"mode 只能是 {'/'.join(siteconfig.VALID_MODES)}"}, 400)
                return
            for key in ("repos", "urls"):
                if isinstance(cfg["source"].get(key), str):
                    cfg["source"][key] = [r.strip() for r in cfg["source"][key].splitlines() if r.strip()]
            # 去重：同一个仓库贴两遍不该变成两次探测、两条同步目标
            if cfg["source"].get("urls"):
                keep, seen = [], set()
                for u in cfg["source"]["urls"]:
                    key = sync_github.parse_spec(u)
                    if key and key in seen:
                        continue
                    seen.add(key)
                    keep.append(u)
                cfg["source"]["urls"] = keep
            if cfg["source"].get("repos"):
                out = []
                for r in cfg["source"]["repos"]:
                    if r and r not in out:
                        out.append(r)
                cfg["source"]["repos"] = out
            cfg = siteconfig.normalize(cfg)
            siteconfig.save(cfg)
            self.send_json({"ok": True, "config": cfg})
            return

        if u.path == "/api/scaffold":
            ids = body.get("ids")
            if ids is not None and not isinstance(ids, list):
                self.send_json({"error": "ids 必须是数组"}, 400)
                return
            res = scaffold.write(ids, force=bool(body.get("force")))
            self.send_json({"ok": True, **res})
            return

        if u.path == "/api/story":
            pid = (body.get("id") or "").strip()
            md = body.get("markdown")
            fp = story_path(pid)
            if not fp:
                self.send_json({"error": "没有这个项目"}, 404)
                return
            if not isinstance(md, str):
                self.send_json({"error": "markdown 必须是文本"}, 400)
                return
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            if os.path.exists(fp):
                bak = os.path.join(ROOT, ".cache", "stories", pid + ".md.bak")
                os.makedirs(os.path.dirname(bak), exist_ok=True)
                open(bak, "w", encoding="utf-8").write(open(fp, encoding="utf-8").read())
            tmp = fp + ".tmp"
            open(tmp, "w", encoding="utf-8").write(md)
            os.replace(tmp, fp)
            self.send_json({"ok": True, "bytes": len(md.encode("utf-8")),
                            "path": os.path.relpath(fp, ROOT)})
            return

        if u.path == "/api/run":
            job, err = run_action((body.get("action") or "").strip())
            if err:
                self.send_json({"error": err}, 400)
                return
            self.send_json({"ok": True, "job": job.snapshot(0)})
            return

        if u.path == "/api/job/cancel":
            if MANAGER.current and MANAGER.current.status == "running":
                MANAGER.current.cancel()
                self.send_json({"ok": True})
            else:
                self.send_json({"error": "没有在跑的任务"}, 400)
            return

        self.send_error(404)


def main():
    global PORT
    port = PORT
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    PORT = port

    if git("rev-parse", "--abbrev-ref", "HEAD") not in ("admin", ""):
        print("提示：当前不在 admin 分支，管理端只改源码与数据，产物发布请用 publish.py")

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"管理端：http://127.0.0.1:{port}/admin/")
    print(f"仓库：{ROOT}")
    print("只监听本机回环地址，Ctrl+C 结束。")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
