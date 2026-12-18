# -*- coding: utf-8 -*-
"""极简 Markdown → HTML：只覆盖本项目用到的语法。

支持：二级/三级标题（带锚点 id）、段落、无序/有序列表、引用、粗体、行内代码、链接、分割线。
不支持表格与嵌套列表——创作记录不需要，硬支持反而容易出错。
"""
import html
import re


def inline(text):
    t = html.escape(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def slug(text, used):
    """中文标题做锚点：保留字母数字，其余按序号兜底。"""
    base = re.sub(r"[^\w\u4e00-\u9fa5]+", "-", text).strip("-").lower()
    if not base:
        base = "section"
    key, i = base, 2
    while key in used:
        key = f"{base}-{i}"
        i += 1
    used.add(key)
    return key


def to_html(md):
    """返回 (html, toc)；toc 是 [(id, 标题), ...]，只收二级标题。"""
    lines = md.split("\n")
    out, toc, used = [], [], set()
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("### "):
            out.append(f"<h3>{inline(s[4:])}</h3>")
            i += 1
        elif s.startswith("## "):
            title = s[3:]
            hid = slug(title, used)
            toc.append((hid, title))
            out.append(f'<h2 id="{hid}">{inline(title)}</h2>')
            i += 1
        elif s.startswith("> "):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip("> ").strip())
                i += 1
            out.append("<blockquote><p>" + inline(" ".join(buf)) + "</p></blockquote>")
        elif re.match(r"^[-*] ", s):
            items = []
            while i < n and re.match(r"^[-*] ", lines[i].strip()):
                items.append(f"<li>{inline(lines[i].strip()[2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
        elif re.match(r"^\d+\. ", s):
            items = []
            while i < n and re.match(r"^\d+\. ", lines[i].strip()):
                items.append(f"<li>{inline(re.sub(r'^\d+\.\s*', '', lines[i].strip()))}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
        elif re.match(r"^---+$", s):
            out.append("<hr>")
            i += 1
        else:
            buf = []
            while i < n and lines[i].strip() and not re.match(r"^(#{2,3} |[-*] |\d+\. |> )", lines[i].strip()):
                buf.append(lines[i].strip())
                i += 1
            out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out), toc


def parse_front_matter(raw):
    meta, body = {}, raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].strip().split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = parts[2].strip()
    return meta, body
