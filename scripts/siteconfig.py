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
        # 品牌后缀（顶栏「品牌 + 后缀」）与左上角方章里那个字
        "suffix": "创作志",
        "mark": "记",
        "description": "GitHub 项目索引与创作过程记录。",
        "repo": "https://github.com/larkerdev",
        # 前端默认风格：paper 纸墨 / minimal 素白 / magazine 杂志 / night 暗夜
        "theme": "paper",
        # 首页首屏：眉标 / 大标题 / 摘要。大标题里换行=分行；摘要可用 {brand} 占位
        "eyebrow": "2024 — 2026 · 项目手记",
        "heroTitle": "把做过的东西，\n连同怎么做的，一起留下来。",
        "heroLead": "这里收录 GitHub 账户 {brand} 下的项目。每个项目除了「是什么」，还整理了一份「怎么做」——来自项目自己的 docs 目录，没有文档的也如实标注。",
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
        # 抓回来的结果怎么写进 data/github.json：
        # replace=只保留这次抓到的；update=这次抓到的覆盖同名记录、其余保留；append=只补没有的仓库
        "merge": "replace",
    },
    "build": {"mirrorSpa": True, "autoPush": False},
}

VALID_THEMES = ("paper", "minimal", "magazine", "night")
VALID_MODES = ("account", "url")
VALID_MERGES = ("replace", "update", "append")
MERGE_LABEL = {"replace": "覆盖", "update": "更新", "append": "追加"}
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
    if src.get("merge") not in VALID_MERGES:
        src["merge"] = "replace"
    cfg["source"] = src
    site = cfg.get("site") or {}
    if site.get("theme") not in VALID_THEMES:
        site["theme"] = "paper"
    cfg["site"] = site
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
