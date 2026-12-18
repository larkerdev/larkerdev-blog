#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""后台任务：同一时刻只跑一个，输出按行缓存，供管理页轮询。

不依赖第三方库；子进程用 -u 保证输出不被缓冲，前端才能看到实时日志。
"""
import json
import os
import signal
import subprocess
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, ".cache", "jobs.json")


def load_history():
    """最近若干次任务的结果，用来在页面上标「这步上次跑成什么样」。"""
    try:
        with open(HISTORY, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_history(items):
    os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
    tmp = HISTORY + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items[-40:], f, ensure_ascii=False, indent=1)
    os.replace(tmp, HISTORY)


class Job:
    def __init__(self, name, cmd, steps=None):
        self.id = uuid.uuid4().hex[:8]
        self.name = name
        self.cmd = cmd
        self.steps = steps or []
        self.lines = []
        self.status = "running"        # running | done | failed | cancelled
        self.code = None
        self.started = time.time()
        self.ended = None
        self._proc = None
        self._lock = threading.Lock()

    def record(self):
        return {
            "name": self.name,
            "status": self.status,
            "code": self.code,
            "started": int(self.started),
            "ended": int(self.ended or time.time()),
            "elapsed": int((self.ended or time.time()) - self.started),
            "steps": self.steps,
            "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started)),
        }

    def append(self, line):
        with self._lock:
            self.lines.append(line.rstrip("\n"))

    def snapshot(self, since=0):
        with self._lock:
            return {
                "id": self.id,
                "name": self.name,
                "status": self.status,
                "code": self.code,
                "started": int(self.started),
                "elapsed": int((self.ended or time.time()) - self.started),
                "total": len(self.lines),
                "lines": self.lines[since:],
            }

    def cancel(self):
        if self._proc and self._proc.poll() is None:
            self.status = "cancelled"
            try:
                os.killpg(os.getpgid(self._proc.pid), signal.SIGTERM)
            except Exception:
                self._proc.terminate()


class Manager:
    def __init__(self):
        self.current = None
        self.history = []

    def start(self, name, args, cwd=ROOT):
        if self.current and self.current.status == "running":
            return None, "已有任务在跑，等它结束或取消"
        cmd = ["python3", "-u"] + args
        job = Job(name, " ".join(cmd))
        job.append("$ " + job.cmd)

        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        proc = subprocess.Popen(
            cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1, env=env, start_new_session=True,
        )
        job._proc = proc

        def pump():
            for line in proc.stdout:
                job.append(line)
            code = proc.wait()
            job.code = code
            if job.status != "cancelled":
                job.status = "done" if code == 0 else "failed"
            job.ended = time.time()
            job.append(f"[{'完成' if code == 0 else f'退出码 {code}'}] 用时 {int(job.ended - job.started)} 秒")
            items = load_history()
            items.append(job.record())
            save_history(items)

        threading.Thread(target=pump, daemon=True).start()
        self.current = job
        self.history.append(job)
        del self.history[:-20]
        return job, None

    def start_pipeline(self, name, steps, cwd=ROOT):
        """按顺序跑多步：任何一步非 0 就停，后面的不再跑。

        steps 是 [(label, argv), ...]；argv 不含 python3。
        """
        if self.current and self.current.status == "running":
            return None, "已有任务在跑，等它结束或取消"
        labels = [label for label, _ in steps]
        job = Job(name, " → ".join(labels), steps=labels)
        job.append("$ 全流程：" + " → ".join(labels))

        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")

        def pump():
            code = 0
            for i, (label, argv) in enumerate(steps, 1):
                if job.status == "cancelled":
                    break
                job.append("")
                job.append(f"[{i}/{len(steps)}] {label}")
                cmd = ["python3", "-u"] + argv
                job.append("$ " + " ".join(cmd))
                try:
                    proc = subprocess.Popen(
                        cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, bufsize=1, env=env, start_new_session=True,
                    )
                except OSError as e:
                    job.append(f"启动失败：{e}")
                    code = 1
                    break
                job._proc = proc
                for line in proc.stdout:
                    job.append(line)
                code = proc.wait()
                if code != 0:
                    job.append(f"这一步失败（退出码 {code}），后面的步骤不再执行")
                    break
            job.code = code
            if job.status != "cancelled":
                job.status = "done" if code == 0 else "failed"
            job.ended = time.time()
            job.append(f"[{'完成' if code == 0 else f'退出码 {code}'}] 用时 {int(job.ended - job.started)} 秒")
            items = load_history()
            items.append(job.record())
            save_history(items)

        threading.Thread(target=pump, daemon=True).start()
        self.current = job
        self.history.append(job)
        del self.history[:-20]
        return job, None

    def get(self, job_id):
        for job in self.history:
            if job.id == job_id:
                return job
        return None


MANAGER = Manager()
