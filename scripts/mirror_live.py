#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 live/ 镜像到 spa/，让两个路径提供完全相同的页面。

live/ 是唯一手工维护的源目录；spa/ 只是同一份文件的副本，用来兼容
/spa/ 这个旧路径。脚本只拷贝 .html（页面里全是相对路径，复制即可用）。

用法：
    python3 scripts/mirror_live.py          # 有差异才写盘
    python3 scripts/mirror_live.py --check   # 只报告差异，不写盘
"""
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "live")
DST = os.path.join(ROOT, "spa")


def main():
    check_only = "--check" in sys.argv
    if not os.path.isdir(SRC):
        sys.exit("找不到 live/ 目录")
    os.makedirs(DST, exist_ok=True)

    names = sorted(f for f in os.listdir(SRC) if f.endswith(".html"))
    same, copied = [], []
    for name in names:
        a, b = os.path.join(SRC, name), os.path.join(DST, name)
        if os.path.exists(b) and filecmp.cmp(a, b, shallow=False):
            same.append(name)
            continue
        copied.append(name)
        if not check_only:
            shutil.copy2(a, b)

    # spa/ 里多出来的 .html 清掉，避免两步之后出现幽灵页
    extra = sorted(f for f in os.listdir(DST) if f.endswith(".html") and f not in names)
    for name in extra:
        if not check_only:
            os.remove(os.path.join(DST, name))

    if check_only:
        if copied or extra:
            print("spa/ 与 live/ 不一致：" + "、".join(copied + extra))
            sys.exit(1)
        print(f"一致：spa/ 与 live/ 的 {len(same)} 个页面完全相同")
        return

    if copied:
        print(f"镜像 live/ → spa/：更新 {len(copied)} 个页面（{'、'.join(copied)}）")
    else:
        print(f"镜像 live/ → spa/：{len(same)} 个页面已一致，无需写入")
    if extra:
        print("已删除 spa/ 中的多余页面：" + "、".join(extra))


if __name__ == "__main__":
    main()
