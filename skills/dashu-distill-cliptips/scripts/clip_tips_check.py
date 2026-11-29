#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""clip_tips_check.py —— G-FRAME 画面证据闸（260929 v4 五板块制）

规矩：剪辑技巧板块里，前3秒 / 首帧 / 尾帧 三块必须各有
  1) 至少一个「实测存在的 .png 帧文件」引用
  2) 至少一个 mm:ss 或 hh:mm:ss 时间码
不然就是"描述"不是"复刻参数"。

用法：
  python clip_tips_check.py --report <蒸馏报告.md> [--evidence-root <证据包目录>]
退出码：0=通过；1=缺项；2=用法错。
"""
import argparse
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TIME = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
PNG = re.compile(r"[\w\-.\\/\u4e00-\u9fff]+\.png", re.I)


def read(p):
    return io.open(p, encoding="utf-8-sig", errors="replace").read()


def find_block_table(text, heading_keys):
    lines = text.split("\n")
    blocks, cur = [], []
    for ln in lines:
        if ln.strip().startswith("|"):
            cur.append(ln)
        else:
            if cur:
                blocks.append(cur)
                cur = []
    if cur:
        blocks.append(cur)
    for tb in blocks:
        head = tb[0] if tb else ""
        if all(k in head for k in heading_keys):
            return tb
    return None


def section_text(text, heading_kw):
    lines = text.split("\n")
    start, level = None, None
    for i, ln in enumerate(lines):
        s = ln.lstrip()
        if s.startswith("#") and all(k in ln for k in heading_kw):
            start, level = i, len(ln) - len(s)
            break
    if start is None:
        return ""
    out = []
    for ln in lines[start + 1:]:
        s = ln.lstrip()
        if s.startswith("#"):
            if len(ln) - len(s) <= level:
                break
            continue
        out.append(ln)
    return "\n".join(out)


def cells_of(ln):
    s = ln.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--evidence-root", default=None)
    a = ap.parse_args()
    if not os.path.isfile(a.report):
        print("报告不存在：", a.report)
        return 2

    text = read(a.report)
    root = a.evidence_root or os.path.dirname(os.path.abspath(a.report))
    problems = []
    found_png_total = 0

    # 三块必检：前3秒 / 首帧 / 尾帧
    BLOCKS = [
        ("前3秒", (["3.1"], ["前 3 秒", "前3秒"])),
        ("首帧", (["3.3"], ["首帧"])),
        ("尾帧", (["3.4"], ["尾帧"])),
    ]

    OTHER_LABELS = ["前3秒", "前 3 秒", "首帧", "尾帧"]

    def pick_section(nums, labels):
        # 1) 先按小节号定位（3.1/3.3/3.4），最准
        for n in nums:
            sec = section_text(text, [n])
            if sec.strip():
                return sec
        # 2) 退回按标题词定位，但必须排除命中其他块的小节
        for lb in labels:
            for ln in text.split("\n"):
                s = ln.lstrip()
                if not s.startswith("#"):
                    continue
                if lb not in ln:
                    continue
                if any(o in ln for o in OTHER_LABELS if o != lb):
                    continue
                return section_text(text, [lb])
        return ""

    for label, kws in BLOCKS:
        sec = pick_section(kws[0], kws[1])
        if not sec.strip():
            problems.append((label, "报告里找不到该小节标题"))
            continue
        body = "\n".join(ln for ln in sec.split("\n") if not ln.strip().startswith("|"))
        pngs = PNG.findall(sec)
        times = TIME.findall(sec)
        found_png_total += len(pngs)
        # 帧文件必须真实存在
        exist = 0
        missing = []
        for p in pngs:
            cand = p if os.path.isabs(p) else os.path.join(root, p.replace("/", os.sep))
            if os.path.isfile(cand):
                exist += 1
            else:
                missing.append(p)
        if not pngs:
            problems.append((label, "无 .png 帧文件引用"))
        elif exist == 0:
            problems.append((label, "帧文件全部不存在：%s" % ", ".join(missing[:3])))
        if not times:
            problems.append((label, "无 mm:ss 时间码"))
        # 密度：前3秒段至少 3 格（0-1/1-2/2-3），首帧与尾帧至少 1 条实存帧引用
        if label == "前3秒":
            grid = re.findall(r"0?\d:\d{2}\s*[–\-~至]\s*0?\d:\d{2}", sec)
            if len(grid) < 3:
                problems.append((label, "0-3s 逐格不足 3 格（现有 %d），须拆成 0-1s/1-2s/2-3s" % len(grid)))
        else:
            real = 0
            for p in pngs:
                cand = p if os.path.isabs(p) else os.path.join(root, p.replace("/", os.sep))
                if os.path.isfile(cand):
                    real += 1
            if real < 1:
                problems.append((label, "无实存帧文件"))

    print("帧文件引用总数=%d" % found_png_total)
    for where, why in problems:
        print("  FAIL [%s] %s" % (where, why))
    print("-" * 60)
    if problems:
        print("判定：G-FRAME 不通过 → 补密抽帧与时间码后重跑")
        return 1
    print("判定：G-FRAME 通过（前3秒/首帧/尾帧 各有实存帧图 + 时间码）")
    return 0


if __name__ == "__main__":
    sys.exit(main())


