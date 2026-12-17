#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""site.config.json 的统一读写口，脚本与管理端共用。

配置只放「跟这台机器无关」的东西：站点信息、抓取源、构建选项。
管理端的端口、路径、日志位置由 admin/server.py 自己决定，不进配置。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "site.config.json")

DEFAULTS = {
    "site": {
        "title": "larkerdev 创作志",
        "brand": "larkerdev",
        "description": "GitHub 项目索引与创作过程记录。",
        "repo": "https://github.com/larkerdev",
    },
    "source": {
        "owner": "larkerdev",
        "mode": "list",          # all | list | repo
        "repos": [],
        "includeForks": False,
        "limit": 50,
        "archive": True,
    },
    "build": {"mirrorSpa": True, "autoPush": False},
}

VALID_MODES = ("all", "list", "repo")


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            return _merge(DEFAULTS, json.load(f))
    except (OSError, ValueError):
        return json.loads(json.dumps(DEFAULTS))


def save(cfg):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")


def get(path, default=None):
    """get("site.title") 这种点号取法。"""
    cur = load()
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur
