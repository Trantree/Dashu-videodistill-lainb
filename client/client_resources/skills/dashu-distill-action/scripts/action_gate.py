#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""蒸馏落地闸（dashu-distill-action 的可执行件，260925 立）。

规矩过去只写在正文里：「蒸馏完必须当场做掉至少一个真动作」。本脚本把它变成机器闸——
读一份蒸馏报告的『落地记录』段，逐条验证它声称改过/建过的文件：
  ① 路径存在；② 是文件不是空壳（>0 字节）；③ 修改时间不早于报告自身时间（防"早就存在"充数）；
  ④ 报告里若只写"本周/待评估/后续跟进"这类空口话，直接判不通过。
退出码 0＝有真落地；1＝空头支票；2＝参数/文件问题。

用法：
  python action_gate.py <蒸馏报告.md> [--since-fallback 30d] [--verbose]
"""
import argparse, os, re, sys, time

PLACEHOLDER = ("本周", "待评估", "后续跟进", "建议考虑", "应该有用", "TODO", "待办", "计划", "将要")
KEYWORDS = ("落地记录", "真动作", "改了什么", "落地动作", "做了什么")


def section(text):
    blocks = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("#") and any(k in l for k in KEYWORDS):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("#"):
                j += 1
            blocks.append("\n".join(lines[i:j]))
            i = j
        else:
            i += 1
    return "\n".join(blocks)


def paths_in(txt):
    out = []
    for m in re.finditer(r"[A-Za-z]:[\\/][^\s`\"'<>|，、）)；;。]*", txt):
        p = m.group(0).rstrip("，。;；,)）")
        if len(p) > 5:
            out.append(p)
    for m in re.finditer(r"`([^`\n]{4,240})`", txt):
        t = m.group(1)
        if re.match(r"^\.?[\w\-./\\]+\.(md|py|json|js|css|html|txt|csv|bat|ps1)$", t):
            out.append(t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--allow-backdate", type=int, default=24,
                    help="落地件允许比报告早多少小时（默认 24h：正常顺序是当场做完再补报告）。超过即判拿旧件充数")
    a = ap.parse_args()
    if not os.path.isfile(a.report):
        print("报告不存在：", a.report, file=sys.stderr)
        return 2
    text = open(a.report, encoding="utf-8", errors="replace").read()
    rep_t = os.path.getmtime(a.report)
    sec = section(text)
    body = sec or text
    ok, bad = [], []
    cands = paths_in(sec or text)
    if not sec:
        bad.append("没有『落地记录／真动作』章节——蒸馏报告写完就交付，按规矩不算完")
    plist = paths_in(sec)
    if not plist:
        bad.append("落地记录里没有写出具体文件路径（只写动作名不给路径＝不可验证）")
    for p in plist:
        full = p if os.path.isabs(p) else os.path.join(r".", p)
        if not os.path.exists(full):
            bad.append(f"声称改过但文件不存在：{p}")
            continue
        if os.path.isfile(full) and os.path.getsize(full) == 0:
            bad.append(f"文件存在但是 0 字节空壳：{p}")
            continue
        mt = os.path.getmtime(full)
        drift = rep_t - mt
        if drift <= a.allow_backdate * 3600:
            ok.append("%s（落地件时间 %s，与报告相差 %s）" % (p, time.strftime("%m-%d %H:%M", time.localtime(mt)),
                          ("%.0f 分钟内" % (drift / 60)) if drift < 7200 else ("%.1f 小时前" % (drift / 3600))))
        else:
            bad.append(f"落地件比报告早于 {a.allow_backdate} 小时以上，疑似拿旧件充数：{p}"
                       f"（{time.strftime('%m-%d %H:%M', time.localtime(mt))}）")
    ph = [w for w in PLACEHOLDER if w in body and not any(k in body for k in ("改", "建", "跑", "写入"))]
    if ph and not ok:
        bad.append("只出现空口词没有可验证动作：" + "/".join(ph))
    print(f"[action_gate] {os.path.basename(a.report)}｜可验证真动作 {len(ok)} 项｜不合格 {len(bad)} 项")
    for x in (ok if a.verbose else ok[:5]):
        print("   ✅", x)
    for x in bad:
        print("   ❌", x)
    print("   结论：" + ("通过（当场真做了）" if ok and not bad else "不通过——禁止交付，回去做掉再跑"))
    return 0 if (ok and not bad) else 1


if __name__ == "__main__":
    sys.exit(main())
