#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把管理端当成一个本地常驻服务来管：起、停、看状态、开窗口。

    python3 scripts/appctl.py start     # 交给 launchd 常驻（崩了自动拉起）
    python3 scripts/appctl.py stop
    python3 scripts/appctl.py status
    python3 scripts/appctl.py open      # 用默认浏览器打开 /admin/

为什么用 launchd：直接在 shell 里 Popen 出来的进程，会随发起它的命令一起被回收，
表现就是「页面在，但一会儿接口就 Failed to fetch」。launchd 托管的进程独立于终端会话。
不装依赖，只在本机回环地址上跑。
"""
import os
import plistlib
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
PID = os.path.join(CACHE, "admin.pid")
LOG = os.path.join(CACHE, "admin.log")
ERR = os.path.join(CACHE, "admin.err.log")
URL = "http://127.0.0.1:8800/admin/"
LABEL = "com.larkerdev.chuangzuozhi.admin"
PLIST = os.path.expanduser("~/Library/LaunchAgents/%s.plist" % LABEL)
UID = str(os.getuid())
DOMAIN = "gui/%s" % UID
TARGET = "%s/%s" % (DOMAIN, LABEL)


def py():
    if os.path.exists("/usr/bin/python3"):
        return "/usr/bin/python3"
    return shutil.which("python3") or sys.executable


def alive():
    try:
        with urllib.request.urlopen(URL, timeout=1.2) as r:
            return r.status == 200
    except Exception:
        return False


def launchctl(*args):
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def write_plist():
    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    data = {
        "Label": LABEL,
        "ProgramArguments": [py(), os.path.join(ROOT, "admin", "server.py")],
        "WorkingDirectory": ROOT,
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 3,
        "ProcessType": "Interactive",
        "StandardOutPath": LOG,
        "StandardErrorPath": ERR,
        "EnvironmentVariables": {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
                                 "PYTHONUNBUFFERED": "1"},
    }
    with open(PLIST, "wb") as fh:
        plistlib.dump(data, fh)
    return PLIST


def wait_up(seconds=12):
    for _ in range(int(seconds / 0.25)):
        if alive():
            return True
        time.sleep(0.25)
    return False


def read_pid():
    try:
        out = launchctl("print", TARGET).stdout
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("pid = "):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return ""


def start():
    if alive():
        print("已在运行：" + URL)
        return 0
    write_plist()
    r = launchctl("bootstrap", DOMAIN, PLIST)
    if r.returncode != 0 and "already bootstrapped" not in (r.stderr or ""):
        # 已登记但没跑起来：先踢一脚再等
        launchctl("kickstart", "-k", TARGET)
    else:
        launchctl("kickstart", "-k", TARGET)
    if wait_up():
        pid = read_pid()
        print("已启动：%s（launchd 常驻%s，日志 .cache/admin.log）" % (URL, "，pid %s" % pid if pid else ""))
        return 0
    print("起服务超时。最近输出：")
    for p in (ERR, LOG):
        if os.path.exists(p):
            with open(p, "rb") as fh:
                tail = fh.read()[-800:].decode("utf-8", "replace")
            if tail.strip():
                print("--- %s\n%s" % (os.path.basename(p), tail.rstrip()))
    return 1


def stop():
    if os.path.exists(PLIST):
        launchctl("bootout", TARGET)
        launchctl("unload", PLIST)
    # 兜底：清掉遗留的监听进程（socket 释放有延迟，多试几轮）
    for _ in range(10):
        leftover = subprocess.run(["lsof", "-ti", "tcp:8800"], capture_output=True, text=True).stdout.split()
        if not leftover:
            break
        for pid in leftover:
            try:
                os.kill(int(pid), 15)
            except Exception:
                pass
        time.sleep(0.3)
    if os.path.exists(PID):
        os.remove(PID)
    if alive():
        print("仍有人在 8800 上应答，可能不是本项目起的；用 lsof -i tcp:8800 看看")
        return 1
    print("已停止（launchd 已注销，端口 8800 释放）")
    return 0


def status():
    if alive():
        pid = read_pid()
        print("运行中 " + URL)
        print("托管：launchd %s%s" % (LABEL, "（pid %s）" % pid if pid else ""))
    else:
        print("未运行 " + URL)
        print("提示：python3 scripts/appctl.py start，或双击「创作志管理端」")
    return 0


def restart():
    stop()
    time.sleep(0.5)
    return start()


def open_app():
    if not alive():
        start()
    webbrowser.open(URL)
    print("已请求打开：" + URL)
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    sys.exit({"start": start, "stop": stop, "restart": restart,
                  "status": status, "open": open_app}.get(cmd, status)())
