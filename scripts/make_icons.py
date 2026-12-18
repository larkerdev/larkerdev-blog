#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成管理端的网页应用图标（192 / 512 PNG，无第三方依赖）。

    python3 scripts/make_icons.py

图形很简单：深红圆角底 + 三行白色「记录条」，和站点主色一致。
"""
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "admin", "ui")

BG = (140, 47, 39)
FG = (250, 246, 238)


def rounded(x, y, w, h, r):
    """判断点是否落在圆角矩形内。"""
    if x < 0 or y < 0 or x >= w or y >= h:
        return False
    cx = min(max(x, r), w - r)
    cy = min(max(y, r), h - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def draw(size):
    r = int(size * 0.22)
    bars = [  # (左边距比例, 宽度比例, 中心 y 比例)
        (0.24, 0.52, 0.34),
        (0.24, 0.40, 0.50),
        (0.24, 0.46, 0.66),
    ]
    bar_h = max(2, int(size * 0.055))
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            if not rounded(x, y, size, size, r):
                row += bytes((0, 0, 0, 0))
                continue
            color = BG
            for left, width, cy in bars:
                x0, x1 = int(size * left), int(size * (left + width))
                y0, y1 = int(size * cy) - bar_h // 2, int(size * cy) + bar_h // 2
                if x0 <= x <= x1 and y0 <= y <= y1:
                    color = FG
                    break
            row += bytes((*color, 255))
        rows.append(bytes(row))
    return rows


def write_png(path, size):
    rows = draw(size)
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return path


def main():
    os.makedirs(UI, exist_ok=True)
    for size in (192, 512):
        print("写入", write_png(os.path.join(UI, f"icon-{size}.png"), size))


if __name__ == "__main__":
    main()
