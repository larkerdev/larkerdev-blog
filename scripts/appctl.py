#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把管理端当成一个本地网页应用来管：起服务、停服务、看状态、开窗口。

    python3 scripts/appctl.py start     # 后台起服务（已在跑就跳过）
    python3 scripts/appctl.py stop
    python3 scripts/appctl.py status
    python3 scripts/appctl.py open      # 用默认浏览器打开 /admin/

不装依赖，只在本机回环地址上跑。
"""
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable or "python3"
PID = os.path.join(ROOT, ".cache", "admin.pid")
LOG = os.path.join(ROOT, ".cache", "admin.log")
URL = "http://127.0.0.1:8800/admin/"


def alive():
    try:
        with urllib.request.urlopen(URL, timeout=1.2) as r:
            return r.status == 200
    except Exception:
        return False


def start():
    if alive():
        print("已在运行：" + URL)
        return 0
    os.makedirs(os.path.dirname(PID), exist_ok=True)
    log = open(LOG, "ab")
    p = subprocess.Popen([PY, "admin/server.py"], cwd=ROOT,
                         stdout=log, stderr=log, start_new_session=True)
    with open(PID, "w") as fh:
        fh.write(str(p.pid))
    for _ in range(40):
        if alive():
            print(f"已启动：{URL}（pid {p.pid}，日志 .cache/admin.log）")
            return 0
        time.sleep(0.25)
    print("起服务超时，看 .cache/admin.log")
    return 1


def stop():
    if not os.path.exists(PID):
        print("没有 pid 文件；如果端口还占用，用 lsof -ti tcp:8800 | xargs kill")
        return 0
    pid = int(open(PID).read().strip() or 0)
    try:
        os.kill(pid, 15)
        print(f"已停止 pid {pid}")
    except ProcessLookupError:
        print("进程已不在")
    os.remove(PID)
    return 0


def status():
    print(("运行中 " if alive() else "未运行 ") + URL)
    return 0


def open_app():
    if not alive():
        start()
    webbrowser.open(URL)
    print("已请求打开：" + URL)
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    sys.exit({"start": start, "stop": stop, "status": status, "open": open_app}.get(cmd, status)())
