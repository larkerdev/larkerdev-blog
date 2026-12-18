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
        # 两种抓取方式：account=按账户（全部/清单）；url=按仓库链接（可多个，跨账户）
        "mode": "account",       # account | url
        "owner": "larkerdev",
        "scope": "list",         # 仅 account 模式：all | list
        "repos": [],             # account + list 模式用
        "urls": [],              # url 模式用：github 链接或 owner/name
        "includeForks": False,
        "limit": 50,
        "archive": True,
    },
    "build": {"mirrorSpa": True, "autoPush": False},
}

VALID_MODES = ("account", "url")
LEGACY_MODES = {"all": ("account", "all"), "list": ("account", "list"), "repo": ("url", "list")}


def normalize(cfg):
    """兼容老配置：mode=all/list/repo → mode=account/url + scope。"""
    src = cfg.get("source") or {}
    mode = src.get("mode")
    if mode in LEGACY_MODES:
        src["mode"], src["scope"] = LEGACY_MODES[mode]
    if src.get("mode") not in VALID_MODES:
        src["mode"] = "account"
    if src.get("scope") not in ("all", "list"):
        src["scope"] = "list"
    src.setdefault("urls", [])
    if not isinstance(src.get("urls"), list):
        src["urls"] = []
    cfg["source"] = src
    return cfg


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
            cfg = _merge(DEFAULTS, json.load(f))
    except (OSError, ValueError):
        cfg = json.loads(json.dumps(DEFAULTS))
    return normalize(cfg)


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
